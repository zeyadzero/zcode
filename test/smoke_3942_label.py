"""A label on a rounded shape is fitted inside it; a rectangle keeps what it had."""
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


def paint(item):
    img = QImage(int(item.w) + 40, int(item.h) + 40, QImage.Format_ARGB32)
    img.fill(0)
    pt = QPainter(img)
    pt.translate(item.w / 2 + 20, item.h / 2 + 20)
    item.paint(pt, None, None)
    pt.end()
    return img


short = "الفكرة"
long = "كلمة طويلة جدا للاختبار هنا"

c1 = zdraw.ShapeItem("cloud", short)
paint(c1)
check("a short label on a cloud stays at 9 pt", c1._label_pt == 9, str(c1._label_pt))

c2 = zdraw.ShapeItem("cloud", long)
paint(c2)
check("a long label on a cloud shrinks", c2._label_pt < 9, str(c2._label_pt))

d = zdraw.ShapeItem("database", long)
paint(d)
check("and so does one on a cylinder", d._label_pt < 9, str(d._label_pt))

r = zdraw.ShapeItem("rect", long)
paint(r)
check("a rectangle keeps its old box and size", r._label_pt == 9, str(r._label_pt))

# the text of the long cloud label stays inside the shape's own width
img = paint(c2)
xs = [x for x in range(img.width()) for y in range(0, img.height(), 3)
      if img.pixelColor(x, y).red() > 200 and img.pixelColor(x, y).green() > 200]
if xs:
    left, right = min(xs) - (c2.w / 2 + 20), max(xs) - (c2.w / 2 + 20)
    check("its text sits inside the cloud, not past the edge",
          left > -c2.w / 2 and right < c2.w / 2, "%.0f..%.0f of %.0f" % (left, right, c2.w))
else:
    check("its text sits inside the cloud, not past the edge", False, "no text pixels found")

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
