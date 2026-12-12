"""Row 101: the destructive dialog's own pixels, and a guard so a blank grab cannot pass.

scrot never showed this dialog: `isVisible()` was True and the geometry was set, yet no pixel
of it appeared on the screen capture (three attempts, xfwm4 included). A widget grab draws the
dialog without X, which works - but a grab that returns an empty pixmap would look like success
to anyone who only checks that a file was written. So the guard measures the pixmap: a null or
tiny image, or one with fewer than 8 distinct colours, is a failure, not a frame.
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-101dlg-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode import confirm
from zcode.i18n import T, isolate
from zcode.mainwindow import MainWindow

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


w = MainWindow(None)
w.resize(1400, 900)
w.show()


def pump(n=30):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


pump(40)
w.set_language("ar")
pump(30)

body = isolate(T("remove the container web-1? | تحذف الحاوية web-1؟")) + "<br><br>" + \
    isolate(T("it stops and goes away, the image stays | هتتوقف وتتشال، والصورة بتفضل"))
dlg = confirm.AskDialog(w, T("remove container | حذف حاوية"), body,
                        primary="continue | متابعة", secondary="cancel | إلغاء")
dlg.primary_btn.setDefault(False)
dlg.secondary_btn.setDefault(True)
dlg.show()
pump(15)
dlg.adjustSize()
dlg.layout().activate()
pump(25)

check("the dialog is on screen", dlg.isVisible())
check("the title is Arabic", dlg.windowTitle() == "حذف حاوية", dlg.windowTitle())
check("the buttons are Arabic", (dlg.primary_btn.text(), dlg.secondary_btn.text()) == ("متابعة", "إلغاء"),
      "%s / %s" % (dlg.primary_btn.text(), dlg.secondary_btn.text()))
check("the body is Arabic and keeps the container name", "web-1" in dlg.body.text() and "هتتوقف" in dlg.body.text())

pm = dlg.grab()
img = pm.toImage()
colours = set()
for y in range(0, img.height(), 2):
    for x in range(0, img.width(), 2):
        colours.add(img.pixel(x, y))
blank = pm.isNull() or pm.width() < 100 or pm.height() < 40 or len(colours) < 8
print("  grab: %dx%d, %d distinct colours, blank=%s" % (pm.width(), pm.height(), len(colours), blank))
check("the grab is not blank", not blank, "%dx%d, %d colours" % (pm.width(), pm.height(), len(colours)))

# which side the eye meets first: in Arabic the affirmative should be the rightmost
right_is_primary = dlg.primary_btn.x() > dlg.secondary_btn.x()
print("  sides: primary x=%d secondary x=%d -> affirmative is %s"
      % (dlg.primary_btn.x(), dlg.secondary_btn.x(), "rightmost" if right_is_primary else "leftmost"))
check("the affirmative is the rightmost button in Arabic", right_is_primary)

# Enter must never be the destructive answer: on a delete dialog a held Enter deletes
# a QDialog has no defaultButton(); the default is whichever button says so
default_text = None
for b in (dlg.primary_btn, dlg.secondary_btn):
    if b.isDefault():
        default_text = b.text()
print("  default button: %r (primary default=%s, secondary default=%s)"
      % (default_text, dlg.primary_btn.isDefault(), dlg.secondary_btn.isDefault()))
check("Enter is not the destructive answer", default_text == "إلغاء", str(default_text))

out = "/downloads/reports/r101-confirm-dialog-grab.png"
pm.save(out)
print("  saved %s" % out)
dlg.reject()

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
