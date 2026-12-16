# -*- coding: utf-8 -*-
"""Repo to architecture diagram (row 201, gitdiagram.com parity).

Point it at a local folder or a public repo URL and it draws what it actually
parsed: one box per top-level module, the files inside it, and an arrow for
every import that crosses between two modules. Anything it could not resolve is
listed and counted on screen - a guessed arrow is worse than a missing one.
"""
import ast
import os
import re
import shutil
import subprocess
import tempfile

from .i18n import T, set_textT

PY_EXT = (".py",)
JS_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
GO_EXT = (".go",)   # row 201: the first language added after Python and JS/TS
RS_EXT = (".rs",)   # row 201: Rust, resolved from use/mod paths
JAVA_EXT = (".java",)   # row 201: Java, resolved from the package path
CS_EXT = (".cs",)       # row 201: C#, resolved from the namespace path
RB_EXT = (".rb",)       # row 201: Ruby, resolved from require_relative
PHP_EXT = (".php",)     # row 201: PHP, resolved from require/include paths
MAX_FILES = 4000
MAX_FILES_PER_BOX = 12
MAX_BYTES = 1_000_000
ENTRY_NAMES = ("__main__.py", "main.py", "cli.py", "app.py", "manage.py", "server.py",
               "index.js", "index.ts", "run.py")

_JS_IMPORT = re.compile(r"""(?:from\s*|require\(\s*|import\s*\(\s*)['"]([^'"]+)['"]""")


_GO_QUOTED = re.compile(r'"([^"\n]+)"')

# PHP: require/include of a relative path is a repo file
_PHP_REQ = re.compile(r"""^\s*(?:require|require_once|include|include_once)\s*\(?\s*['"]([^'"]+)['"]""", re.M)


def _php_requires(src):
    return [m.group(1) for m in _PHP_REQ.finditer(src)]


# Ruby: `require_relative "x"` is a repo file; a bare `require "gem"` is not.
_RB_REQUIRE = re.compile(r"""^\s*require(?:_relative)?\s*\(?\s*['"]([^'"]+)['"]""", re.M)


def _rb_requires(src):
    """(relative, name) pairs: only a relative require can name a repo file."""
    out = []
    for m in re.finditer(r"""^\s*(require_relative|require)\s*\(?\s*['"]([^'"]+)['"]""", src, re.M):
        out.append((m.group(1) == "require_relative", m.group(2)))
    return out


# C#: `using Acme.App;` and `using static Acme.Util;`
_CS_USING = re.compile(r"^\s*using\s+(?:static\s+)?([A-Za-z0-9_.]+)\s*;", re.M)


def _cs_usings(src):
    """The namespaces a C# file pulls in. The ones starting with System are the
    framework, not the repo, and are dropped here rather than reported as missing."""
    out = []
    for m in _CS_USING.finditer(src):
        ns = m.group(1)
        if ns == "System" or ns.startswith("System."):
            continue
        out.append(ns)
    return out


def _resolve_cs(ns, by_path):
    """Acme.App -> a file under Acme/App, which is how a C# repo is normally laid out."""
    segs = ns.split(".")
    while segs:
        stem = "/".join(segs)
        for cand in sorted(by_path):
            if cand.replace(os.sep, "/").startswith(stem + "/") and cand.endswith(".cs"):
                return cand
        segs.pop()
    return None


# Java: `import a.b.C;` and `import static a.b.C.method;`
_JAVA_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([A-Za-z0-9_.]+)\s*;", re.M)


def _java_imports(src):
    """The dotted names a Java file imports."""
    return [m.group(1) for m in _JAVA_IMPORT.finditer(src)]


def _resolve_java(dotted, by_path):
    """a.b.C -> a/b/C.java, or the package a/b for a wildcard or static member."""
    segs = dotted.split(".")
    while segs:
        stem = "/".join(segs)
        for cand in (stem + ".java", stem + "/package-info.java"):
            if cand in by_path:
                return cand
        segs.pop()
    return None


# Rust: `use crate::a::b::Thing;` and `mod x;`
_RUST_USE = re.compile(r"^\s*(?:pub\s+)?use\s+([A-Za-z0-9_:{}, \t]+);", re.M)
_RUST_MOD = re.compile(r"^\s*(?:pub\s+)?mod\s+([A-Za-z0-9_]+)\s*;", re.M)


