"""Enter must never be the destructive answer in a question box.

The app rebuilds Qt's message boxes so their buttons are Arabic (msgbox.py). Rebuilding kept
Qt's default-button behaviour, and Qt's fallback is the first button in the set - which on
Yes|No is Yes. So on any question whose caller did not name a default, a held Enter answered
"Yes": on a delete question, Enter deleted. Measured here, not assumed: the default button of
a Yes|No question must be No, of an Ok|Cancel question must be Cancel, and an information box
(Ok only) must keep Ok.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-101q-")

from PyQt5.QtWidgets import QApplication, QMessageBox

app = QApplication([])
from zcode import msgbox

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def default_of(buttons):
    # the box must outlive the call: returning only the button let Qt delete the box and
    # with it the button, which reads as "no default" and would pass for the wrong reason
    box = msgbox.build(None, QMessageBox.Question, "t", "حذف؟", buttons, None)
    return box, box.defaultButton()


b1, d = default_of(QMessageBox.Yes | QMessageBox.No)
check("Yes|No question defaults to No", d is not None and d.text() in ("No", "لا"),
      d.text() if d is not None else "none")

b2, d2 = default_of(QMessageBox.Ok | QMessageBox.Cancel)
check("Ok|Cancel question defaults to Cancel", d2 is not None and d2.text() in ("Cancel", "إلغاء"),
      d2.text() if d2 is not None else "none")

b3, d3 = default_of(QMessageBox.Ok)
# a box with one button has nothing to choose between: Qt leaves defaultButton() empty and
# Enter presses the only button, which is the point of an information box
check("an information box is left alone (one button, nothing to choose)",
      d3 is None or d3.text() in ("OK", "Ok", "موافق"),
      d3.text() if d3 is not None else "no explicit default, one button")

# an explicit default from the caller must still win
box = msgbox.build(None, QMessageBox.Question, "t", "حذف؟", QMessageBox.Yes | QMessageBox.No,
                   QMessageBox.Yes)
d4 = box.defaultButton()
check("a caller that names a default keeps it", d4 is not None and d4.text() in ("Yes", "نعم"),
      d4.text() if d4 is not None else "none")

# the app's own question dialog: every confirm.ask() call site builds it with no override,
# so the default has to be safe inside the dialog itself
from zcode import confirm
dlg = confirm.AskDialog(None, "delete | حذف", "delete the container? | تحذف الحاوية؟")
dflt = None
for b in (dlg.primary_btn, dlg.secondary_btn):
    if b.isDefault():
        dflt = b.text()
# the labels carry bidi isolate marks, so a plain string compare would pass for the wrong
# reason; strip them before deciding which button the default is
# by identity, not by text: the labels carry bidi marks and the wording can change, but
# "the affirmative must not be the default" is the rule and it is the same either way
check("the app's own question dialog does not default to the affirmative",
      not dlg.primary_btn.isDefault() and dlg.secondary_btn.isDefault(),
      "primary default=%s secondary default=%s" % (dlg.primary_btn.isDefault(), dlg.secondary_btn.isDefault()))

# Escape must be the same answer as the safe button, in both paths
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog
from PyQt5.QtTest import QTest

d_esc = confirm.AskDialog(None, "delete | حذف", "delete? | تحذف؟")
d_esc.show()
app.processEvents()
QTest.keyClick(d_esc, Qt.Key_Escape)
app.processEvents()
check("Escape is not the destructive answer in the app's dialog",
      d_esc.result() != QDialog.Accepted, "result=%r" % (d_esc.result(),))

box_esc = msgbox.build(None, QMessageBox.Question, "t", "حذف؟", QMessageBox.Yes | QMessageBox.No, None)
box_esc.show()
app.processEvents()
QTest.keyClick(box_esc, Qt.Key_Escape)
app.processEvents()
check("Escape is not the destructive answer in the rebuilt message box",
      box_esc.result() != QMessageBox.Yes, "result=%r" % (box_esc.result(),))

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
