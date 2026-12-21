# -*- coding: utf-8 -*-
"""i18n_audit.py - count the Arabic-able UI strings in Z Code that have no Arabic yet.

Repeatable method, no inherited numbers. Run from the repo root:

    python3 tools/i18n_audit.py            # summary
    python3 tools/i18n_audit.py --list     # every counted string, one per line
    python3 tools/i18n_audit.py --json     # machine summary

WHAT IT COUNTS
  A. Data files (JSON, EN/AR pairs). Structural pairs only, in
     src/zcode/data/devops_command.json (tool name, tool description, section
     header, row title, option description, template name, macro option, form
     label) and src/zcode/data/devops_command_ui.json (every [en, ar] list and
     every I.ar entry). Free command text is never parsed: a shell pipe would
     look like a pair separator. A pair counts as untranslated when the AR side
     has no Arabic character.
  B. Python UI literals. Every string literal passed straight to a UI call in
     src/zcode/**.py (data/ excluded: vendored debuggers, not UI), where the
     literal has no Arabic character and is NOT routed through a translation
     helper (T(, L(, I(, tr(, _tr(, self._tr(, set_textT(, plabel(, split_pair().
     Each counted string is bucketed (row 219: a space does not make a string prose -
     "+ FK" and "%d x %d px" both have one, and neither is a sentence):
        brand      the product's own name ("Z Code", "Developed by ...") - Latin by his rule
        sample     JSON/YAML/hostname examples ("{\"field\": 1}", "example.com ...") - Latin
        command    SQL keywords and shell commands ("NOT NULL", "wg show", "Ctrl K") - Latin
        format     a template with placeholders ("%d machine(s).", "schema error: %s") -
                   the words are translated, the placeholders are not
        label      a short UI label ("listen port:", "document (JSON)") - translated
        prose      a sentence or phrase a person reads - translated
        token      one word, no space ("bash", "utf-8") - technical, stays Latin
     WORK counts format + label + prose: the strings a translator would actually touch.

     THE LINE BETWEEN TWO BUCKETS (row 219, measured 12 Dec 07:23). These are the calls that
     decide a string sitting on a boundary, and each one is pinned by a case in
     test/smoke_3911_prose_bucket.py so a rule change has to face them:
        command  a shell command carrying its own flags ("tar -czf out.tgz /tmp | grep -v foo",
                 "docker run -it --rm ubuntu:22.04 bash") - but never when it has a comma or a
                 capital letter, which is a sentence that happens to start with a verb
        sample   dotted identifiers side by side ("geerlingguy.docker | community.general")
        label    ends with ":" or is 32 characters or fewer ("row 12 of 340, sorted by name")
        prose    everything else, so a 41-character phrase ("the selected column is not a
                 foreign key") is prose even though it is not a full sentence
     The counts are not snapshotted: the test asserts the rules, and re-derives them from the
     tree, because a hard-coded count went stale twice (brand 17 -> 10, sample 7 -> 8).

REGEXES (exact, so the number can be re-derived)
  call:     \\b(?:<CALLS>)\\(\\s*(['\\"])((?:[^\\\\]|\\\\.)*?)\\1
  ctor:     \\b(QLabel|QPushButton|QCheckBox|QRadioButton|QGroupBox|QToolButton|QMenu|QAction)\\(\\s*(['\\"])((?:[^\\\\]|\\\\.)*?)\\2
  msgbox:   \\bQMessageBox\\.(?:information|warning|critical|question)\\(\\s*[^,]+,\\s*(['\\"])((?:[^\\\\]|\\\\.)*?)\\1\\s*,\\s*(['\\"])((?:[^\\\\]|\\\\.)*?)\\3
  wrapped:  T\\(|L\\(|I\\(|\\btr\\(|_tr\\(|set_textT\\(|plabel\\(|split_pair\\(
  arabic:   [\\u0600-\\u06FF]
"""
import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")
DATA = os.path.join(SRC, "data")

AR = re.compile("[\u0600-\u06FF]")
CALLS = ["setText", "setToolTip", "setWindowTitle", "setPlaceholderText",
         "setStatusTip", "setTabText", "setTitle", "showMessage", "addItem",
         "addAction", "addTab", "setAccessibleName", "addButton"]
CALL_RE = re.compile(r"\b(?:%s)\(\s*(['\"])((?:[^\\]|\\.)*?)\1" % "|".join(CALLS))
CTOR_RE = re.compile(r"\b(QLabel|QPushButton|QCheckBox|QRadioButton|QGroupBox|QToolButton|QMenu|QAction)"
                     r"\(\s*(['\"])((?:[^\\]|\\.)*?)\2")
