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
_BALANCE_ONLY = ("lua", "ruby", "r", "julia", "coffee", "tcl", "asm")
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
    # 3.69.0: dedicated checkers for the remaining languages
    if lang == "asm":
        ext = _ext_nasm(text)
        if ext is not None:
            return ext
    if lang == "makefile":
        return _lint_makefile(text)
    if lang == "cmake":
        return _lint_cmake(text)
    if lang == "batch":
        return _lint_batch(text)
    if lang == "nginx":
        return _lint_nginx(text)
    if lang == "powershell":
        ext = _ext_pwsh(text)
        if ext is not None:
            return ext
        return _lint_powershell(text)
    if lang in ("hcl", "terraform"):
        return _lint_hcl(text)
    if lang == "graphql":
        return _lint_graphql(text)
    if lang == "haskell":
        return _lint_haskell(text)
    if lang == "tex":
        return _lint_tex(text)
    if lang == "diff":
        return _lint_diff(text)
    if lang == "text":
        return _lint_text(text)
    if lang == "elixir":
        return _lint_tokens(text, _ELIXIR_TOKENS, r"#[^\n]*", r'(""".*?"""|\'\'\'.*?\'\'\')')
    if lang == "matlab":
        return _lint_tokens(text, _MATLAB_TOKENS, r"%[^\n]*", end_guard=_matlab_end_guard)
    if lang == "fortran":
        return _lint_tokens(text, _FORTRAN_TOKENS, r"![^\n]*")
    if lang == "pascal":
        return _lint_tokens(text, _PASCAL_TOKENS, r"//[^\n]*", r"(\{[^}]*\}|\(\*.*?\*\))")
    if lang == "vhdl":
        return _lint_tokens(text, _VHDL_TOKENS, r"--[^\n]*")
    if lang == "verilog":
        return _lint_tokens(text, _VERILOG_TOKENS, r"//[^\n]*", r"/\*.*?\*/")
    ext = _ext_check(lang, text)
    if ext is not None:
        return ext
    if lang in _C_FAMILY:
        return _lint_cfamily(text)
    if lang in _BALANCE_ONLY:
        return _lint_cfamily(text, braces=False, comment_re=_COMMENT_RE.get(lang))
    return None


# ================= 3.69.0: live checks for the remaining languages ==========

