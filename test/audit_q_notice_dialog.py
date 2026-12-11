"""Row 254, the notice slice: messages are the app's dialog too, not Qt's stock box.

The question boxes were replaced first; the 113 messages (warning/information/critical)
were still drawn by Qt, grey with an icon and an OK that belongs to no other window here.
This checks the dialog's shape, that nothing in the tree calls the stock statics any more,
and that a real call site reaches the new dialog with its text intact.
"""
import io, os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

n = bad = 0
def ck(ok, what, detail=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
    print(("PASS " if ok else "FAIL ") + what + (("  " + detail) if detail else ""))

from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton
app = QApplication.instance() or QApplication([])
from zcode import i18n, confirm

class Root(object):
    pass

from PyQt5.QtWidgets import QWidget
root = QWidget()
i18n.apply_language(root, "ar", app)

d = confirm.NoticeDialog(root, "Z Code", "الحفظ فشل | save failed")
d.resize(520, 180)
d.show()
d.layout().activate()

ck(d.windowTitle() == "Z Code", "the title is the one passed in", d.windowTitle())
ck("save failed" not in d.body.text() and "الحفظ فشل" in d.body.text(),
   "the body is one language, the one on screen", d.body.text())
btns = [b for b in d.findChildren(QPushButton)]
ck(len(btns) == 1, "a notice has exactly one button", str([b.text() for b in btns]))
ck(btns and btns[0].text() == "تمام", "and it says تمام, the app's word", btns[0].text() if btns else "")
ck(btns and btns[0].x() > d.width() / 2, "the button sits on the reading side, not in a corner",
   "x=%d of %d" % (btns[0].x(), d.width()) if btns else "")
ck(not d.isSizeGripEnabled(), "no size grip: it is a message, not a window")
ck(d.findChildren(QMessageBox) == [], "no stock message box inside it")
ck(d.ok_btn.isDefault(), "Enter closes it")

# the tree: no stock static left anywhere
left = []
for f in sorted(glob.glob(os.path.join(SRC, "zcode", "*.py"))):
    t = io.open(f, encoding="utf-8").read()
    for kind in ("warning(", "information(", "critical("):
        if "QMessageBox." + kind in t:
            left.append(os.path.basename(f) + ":" + kind)
ck(not left, "no file calls QMessageBox.warning/information/critical", ",".join(left[:4]))

sites = 0
for f in sorted(glob.glob(os.path.join(SRC, "zcode", "*.py"))):
    sites += io.open(f, encoding="utf-8").read().count("confirm.notice(")
ck(sites >= 113, "every converted message is still a confirm.notice call", "%d sites" % sites)

# a real call site reaches the new dialog with the path in its text
from zcode import savefeedback
seen = []
confirm.notice = lambda parent, title, body, **k: seen.append((title, body))
savefeedback._no_fm(root, "/home/zeyad/out/report.pdf")
ck(seen and "/home/zeyad/out/report.pdf" in seen[0][1],
   "a real message names the path it is about", seen[0][1][:60] if seen else "nothing shown")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