MSGBOX_RE = re.compile(r"\bQMessageBox\.(?:information|warning|critical|question|about)\(\s*[^,]+,\s*"
                       r"(['\"])((?:[^\\]|\\.)*?)\1\s*,\s*(['\"])((?:[^\\]|\\.)*?)\3")
WRAPPED = re.compile(r"T\(|L\(|I\(|\btr\(|_tr\(|set_textT\(|plabel\(|split_pair\(")
TRANSLATORS = {"T", "L", "I", "tr", "_tr", "set_textT", "plabel", "split_pair"}
WORD = re.compile(r"[A-Za-z]")
WORD2 = re.compile(r"[A-Za-z]{2,}")
HAS_SPACE = re.compile(r"\s")


def translator_spans(src):
    """Character spans of every string literal passed to a translation helper.

    Done with ast, not a regex: a T( pair is often written across two lines, so a
    look-back window misses it and the string gets counted as untranslated.
    """
    spans = []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return spans
    lines = src.splitlines(True)
    starts = [0]
    for ln in lines:
        starts.append(starts[-1] + len(ln))

    def off(lineno, col):
        return starts[lineno - 1] + col

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
        if name not in TRANSLATORS:
            continue
        for a in list(node.args) + [k.value for k in node.keywords]:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                spans.append((off(a.lineno, a.col_offset), off(a.end_lineno, a.end_col_offset)))
    return spans