def _clean_text(text, comment_re=None, block_re=None):
    """Blank out comments and string bodies, preserving newlines and columns."""
    if block_re:
        text = re.sub(block_re, lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    if comment_re:
        text = re.sub(comment_re, "", text)
    out = []
    in_str = None
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            out.append("\n" if ch == "\n" else " ")
            continue
        if ch in "\"'":
            in_str = ch
            out.append(" ")
            continue
        out.append(ch)
    return "".join(out)


def _lint_tokens(text, tokens, comment_re=None, block_re=None, end_guard=None):
    """Token-stream keyword-block balance.
    tokens: [(kind, action, regex)] tried in order; action open/close.
    A close token carries the allowed opener kinds as kind=tuple.
    end_guard: optional fn(text, start, end) -> True if the match is NOT a closer
    (e.g. matlab's `end` used as an array index)."""
    clean = _clean_text(text, comment_re, block_re)
    master = re.compile("|".join("(?P<g%d>%s)" % (i, rx) for i, (_, _, rx) in enumerate(tokens)))
    rows = []
    stack = []
    line0 = 0
    pos = 0
    for m in master.finditer(clean):
        line0 = clean.count("\n", 0, m.start())
        for i, (kind, action, _rx) in enumerate(tokens):
            if m.group("g%d" % i) is None:
                continue
            if action == "open":
                stack.append((kind, line0))
            else:
                if end_guard and not end_guard(clean, m.start(), m.end()):
                    break
                if not stack:
                    rows.append((line0, 0, 1, "'%s' with no open block" % m.group(0).strip()))
                elif kind == "any":
                    stack.pop()
                elif stack[-1][0] in (kind if isinstance(kind, tuple) else (kind,)):
                    stack.pop()
                else:
                    okind, oln = stack[-1]
                    rows.append((line0, 0, 1, "'%s' does not match '%s' opened on line %d"
                                 % (m.group(0).strip(), okind, oln + 1)))
                    stack.pop()
            break
    for kind, ln in stack[:5]:
        rows.append((ln, 0, 1, "unclosed '%s' block" % kind))
    return rows[:50]


def _matlab_end_guard(clean, start, _end):
    """`end` is an array index when it sits inside ( ) [ ] { } or after , or :."""
    ls = clean.rfind("\n", 0, start) + 1
    prev = clean[ls:start].rstrip()
    nxt = clean[_end:clean.find("\n", _end) if clean.find("\n", _end) != -1 else len(clean)].lstrip()
    if prev and prev[-1] in "(:,[":
        return False
    if nxt and nxt[0] in ",)]}":
        return False
    return True


_MATLAB_TOKENS = [
    ("block", "open", r"\b(?:function|if|for|while|switch|try|parfor|classdef|methods|properties|events|enumeration|arguments)\b"),
    ("block", "close", r"\bend\b"),
]
_ELIXIR_TOKENS = [
    ("do", "open", r"\bdo\b(?!\s*:)"),
    ("do", "open", r"\bfn\b"),
    ("do", "close", r"\bend\b"),
]
_FORTRAN_TOKENS = [
    ("if", "open", r"\bif\s*\(.*\bthen\b"),
    ("do", "open", r"(?<![\w])do\s+(?:while\b|[\w']+\s*=)"),
    ("select", "open", r"\bselect\s+(?:case|type|rank)\b"),
    ("mod", "open", r"(?<![\w])(?:module\s+(?!procedure\b|endmodule)|program\s+)\w"),
    ("sub", "open", r"\b(?:subroutine|function|interface|associate|critical|block)\b"),
    ("type", "open", r"(?<![\w])type\s+(?![\s:(=]|is\b)\w"),
    ("any", "close", r"\bend\s*(?:program|module|subroutine|function|interface|select|do|if|block|associate|type|critical|team)?\b"),
]
_PASCAL_TOKENS = [
    ("block", "open", r"\b(?:begin|record|case|try|asm)\b"),
    ("block", "close", r"\bend\b"),
]
_VERILOG_TOKENS = [
    ("ifdef", "open", r"`(?:ifdef|ifndef)\b"),
    ("ifdef", "close", r"`endif\b"),
    ("module", "close", r"\bendmodule\b"),
    ("case", "close", r"\bendcase\b"),
    ("function", "close", r"\bendfunction\b"),
    ("task", "close", r"\bendtask\b"),
    ("generate", "close", r"\bendgenerate\b"),
    ("misc", "close", r"\bend(?:primitive|specify|table|config)\b"),
    ("begin", "close", r"\bend\b"),
    ("module", "open", r"(?<![\w])(?:macromodule|module)\b"),
    ("case", "open", r"\b(?:case|casex|casez)\b"),
    ("function", "open", r"\bfunction\b"),
    ("task", "open", r"\btask\b"),
    ("generate", "open", r"\bgenerate\b"),
    ("misc", "open", r"\b(?:primitive|specify|table|config)\b"),
    ("begin", "open", r"\bbegin\b"),
]
_VHDL_TOKENS = [
    ("if", "close", r"\bend\s+if\b"),
    ("case", "close", r"\bend\s+case\b"),
    ("loop", "close", r"\bend\s+loop\b"),
    ("process", "close", r"\bend\s+process\b"),
    ("generate", "close", r"\bend\s+generate\b"),
    ("record", "close", r"\bend\s+record\b"),
    ("block", "close", r"\bend\s+block\b"),
    ("package", "close", r"\bend\s+package\b"),
    ("arch", "close", r"\bend\s+architecture\b"),
    ("entity", "close", r"\bend\s+entity\b"),
    ("any", "close", r"\bend\s*(?:\w+\s+)?(?:\w+)?\s*;"),
    ("entity", "open", r"\bentity\s+\w+\s+is\b"),
    ("arch", "open", r"\barchitecture\s+\w+\s+of\b"),
    ("package", "open", r"\bpackage\s+(?:body\s+)?\w+\s+is\b"),
    ("process", "open", r"\bprocess\b"),
    ("record", "open", r"\brecord\b"),
    ("block", "open", r"\bblock\b"),
    ("generate", "open", r"\bgenerate\b"),
    ("case", "open", r"\bcase\b"),
    ("loop", "open", r"\bloop\b"),
    ("if", "open", r"\bif\b"),
]
_HASKELL_COMMENT = r"--[^\n]*"
_HASKELL_BLOCK = r"\{-.*?-\}"
_PS_BLOCK = r"@\".*?\"@|@'.*?'@"


def _lint_haskell(text):
    return _lint_cfamily(_clean_text(text, _HASKELL_COMMENT, _HASKELL_BLOCK), braces=True, comment_re=None)


def _lint_graphql(text):
    return _lint_cfamily(_clean_text(text, r"#[^\n]*", r'""".*?"""'), braces=True, comment_re=None)


def _lint_powershell(text):
    return _lint_cfamily(_clean_text(text, r"#[^\n]*", _PS_BLOCK), braces=True, comment_re=None)


def _lint_nginx(text):
    rows = []
    clean = _clean_text(text, r"#[^\n]*")
    depth = 0
    for ln, line in enumerate(clean.splitlines()):
        s = line.strip()
        if not s:
            continue
        depth += s.count("{")
        closers = s.count("}")
        if depth - closers < 0:
            rows.append((ln, 0, 1, "stray } with no matching {"))
        depth -= closers
        body = s.strip("{}").strip()
        if body and "{" not in s and "}" not in s and not s.endswith(";"):
            rows.append((ln, 0, 1, "directive missing terminating ;"))
    if depth > 0:
        rows.append((len(clean.splitlines()) - 1, 0, 1, "%d unclosed { block%s" % (depth, "s" if depth > 1 else "")))
    if re.search(r'"[^"\n]*$|\'[^\'\n]*$', text, flags=re.M):
        rows.append((0, 0, 1, "unterminated quoted value"))
    return rows[:50]


def _lint_cmake(text):
    rows = []
    depth = 0
    stack = []
    defined = set(re.findall(r"(?im)^\s*(?:function|macro)\s*\(\s*([\w-]+)", text))
    block_open = {"if": "endif", "foreach": "endforeach", "while": "endwhile",
                  "function": "endfunction", "macro": "endmacro", "block": "endblock"}
    block_close = {"endif": "if", "endforeach": "foreach", "endwhile": "while",
                   "endfunction": "function", "endmacro": "macro", "endblock": "block"}
    builtin = set("""add_executable add_library add_subdirectory add_custom_command add_custom_target
add_definitions add_dependencies add_test add_compile_options add_compile_definitions add_link_options
cmake_minimum_required project set unset option message include find_package find_library find_path
find_file find_program find_path install target_link_libraries target_include_directories
target_compile_definitions target_compile_options target_compile_features target_sources
target_link_options target_link_directories set_target_properties set_property get_property
get_filename_component file string list math configure_file execute_process include_directories
link_directories link_libraries enable_testing return break continue foreach endforeach if elseif
else endif while endwhile function endfunction macro endmacro block endblock mark_as_advanced
try_compile try_run separate_arguments unset variable_watch aux_source_directory build_name
export fltk_wrap_ui qt_wrap_cpp qt_wrap_ui source_group define_property""".split())
    orig_lines = text.splitlines()
    for ln, line in enumerate(_clean_text(text, r"#[^\n]*").splitlines()):
        s = line.strip()
        orig = orig_lines[ln] if ln < len(orig_lines) else ""
        if not s:
            continue
        m = re.match(r"([A-Za-z_][\w]*)\s*\(", s)
        if m:
            cmd = m.group(1).lower()
            if cmd in block_open:
                stack.append((cmd, ln))
            elif cmd in block_close:
                if stack and stack[-1][0] == block_close[cmd]:
                    stack.pop()
                elif cmd != "else" and cmd != "elseif":
                    rows.append((ln, 0, 1, "%s() with no open %s()" % (cmd, block_close[cmd])))
            elif cmd not in builtin and cmd not in defined and not cmd.startswith("_"):
                rows.append((ln, 0, 1, "unknown command '%s'" % m.group(1)))
        depth += s.count("(") - s.count(")")
        if orig.count('"') % 2:
            rows.append((ln, 0, 1, "unterminated quoted argument"))
    for cmd, ln in stack[:5]:
        rows.append((ln, 0, 1, "unclosed %s() block" % cmd))
    if depth != 0:
        rows.append((0, 0, 1, "unbalanced ( ) across the file"))
    return rows[:50]


def _lint_batch(text):
    rows = []
    labels = {m.group(1).lower() for m in re.finditer(r"(?im)^\s*:([A-Za-z_][\w]*)\s*$", text)}
    depth = 0
    for ln, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s or s.lower().startswith("rem ") or s.startswith("::"):
            continue
        if s.count('"') % 2:
            rows.append((ln, 0, 1, "odd number of quotes on this line"))
        depth += s.count("(") - s.count(")")
        for lbl in re.findall(r"(?i)\b(?:goto|call)\s+:([\w-]+)", s):
            if lbl.lower() not in labels and lbl.lower() != "eof":
                rows.append((ln, 0, 1, "goto/call target :%s is not defined" % lbl))
    if depth != 0:
        rows.append((0, 0, 1, "unbalanced ( ) blocks"))
    return rows[:50]


_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _lint_diff(text):
    rows = []
    in_hunk = False
    need_old = need_new = 0
    hunk_ln = 0
    for ln, line in enumerate(text.splitlines()):
        m = _HUNK_RE.match(line)
        if m:
            if in_hunk and (need_old or need_new):
                rows.append((hunk_ln, 0, 1, "hunk header counts do not match its content"))
            in_hunk = True
            hunk_ln = ln
            need_old = int(m.group(2) or 1)
            need_new = int(m.group(4) or 1)
            continue
        if in_hunk:
            if line.startswith("\\"):
                continue
            if not line:
                ch = " "
            else:
                ch = line[0]
            if ch == " ":
                need_old -= 1
                need_new -= 1
            elif ch == "-":
                need_old -= 1
            elif ch == "+":
                need_new -= 1
            elif line.startswith(("diff ", "--- ", "+++ ", "index ", "new file", "deleted file", "similarity", "rename ", "Binary")):
                if need_old or need_new:
                    rows.append((hunk_ln, 0, 1, "hunk header counts do not match its content"))
                in_hunk = False
            else:
                rows.append((ln, 0, 1, "line inside a hunk must start with space, + or -"))
        elif line.startswith(("diff ", "--- ", "+++ ", "index ", "new file", "deleted file", "Binary", "similarity", "rename ")) or not line.strip():
            continue
        else:
            rows.append((ln, 0, 1, "expected a diff header (diff ---, ---, +++ or @@ hunk)"))
    if in_hunk and (need_old or need_new):
        rows.append((hunk_ln, 0, 1, "hunk header counts do not match its content"))
    return rows[:50]


def _lint_text(text):
    rows = []
    for ln, line in enumerate(text.splitlines()):
        for col, ch in enumerate(line):
            o = ord(ch)
            if (o < 32 and ch != "\t") or 0x202A <= o <= 0x202E or 0x2066 <= o <= 0x2069 or o == 0xFEFF:
                rows.append((ln, col, 1, "invisible control character U+%04X" % o))
                break
    return rows[:50]


def _vendor_hcl2():
    import sys
    vd = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_vendor")
    if vd not in sys.path:
        sys.path.insert(0, vd)
    try:
        import hcl2  # vendored python-hcl2 (MIT)
        return hcl2
    except Exception:
        return None


def _lint_hcl(text):
    hcl2 = _vendor_hcl2()
    if hcl2 is None:
        return _lint_cfamily(_clean_text(text, r"#[^\n]*|//[^\n]*", r"/\*.*?\*/"), braces=True, comment_re=None)
    try:
        hcl2.loads(text)
        return []
    except Exception as ex:
        m = re.search(r"line\s+(\d+)", str(ex))
        ln = int(m.group(1)) - 1 if m else 0
        msg = str(ex).splitlines()[0][:140] if str(ex) else "HCL parse error"
        return [(max(ln, 0), 0, 1, msg)]


def _ext_nasm(text):
    nasm = _tool("nasm")
    if not nasm:
        return None
    if re.search(r"(?m)^\s*\.(globl|section|text|data|intel_syntax)\b", text):
        return None  # AT&T / gas dialect — nasm would false-alarm
    with tempfile.NamedTemporaryFile("w", suffix=".asm", delete=False) as f:
        f.write(text)
        tmp = f.name
    out = _run([nasm, "-f", "bin", "-o", os.devnull, tmp])
    os.unlink(tmp)
    rows = []
    for line in out.splitlines():
        m = re.search(r":(\d+):\s*(?:error|warning):?\s*(.*)", line)
        if m and "error" in line.lower():
            rows.append((int(m.group(1)) - 1, 0, 1, m.group(2).strip()[:120] or "nasm error"))
    return rows[:50]


def _ext_make(text):
    make = _tool("zmake") or _tool("make")
    if not make:
        return None
    tmpdir = tempfile.mkdtemp()
    path = os.path.join(tmpdir, "Makefile")
    with open(path, "w") as f:
        f.write(text)
    out = _run([make, "-n", "-C", tmpdir, "__zlint_no_such_target__"])
    shutil.rmtree(tmpdir, ignore_errors=True)
    rows = []
    for line in out.splitlines():
        m = re.match(r"(?:.*[Mm]akefile):(\d+):\s*(.*)", line)
        if m and "***" in line:
            rows.append((int(m.group(1)) - 1, 0, 1, m.group(2).strip(" *")[:120]))
    return rows[:50]


def _lint_makefile(text):
    ext = _ext_make(text)
    if ext is not None:
        return ext
    rows = []
    seen_rule = False
    for ln, line in enumerate(text.splitlines()):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("\t"):
            continue
        if line.startswith(" ") and seen_rule and re.match(r"\S", line[1:2] or ""):
            rows.append((ln, 0, 1, "recipe line starts with spaces — make requires a TAB"))
        if re.match(r"^[\w%.-]+\s*:", line):
            seen_rule = True
    return rows[:50]


def _ext_pwsh(text):
    pwsh = shutil.which("pwsh") or shutil.which("powershell")
    if not pwsh:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False) as f:
        f.write(text)
        tmp = f.name
    out = _run([pwsh, "-NoProfile", "-NonInteractive", "-Command",
                "try { $null = [scriptblock]::Create((Get-Content -Raw $args[0])) } "
                "catch { $_.Exception.Message }", tmp], timeout=15)
    os.unlink(tmp)
    rows = []
    for line in out.splitlines():
        m = re.search(r"line\s+(\d+)", line)
        if m:
            rows.append((int(m.group(1)) - 1, 0, 1, line.strip()[:140]))
    return rows[:50]


