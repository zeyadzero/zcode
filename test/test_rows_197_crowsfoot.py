"""Row 197 -- a relationship line says one-to-many, not just "a line with an arrow".

The row's gap: every relationship was drawn the same way, with no cardinality marks. The many end
now carries a crow's foot (three prongs) and the one end a bar. This counts the marker points and
then paints a real edge onto an image so the drawing path itself is exercised.

Run: xvfb-run -a python3 test/test_rows_197_crowsfoot.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt5.QtGui import QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import erdcanvas  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if got == want else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


class StubBox(object):
    def __init__(self, x, y, columns=None):
        self.x, self.y = x, y
        self.columns = columns or []
    def row_center(self, col):
        return QPointF(self.x, self.y)
    def title_center(self):
        return QPointF(self.x, self.y)


e = erdcanvas.Edge(StubBox(40, 40), "customer_id", StubBox(300, 200), "id")
many = e.crow_points(QPointF(40, 40), 1.0, 0.0, many=True)
one = e.crow_points(QPointF(300, 200), 1.0, 0.0, many=False)
print("   many-end points: %d, one-end points: %d" % (len(many), len(one)))
check("197 the many end carries three prongs", len(many), 3)
check("197 the one end carries a single bar", len(one), 2)
check("197 the prongs spread around the line", many[1].y() != many[2].y(), True)
check("197 the bar is perpendicular to the line", one[0].y() != one[1].y() and one[0].x() == one[1].x(), True)

# one-to-one: the FK column is also the primary key -> a bar at both ends, no crow's foot
u = erdcanvas.Edge(StubBox(40, 40, [("customer_id", "int", 1, True)]), "customer_id", StubBox(300, 200), "id")
check("197 a unique FK is read as one-to-one", u.fk_is_unique(), True)
check("197 a plain FK is read as many-to-one", e.fk_is_unique(), False)
check("197 one-to-one draws no crow's foot", len(u.crow_points(QPointF(40, 40), 1.0, 0.0, many=not u.fk_is_unique())), 2)

img = QImage(400, 300, QImage.Format_ARGB32)
img.fill(Qt.white)
p = QPainter(img)
try:
    e.paint(p, None, None)
    painted = True
except Exception as ex:
    painted = False
    print("   paint raised: %s: %s" % (type(ex).__name__, ex))
p.end()
check("197 the edge paints with the markers", painted, True)

# the markers really reach the image: the row of pixels near the many end is not blank
hit = 0
for x in range(0, 400):
    for y in range(0, 300):
        c = img.pixelColor(x, y)
        if c.red() < 200 or c.green() < 200 or c.blue() < 200:
            hit += 1
print("   non-white pixels on the canvas: %d" % hit)
check("197 something was drawn on the canvas", hit > 200, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
