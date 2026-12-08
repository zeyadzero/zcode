"""A fractional guide coordinate is painted, not silently dropped."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import QRectF  # noqa: E402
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


p = zdraw.DrawPanel(lambda: None)
p.resize(900, 600)
# a vertical guide at a fractional scene coordinate, and a horizontal one too
p.canvas._compute_guides = lambda: [("v", 10.5, -150, 150), ("h", 10.5, -150, 150)]

img = QImage(400, 400, QImage.Format_ARGB32)
img.fill(0)
pt = QPainter(img)
pt.setRenderHint(QPainter.Antialiasing)
pt.translate(200, 200)          # scene (0,0) at the middle of the image
p.canvas.drawForeground(pt, QRectF(-200, -200, 400, 400))
pt.end()

col = 0
for y in range(20, 380):
    if img.pixelColor(210, y).alpha() > 60:
        col += 1
row = 0
for x in range(20, 380):
    if img.pixelColor(x, 210).alpha() > 60:
        row += 1
check("the vertical guide at x=10.5 is painted", col > 100, "%d painted pixels" % col)
check("the horizontal guide at y=10.5 is painted", row > 100, "%d painted pixels" % row)

# nothing is painted when there is no guide
p.canvas._compute_guides = lambda: []
img2 = QImage(200, 200, QImage.Format_ARGB32)
img2.fill(0)
pt = QPainter(img2)
p.canvas.drawForeground(pt, QRectF(-100, -100, 200, 200))
pt.end()
check("with no guides the canvas is untouched",
      all(img2.pixelColor(x, y).alpha() == 0 for x in range(0, 200, 7) for y in range(0, 200, 7)))
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