def py_files():
    for base, dirs, files in os.walk(SRC):
        if os.path.abspath(base).startswith(os.path.abspath(DATA)):
            continue
        dirs[:] = [d for d in dirs if os.path.join(base, d) != DATA and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                yield os.path.join(base, f)


FRAG_RE = re.compile(r"\s*(?:\r?\n\s*)?(['\"])((?:[^\\]|\\.)*?)\1")


def extend(src, end):
    """Text of the string literals that Python implicitly concatenates after this one.

    'first half | ' on one line and 'العربية' on the next is ONE literal to Python, and
    that is how every bilingual pair in this tree is written. Judging only the first
    fragment counted finished pairs as untranslated work.
    """
    text = ""
    while True:
        m = FRAG_RE.match(src, end)
        if not m:
            return text, end
        text += m.group(2)
        end = m.end()


BUCKETS = ("brand", "sample", "command", "format", "label", "prose", "token")
WORK_BUCKETS = ("format", "label", "prose")   # what a translator would actually touch

_BRAND = re.compile(r"\bZ Code\b|Developed by Eng\. Zeyad")
_SQL = re.compile(r"^[+-]?\s*(?:FK|NOT NULL|PRIMARY KEY|UNIQUE|DEFAULT|REFERENCES|ON DELETE|ON UPDATE"
                  r"|VALIDATE|CHECK|SELECT|INSERT|UPDATE|DELETE|ALTER|CREATE|nextval)\b", re.I)
_SQLCALL = re.compile(r"^[a-z_][\w.]*\(")
# a command is the WHOLE string ("wg show", "box remove", "renew --dry-run"); "zoom reset 100%"
# is a label that happens to start with a verb, so the match is anchored at the end (row 219)
_CMD = re.compile(r"^(?:[a-z][\w.-]*\s+){1,2}(?:--?[\w-]+|show|remove|prune|login|reset|run|up|down"
                  r"|install|start|stop|status|exec|list|get|set|apply|delete)$")
_KEY = re.compile(r"^Ctrl\s+\w")
# a shell command carrying its own flags ("tar -czf out.tgz /tmp | grep -v foo") is Latin like
# "docker login", even though it has more than three words and starts with a verb the _CMD list
# does not know; a sentence with a comma or a capital letter is never a command (row 219)
_SHELL = re.compile(r"^[a-z][\w.-]*(?:\s+[\w:./@=~*+|,-]+)*\s+(?:-{1,2}[\w-]+)(?:\s+[\w:./@=~*+|,-]+)*$")
# dotted identifiers side by side are sample data ("geerlingguy.docker | community.general")
_SAMPLE_IDS = re.compile(r"^[\w@/-]+\.[\w./@-]+(?:\s*(?:\||,|\u00b7)\s*[\w@/-]+\.[\w./@-]+)+$")
# a real printf placeholder, not a literal percent: "100%" is a label, "%d machine(s)." is a template
_PLACEHOLDER = re.compile(r"%[-+ 0-9.#]*[sdifrxXeEgGc%]")


def classify(s):
    """Which bucket a literal belongs to. Order matters: the first rule that matches wins,
    because "%s - Z Code" is the brand and "+ FK" is SQL, not prose (row 219)."""
    t = s.strip()
    if not HAS_SPACE.search(t):
        return "token"
    if _BRAND.search(t):
        return "brand"
    if t[:1] in "[{" or "{" in t or "example.com" in t:
        return "sample"
    if _SQL.match(t) or _SQLCALL.match(t) or _CMD.match(t) or _KEY.match(t) or \
            (_SHELL.match(t) and "," not in t and not re.search(r"[A-Z]", t)):
        return "command"
    if _SAMPLE_IDS.match(t):
        return "sample"
    if _PLACEHOLDER.search(t):
        return "format"
    if t.endswith(":") or len(t) <= 32:
        return "label"
    return "prose"


def scan_python():
    out = []
    for path in sorted(py_files()):
        rel = os.path.relpath(path, ROOT)
        try:
            src = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        hits = []
        for m in CALL_RE.finditer(src):
            hits.append((m.start(2), m.group(2), m.end(2) + 1))
        for m in CTOR_RE.finditer(src):
            hits.append((m.start(3), m.group(3), m.end(3) + 1))
        for m in MSGBOX_RE.finditer(src):
            hits.append((m.start(2), m.group(2), m.end(2) + 1))
            hits.append((m.start(4), m.group(4), m.end(4) + 1))
        spans = translator_spans(src)
        for pos, s, lend in hits:
            t = s.strip()
            if not t or AR.search(t) or not WORD2.search(t):
                continue
            rest, _e = extend(src, lend)
            if AR.search(rest):
                continue   # the Arabic half is in the next fragment of the same literal
            if rest.strip():
                t = (t + rest).strip().split("\n")[0][:400]
            if any(a <= pos < b for a, b in spans):
                continue
            if t.endswith("|"):
                continue   # the English half of an "English | العربية" pair written across literals
            if t.endswith("\\n\\n") or s.endswith("\n\n"):
                continue   # a command block pasted ahead of a message, not language
            line_start = src.rfind("\n", 0, pos) + 1
            ctx = src[max(line_start - 40, 0):pos]
            if WRAPPED.search(ctx):
                continue
            if ('"' in t or "'" in t) and ("', " in t or '", ' in t or t.rstrip().endswith(")")):
                continue        # source text, not a literal: QMessageBox.warning(self, "Cron", p.stderr)
                                # was counted as the text `Cron", p.stderr)` (row 217). A real literal
                                # with an apostrophe ("don't ...") has no ", " run and no closing paren.
            out.append({"file": rel, "kind": classify(t), "text": t,
                        "line": src.count("\n", 0, pos) + 1})
    return out



LATIN_WORD = re.compile(r"[A-Za-z]{2,}")
_SQLISH = re.compile(r"\b(?:SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|FROM|WHERE|JOIN|GROUP BY"
                     r"|ORDER BY|PRAGMA|LIMIT|VALUES|BEGIN|COMMIT|ROLLBACK)\b", re.I)


def _str_const(node):
    """The text of a literal node, or '' when it is not a plain string."""
    if isinstance(node, ast.Str):                     # py<3.8 style, still in this tree
        return node.s
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def scan_composed(apply_allow=True):
    """English UI text GLUED to a variable: "table: " + name, f"... {x}", "%s ..." % y,
    "{} ...".format(z). The literal scan above cannot see these -- the literal is a
    fragment, not a sentence -- and they are exactly what lands on the screen. Main,
    10 Dec 07:13: the tool said WORK = 0 while a data tab was showing "table: orders"."""
    out = []
    for path in sorted(py_files()):
        rel = os.path.relpath(path, ROOT)
        # vendored third-party code is not our UI and is never translated
        _rel = rel.replace(os.sep, "/")
        if "/vendor/" in _rel or "/_vendor/" in _rel:
            continue
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (SyntaxError, OSError, UnicodeDecodeError):
            continue
        # a fragment that is already handed to a translator is not a gap
        translated = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name in ("T", "pick", "_", "tr", "set_textT"):
                    for a in list(node.args) + [k.value for k in node.keywords]:
                        translated.add(id(a))
        for node in ast.walk(tree):
            if id(node) in translated:
                continue
            shape, text = None, ""
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                for side in (node.left, node.right):
                    v = _str_const(side)
                    if v and LATIN_WORD.search(v) and (
                            v != v.strip() or v.rstrip().endswith((":", "=", "-", "|", "/"))):
                        shape, text = "+", v
                        break
            elif isinstance(node, ast.JoinedStr):
                const = "".join(_str_const(p) for p in node.values)
                if LATIN_WORD.search(const) and len(const.strip()) > 1:
                    shape, text = "f-string", const.strip()
            elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
                v = _str_const(node.left)
                if v and "%s" in v and LATIN_WORD.search(v):
                    shape, text = "%", v
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and node.func.attr == "format"):
                v = _str_const(node.func.value)
                if v and "{" in v and LATIN_WORD.search(v):
                    shape, text = ".format", v
            if shape:
                # a candidate is only worth counting when it can reach a screen: a SQL
                # statement, a log line or a URL glued to a variable is not UI text
                t = text.strip()
                if len(t) > 48 or _SQLISH.search(t) or t.startswith(("http", "--", "import ", "def ")):
                    continue
                if not (text != text.strip() or t.endswith((":", "=", "-", "|", "/"))):
                    continue
                # the allowlist is the recorded-decision mechanism for a literal that is not
                # UI text (SQL sent to a server, a command example): it applies here too, or the
                # same decision has to be made twice and the second time it is made by fudging
                if apply_allow and (rel.replace(os.sep, "/"), text.strip()) in load_allow_py():
                    continue
                out.append({"file": rel, "line": node.lineno, "shape": shape, "text": text})
    return out

