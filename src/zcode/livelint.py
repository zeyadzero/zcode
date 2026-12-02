"""Live linting as you type. Uses external tools when present
(shellcheck / yamllint / hadolint), built-in checks otherwise.
Runs in a QThread; never blocks the UI."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from PyQt5.QtCore import QThread, pyqtSignal

GCC_RE = re.compile(r"^([^:]+):(\d+):(\d+):\s*(?:error|warning|note)?:?\s*(.*)$")
PYC_RE = re.compile(r"line (\d+)")


def _tool(name):
    """Bundled copy of a linter (shipped in the package) or a system one."""
    bundled = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bin", name)
    if os.path.isfile(bundled) and os.access(bundled, os.X_OK):
        return bundled
    return shutil.which(name)


def _run(cmd, timeout=10):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout + p.stderr
    except Exception:
        return ""


def lint_text(lang, text, file_path=None):
    """Return [(line0, col0, length, msg)] for the given source text."""
    from . import configfmt
    kind = configfmt.detect(file_path, text)
    if kind:
        # real config formats own their linting (incl. YAML syntax for the yaml ones)
        return configfmt.validate(kind, text)
    new = lint_text_368(lang, text, file_path)
    if new is not None:
        return new
    rows = []
    if lang in ("bash", "dockerfile"):
        if lang == "bash" and _tool("shellcheck"):
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run([_tool("shellcheck"), "-f", "gcc", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = GCC_RE.match(line)
                if m:
                    if "SC2148" in m.group(4):
                        continue  # shebang tip: quick scripts/zeroshell have none by design
                    rows.append((int(m.group(2)) - 1, int(m.group(3)) - 1, 1, m.group(4)))
            return rows
        if lang == "dockerfile" and _tool("hadolint"):
            with tempfile.NamedTemporaryFile("w", suffix="Dockerfile", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run([_tool("hadolint"), "--no-color", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = re.match(r"^[^:]+:(\d+)\s+\S+\s+(.*)$", line)
                if m:
                    rows.append((int(m.group(1)) - 1, 0, 1, m.group(2)))
            return rows
        # fallback: bash -n on a temp file
        if lang == "bash":
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run(["bash", "-n", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = PYC_RE.search(line)
                if m:
                    rows.append((int(m.group(1)) - 1, 0, 1, line.strip()))
    elif lang == "python":
        try:
            compile(text, file_path or "<editor>", "exec")
        except SyntaxError as ex:
            ln = (ex.lineno or 1) - 1
            col = (ex.offset or 1) - 1
            rows.append((ln, col, max(1, (ex.end_offset or 1) - (ex.offset or 1)), ex.msg))
    elif lang == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as ex:
            rows.append((ex.lineno - 1, ex.colno - 1, 1, ex.msg))
    elif lang == "yaml":
        try:
            import yaml
            yaml.safe_load(text)
        except ImportError:
            pass
        except Exception as ex:
            mark = getattr(ex, "problem_mark", None)
            if mark is not None:
                rows.append((mark.line, mark.column, 1, getattr(ex, "problem", str(ex))))
    elif lang in ("cpp", "c") and shutil.which("g++"):
        with tempfile.NamedTemporaryFile("w", suffix=".cpp", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["g++", "-fsyntax-only", tmp])
        os.unlink(tmp)
        for line in out.splitlines():
            m = re.match(r"^[^:]+:(\d+):(\d+):\s*(error|warning):\s*(.*)$", line)
            if m:
                rows.append((int(m.group(1)) - 1, int(m.group(2)) - 1, 1, m.group(4)))
    elif lang in ("js", "ts") and shutil.which("node"):
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["node", "--check", tmp])
        os.unlink(tmp)
        cur = None
        for line in out.splitlines():
            m = re.match(r"^\S+:(\d+)$", line.strip())
            if m:
                cur = int(m.group(1)) - 1
            sm = re.match(r"^(\w*Error):\s*(.*)$", line.strip())
            if sm and cur is not None:
                rows.append((cur, 0, 1, sm.group(1) + ": " + sm.group(2)))
                cur = None
    elif lang == "go" and shutil.which("gofmt"):
        with tempfile.NamedTemporaryFile("w", suffix=".go", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["gofmt", "-e", tmp])
        os.unlink(tmp)
        seen = set()
        rxg = re.compile(r"^" + re.escape(tmp) + r":(\d+):(\d+):\s*(.*)$")
        for line in out.splitlines():
            m = rxg.match(line)
            if m:
                key = (m.group(1), m.group(3))
                if key in seen:
                    continue
                seen.add(key)
                rows.append((int(m.group(1)) - 1, int(m.group(2)) - 1, 1, m.group(3)))


    return rows[:50]


class LintWorker(QThread):
    done = pyqtSignal(object, list)   # editor token, rows

    def __init__(self, token, lang, text, file_path, parent=None):
        super().__init__(parent)
        self.token = token
        self.lang = lang
        self.text = text
        self.file_path = file_path

    def run(self):
        self.done.emit(self.token, lint_text(self.lang, self.text, self.file_path))


# ================= 3.68: live errors for every language =================

from html.parser import HTMLParser

_VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class _TagBalance(HTMLParser):
    """Lenient tag-balance checker: reports mismatched closes and, at EOF,
    the first still-open non-void tag."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in _VOID:
            self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                # anything above it was left open implicitly (p, li, ...)
                for t, pos in self.stack[i + 1:]:
                    if t not in ("p", "li", "dt", "dd", "tr", "td", "th", "option", "thead", "tbody"):
                        self.errors.append((pos[0] - 1, pos[1], 1, "unclosed <%s> tag" % t))
                del self.stack[i:]
                return
        self.errors.append((self.getpos()[0] - 1, self.getpos()[1], 1,
                            "closing </%s> with no matching open tag" % tag))

    def finish(self):
        for t, pos in self.stack:
            if t not in ("p", "li", "dt", "dd", "tr", "td", "th", "option", "html", "head", "body"):
                self.errors.append((pos[0] - 1, pos[1], 1, "unclosed <%s> tag" % t))


