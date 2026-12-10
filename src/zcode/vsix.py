"""Import a .vsix (VS Code extension package). A .vsix is a zip with extension/package.json.

What Z Code can really use from it, and does:
  themes   -> full Z Code themes (same path as importing a theme .json)
  snippets -> kept in the extension folder, listed in the report (applied by the snippet stage)
  grammars -> kept in the extension folder (TextMate highlighting stage)
What it cannot run, and says so per extension: extension.js / main (needs the VS Code API and a Node host),
webviews and custom editors, debuggers and language-server launchers declared by the extension, Marketplace
sign-in or download (supply the .vsix file yourself). Nothing from the package is executed."""
import json
import os
import re
import shutil
import zipfile

from . import themeimport as TI
from .i18n import T


def ext_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "zcode", "extensions")


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def read_manifest(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        pj = next((n for n in names if n.endswith("extension/package.json") or n == "package.json"), None)
        if not pj:
            raise ValueError("not a VS Code extension: no extension/package.json in the package")
        return TI.parse_jsonc(z.read(pj).decode("utf-8")), pj.rsplit("package.json", 1)[0]


def analyse(manifest):
    """-> (usable: list[str], unsupported: list[str]) from the manifest alone."""
    c = manifest.get("contributes") or {}
    use, no = [], []
    if c.get("themes"):
        use.append("%d colour theme(s)" % len(c["themes"]))
    if c.get("snippets"):
        use.append("%d snippet file(s)" % len(c["snippets"]))
    if c.get("grammars"):
        use.append("%d TextMate grammar(s)" % len(c["grammars"]))
    if c.get("iconThemes") or c.get("productIconThemes"):
        no.append("icon themes: not imported (Z Code uses its own icon set)")
    if manifest.get("main") or manifest.get("browser"):
        no.append("extension code (%s): needs the VS Code API and a Node extension host, not run" % (manifest.get("main") or manifest.get("browser")))
    for key, why in (("commands", "commands"), ("debuggers", "debug adapters"), ("views", "side-bar views"),
                     ("customEditors", "custom editors"), ("webviews", "webviews"), ("languages", None),
                     ("menus", "menus"), ("keybindings", "keybindings"), ("configuration", "settings"),
                     ("taskDefinitions", "task definitions"), ("viewsContainers", "view containers")):
        if why and c.get(key):
            no.append("%s: declared by the extension, not available without its code" % why)
    return use, no


def install(path):
    """Install what is usable. -> dict(id, name, imported_themes[list], report[list of lines])."""
    manifest, root = read_manifest(path)
    pub, nm = manifest.get("publisher", ""), manifest.get("name", "extension")
    ext_id = _safe("%s.%s" % (pub, nm) if pub else nm)
    c = manifest.get("contributes") or {}
    use, no = analyse(manifest)
    out = dict(id=ext_id, name=manifest.get("displayName") or nm, version=manifest.get("version", ""),
               imported_themes=[], snippets=[], grammars=[], report=[])
    dest = os.path.join(ext_dir(), ext_id)
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    with zipfile.ZipFile(path) as z:
        def read(rel):
            rel = os.path.normpath(rel.lstrip("./")).replace("\\", "/")
            if rel.startswith(".."):
                raise ValueError(T("path escapes the package: | المسار بيخرج بره الحزمة: ") + rel)
            return z.read(root + rel)

        def keep(rel):
            data = read(rel)
            rel_n = os.path.normpath(rel.lstrip("./"))
            tgt = os.path.join(dest, rel_n)
            if not os.path.abspath(tgt).startswith(os.path.abspath(dest) + os.sep):
                raise ValueError(T("path escapes the package: | المسار بيخرج بره الحزمة: ") + rel)
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            open(tgt, "wb").write(data)
            return tgt
        for th in c.get("themes") or []:
            try:
                data = TI.parse_jsonc(read(th["path"]).decode("utf-8"))
                nm_t = TI.import_data(data, th.get("label", "Imported"), th.get("label"), th.get("uiTheme"))
                out["imported_themes"].append(nm_t)
                out["report"].append(T("مستورد من | theme imported:") + " " + nm_t)
            except Exception as e:
                out["report"].append(T("سبب الرفض %s: %s | theme %s skipped: %s") % (th.get("label", "?"), e))
        for sn in c.get("snippets") or []:
            try:
                out["snippets"].append((sn.get("language", ""), keep(sn["path"])))
                out["report"].append("snippets installed for %s (prefix + Tab in the completion list)" % sn.get("language", "?"))
            except Exception as e:
                out["report"].append(T("ملف المقتطف اترفض: %s | snippet file skipped: %s") % e)
        for g in c.get("grammars") or []:
            try:
                out["grammars"].append((g.get("language", ""), g.get("scopeName", ""), keep(g["path"])))
                out["report"].append("grammar kept: %s" % g.get("scopeName", "?"))
            except Exception as e:
                out["report"].append("grammar skipped: %s" % e)
    langs = {l.get("id"): l for l in (c.get("languages") or []) if l.get("id")}
    out["bindings"] = []
    for lang, scope, gpath in out["grammars"]:
        l = langs.get(lang, {})
        exts = [e.lower() for e in (l.get("extensions") or [])]
        names = [f.lower() for f in (l.get("filenames") or [])]
        if exts or names:
            out["bindings"].append(dict(extensions=exts, filenames=names, grammar=gpath, scope=scope))
        else:
            out["report"].append("grammar %s has no file extension to bind to, not used" % scope)
    for line in no:
        out["report"].append(T("غير مدعوم | NOT SUPPORTED:") + " " + line)
    out["report"].append("grammar ceiling: TextMate-lite handles simple match and begin/end rules, captures and "
                         "includes; injections, embedded languages and 'while' rules are not supported")
    json.dump(dict(manifest={k: manifest.get(k) for k in ("name", "publisher", "displayName", "version")},
                   themes=out["imported_themes"], snippets=out["snippets"], grammars=out["grammars"], bindings=out["bindings"],
                   unsupported=no), open(os.path.join(dest, "zcode-extension.json"), "w"), indent=1)
    out["snippets_added"] = apply_snippets()
    return out


def installed():
    d = ext_dir()
    res = []
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n, "zcode-extension.json")
            if os.path.exists(p):
                try:
                    res.append((n, json.load(open(p))))
                except Exception:
                    pass
    return res