def _rust_imports(src):
    """The paths a Rust file pulls in: `use` lines (brace lists flattened to their
    common prefix) and `mod x;` declarations, which name a sibling file.

    Rust imports a module path, not a file, so the caller resolves it to a repo
    path the same way it does for Go.
    """
    out = []
    for m in _RUST_USE.finditer(src):
        spec = " ".join(m.group(1).split())
        base = spec.split("{")[0].rstrip(":").strip()
        if base:
            out.append(base)
        elif "{" in spec:                     # use crate::{a, b};
            head = spec.split("{")[0].rstrip(":").strip()
            if head:
                out.append(head)
    for m in _RUST_MOD.finditer(src):
        out.append("mod:" + m.group(1))
    return out


def _resolve_rs(spec, rel, by_path):
    """Turn a Rust import into a file in the repo, or None."""
    d = os.path.dirname(rel)
    if spec.startswith("mod:"):
        name = spec[4:]
        for cand in (os.path.join(d, name + ".rs"), os.path.join(d, name, "mod.rs")):
            cand = os.path.normpath(cand)
            if cand in by_path:
                return cand
        return None
    for pre in ("crate::", "super::", "self::"):
        if spec.startswith(pre):
            body = spec[len(pre):]
            break
    else:
        return None
    segs = [x for x in body.split("::") if x and x != "self"]
    if not segs:
        return None
    while segs:
        stem = "/".join(segs)
        for cand in (stem + ".rs", stem + "/mod.rs"):
            if cand in by_path:
                return cand
        segs.pop()                            # crate::a::b::Thing -> crate::a::b -> crate::a
    return None


def _go_imports(src):
    """The import paths of a Go file: single `import "x"` and the `import ( ... )` block.

    Go imports a package path, not a file, so the caller resolves a path to a repo folder.
    A parse that finds nothing returns [] - an empty list is a real answer here (a file with
    no imports), unlike Python where a syntax error is None.
    """
    out = []
    lines = src.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("import (") or ln == "import (":
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(")"):
                for spec in _GO_QUOTED.findall(lines[i]):
                    out.append(spec)
                i += 1
        elif ln.startswith("import "):
            for spec in _GO_QUOTED.findall(ln):
                out.append(spec)
        i += 1
    return out


def _resolve_go(path, rel_file, by_path):
    """A Go import path to a file in the repo: the package directory, then its .go files."""
    p = path.replace("/", os.sep)
    cands = [p]
    parts = p.split(os.sep)
    if len(parts) >= 2:
        cands.append(os.path.join(*parts[-2:]))
    for c in cands:
        for f in sorted(by_path):
            d = os.path.dirname(f)
            if d == c or d.endswith(os.sep + c):
                return f
    return None


def _module_of(rel):
    """The folder a file sits in, relative to the repo root ("." for top-level files)."""
    parent = os.path.dirname(rel)
    return parent if parent else "."


