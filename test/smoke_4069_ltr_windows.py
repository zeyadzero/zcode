"""Row 234: a window that must keep left-to-right is not mirrored by the switch.

apply_language flips every top-level widget that is not the main window. It never asked
_keeps_ltr(), the rule that says a code editor, a terminal or anything flagged _i18n_ltr
stays left-to-right in both languages - so a top-level window of one of those types came
out mirrored in an Arabic session.

Run: python3 test/smoke_4069_ltr_windows.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QPlainTextEdit, QDialog

app = QApplication.instance() or QApplication([])

from zcode.mainwindow import MainWindow
from zcode import i18n

fails, checks = [], []


def check(name, ok, detail=""):
    checks.append((name, ok, detail))
    if not ok:
        fails.append(name)


w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.show()
for _ in range(40):
    app.processEvents()

if getattr(w, "lang", "en") != "en":
    w.toggle_language()
for _ in range(40):
    app.processEvents()

# a top-level window whose type must stay LTR, and a plain dialog that must mirror
code = QPlainTextEdit()
code.setPlainText("SELECT * FROM t WHERE a = 1;")
code.resize(420, 220)
code.show()
plain = QDialog(w)
plain.resize(240, 120)
plain.show()
for _ in range(40):
    app.processEvents()

check("the code window starts left-to-right", code.layoutDirection() == Qt.LeftToRight,
      str(code.layoutDirection()))
check("the code window is a top-level widget (so the flip reaches it)",
      code in app.topLevelWidgets(), "listed=%s" % (code in app.topLevelWidgets()))
check("the plain dialog starts left-to-right", plain.layoutDirection() == Qt.LeftToRight,
      str(plain.layoutDirection()))

w.toggle_language()   # -> Arabic
for _ in range(60):
    app.processEvents()

check("a top-level code window is NOT mirrored by the switch",
      code.layoutDirection() == Qt.LeftToRight, str(code.layoutDirection()))
check("an ordinary dialog still mirrors (the guard is not a blanket skip)",
      plain.layoutDirection() == Qt.RightToLeft, str(plain.layoutDirection()))

# and the flag itself works for any widget type
flagged = QDialog(w)
flagged._i18n_ltr = True
flagged.show()
for _ in range(20):
    app.processEvents()
w.toggle_language()   # -> English
w.toggle_language()   # -> Arabic again, with the flagged dialog open
for _ in range(60):
    app.processEvents()
check("a dialog flagged _i18n_ltr is not mirrored either",
      flagged.layoutDirection() == Qt.LeftToRight, str(flagged.layoutDirection()))

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