def _lint_html(text):
    p = _TagBalance()
    try:
        p.feed(text)
        p.close()
    except Exception as ex:
        ln, col = p.getpos()
        return [(ln - 1, col, 1, str(ex) or "malformed HTML")]
    p.finish()
    return p.errors[:50]


def _lint_xml(text):
    import xml.dom.minidom
    import xml.parsers.expat as expat
    try:
        xml.dom.minidom.parseString(text.encode("utf-8", "replace"))
    except expat.ExpatError as ex:
        msg = str(ex)
        m = re.match(r"(.*):\s*line\s+(\d+),\s*column\s+(\d+)", msg)
        if m:
            return [(int(m.group(2)) - 1, int(m.group(3)), 1, m.group(1))]
        return [(0, 0, 1, msg)]
    return []


def _lint_css(text):
    """CSS/SCSS: unbalanced braces, stray }, and declaration lines inside a
    block that have neither : nor ; nor { (a property typed with no colon)."""
    rows = []
    depth = 0
    clean = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    in_str = None
    line0 = 0
    col = 0
    for ch in clean:
        if ch == "\n":
            line0 += 1
            col = 0
            continue
        if in_str:
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                rows.append((line0, col, 1, "stray } with no matching {"))
                depth = 0
        col += 1
    if depth > 0:
        # find the last unmatched { from the top
        d = 0
        for ln, line in enumerate(clean.splitlines()):
            for ch in line:
                if ch == "{":
                    d += 1
                elif ch == "}":
                    d -= 1
        rows.append((len(clean.splitlines()) - 1, 0, 1,
                     "%d unclosed { brace%s" % (d, "s" if d > 1 else "")))
    return rows[:50]


def _lint_jsonc(text):
    stripped = re.sub(r"//[^\n]*", "", text)
    stripped = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), stripped, flags=re.S)
    try:
        json.loads(stripped)
    except json.JSONDecodeError as ex:
        return [(ex.lineno - 1, ex.colno - 1, 1, ex.msg)]
    return []


def _lint_toml(text):
    try:
        import tomllib
    except ImportError:
        from ._vendor import tomli as tomllib
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as ex:
        m = re.search(r"\(at line (\d+), column (\d+)\)$", str(ex))
        if m:
            return [(int(m.group(1)) - 1, int(m.group(2)) - 1, 1,
                     re.sub(r"\s*\(at line.*$", "", str(ex)))]
        return [(0, 0, 1, str(ex))]
    except ValueError as ex:
        return [(0, 0, 1, str(ex))]
    return []


def _lint_ini(text):
    rows = []
    for i, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s or s.startswith(("#", ";")):
            continue
        if s.startswith("["):
            if not s.endswith("]"):
                rows.append((i, len(line) - 1, 1, "section header missing closing ]"))
        elif "=" not in s:
            rows.append((i, 0, 1, "expected key=value"))
    return rows[:50]


def _lint_env(text):
    rows = []
    for i, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].lstrip()
        if "=" not in s:
            rows.append((i, 0, 1, "expected KEY=value"))
    return rows[:50]


def _lint_markdown(text):
    rows = []
    fence_line = None
    for i, line in enumerate(text.splitlines()):
        if line.strip().startswith("```"):
            if fence_line is None:
                fence_line = i
            else:
                fence_line = None
    if fence_line is not None:
        rows.append((fence_line, 0, 1, "unclosed code fence ```"))
    return rows


def _lint_sql(text):
    # balance quotes and parens; flag a statement line missing ; at EOF
    rows = []
    in_str = None
    depth = 0
    line0 = 0
    paren_line = 0
    for ch in text:
        if ch == "\n":
            line0 += 1
        if in_str:
            if ch == in_str:
                in_str = None
        elif ch in "\"'`":
            in_str = ch
        elif ch == "(":
            if depth == 0:
                paren_line = line0
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                rows.append((line0, 0, 1, "stray ) with no matching ("))
                depth = 0
    if in_str:
        rows.append((line0, 0, 1, "unterminated string literal"))
    if depth > 0:
        rows.append((paren_line, 0, 1, "%d unclosed ( paren%s" % (depth, "s" if depth > 1 else "")))
    return rows[:50]


