"""Rows 53, 56, 82 -- the template library, measured through the widget the user opens.

53: the six shortened template names keep their Arabic (nothing in the list falls back
    to English when the UI language is Arabic).
56: 9 section headers, 89 template names, 7 form labels in Arabic, and split_pair
    honours "/" inside a name (it only splits where the right side is Arabic).
82: one language at a time -- every label of the panel is Arabic in Arabic mode.

Run:  xvfb-run -a python3 test/test_rows_53_56_82.py
Exit 0 = every count matches. Any mismatch prints the offenders and exits 1.
"""
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QLabel, QWidget  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")
app = QApplication(sys.argv[:1])

from zcode import i18n  # noqa: E402
from zcode.tpllib import TemplateLibrary  # noqa: E402
from zcode.devcmd import split_pair, I as _I  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-46s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


i18n._CURRENT = "ar"
MUT = os.environ.get("ZC82_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
if MUT == "english":
    # the behaviour this row was filed against: the panel's own labels took the English side of
    # the pair, so an Arabic session showed a half-English panel. Every label read below is then
    # English, and row 82's check goes red.
    import zcode.tpllib as _tl
    _orig_I = _tl.I

    def _en_only(key):
        cur = i18n._CURRENT
        i18n._CURRENT = "en"
        try:
            return _orig_I(key)
        finally:
            i18n._CURRENT = cur
    _tl.I = _en_only
w = TemplateLibrary()
w.resize(1100, 700)
w.show()
app.processEvents()

# ---- row 56: 89 names, all Arabic in the list (row 53 is the six shortened ones) ----
items = [w.list.item(i).text() for i in range(w.list.count())]
check("56 template rows shown", len(items), len(w.tpls))
check("56 template count in the header", w.count.text(), "%d / %d" % (len(w.tpls), len(w.tpls)))
no_ar = [(i, t.split("\n")[0]) for i, t in enumerate(items) if not AR.search(t.split("\n")[0])]
print("53/56 names with no Arabic: %d" % len(no_ar))
for i, t in no_ar:
    print("   row %d: %s" % (i, t))
check("53/56 names with no Arabic", len(no_ar), 0)

# ---- row 56: every section header the Command Center draws is Arabic ----
# the headers are built by devcmd.section() from I("key") / L(name); read the keys out of the
# call sites with AST (grep would also match the CSS rule) and resolve each in Arabic mode
import ast
from zcode import i18n as _i18n
tree = ast.parse(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                  "src", "zcode", "devcmd.py"), encoding="utf-8").read())
keys = []
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "section":
        for a in ast.walk(n):
            if isinstance(a, ast.Call) and getattr(a.func, "id", None) == "I" and a.args \
               and isinstance(a.args[0], ast.Constant):
                keys.append(a.args[0].value)
check("56 section() call sites", len([n for n in ast.walk(tree)
                                      if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "section"]), 8)
check("56 section header keys found", len(keys) > 0, True)
_i18n._CURRENT = "ar"
bad_sec = [k for k in keys if not AR.search(_I(k))]
check("56 section headers without Arabic", len(bad_sec), 0)
for k in keys:
    print("   section key %-14s -> %s" % (k, _I(k)))

# ---- row 56: every form label of every template is Arabic ----
all_labels = set()
for idx in range(w.list.count()):
    w.list.setCurrentRow(idx)
    app.processEvents()
    for l in w.form_box.findChildren(QLabel):
        all_labels.add(l.text())
check("56 form labels without Arabic", len([s for s in all_labels if not AR.search(s)]), 0)
print("56 distinct form labels across all 89 templates: %d" % len(all_labels))

# ---- row 56: split_pair honours "/" ----
cases = [
    ("PersistentVolume (hostPath / NFS)|وحدة تخزين دائمة (hostPath أو NFS)",
     ("PersistentVolume (hostPath / NFS)", "وحدة تخزين دائمة (hostPath أو NFS)")),
    ("Dockerfile — Python (Flask/FastAPI)", None),
    ("Docker / دوكر", ("Docker", "دوكر")),
    ("Docker | دوكر", ("Docker", "دوكر")),
    ("Nginx/nginx.conf", None),
]
for raw, want in cases:
    got = split_pair(raw)
    ok = got == want
    print("%-46s %s  %r -> %r" % ("56 split_pair", "OK " if ok else "FAIL", raw, got))
    if not ok:
        fails.append("split_pair %r" % raw)

# ---- row 82: one language at a time, in this panel ----
labels = [w.title.text(), w.tabs.tabText(0), w.tabs.tabText(1), w.q.placeholderText()]
labels += [b.text() for b in w.btn.values()]
mixed = [s for s in labels if not AR.search(s)]
check("82 panel labels that are not Arabic", len(mixed), 0)
for s in mixed:
    print("   not Arabic: %r" % s)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
