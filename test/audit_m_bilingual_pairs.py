"""Row 253: an 'EN | AR' pair must not leak both languages through the picker.

`i18n.pick` splits on " | " and sorts each part by whether it holds Arabic. A pair with
a newline inside one side, or with a " | " used as a visual separator, produces three or
more parts, and the side that holds Arabic swallows the English sentence next to it. The
result looks deliberate, so nothing catches it except a sweep.

This sweeps every UI-pair literal in the app (vendor trees, data files and docstrings
excluded) and fails on the two shapes that leak.

    python3 test/audit_m_bilingual_pairs.py
    BIPAIR_SCAN_DIR=/tmp/old_copy python3 test/audit_m_bilingual_pairs.py   # must go red
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, ROOT)

from zcode.i18n import pick                        # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
LATIN_PHRASE = re.compile(r"(?:[A-Za-z][A-Za-z'’-]*[ ,]+){2,}[A-Za-z][A-Za-z'’-]*")
SKIP_DIRS = {"__pycache__", "vendor", "_vendor", "data"}
# only text that reaches the UI goes through pick(); a shell hook template or a plugin
# sample that happens to contain " | " is file content, not a label
UI_CALLS = {"T", "set_textT", "setText", "setToolTip", "setWindowTitle", "setTabText",
            "setPlaceholderText", "addTab", "addItem", "QLabel", "QPushButton", "QCheckBox",
            "QRadioButton", "QAction", "setStatusTip", "setWhatsThis", "show_confirm",
            "confirm", "ask", "inform", "warn", "error", "setTextFormat"}

scan = os.environ.get("BIPAIR_SCAN_DIR") or os.path.join(ROOT, "zcode")
bad = 0
n = 0
pairs = 0


def fail(where, what, text):
    global bad
    bad += 1
    print("FAIL %s: %s\n     %r" % (where, what, text[:110]))


for root, dirs, files in os.walk(scan):
    dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
    for fn in sorted(files):
        if not fn.endswith(".py"):
            continue
        path = os.path.join(root, fn)
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except SyntaxError:
            continue
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
                d = ast.get_docstring(node, clean=False)
                if d:
                    docs.add(d)
        wanted = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                name = getattr(f, "attr", None) or getattr(f, "id", None)
                if name in UI_CALLS:
                    for arg in list(node.args) + [k.value for k in node.keywords]:
                        for sub in ast.walk(arg):
                            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                                wanted.add(id(sub))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            if id(node) not in wanted:
                continue
            text = node.value
            if text in docs or " | " not in text or not AR.search(text):
                continue
            pairs += 1
            where = "%s:%d" % (os.path.relpath(path, os.path.dirname(HERE)), node.lineno)
            n += 1
            if AR.search(pick(text, "en")):
                fail(where, "the English side still carries Arabic", text)
            for part in text.split(" | "):
                if not AR.search(part):
                    continue
                for line in part.split("\n"):
                    if LATIN_PHRASE.search(line) and not AR.search(line):
                        fail(where, "an Arabic side carries a whole English line", text)
                        break

# The three pairs the sweep found by hand on 11 Dec, held directly: each side must come
# out in one language only. BIPAIR_MUTATION=old puts back the shapes that leaked.
FIXED = [
    ("dbclient row-fail line",
     "row %d: not changed (row no longer matches) | صف %d: لم يتغير (تغيّر الصف في قاعدة البيانات)",
     "صف %d | row %d: لم يتغير (تغيّر الصف في قاعدة البيانات) | not changed (row no longer matches)"),
    ("dbclient cancelled line",
     "row %d: cancelled, would touch %d rows | صف %d: أُلغي، عدد الصفوف المتأثرة: %d",
     "صف %d | row %d: أُلغي. عدد الصفوف المتأثرة: %d | cancelled - would touch %d rows"),
    ("image preview caption",
     "%s  ·  %d x %d px  ·  %d bytes | %s  ·  %d x %d px  ·  بايت: %d",
     "%s  |  %d x %d px  |  %d bytes | %s  |  %d x %d px  |  بايت: %d"),
    ("key generated block",
     "key generated ✓ permissions 600 ✓ | تم إنشاء المفتاح ✓ الصلاحيات 600 ✓",
     "key generated ✓ permissions 600 ✓ | تم إنشاء المفتاح ✓ الصلاحيات 600 ✓"),
]
old = os.environ.get("BIPAIR_MUTATION") == "old"
for label, good, bad_text in FIXED:
    text = bad_text if old else good
    n += 1
    ar, en = pick(text, "ar"), pick(text, "en")
    if AR.search(en) or (LATIN_PHRASE.search(ar) and not AR.search(LATIN_PHRASE.sub("", ar))):
        fail(label, "one side carries the other language", text)
    if old and "%d" in text and ar.count("%d") != en.count("%d") and label != "key generated block":
        fail(label, "the two sides take different numbers of values", text)

print("scanned %d pair literals in %s" % (pairs, scan))
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