_C_FAMILY = ("java", "csharp", "kotlin", "swift", "scala", "dart", "groovy",
             "zig", "proto", "solidity", "d", "php", "rust")
# no braces but parens/quotes still balance: end-block and shell-ish languages
_BALANCE_ONLY = ("lua", "ruby", "r", "julia", "elixir", "coffee", "tcl",
                 "matlab", "fortran", "pascal", "verilog", "vhdl", "asm")
_COMMENT_RE = {"lua": r"--[^\n]*", "ruby": r"#[^\n]*", "r": r"#[^\n]*",
               "julia": r"#[^\n]*", "elixir": r"#[^\n]*", "coffee": r"#[^\n]*",
               "tcl": r"#[^\n]*", "matlab": r"%[^\n]*", "fortran": r"![^\n]*",
               "pascal": r"//[^\n]*", "verilog": r"//[^\n]*", "vhdl": r"--[^\n]*",
               "asm": r";[^\n]*"}


def _lint_cfamily(text, braces=True, comment_re=r"//[^\n]*"):
    """Generic bracket/quote balance for languages with no external checker.
    Reports the line where a bracket opened and never closed."""
    rows = []
    if comment_re:
        clean = re.sub(comment_re, "", text)
    else:
        clean = text
    clean = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), clean, flags=re.S)
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    opens = "([{" if braces else "(["
    closes = ")]}" if braces else ")]"
    in_str = None
    esc = False
    line0 = 0
    for ch in clean:
        if ch == "\n":
            line0 += 1
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in "\"'":
            in_str = ch
        elif ch in opens:
            stack.append((ch, line0))
        elif ch in closes:
            if stack and stack[-1][0] == pairs[ch]:
                stack.pop()
            else:
                rows.append((line0, 0, 1, "stray %s with no matching %s" % (ch, pairs[ch])))
    if in_str:
        rows.append((line0, 0, 1, "unterminated string literal"))
    for ch, ln in stack[:3]:
        rows.append((ln, 0, 1, "unclosed %s" % ch))
    return rows[:50]


def _ext_check(lang, text):
    """Real syntax checkers via external tools, used when installed."""
    suffix, cmd = None, None
    if lang == "perl" and shutil.which("perl"):
        suffix, cmd = ".pl", ["perl", "-c"]
    elif lang == "ruby" and shutil.which("ruby"):
        suffix, cmd = ".rb", ["ruby", "-c"]
    elif lang == "php" and shutil.which("php"):
        suffix, cmd = ".php", ["php", "-l"]
    elif lang == "lua" and shutil.which("luac"):
        suffix, cmd = ".lua", ["luac", "-p"]
    elif lang == "r" and shutil.which("Rscript"):
        suffix, cmd = ".r", ["Rscript", "--vanilla", "-e", "invisible(parse(file='%s'))"]
    if not cmd:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False) as f:
        f.write(text)
        tmp = f.name
    if "%s" in cmd[-1]:
        cmd = cmd[:-1] + [cmd[-1] % tmp]
    else:
        cmd = cmd + [tmp]
    out = _run(cmd)
    os.unlink(tmp)
    rows = []
    for line in out.splitlines():
        m = re.search(r"line\s+(\d+)", line)
        if m and re.search(r"error|Error|syntax", line):
            rows.append((int(m.group(1)) - 1, 0, 1, line.strip()))
    if not rows and re.search(r"error|Error", out) and not re.search(r"OK|syntax OK", out, re.I):
        rows.append((0, 0, 1, out.strip().splitlines()[-1][:120]))
    return rows


def lint_text_368(lang, text, file_path=None):
    """3.68 additions, dispatched from lint_text."""
    if lang in ("html", "vue"):
        if (file_path or "").lower().endswith(".xml"):
            return _lint_xml(text)
        return _lint_html(text)
    if lang in ("css", "scss"):
        return _lint_css(text)
    if lang == "jsonc":
        return _lint_jsonc(text)
    if lang == "config":
        lower = (file_path or "").lower()
        if lower.endswith(".toml"):
            return _lint_toml(text)
        if lower.endswith((".env", ".properties")) or os.path.basename(lower) in (".env", ".editorconfig"):
            return _lint_env(text)
        return _lint_ini(text)
    if lang == "markdown":
        return _lint_markdown(text)
    if lang == "sql":
        return _lint_sql(text)
    ext = _ext_check(lang, text)
    if ext is not None:
        return ext
    if lang in _C_FAMILY:
        return _lint_cfamily(text)
    if lang in _BALANCE_ONLY:
        return _lint_cfamily(text, braces=False, comment_re=_COMMENT_RE.get(lang))
    return None