_LANG_MAP = {"javascript": "js", "typescript": "js", "javascriptreact": "js", "typescriptreact": "js",
             "shellscript": "bash", "dockerfile": "dockerfile", "yaml": "yaml", "json": "json", "jsonc": "json"}
_ADDED = []       # (lang, trigger) added by extensions, so remove() can take them out


def _plain(body):
    """VS Code snippet body -> plain text: $1 / ${1:text} / ${1|a,b|} placeholders become their default text."""
    import re
    t = "\n".join(body) if isinstance(body, list) else str(body)
    t = re.sub(r"\$\{\d+\|([^,}|]*)[^}]*\}", r"\1", t)
    t = re.sub(r"\$\{\d+:([^}]*)\}", r"\1", t)
    t = re.sub(r"\$\{?\d+\}?", "", t)
    return t


def apply_snippets():
    """Load snippet files of installed extensions into the completion engine. -> number of snippets added."""
    from . import completion
    n = 0
    for lang, trig in _ADDED:
        completion.SNIPPETS.get(lang, {}).pop(trig, None)
    del _ADDED[:]
    for _id, meta in installed():
        for lang, path in meta.get("snippets", []):
            z = _LANG_MAP.get(lang, lang)
            try:
                data = TI.parse_jsonc(open(path, encoding="utf-8").read())
            except Exception:
                continue
            for _name, sn in data.items():
                pre = sn.get("prefix")
                for trig in (pre if isinstance(pre, list) else [pre]):
                    if trig and sn.get("body") is not None:
                        completion.SNIPPETS.setdefault(z, {})[trig] = _plain(sn["body"])
                        _ADDED.append((z, trig))
                        n += 1
    return n


GRAMMAR_CEILING = ("Highlighting from an extension grammar uses TextMate-lite: simple rules only. | "
                   "التلوين من قواعد الامتداد يعتمد TextMate مبسّطًا: قواعد بسيطة فقط.")


def grammar_for(path):
    """-> Grammar for a file from an installed extension, or None. Only used for files Z Code has no lexer for."""
    from . import tmgrammar
    base = os.path.basename(path or "").lower()
    ext = os.path.splitext(base)[1]
    for _id, meta in installed():
        for b in meta.get("bindings", []):
            if ext in b["extensions"] or base in b["filenames"]:
                try:
                    return tmgrammar.load(b["grammar"])
                except Exception:
                    return None
    return None


def remove(ext_id):
    """Remove the extension folder and the themes it imported."""
    p = os.path.join(ext_dir(), ext_id)
    meta = os.path.join(p, "zcode-extension.json")
    if os.path.exists(meta):
        for t in json.load(open(meta)).get("themes", []):
            TI.delete_user_theme(t)
    shutil.rmtree(p, ignore_errors=True)
    apply_snippets()
    return True