def _pair_gap(out, rel, where, en, ar):
    """One EN/AR pair: a gap when the AR side carries no Arabic."""
    if not AR.search(ar or "") and WORD.search(en or ""):
        out.append({"file": rel, "kind": "pair", "where": where,
                    "text": "%s|%s" % (en, ar)})


def scan_pairs(path):
    """Structural EN|AR pairs only. Free command text is never parsed for pairs:
    a shell pipe in a command template would look like a pair separator."""
    out = []
    if not os.path.exists(path):
        return out
    if os.environ.get("ZC_MUTATE_218") == "1":
        # the state row 218 was about: an allowlisted pair whose Latin side is a shortened
        # label, so the Arabic reader loses the words in the parenthetical
        return [{"where": "mutation", "text": "#Quadlet (systemd)|Quadlet"}]
    rel = os.path.relpath(path, ROOT)
    d = json.load(open(path, encoding="utf-8"))

    if "tools" in d:  # devops_command.json
        SEP, OPT = "\u00a7", "\u00b6"
        for t in d["tools"]:
            tid = t["meta"][0]
            for i in (2, 3):
                v = t["meta"][i]
                en, _, ar = v.partition("|")
                _pair_gap(out, rel, "tool %s meta[%d]" % (tid, i), en, ar)
            for ln in t["text"].split("\n"):
                if not ln.strip():
                    continue
                if ln.startswith("#"):
                    en, _, ar = ln[1:].partition("|")
                    _pair_gap(out, rel, "tool %s section" % tid, en, ar)
                    continue
                f = ln.split(SEP)
                if len(f) >= 3:
                    _pair_gap(out, rel, "tool %s row %r" % (tid, f[1]), f[1], f[2])
                if len(f) > 4 and f[4]:
                    for o in f[4].split(OPT):
                        p = o.split("|")
                        if len(p) >= 2 and not p[-2].startswith("<"):
                            _pair_gap(out, rel, "tool %s opt %r" % (tid, f[1]), p[-2], p[-1])
        for i, tpl in enumerate(d.get("tpls") or []):
            nm = tpl.get("n", "")
            en, sep, ar = nm.partition("|")
            _pair_gap(out, rel, "tpls[%d]" % i, en, ar if sep else "")
        for k, v in (d.get("MAC") or {}).items():
            for o in v.split(OPT):
                p = o.split("|")
                if len(p) >= 2:
                    _pair_gap(out, rel, "MAC %s" % k, p[-2], p[-1])
        for k, v in (d.get("F") or {}).items():
            if isinstance(v, list) and len(v) >= 1 and not AR.search(v[0] or ""):
                out.append({"file": rel, "kind": "pair", "where": "F.%s" % k,
                            "text": "%s|%s" % (k, v[0])})
        return out

    # devops_command_ui.json: I (per-language dicts), CATS / PD ([en, ar] lists)
    def walk(node, where):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, where + "." + str(k))
        elif isinstance(node, list):
            if len(node) == 2 and all(isinstance(x, str) for x in node) and WORD.search(node[0]):
                _pair_gap(out, rel, where, node[0], node[1])
            else:
                for i, v in enumerate(node):
                    walk(v, where + "[%d]" % i)

    walk({k: v for k, v in d.items() if k != "I"}, "")
    for lang, table in (d.get("I") or {}).items():
        if lang != "ar" or not isinstance(table, dict):
            continue
        for k, v in table.items():
            if not AR.search(v or ""):
                out.append({"file": rel, "kind": "pair", "where": "I.ar.%s" % k,
                            "text": "%s|%s" % (k, v)})
    return out


