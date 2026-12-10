"""Row 235: a message box built with a pair title never shows both languages.

The guards wrapped setText / setInformativeText but not the constructor, so
QMessageBox(icon, "EN | AR", "EN | AR") - the shape main.py:136 uses for the box shown
when the app fails to start - kept the raw pair in its title: in an Arabic session the
window read "Z Code - error | خطأ".

Run: python3 test/smoke_4071_msgbox_title.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog

app = QApplication.instance() or QApplication([])

from zcode import i18n

i18n.install_guards()

from zcode.mainwindow import MainWindow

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

if getattr(w, "lang", "en") != "ar":
    w.toggle_language()
for _ in range(40):
    app.processEvents()

# the exact shape of the app's fatal-error box
box = QMessageBox(QMessageBox.Critical, "Z Code - error | خطأ",
                  "the app could not start | البرنامج مش قادر يقلع",
                  QMessageBox.Ok, w)
box.show()
for _ in range(40):
    app.processEvents()

check("the Arabic session shows the Arabic title only",
      box.windowTitle() == "خطأ", repr(box.windowTitle()))
check("no raw pair reaches the screen in the title", " | " not in box.windowTitle(),
      repr(box.windowTitle()))
check("the body is one language too", " | " not in box.text(), repr(box.text()[:40]))

w.toggle_language()   # -> English, box still open
for _ in range(60):
    app.processEvents()
check("an open message box title follows the switch", box.windowTitle() == "Z Code - error",
      repr(box.windowTitle()))
check("and the body follows it", " | " not in box.text() and "could not start" in box.text(),
      repr(box.text()[:40]))

w.toggle_language()   # -> Arabic again
for _ in range(60):
    app.processEvents()
check("and back to Arabic", box.windowTitle() == "خطأ", repr(box.windowTitle()))

# nothing else in the window carries a raw pair either
raw = []
for d in app.topLevelWidgets():
    t = getattr(d, "windowTitle", lambda: "")()
    if isinstance(t, str) and " | " in t:
        raw.append(t)
check("no open window in the app carries a raw pair title", not raw, str(raw[:3]))

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