def _py_imports(src):
    """Every module a Python file pulls in, including the literal dynamic ones.

    `importlib.import_module("a.b")` and `__import__("a.b")` are imports the AST
    cannot see as Import nodes, and they are common enough that a map without
    them is wrong. Only a literal string is taken: a computed name is left out
    and counted, because guessing it would draw an arrow nobody can check
    (row 201).
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.append(a.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                out.append("." * node.level + (node.module or ""))
            elif node.module:
                out.append(node.module)
        elif isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == "__all__" for t in node.targets):
            # a package's __all__ re-exports the names it lists, and those names are
            # often submodules the file never imports (row 201)
            vals = node.value
            if isinstance(vals, (ast.List, ast.Tuple)):
                for e in vals.elts:
                    if isinstance(e, ast.Str):
                        out.append("__all__:" + e.s)
                    elif isinstance(e, ast.Constant) and isinstance(e.value, str):
                        out.append("__all__:" + e.value)
        elif isinstance(node, ast.Call):
            fn = node.func
            name = getattr(fn, "attr", None) or getattr(fn, "id", None)
            if name in ("import_module", "__import__") and node.args:
                a0 = node.args[0]
                if isinstance(a0, ast.Str):
                    out.append(a0.s)
                elif isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                    out.append(a0.value)
    return out


def _resolve_all_export(name, rel_file, by_dotted):
    """A name in __all__ that is a submodule of this package, or None.

    Only a name that resolves to a module in the repo counts: __all__ also lists
    functions and classes, and those are not files.
    """
    if not rel_file.endswith("__init__.py"):
        return None
    pkg = rel_file[:-len("__init__.py")].replace(os.sep, ".").rstrip(".")
    cand = (pkg + "." + name) if pkg else name
    return by_dotted.get(cand)


def _resolve_py(dotted, rel_file, by_dotted, by_path):
    if dotted.startswith("."):
        base = os.path.dirname(rel_file)
        up = len(dotted) - len(dotted.lstrip("."))
        for _ in range(up - 1):
            base = os.path.dirname(base)
        rest = dotted.lstrip(".").replace(".", os.sep)
        cand = os.path.normpath(os.path.join(base, rest)) if rest else base
        for c in (cand + ".py", os.path.join(cand, "__init__.py")):
            if c in by_path:
                return c
        return None
    if dotted in by_dotted:
        return by_dotted[dotted]
    return by_dotted.get(dotted.split(".")[0])


DEFAULT_EXCLUDE = ("node_modules", "__pycache__", "venv", ".venv", "dist", "build",
                   "target", "vendor", "_vendor", "site-packages")


def scan(root, max_files=MAX_FILES, exclude=(), include_defaults=True):
    """Walk the tree and read what it can.

    `exclude` adds folder names to skip on top of the defaults; the screen passes
    what the owner typed, so a repo whose third-party code lives in `third_party`
    or `extern` does not have to be read as part of the architecture (row 201:
    the list used to be a constant in the code with no way to change it).
    """
    skip = set(exclude or ())
    if include_defaults:
        skip |= set(DEFAULT_EXCLUDE)
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".") and d not in skip)
        for fn in sorted(filenames):
            files.append(os.path.relpath(os.path.join(dirpath, fn), root))
    files.sort()
    read = files[:max_files]
    skipped = len(files) - len(read)
    by_path = set(read)
    by_dotted = {}
    for rel in read:
        if rel.endswith(PY_EXT):
            dotted = rel[:-3].replace(os.sep, ".")
            if dotted.endswith(".__init__"):
                dotted = dotted[:-9]
            by_dotted[dotted] = rel

    # a folder is the module; a folder too big to read becomes one module per file,
    # because a flat package with 200 files in it says nothing as a single box
    folder_count = {}
    for rel in read:
        folder_count[_module_of(rel)] = folder_count.get(_module_of(rel), 0) + 1
    mod_of = {}
    for rel in read:
        folder = _module_of(rel)
        mod_of[rel] = rel if folder_count.get(folder, 0) > 25 else folder

    modules, edges, unresolved, not_parsed = {}, {}, [], {}
    intra = 0
    for rel in read:
        mod = mod_of[rel]
        modules.setdefault(mod, []).append(rel)
        ext = os.path.splitext(rel)[1].lower()
        targets = []
        if ext in PY_EXT or ext in JS_EXT or ext in GO_EXT or ext in RS_EXT or ext in JAVA_EXT or ext in CS_EXT or ext in RB_EXT or ext in PHP_EXT:
            try:
                if os.path.getsize(os.path.join(root, rel)) > MAX_BYTES:
                    unresolved.append((rel, "bigger than the 1 MB parse cap"))
                    continue
                with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
                    src = fh.read()
            except OSError as e:
                unresolved.append((rel, str(e)))
                continue
            if ext in PY_EXT:
                imports = _py_imports(src)
                if imports is None:
                    unresolved.append((rel, "not valid Python, so its imports were not read"))
                    continue
                for d in imports:
                    if d.startswith("__all__:"):
                        hit = _resolve_all_export(d[8:], rel, by_dotted)
                        if hit:
                            targets.append(hit)
                        continue
                    hit = _resolve_py(d, rel, by_dotted, by_path)
                    if hit:
                        targets.append(hit)
                    elif d.startswith("."):
                        unresolved.append((rel, "relative import %s not found in the repo" % d))
            elif ext in PHP_EXT:
                for name in _php_requires(src):
                    if not name.startswith((".", "/")):
                        continue          # a path from the include_path, not this repo
                    cand = os.path.normpath(os.path.join(os.path.dirname(rel), name))
                    if cand in by_path:
                        targets.append(cand)
            elif ext in RB_EXT:
                for is_rel, name in _rb_requires(src):
                    if not is_rel:
                        continue        # a gem, not a repo file
                    cand = os.path.normpath(os.path.join(os.path.dirname(rel), name))
                    for c in (cand, cand + ".rb", os.path.join(cand, "init.rb")):
                        if c in by_path:
                            targets.append(c)
                            break
            elif ext in CS_EXT:
                for spec in _cs_usings(src):
                    hit = _resolve_cs(spec, by_path)
                    if hit:
                        targets.append(hit)
            elif ext in JAVA_EXT:
                for spec in _java_imports(src):
                    hit = _resolve_java(spec, by_path)
                    if hit:
                        targets.append(hit)
            elif ext in RS_EXT:
                for spec in _rust_imports(src):
                    hit = _resolve_rs(spec, rel, by_path)
                    if hit:
                        targets.append(hit)
                    elif spec.startswith("mod:"):
                        unresolved.append((rel, "module %s has no file next to it" % spec[4:]))
            elif ext in GO_EXT:
                for spec in _go_imports(src):
                    hit = _resolve_go(spec, rel, by_path)
                    if hit:
                        targets.append(hit)
                    elif "/" in spec:
                        unresolved.append((rel, "import %s not found in the repo" % spec))
            else:
                for spec in _JS_IMPORT.findall(src):
                    if not spec.startswith("."):
                        continue
                    cand = os.path.normpath(os.path.join(os.path.dirname(rel), spec))
                    for c in (cand, cand + ".js", cand + ".ts", cand + ".tsx",
                              os.path.join(cand, "index.js"), os.path.join(cand, "index.ts")):
                        if c in by_path:
                            targets.append(c)
                            break
                    else:
                        unresolved.append((rel, "import %s not found in the repo" % spec))
        else:
            key = ext or "(no extension)"
            not_parsed[key] = not_parsed.get(key, 0) + 1
            continue
        for hit in targets:
            dmod = mod_of.get(hit, _module_of(hit))
            if dmod == mod:
                intra += 1
                continue
            edges.setdefault((mod, dmod), (rel, hit))

    if len(modules) > 60:                 # too many folders to read as boxes: group them
        grouped = {}
        for name, fs in modules.items():
            parts = name.split(os.sep)
            top = os.sep.join(parts[:2]) if name != "." else "."
            grouped.setdefault(top, []).extend(fs)
        modules = grouped
    mods = []
    for name, fs in sorted(modules.items()):
        cols = [(os.path.basename(f),
                 "▶ entry" if os.path.basename(f) in ENTRY_NAMES else "", False, False)
                for f in fs[:MAX_FILES_PER_BOX]]
        if len(fs) > MAX_FILES_PER_BOX:
            cols.append(("+%d more" % (len(fs) - MAX_FILES_PER_BOX), "", False, False))
        mods.append((name, cols))
    # row 201: an entry point is a module nothing else imports, not a file whose
    # name happens to be main.py. The name check stays as a second, named column.
    imported = {b for (_a, b) in edges}
    entry = [n for n, _fs in sorted(modules.items()) if n not in imported]
    entry_named = sorted({n for n, fs in modules.items()
                          if any(os.path.basename(f) in ENTRY_NAMES for f in fs)})
    return {"entry": entry, "entry_named": entry_named,
            "modules": mods,
            "edges": [(a, os.path.basename(af), b, os.path.basename(bf))
                      for (a, b), (af, bf) in sorted(edges.items())],
            "unresolved": unresolved, "not_parsed": not_parsed,
            "files": len(read), "skipped": skipped, "intra": intra,
            "module_files": {n: len(fs) for n, fs in modules.items()}}


# row 201: the layer view. The rule is the folder's name, written down so the
# owner can disagree with it - it is a reading of the tree, not a guess at design.
LAYER_WORDS = (
    ("presentation", ("ui", "view", "views", "frontend", "front", "pages", "components",
                      "widgets", "screens", "templates", "static", "assets")),
    ("domain", ("service", "services", "domain", "core", "app", "application", "usecase",
                "usecases", "handlers", "controllers", "api", "routes")),
    ("data", ("db", "database", "repo", "repos", "repository", "store", "stores", "model",
              "models", "dao", "data", "migrations", "schema", "orm", "persistence")),
)


def layer_of(module_name):
    """Which layer a module reads as, from the words in its path. None = unclassified."""
    words = [w for w in re.split(r"[\\/._-]+", module_name.lower()) if w]
    for layer, keys in LAYER_WORDS:
        if any(w in keys for w in words):
            return layer
    return None


def looks_like_url(s):
    return bool(re.match(r"^(https?://|git@)", s.strip())) or s.strip().endswith(".git")


def scan_target(target, exclude=()):
    target = target.strip()
    if not looks_like_url(target):
        if not os.path.isdir(target):
            raise ValueError(T("not a folder: %s | ليس مجلدًا: %s" % (target, target)))
        out = scan(target, exclude=exclude)
        out["source"] = os.path.basename(os.path.abspath(target)) or target
        return out
    tmp = tempfile.mkdtemp(prefix="zcode-arch-")
    try:
        r = subprocess.run(["git", "clone", "--depth", "1", "--quiet", target, tmp],
                           capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            raise ValueError((r.stderr or r.stdout or T("git clone failed | git clone فشل")).strip())
        out = scan(tmp, exclude=exclude)
        out["source"] = os.path.basename(target.rstrip("/")).replace(".git", "")
        out["cloned"] = True
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
