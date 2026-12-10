"""Row 222: Qt's own buttons follow the app language even without qt_ar.qm.

The row said: "on a machine where qt_ar.qm is missing the code does nothing and those
buttons stay English, and a dialog that is already open keeps the words it was drawn with
until it is reopened". Both are fixed here: the dialog's stock buttons are relabelled when
it appears (showEvent) and on every language switch, and the pair is remembered on the
button so it goes back to English when the language does.

Run: python3 test/smoke_4070_qm_missing.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import (QApplication, QMessageBox, QDialog, QDialogButtonBox,
                             QVBoxLayout)

app = QApplication.instance() or QApplication([])

from zcode import i18n

i18n.install_guards()
# the machine this test stands for: no qt_ar.qm anywhere
i18n.install_qt_language = lambda _app, _lang: False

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
check("the session is Arabic with no Qt translator loaded",
      w.lang == "ar" and i18n._QT_TR is None, "lang=%s tr=%s" % (w.lang, i18n._QT_TR))

box = QMessageBox(QMessageBox.Question, "t", "body",
                  QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, w)
box.show()
dlg = QDialog(w)
lay = QVBoxLayout(dlg)
bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
lay.addWidget(bb)
dlg.show()
for _ in range(60):
    app.processEvents()

box_texts = [b.text().replace("&", "") for b in box.buttons()]
bb_texts = [b.text().replace("&", "") for b in bb.buttons()]
check("a message box shown without qt_ar.qm carries Arabic buttons",
      "Yes" not in box_texts and "Cancel" not in box_texts, str(box_texts))
check("a plain dialog shown without qt_ar.qm carries Arabic buttons",
      "OK" not in bb_texts and "Cancel" not in bb_texts, str(bb_texts))

w.toggle_language()   # -> English, both still open
for _ in range(60):
    app.processEvents()
box_texts = [b.text().replace("&", "") for b in box.buttons()]
bb_texts = [b.text().replace("&", "") for b in bb.buttons()]
check("an open message box follows the switch back to English",
      "Yes" in box_texts and "Cancel" in box_texts, str(box_texts))
check("an open dialog follows the switch back to English",
      "OK" in bb_texts and "Cancel" in bb_texts, str(bb_texts))

w.toggle_language()   # -> Arabic again, still open
for _ in range(60):
    app.processEvents()
box_texts = [b.text().replace("&", "") for b in box.buttons()]
bb_texts = [b.text().replace("&", "") for b in bb.buttons()]
check("and back to Arabic again without being reopened",
      "Yes" not in box_texts and "OK" not in bb_texts, "%s / %s" % (box_texts, bb_texts))

# a dialog created while the session is English is English at once
w.toggle_language()   # -> English
for _ in range(40):
    app.processEvents()
box2 = QMessageBox(QMessageBox.Question, "t2", "body2", QMessageBox.Ok, w)
box2.show()
for _ in range(40):
    app.processEvents()
check("a dialog created in English shows English buttons",
      box2.button(QMessageBox.Ok).text().replace("&", "") == "OK",
      box2.button(QMessageBox.Ok).text())

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