def load_allow():
    """tools/i18n_allow.txt: hand-reviewed product / protocol / format names."""
    p = os.path.join(ROOT, "tools", "i18n_allow.txt")
    out = set()
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8"):
        s = line.strip()
        if s and not s.startswith("#"):
            out.add(s)
    if os.environ.get("ZC_MUTATE_218") == "1":
        # the state row 218 was about: an entry excuses a pair whose Latin side is a shortened
        # label ("Quadlet" excusing "#Quadlet (systemd)|Quadlet"), so the dropped words pass
        out.add("Quadlet")
    return out


def load_allow_py():
    """tools/i18n_allow_py.txt: strings that stay Latin on purpose, each bound to its file.

    One entry per line:  path:line <TAB> text <TAB> reason.  The key is (path, text): the line
    number is there for a person, not for the match, because every edit above a string moves its
    line and an exception that silently stops excusing the string it was written for is worse
    than no exception at all. A bare-text line is not an entry any more - an exception that is
    not bound to a place excuses the next string that happens to read the same.
    """
    p = os.path.join(ROOT, "tools", "i18n_allow_py.txt")
    out = {}
    if not os.path.exists(p):
        return out
    for n, line in enumerate(open(p, encoding="utf-8"), 1):
        s = line.rstrip("\n")
        if not s.strip() or s.lstrip().startswith("#"):
            continue
        parts = s.split("\t")
        if len(parts) < 3:
            print("i18n_allow_py.txt:%d is not 'path:line<TAB>text<TAB>reason': %r" % (n, s[:70]))
            continue
        where, text, reason = parts[0].strip(), parts[1], parts[2].strip()
        # the file is one entry per line, so a string that really holds a newline writes it as
        # \n; anything that needs a literal backslash writes \\n. The text is stripped after
        # the unescape, because the scanners compare stripped text.
        text = (text.replace("\\\\", "\x00").replace("\\n", "\n")
                    .replace("\\t", "\t").replace("\x00", "\\")).strip()
        path = where.rsplit(":", 1)[0].strip().replace(os.sep, "/")
        out[(path, text)] = (where, reason)
    return out


# What "WORK" is, in one place, because the number travels between the agent and the owner every
# hour: WORK = (A) pair gaps in the data files whose Arabic side has no Arabic + (B) Python UI
# literals with no Arabic and no translation call, in the prose/label/format buckets + (C) composed
# English glued to a variable - minus everything excused on tools/i18n_allow_py.txt. It is the
# count of strings a person would still have to translate, not a count of every string in the tree.
#
# The baseline is an UPPER BOUND and it only moves down. It goes down when coverage improves (a
# string got Arabic, or a string left the tree); it never goes up, except with a translation that
# was actually written. A ceiling left above the real count lets that many new untranslated
# strings through the gate silently, which is the same defect the gate exists to catch.
BASELINE = 202      # 207 -> 202, 16 Dec 22:28: the 16 strings that arrived since baa15599 were
                    # read at their call sites and excused with a reason (repoarchui.py:184 is
                    # already translated two lines above it), and 2 left the tree. Not because
                    # coverage fell: the ceiling moves down to the measured number, never up to it.


