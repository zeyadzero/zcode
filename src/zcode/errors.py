"""Error intelligence: parse compiler/runtime output for every supported language,
explain each error in plain Arabic + English, and offer safe one-click fixes.
Everything is a local rule table - no network, no AI."""
import difflib
import os
import re

# ---------- parsing run/compiler output ----------
# Each parser yields dicts: file, line (1-based), col, msg, lang
PY_TRACE_RE = re.compile(r'^\s*File "([^"]+)", line (\d+)(?:, in .*)?$')
PY_ERR_RE = re.compile(r"^(\w+(?:Error|Exception|Warning|Exit|Interrupt|Error))(?:: (.*))?$")
GCC_RE = re.compile(r"^([^:\n]+\.(?:c|cc|cpp|cxx|h|hpp)):(\d+):(\d+):\s*(error|warning|note):\s*(.*)$")
NODE_RE = re.compile(r"^\s*at\s+.*\(([^()]+\.m?[jt]s):(\d+):(\d+)\)\s*$")
NODE_FILE_RE = re.compile(r"^([^\s()]+\.m?[jt]s):(\d+)\s*$")
GO_RE = re.compile(r"^([^\s]+\.go):(\d+):(\d+):\s*(.*)$")
BASH_RE = re.compile(r"^([^:\n]+\.(?:sh|bash)):\s*line\s+(\d+):\s*(.*)$")
BASH_RE2 = re.compile(r"^bash:\s*line\s+(\d+):\s*(.*)$")
GENERIC_RE = re.compile(r"^([^:\n]+):(\d+):(?:\d+:)?\s*(.*)$")


def parse_errors(text, cwd=""):
    """Parse run/build output into error dicts. Returns [{file,line,col,msg,lang}]."""
    errs = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = PY_TRACE_RE.match(line)
        if m:
            # python traceback frame; the error line comes after the frames
            for j in range(i + 1, len(lines)):
                em = PY_ERR_RE.match(lines[j].strip())
                if em:
                    errs.append({"file": m.group(1), "line": int(m.group(2)), "col": 0,
                                 "msg": (em.group(1) + ": " + (em.group(2) or "")).strip(": "),
                                 "lang": "python"})
                    break
            i += 1
            continue
        for rx, lang, hascol in ((GCC_RE, "cpp", True), (GO_RE, "go", True),
                                 (BASH_RE, "bash", False), (NODE_RE, "js", True),
                                 (NODE_FILE_RE, "js", False)):
            m = rx.match(line.strip())
            if m:
                g = m.groups()
                if lang == "js" and rx is NODE_RE:
                    errs.append({"file": g[0], "line": int(g[1]), "col": int(g[2]), "msg": "", "lang": lang})
                elif lang == "js":
                    errs.append({"file": g[0], "line": int(g[1]), "col": 0, "msg": "", "lang": lang})
                elif hascol:
                    msg = g[4] if rx is GCC_RE else g[3]
                    errs.append({"file": g[0], "line": int(g[1]), "col": int(g[2]) - 1,
                                 "msg": msg, "lang": lang})
                else:
                    errs.append({"file": g[0], "line": int(g[1]), "col": 0, "msg": g[2], "lang": lang})
                break
        else:
            # bare node syntax error: "  <file>:<line>\n  <code>\n  ^\nSyntaxError: msg"
            pass
        i += 1
    # node syntax error format: "file:line" then a line with "SyntaxError: msg"
    for j, line in enumerate(lines):
        sm = re.match(r"^(SyntaxError|ReferenceError|TypeError|RangeError):\s*(.*)$", line.strip())
        if sm and j > 0:
            fm = NODE_FILE_RE.match(lines[j - 3].strip() if j >= 3 else "") or NODE_FILE_RE.match(lines[j - 1].strip())
            if fm and not any(e["file"] == fm.group(1) and e["line"] == int(fm.group(2)) for e in errs):
                errs.append({"file": fm.group(1), "line": int(fm.group(2)), "col": 0,
                             "msg": sm.group(1) + ": " + sm.group(2), "lang": "js"})
        # bare python error without traceback
        em = PY_ERR_RE.match(line.strip())
        if em and not any("File" in l for l in lines) and ":" in line:
            pass  # can't locate without a frame; skip
    # attach node stderr message to frame-only errors
    if any(e["lang"] == "js" and not e["msg"] for e in errs):
        for j in range(len(lines) - 1, -1, -1):
            sm = re.match(r"^(\w*Error):\s*(.*)$", lines[j].strip())
            if sm:
                for e in errs:
                    if e["lang"] == "js" and not e["msg"]:
                        e["msg"] = sm.group(1) + ": " + sm.group(2)
                break
    # resolve relative paths against cwd
    for e in errs:
        if e["file"] and not os.path.isabs(e["file"]) and cwd:
            e["file"] = os.path.normpath(os.path.join(cwd, e["file"]))
    return errs


