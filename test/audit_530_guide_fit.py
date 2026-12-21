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

# ---- the page has to be painted, and the reader has to be able to move down it ----
# A blank rectangle where the page should be is not a page. These two measure the pixels
# the reader actually sees, so a build that draws nothing or cannot scroll fails here.
g.resize(1200, 700)
for _ in range(40):
    app.processEvents()


def non_white(img):
    return sum(1 for y in range(0, img.height(), 4) for x in range(0, img.width(), 4)
               if img.pixel(x, y) & 0xFFFFFF != 0xFFFFFF)


_page = g.labels[0].grab().toImage()
check("the page is painted, not a blank rectangle", non_white(_page) > 200,
      "%d non-white samples" % non_white(_page))

# a page drawn as a strip is not a page: the label has to keep the page's own proportions,
# otherwise the reader scrolls through 101 slices and never sees one whole page
_pw, _ph = g.dims[0]
_expect = int(_ph * g.labels[0].width() / _pw)   # the page's own proportions at the label's width
_tol = max(4, _expect // 100)
check("each page keeps the page's own height", abs(g.labels[0].height() - _expect) <= _tol,
      "label %d, page would be %d" % (g.labels[0].height(), _expect))

sb = g.scroll.verticalScrollBar()
check("the guide scrolls to the last page", sb.maximum() > sb.minimum(),
      "range %d - %d" % (sb.minimum(), sb.maximum()))
_before = g.scroll.viewport().grab().toImage()
sb.setValue(max(sb.minimum(), 560))
for _ in range(30):
    app.processEvents()
_after = g.scroll.viewport().grab().toImage()
_changed = sum(1 for y in range(0, min(_before.height(), _after.height()), 4)
               for x in range(0, min(_before.width(), _after.width()), 4)
               if _before.pixel(x, y) != _after.pixel(x, y))
check("scrolling moves what the reader sees", _changed > 50,
      "%d changed samples" % _changed)

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