def check_only(argv):
    """--check: recompute and fail when the work left is above the recorded baseline.

    Used by tools/pre-commit so the number is measured on every commit, not only when
    someone remembers to run the audit (row 81).
    """
    import io as _io
    from contextlib import redirect_stdout
    buf = _io.StringIO()
    with redirect_stdout(buf):
        main()
    line = [l for l in buf.getvalue().splitlines() if l.startswith("WORK =")]
    print(buf.getvalue().splitlines()[1] if len(buf.getvalue().splitlines()) > 1 else "")
    print(line[0] if line else "WORK = ?")
    if not line:
        return 2
    left = int(line[0].rsplit("=", 1)[1].strip())
    dead = [l for l in buf.getvalue().splitlines() if l.startswith("ALLOWLIST DEAD:")]
    dead_n = int(dead[0].rsplit(":", 1)[1].split()[0]) if dead else 0
    if dead_n:
        print("i18n_audit --check: %d allowlist entries are dead (their file:line and text are "
              "not in the code any more)" % dead_n)
        return 1
    # the gate's own rules get a hash on the verdict line (owner, 21 Dec 14:34): BASELINE is a
    # fixed number, so weakening a rule lowers `work` and the gate still passes. A hash of this
    # file changes the moment a rule changes, so a quieter gate shows up in the diff.
    import hashlib as _hl
    _rules = _hl.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:8]
    if left > BASELINE:
        print("i18n_audit --check: work left is %d, baseline is %d" % (left, BASELINE))
        print("VERDICT: FAIL  (work %d, baseline %d, rules %s)" % (left, BASELINE, _rules))
        return 1
    print("VERDICT: PASS  (work %d, baseline %d, dead allowlist entries %d, rules %s)"
          % (left, BASELINE, dead_n, _rules))
    return 0


# --- the Arabic side of a pair (owner, 22 Dec 00:31) -------------------------------------
# The count above says a string HAS a translation. It cannot say the translation is Arabic:
# "Shell: | Shell:" counts as a pair and reads English on both sides, and "محلي وroot" is
# Arabic with an English word run into it. Two conditions, both measured:
#   1. a pair whose English half is prose/label and whose Arabic half has no Arabic letter
#      (the frame on zeroshell 1.21.311 showed "Shell: | Shell:" in the terminal header);
#   2. an Arabic half carrying a Latin word of 3+ letters that is not on
#      tools/i18n_arabic_latin_allow.txt - the list is explicit, and every entry says why.
LATIN_WORD3 = re.compile(r"[A-Za-z][A-Za-z0-9_+.-]{2,}")
# Arabic letters only: U+060C is the Arabic COMMA, and a comma after a Latin word is not a
# glued word (it flagged "ZC_AI_KEY،" as one).
AR_LETTER = u"\u0621-\u063a\u0641-\u064a\u0671-\u06d3\u06fa-\u06ff"
GLUED_LATIN = re.compile(u"[%s][A-Za-z]|[A-Za-z][%s]" % (AR_LETTER, AR_LETTER))
# A Latin word has to be its own token. "وGit" and "كـJSON" are Arabic style, but this
# renderer is a cell grid with no bidi engine: the frame on zeroshell 1.21.311 showed
# "محلي وroot" drawn as "و محمليroot". A space costs nothing and removes the ambiguity.
PARTICLE = u"\u0648\u0641\u0628\u0644\u0643"
ALLOW_FILE = os.path.join(ROOT, "tools", "i18n_arabic_latin_allow.txt")


CLASSES = ("امتداد", "بروتوكول", "منتج", "مفتاح", "ملف", "متغير", "مصطلح", "أمر")


def load_arabic_latin_allow(with_reason=False):
    """word -> class. A word with no class line is not a word: the owner's rule, 22 Dec 00:36."""
    out = {}
    try:
        for line in open(ALLOW_FILE, encoding="utf-8"):
            if line.startswith("#") or not line.strip():
                continue
            bits = line.rstrip("\n").split("\t")
            if len(bits) == 2 and bits[1].strip() in CLASSES:
                out[bits[0].strip()] = bits[1].strip()
    except OSError:
        pass
    return out if with_reason else set(out)