# ---------- explain + fix rule table ----------
# rule: (id, regex on msg, lang or None, ar explanation, en explanation)
# fix: None or dict(kind=..., ...) handled by apply_fix(editor, err, rule_fix)
RULES = [
    ("py_colon", re.compile(r"invalid syntax|expected ':'", re.I), "python",
     "غالبًا ينقصك النقطتان (:) في آخر السطر. بعد if / for / while / def / class / try / with يلزم وجود :",
     "Most likely a missing colon (:) at end of the line - compound statements (if/for/while/def/class/try/with) must end with ':'.",
     {"kind": "append_eol", "text": ":", "guard": r"^\s*(if|elif|else|for|while|def|class|try|except|finally|with|async)\b"}),
    ("py_quote", re.compile(r"EOL while scanning string literal|unterminated string", re.I), "python",
     "فُتحت علامة اقتباس ولم تُغلق. ينقص السطر علامة اقتباس مزدوجة أو مفردة في آخره",
     "A string quote was opened but never closed - the line is missing a closing \" or '.",
     {"kind": "append_eol_quote"}),
    ("py_paren", re.compile(r"unexpected EOF while parsing|unexpected end of input|was never closed", re.I), None,
     "فُتح قوس ولم يُغلق. راجع الأقواس () [] {} في الملف",
     "A bracket was opened but never closed - check () [] {} balance.",
     {"kind": "append_eol", "text": ")", "guard": r"\($"}),
    ("py_indent", re.compile(r"unexpected indent", re.I), "python",
     "هذا السطر مُزاح لليمين أكثر من اللازم. بايثون حساسة للمسافات، احذف المسافات الزائدة في أول السطر",
     "This line is indented more than expected - Python is whitespace-sensitive; remove the extra leading spaces.",
     {"kind": "dedent_line"}),
    ("py_block", re.compile(r"expected an indented block", re.I), "python",
     "بعد السطر السابق يلزم وجود كتلة مُزاحة (4 مسافات). جسم if/def/for فارغ أو غير مُزاح",
     "The line above must be followed by an indented block (4 spaces) - the if/def/for body is empty or not indented.",
     None),
    ("py_name", re.compile(r"name '([^']+)' is not defined"), "python",
     "اسم غير معرّف — إما غلطة إملائية في متغير/دالة موجودة، أو ناقص import",
     "Undefined name - either a typo of an existing variable/function, or a missing import.",
     {"kind": "suggest_name"}),
    ("py_module", re.compile(r"No module named '?([\w.]+)'?"), "python",
     "مكتبة غير مثبّتة. ثبّتها بـ pip install (انظر الاقتراح بالأسفل)",
     "Missing package - install it with pip install (suggested command below).",
     {"kind": "pip_install"}),
    ("py_attr", re.compile(r"has no attribute '([^']+)'"), "python",
     "الكائن لا يملك هذه الخاصية. غالبًا خطأ إملائي أو أن النوع ليس المتوقع",
     "The object has no such attribute - usually a typo, or the value isn't the type you expected.",
     None),
    ("py_type_none", re.compile(r"'NoneType' object"), "python",
     "تستدعي شيئًا قيمته None. غالبًا أرجعت دالة None بدل قيمة، اطبع القيمة قبل هذا السطر",
     "You're using something that's None - a function likely returned None; print the value before this line to find which.",
     None),
    ("py_index", re.compile(r"list index out of range|IndexError"), "python",
     "تقرأ عنصرًا خارج حدود القائمة. طول القائمة أقل من الرقم المستخدم",
     "Reading past the end of the list - its length is smaller than the index used.",
     None),
    ("py_key", re.compile(r"KeyError"), "python",
     "هذا المفتاح غير موجود في القاموس. استخدم .get() أو تأكد من وجود المفتاح",
     "That key isn't in the dictionary - use .get() or check membership first.",
     None),
    ("cpp_semi", re.compile(r"expected ['\u2018\u2019`]?[;,:]"), "cpp",
     "فاصلة منقوطة ناقصة ;. غالبًا في آخر السطر السابق للمذكور",
     "Missing semicolon ';' - usually at the end of the line above the reported one.",
     {"kind": "append_prev_eol", "text": ";"}),
    ("cpp_undeclared", re.compile(r"'(\w+)' was not declared|undeclared identifier"), "cpp",
     "اسم غير معرّف في هذا النطاق. ينقص #include أو تعريف المتغير/الدالة قبل الاستخدام",
     "Name not declared in this scope - missing #include or the variable/function needs declaring before use.",
     None),
    ("cpp_brace", re.compile(r"expected '\}'|expected declaration before '\}'"), "cpp",
     "قوس معقوف ناقص } — راجع توازن الأقواس في الدالة/الكلاس",
     "Missing closing brace '}' - check brace balance in the function/class.",
     None),
    ("js_undef", re.compile(r"(\w+) is not defined"), "js",
     "اسم غير معرّف — غلطة إملائية أو ناقص require/import",
     "Undefined name - typo, or a missing require/import.",
     {"kind": "suggest_name"}),
    ("js_token", re.compile(r"Unexpected token|missing \) after argument list"), "js",
     "رمز غير متوقع. غالبًا ينقص قوس أو فاصلة في هذا السطر أو الذي قبله",
     "Unexpected token - usually a missing bracket or comma on this line or the one before.",
     None),
    ("js_module", re.compile(r"Cannot find module '([^']+)'"), "js",
     "حزمة غير مثبّتة. نفّذ npm install (انظر الاقتراح)",
     "Missing package - run npm install (suggested below).",
     {"kind": "npm_install"}),
    ("go_undeclared", re.compile(r"undefined: (\w+)"), "go",
     "اسم غير معرّف. في Go يلزم := للتعريف، ويُحذف import إن لم يُستخدم",
     "Undefined name - Go needs := for declaration, and unused imports are errors.",
     None),
    ("go_import", re.compile(r"imported and not used: \"([^\"]+)\""), "go",
     "import غير مستخدم. ترفضه Go، احذف السطر أو استخدمه",
     "Imported and not used - Go rejects this; remove the import line or use it.",
     {"kind": "delete_import", "guard": r"^\s*\""}),
    ("bash_unbound", re.compile(r"unbound variable|parameter not set"), "bash",
     "متغير غير معرّف و set -u مفعّل. عرّفه قبل الاستخدام أو استخدم ${VAR:-default}",
     "Unset variable with set -u active - define it first or use ${VAR:-default}.",
     None),
    ("bash_token", re.compile(r"syntax error near unexpected token"), "bash",
     "خطأ في الصياغة. غالبًا ينقص then/fi/done أو الأقواس غير متوازنة",
     "Syntax error - usually a missing then/fi/done or unbalanced brackets.",
     None),
    ("json_comma", re.compile(r"Expecting ',' delimiter|Expecting property name"), "json",
     "غالبًا فاصلة زائدة في الآخر (trailing comma) أو علامة اقتباس مفردة. يشترط JSON علامة اقتباس مزدوجة وعدم وجود فاصلة قبل قوس الإغلاق",
     "Likely a trailing comma or single quotes - JSON requires double quotes and no comma before } or ].",
     {"kind": "json_trailing_comma"}),
    ("generic_semicolon_c", re.compile(r"expected ['\u2018\u2019`]?;"), None,
     "فاصلة منقوطة ناقصة ; في آخر السطر",
     "Missing semicolon ';' at end of line.",
     {"kind": "append_prev_eol", "text": ";"}),
]


