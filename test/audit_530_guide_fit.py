"""Row 530: the guide page fills the width it is drawn in, and follows a resize.

The page was scaled once, before the dock had a width, so it stayed small in the corner of a
much wider label - which reads as an empty page. This measures the page against the label at
two widths, so a build that stops refilling fails here.
"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.guideview import GuideViewer

gdir = os.path.join(HERE, "src", "zcode", "data", "guide", "ar")
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)


if not os.path.isdir(gdir) or not any(f.endswith(".jpg") for f in os.listdir(gdir)):
    print("the guide pages are not in the tree here; the test needs them to measure")
    sys.exit(2)

g = GuideViewer(gdir, "دليل", rtl=True)
g.resize(1200, 700)
g.show()
import time
_end = time.time() + 0.3
while time.time() < _end:
    app.processEvents(); time.sleep(0.01)

lb = g.labels[0]
pm = lb.pixmap()
check("the first page is loaded", pm is not None and not pm.isNull())
_wide = pm.width()
check("the page fills the width it is drawn in", abs(_wide - lb.width()) <= 8,
      "page %d in label %d" % (_wide, lb.width()))

g.resize(700, 600)
for _ in range(40):
    app.processEvents()
g._heights(); g._fill()
for _ in range(20):
    app.processEvents()
pm2 = g.labels[0].pixmap()
check("a narrower dock gets a narrower page", pm2.width() < _wide,
      "%d then %d" % (_wide, pm2.width()))
check("and it still fills that width", abs(pm2.width() - g.labels[0].width()) <= 8,
      "page %d in label %d" % (pm2.width(), g.labels[0].width()))

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