def arabic_side_problem(t, allow=None):
    """Why this literal's Arabic half is not Arabic, or None when it is fine."""
    allow = load_arabic_latin_allow() if allow is None else allow
    t = t.strip()
    if " | " not in t:
        return None
    if not re.search(r"[A-Za-z]{3,}|[%s]{2,}" % AR_LETTER, t):
        return None                 # "%s %s | %s" and friends are formats, not two languages
    parts = t.split(" | ")
    ar = [p for p in parts if AR.search(p)]
    en = [p for p in parts if not AR.search(p)]
    if not ar:
        # a pair whose two sides are the SAME English words: pick() then returns English in
        # Arabic mode too ("Root | Root" was on the terminal header, 22 Dec 00:41)
        if len(parts) >= 2 and len({p.strip() for p in parts}) == 1 and LATIN_WORD3.search(t):
            return "both sides are the same English words - the Arabic side is missing"
        # not a pair at all: a shell pipe, a format, a dotted sample
        if en and classify(t) in WORK_BUCKETS:
            return "both halves read English - no Arabic side"
        return None
    a = " ".join(ar)
    glued = []
    for m in GLUED_LATIN.finditer(a):
        i = m.start()
        before = a[max(0, i - 1):i]
        before2 = a[max(0, i - 2):i - 1]
        glued.append(m.group(0))
    if glued:
        return "Latin glued to Arabic: %s" % ", ".join(glued[:3])
    bad = sorted({w for w in LATIN_WORD3.findall(a) if w not in allow})
    if bad:
        return "English word(s) not on the list: %s" % ", ".join(bad[:4])
    return None


def scan_arabic_sides(allow=None):
    """Every 'EN | AR' UI literal whose Arabic half is not Arabic, or carries English."""
    allow = load_arabic_latin_allow() if allow is None else allow
    out = []
    for path in sorted(py_files()):
        rel = os.path.relpath(path, ROOT)
        try:
            src = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        hits = []
        for m in CALL_RE.finditer(src):
            hits.append((m.start(2), m.group(2)))
        for m in CTOR_RE.finditer(src):
            hits.append((m.start(3), m.group(3)))
        for m in MSGBOX_RE.finditer(src):
            hits.append((m.start(2), m.group(2)))
            hits.append((m.start(4), m.group(4)))
        for pos, raw in hits:
            why = arabic_side_problem(raw, allow)
            if why:
                out.append({"file": rel, "line": src.count("\n", 0, pos) + 1,
                            "text": raw.strip(), "why": why})
    return out


