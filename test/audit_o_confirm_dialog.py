"""Row 254: a confirmation is the app's dialog, not Qt's stock box.

Zeyad saw the drop-column question and called it a screen from a different program: grey
chrome, a question-mark icon, buttons from no other window. This checks the surface, not
the intention: the file no longer calls QMessageBox.question, and the dialog the app does
open carries the app's own widgets, Arabic buttons and no icon.

    python3 test/audit_o_confirm_dialog.py
    (red: run it against the commit before this change)
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox, QLabel, QPushButton   # noqa: E402

app = QApplication([])
from zcode import i18n                                                      # noqa: E402
try:
    from zcode import confirm
except ImportError:          # the commit before this row has no such module
    confirm = None

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


SRC = os.path.join(os.path.dirname(HERE), "src", "zcode", "dbtabledesign.py")
src = io.open(SRC, encoding="utf-8").read()
left = src.count("QMessageBox.question(")
ck(left == 0, "the table designer no longer opens Qt's stock question box",
   "%d call(s) left" % left)
ck(src.count("confirm.ask(") >= 7, "its destructive questions go through the app's dialog",
   "%d call(s)" % src.count("confirm.ask("))

ck(confirm is not None, "the app has its own confirmation dialog, not only Qt's")
if confirm is None:
    print("%d checks, %d failed" % (n, bad))
    sys.exit(1)

d = confirm.AskDialog(None, "drop column | مسح عمود", "العمود note هيتشال، ومفيش رجوع.")
i18n.apply_language(d, "ar", app)
d.show()
for _ in range(5):
    app.processEvents()
ck("مسح عمود" in d.windowTitle(), "the title is Arabic", d.windowTitle())
buttons = [b.text() for b in d.findChildren(QPushButton)]
print("buttons:", buttons)
ck(any("نعم" in b for b in buttons) and any("لأ" in b for b in buttons),
   "the buttons are the app's own words, in Arabic", str(buttons))
ck(not d.findChildren(QMessageBox), "no stock message box inside it")
labels = [l.text() for l in d.findChildren(QLabel)]
ck(any("note" in t for t in labels), "the message is the one that was passed in", str(labels)[:120])
ck(d.primary_btn.isDefault(), "the primary button takes Enter")
ck(not d.isSizeGripEnabled(), "no size grip: it is a question, not a window to resize")

# answering: the primary accepts, the secondary refuses
d2 = confirm.AskDialog(None, "t | ت", "b | ب")
d2.primary_btn.click()
ck(d2.result() == d2.Accepted, "the primary button accepts")
d3 = confirm.AskDialog(None, "t | ت", "b | ب")
d3.secondary_btn.click()
ck(d3.result() == d3.Rejected, "the secondary button refuses")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