def install_offer(errs):
    """The package a run's errors say is missing, or "" when no install is on offer.

    Only a real missing-module failure counts. A plain failed run must stay quiet:
    an announcement on every error is noise in a panel people read all day (row 71).
    """
    for e in errs or []:
        m = re.search(r"No module named '?([\w.]+)'?", (e.get("msg") or ""))
        if m:
            return m.group(1).split(".")[0]
    return ""


def explain(msg, lang=None):
    """Return (rule_id, ar, en, fix or None) for the first matching rule, else a generic note."""
    for rid, rx, rlang, ar, en, fix in RULES:
        if rlang and lang and rlang != lang:
            continue
        m = rx.search(msg or "")
        if m:
            return rid, ar, en, fix, m
    return None, "هذا الخطأ ليس في جدول الأخطاء الشائعة. اقرأ الرسالة وابحث عن أول سطر تشير إليه", \
        "This error isn't in the common-error table - read the message and check the first line it points to.", None, None


def apply_fix(text, line0, fix, match=None):
    """Apply a safe fix to source text. Returns (new_text, description) or (None, reason)."""
    lines = text.splitlines(keepends=True)
    if not (0 <= line0 < len(lines)):
        return None, "line out of range"
    raw = lines[line0]
    eol = "\n" if raw.endswith("\n") else ""
    body = raw.rstrip("\n")
    kind = fix["kind"]
    if kind == "append_eol":
        guard = fix.get("guard")
        if guard and not re.search(guard, body):
            return None, "السطر ليس من النوع المتوقع | line doesn't match the expected pattern"
        if body.rstrip().endswith(fix["text"]):
            return None, "already fixed"
        return "".join(lines[:line0]) + body.rstrip() + fix["text"] + eol + "".join(lines[line0 + 1:]), \
            ("ضفت %s آخر السطر | appended %s" % (fix["text"], fix["text"]))
    if kind == "append_eol_quote":
        for q in ('"', "'"):
            if body.count(q) % 2 == 1:
                return "".join(lines[:line0]) + body + q + eol + "".join(lines[line0 + 1:]), \
                    "قفلت التنصيص | closed the quote"
        return None, "لا توجد علامة اقتباس مفتوحة | no open quote found"
    if kind == "append_prev_eol":
        idx = line0 - 1 if line0 > 0 else line0
        prev = lines[idx].rstrip("\n")
        if prev.rstrip().endswith(fix["text"]) or prev.strip().startswith(("//", "#")):
            idx = line0
            prev = body
        if prev.rstrip().endswith(fix["text"]):
            return None, "already fixed"
        lines[idx] = prev.rstrip() + fix["text"] + ("\n" if lines[idx].endswith("\n") else "")
        return "".join(lines), "ضفت %s | appended %s" % (fix["text"], fix["text"])
    if kind == "dedent_line":
        stripped = body.lstrip()
        removed = len(body) - len(stripped)
        if removed == 0:
            return None, "no indent"
        lines[line0] = stripped + eol
        return "".join(lines), "شلت المسافات الزيادة | removed extra indent"
    if kind == "suggest_name":
        bad = match.group(1) if match else None
        if not bad:
            return None, "no name"
        names = set(re.findall(r"[A-Za-z_]\w+", text)) - {bad}
        close = difflib.get_close_matches(bad, names, n=3, cutoff=0.6)
        if close and len(close) > 1:
            close = sorted(close, key=lambda n: (abs(len(n) - len(bad)), n))
        if not close:
            return None, "لا يوجد اسم قريب في الملف | no similar name in the file"
        good = close[0]
        lines[line0] = re.sub(r"\b%s\b" % re.escape(bad), good, body, count=1) + eol
        return "".join(lines), "استبدلت %s بـ %s | replaced %s with %s" % (bad, good, bad, good)
    if kind == "delete_import":
        lines[line0] = ""
        return "".join(lines), "مسحت سطر الـ import | removed the import line"
    if kind == "json_trailing_comma":
        # remove a comma directly before a } or ] (same or following lines)
        joined = "".join(lines)
        fixed = re.sub(r",(\s*[}\]])", r"\1", joined)
        if fixed != joined:
            return fixed, "شلت الفاصلة الزيادة | removed the trailing comma"
        return None, "لا توجد trailing comma | no trailing comma found"
    if kind == "pip_install":
        return None, "شغّل: pip install %s | run: pip install %s" % (match.group(1), match.group(1)) if match else (None, "")
    if kind == "npm_install":
        return None, "شغّل: npm install %s | run: npm install %s" % (match.group(1), match.group(1)) if match else (None, "")
    return None, "لا يوجد إصلاح تلقائي آمن | no safe auto-fix"