def _lint_tex(text):
    rows = []
    clean = _clean_text(text, r"(?<!\\)%[^\n]*")
    env_stack = []
    for m in re.finditer(r"\\(begin|end)\{([\w*]+)\}", clean):
        ln = clean.count("\n", 0, m.start())
        if m.group(1) == "begin":
            env_stack.append((m.group(2), ln))
        else:
            if not env_stack:
                rows.append((ln, 0, 1, "\\end{%s} with no matching \\begin" % m.group(2)))
            else:
                env, oln = env_stack.pop()
                if env != m.group(2):
                    rows.append((ln, 0, 1, "\\end{%s} does not match \\begin{%s} on line %d"
                                 % (m.group(2), env, oln + 1)))
    for env, ln in env_stack[:5]:
        rows.append((ln, 0, 1, "\\begin{%s} never closed" % env))
    depth = 0
    open_ln = 0
    for m in re.finditer(r"[{}]", re.sub(r"\\[{}]", "", clean)):
        ln = clean.count("\n", 0, m.start())
        if m.group(0) == "{":
            if depth == 0:
                open_ln = ln
            depth += 1
        else:
            depth -= 1
            if depth < 0:
                rows.append((ln, 0, 1, "stray } with no matching {"))
                depth = 0
    if depth > 0:
        rows.append((open_ln, 0, 1, "%d unclosed { brace%s" % (depth, "s" if depth > 1 else "")))
    for ln, line in enumerate(re.sub(r"\\?\$[^$]*\$", "", re.sub(r"\\\$", "", text)).splitlines()):
        if line.count("$") % 2:
            rows.append((ln, 0, 1, "unclosed inline math $"))
    return rows[:50]
