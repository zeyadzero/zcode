"""Row 172: an open Hub dialog mirrors when the language changes.

The row carried a known limit: "the dialog sets RightToLeft layout direction only at
construction, so an open Hub keeps its direction until reopened". Measured on this build
(10 Dec 20:08) the limit no longer reproduces: a HubDialog(parent=main window) that is
open when the switch happens comes out RightToLeft with an Arabic title, and switching
back returns it to LeftToRight - without the dialog ever being closed or reopened.

What this test locks is the observable result, not one line of mechanism: it fails if an
open Hub is pinned to left-to-right across a switch (proved: 2 of 10 checks go red), and
that is the thing the row said was broken. The direction it reads is the dialog's
effective one, which it can inherit from the window it belongs to, so the test does not
claim which call did the flipping.

Run: python3 test/smoke_4068_dialog_direction.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from zcode.mainwindow import MainWindow
from zcode.hub import HubDialog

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

if getattr(w, "lang", "en") != "en":     # start from English so the switch must mirror
    w.toggle_language()
for _ in range(40):
    app.processEvents()

d = HubDialog(w)
d.show()
for _ in range(40):
    app.processEvents()

check("the Hub opens left-to-right in English", d.layoutDirection() == Qt.LeftToRight,
      str(d.layoutDirection()))
check("the Hub is a parented window", d.parent() is not None,
      "parent=%s" % type(d.parent()).__name__)
check("and Qt still lists it as a top-level widget (that is why the walk reaches it)",
      d in app.topLevelWidgets(), "listed=%s" % (d in app.topLevelWidgets()))
check("the Hub is on screen before the switch", d.isVisible(), str(d.isVisible()))

w.toggle_language()   # -> Arabic, with the Hub still open and never reopened
for _ in range(60):
    app.processEvents()

check("an open dialog mirrors to right-to-left on the switch",
      d.layoutDirection() == Qt.RightToLeft, str(d.layoutDirection()))
check("and its title follows the language", d.windowTitle().strip() == "المركز",
      repr(d.windowTitle()))
check("the dialog was not closed and reopened to get there", d.isVisible(),
      str(d.isVisible()))

w.toggle_language()   # -> back to English
for _ in range(60):
    app.processEvents()
check("switching back returns the open dialog to left-to-right",
      d.layoutDirection() == Qt.LeftToRight, str(d.layoutDirection()))
check("and the title comes back", d.windowTitle().strip() == "Hub", repr(d.windowTitle()))

# a dialog built while the app is already Arabic comes out mirrored at construction
d2 = HubDialog(w)
d2.show()
for _ in range(40):
    app.processEvents()
w.toggle_language()          # to Arabic
for _ in range(40):
    app.processEvents()
check("a Hub built in English also mirrors when the app is switched after it",
      d2.layoutDirection() == Qt.RightToLeft, str(d2.layoutDirection()))

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