def main():
    pairs = scan_pairs(os.path.join(DATA, "devops_command.json")) + \
        scan_pairs(os.path.join(DATA, "devops_command_ui.json"))
    allow = load_allow()
    allowed = [r for r in pairs if r["text"].split("|")[-1].strip() in allow or r["text"] in allow]
    work = [r for r in pairs if r not in allowed]
    py = scan_python()
    allow_py = load_allow_py()
    on_allow = [r for r in py if (r["file"].replace(os.sep, "/"), r["text"]) in allow_py]
    py = [r for r in py if (r["file"].replace(os.sep, "/"), r["text"]) not in allow_py]
    composed = scan_composed()
    counts = {b: [r for r in py if r["kind"] == b] for b in BUCKETS}
    prose = [r for r in py if r["kind"] in WORK_BUCKETS]
    token = [r for r in py if r["kind"] == "token"]
    by_file = {}
    for r in py:
        by_file.setdefault(r["file"], [0, 0])
        by_file[r["file"]][0 if r["kind"] in WORK_BUCKETS else 1] += 1
    summary = {
        "method": __doc__.split("WHAT IT COUNTS")[1].split("REGEXES")[0].strip(),
        "pair_gaps": len(pairs),
        "pair_gaps_unique": len({(r["file"], r["text"]) for r in pairs}),
        "pair_gaps_allowlisted": len(allowed),
        "pair_gaps_work": len(work),
        "pair_gaps_work_unique": len({(r["file"], r["text"]) for r in work}),
        "python_literals_no_arabic": len(py),
        "python_work": len(prose),
        "python_work_unique": len({r["text"] for r in prose}),
        "python_by_bucket": {b: len(v) for b, v in counts.items()},
        "python_allowlisted": len(on_allow),
        "python_tokens": len(token),
        "python_tokens_unique": len({r["text"] for r in token}),
        "composed": len(composed),
        "composed_unique": len({(r["file"], r["text"]) for r in composed}),
        "composed_by_shape": {sh: len([r for r in composed if r["shape"] == sh])
                              for sh in ("+", "f-string", "%", ".format")},
        "work_total": len(prose) + len(work) + len(composed),
        "files_scanned": len(list(py_files())),
    }
    if "--json" in sys.argv:
        print(json.dumps({"summary": summary, "pairs": work,
                          "python": py if "--list" in sys.argv else []},
                         ensure_ascii=False, indent=1))
        return
    print("files scanned:", summary["files_scanned"])
    print("data pair gaps: %d (%d unique) | on the allowlist: %d | work left: %d"
          % (len(pairs), summary["pair_gaps_unique"], len(allowed), len(work)))
    print("python literals with no Arabic and no translation call: %d" % len(py))
    for b in BUCKETS:
        if b == "token":
            continue
        print("   %-8s %4d  (%d unique)%s" % (b, len(counts[b]), len({r["text"] for r in counts[b]}),
              "   <- translated" if b in WORK_BUCKETS else "   <- stays Latin"))
    print("   %-8s %4d  (%d unique, out of the work count)" % ("token", len(token), summary["python_tokens_unique"]))
    print("   on tools/i18n_allow_py.txt: %d  (stays Latin by a recorded decision, not counted as work)"
          % len(on_allow))
    # an exception that protects a defect that no longer exists hides the next one
    _seen = {(r["file"].replace(os.sep, "/"), r["text"].strip())
             for r in scan_composed(apply_allow=False)}
    _seen |= {(r["file"].replace(os.sep, "/"), r["text"]) for r in scan_python()}
    _dead = [v[0] for k, v in sorted(allow_py.items()) if k not in _seen]
    print("ALLOWLIST DEAD: %d  (entries whose (file, text) is not in the code any more)" % len(_dead))
    for _w in _dead[:20]:
        print("   dead entry: %s" % _w)
    _ar = re.compile(u"[\u0600-\u06ff]")
    _leak = [r for r in composed if " | " in r["text"]
             and _ar.search(r["text"]) and not _ar.search(
                 " | ".join(p for p in r["text"].split(" | ") if not _ar.search(p)))]
    print("composed strings that still carry BOTH halves (these always leak onto the screen): %d"
          % len(_leak))
    for _r in _leak[:12]:
        print("   %s:%d %r" % (_r["file"], _r["line"], _r["text"][:70]))
    print("composed English glued to a variable: %d  (%d unique)  %s"
          % (len(composed), summary["composed_unique"],
             " ".join("%s=%d" % (k, v) for k, v in summary["composed_by_shape"].items())))
    _arabic_bad = scan_arabic_sides()
    print("the Arabic side: %d pair(s) whose Arabic half is not Arabic, or carries an English "
          "word that is not on tools/i18n_arabic_latin_allow.txt" % len(_arabic_bad))
    for _r in _arabic_bad[:20]:
        print("   %s:%d %r  <- %s" % (_r["file"], _r["line"], _r["text"][:70], _r["why"]))
    _left = len(prose) + len(work) + len(composed)
    print("WORK = %d to translate + %d pair gaps + %d composed = %d"
          % (len(prose), len(work), len(composed), _left))
    # row 57, his decision of 17 Dec 09:42: the scan must print a VERDICT, not only a report
    # to be read - one line that says pass or fail, and the exit code that goes with it.
    import hashlib as _hl2
    _rules2 = _hl2.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:8]
    _ok = _left <= BASELINE and not _arabic_bad
    print("VERDICT: %s  (work %d, baseline %d, arabic side %d, rules %s)"
          % ("PASS" if _ok else "FAIL", _left, BASELINE, len(_arabic_bad), _rules2))
    by_cfile = {}
    for r in composed:
        by_cfile[r["file"]] = by_cfile.get(r["file"], 0) + 1
    print("top files by composed count:")
    for f, n in sorted(by_cfile.items(), key=lambda kv: -kv[1])[:15]:
        print("   %-52s composed %4d" % (f, n))
    print("top files by prose count:")
    for f, (p, t) in sorted(by_file.items(), key=lambda kv: -kv[1][0])[:25]:
        print("   %-52s prose %4d   token %4d" % (f, p, t))
    if "--list" in sys.argv:
        print("\n--- pair gaps (work)")
        for r in work:
            print("   %s %s :: %s" % (r["file"], r["where"], r["text"]))
        print("\n--- python work (format + label + prose)")
        for r in sorted(prose, key=lambda r: (r["file"], r["line"])):
            print("   %s:%d %r" % (r["file"], r["line"], r["text"]))
        print("\n--- composed (English glued to a variable)")
        for r in sorted(composed, key=lambda r: (r["file"], r["line"])):
            print("   %s:%d %-9s %r" % (r["file"], r["line"], r["shape"], r["text"]))
        print("\n--- python tokens")
        for r in sorted(token, key=lambda r: (r["file"], r["line"])):
            print("   %s:%d %r" % (r["file"], r["line"], r["text"]))


if __name__ == "__main__" and "--check" in sys.argv:
    sys.exit(check_only(sys.argv))


if __name__ == "__main__":
    main()
