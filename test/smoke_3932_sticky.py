"""Row 41: a sticky is paper on the canvas, and nothing else changed."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtGui import QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import zdraw  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


kinds = [k for k, _l, _c, _cat, _b in zdraw.PALETTE]
check("sticky is in the palette", "sticky" in kinds, str(kinds[-3:]))
check("with its own size", zdraw.SHAPE_DIMS.get("sticky") == (180, 140), str(zdraw.SHAPE_DIMS.get("sticky")))
check("and a bilingual label", "ملاحظة لاصقة" in zdraw.KIND_INFO["sticky"][0] and "Sticky" in zdraw.KIND_INFO["sticky"][0])

# render one and read the pixels
s = zdraw.ShapeItem("sticky", "اكتب هنا\nsecond line")
img = QImage(int(s.w) + 8, int(s.h) + 8, QImage.Format_ARGB32)
img.fill(0)
pt = QPainter(img)
pt.translate(s.w / 2 + 4, s.h / 2 + 4)
s.paint(pt, None, None)
pt.end()
centre = img.pixelColor(int(s.w / 2) + 4, int(s.h / 2) + 4)
check("the sheet is painted in its paper colour", centre.alpha() > 200 and centre.name().lower() == "#e8c547",
      centre.name())

# a normal node must still look like a node: its fill is translucent
n = zdraw.ShapeItem("rect", "box")
img2 = QImage(int(n.w) + 8, int(n.h) + 8, QImage.Format_ARGB32)
img2.fill(0)
pt = QPainter(img2)
pt.translate(n.w / 2 + 4, n.h / 2 + 4)
n.paint(pt, None, None)
pt.end()
node_centre = img2.pixelColor(int(n.w / 2) + 4, int(n.h / 2) + 4)
check("a plain node keeps its translucent fill", node_centre.alpha() < 200, str(node_centre.alpha()))
check("the two are different kinds", n.kind != s.kind)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