# ---------- whose error is this? (row 231) ----------
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))


def external_origin(exc, pkg_dir=None):
    """The library an exception came from when no frame of ours is involved, else "".

    A crash raised inside a third-party library used to reach the user as the library's own
    raw English text, with nothing saying where it came from. This decides whether the error
    is ours or the library's, so the message can open with a line that says which.
    """
    tb = getattr(exc, "__traceback__", None)
    if tb is None:
        return ""
    pkg_dir = (pkg_dir or _PKG_DIR).rstrip(os.sep) + os.sep
    ours = False
    origin = ""
    while tb is not None:
        fn = tb.tb_frame.f_code.co_filename or ""
        try:
            fn = os.path.abspath(fn)
        except Exception:
            pass
        if fn.startswith(pkg_dir):
            ours = True
        else:
            # the deepest frame outside our package is where the library itself gave up
            mod = tb.tb_frame.f_globals.get("__name__") or ""
            origin = mod.split(".")[0] if mod else os.path.basename(fn)
        tb = tb.tb_next
    if ours:
        return ""
    return origin or "?"


def origin_line(exc, pkg_dir=None):
    """A bilingual first line for an error that came from outside our code, else ""."""
    lib = external_origin(exc, pkg_dir)
    if not lib:
        return ""
    return ("خطأ من مكتبة خارجية: %s | error from an external library: %s" % (lib, lib))
