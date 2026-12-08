"""Row 41: a frame is a container that carries what it holds, and nothing else changed."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import QPointF  # noqa: E402
from PyQt5.QtGui import QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication, QGraphicsScene  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import zdraw  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


kinds = [k for k, _l, _c, _cat, _b in zdraw.PALETTE]
check("frame is in the palette", "frame" in kinds)
check("with its own size", zdraw.SHAPE_DIMS.get("frame") == (420, 300))
check("and a bilingual label",
      "فريم" in zdraw.KIND_INFO["frame"][0] and "Frame" in zdraw.KIND_INFO["frame"][0])

sc = QGraphicsScene()
fr = zdraw.ShapeItem("frame", "فريم تجربة")
fr.setPos(0, 0)
sc.addItem(fr)
st = zdraw.ShapeItem("sticky", "داخل الفريم")
st.setPos(40, 30)
sc.addItem(st)
out = zdraw.ShapeItem("rect", "بره")
out.setPos(900, 700)
sc.addItem(out)

check("the frame draws behind the items", fr.zValue() < st.zValue(), "%s vs %s" % (fr.zValue(), st.zValue()))

img = QImage(int(fr.w) + 8, int(fr.h) + 8, QImage.Format_ARGB32)
img.fill(0)
pt = QPainter(img)
pt.translate(fr.w / 2 + 4, fr.h / 2 + 4)
fr.paint(pt, None, None)
pt.end()
body = img.pixelColor(int(fr.w * 0.8), int(fr.h * 0.8))
check("the frame area is tinted, not solid", 0 < body.alpha() < 200, "alpha %d" % body.alpha())

# the edge is dashed, which is what separates a container from a node's solid box
gaps = 0
for x in range(10, int(fr.w) - 10):
    if img.pixelColor(x, 4).alpha() < 40:
        gaps += 1
check("the frame edge is dashed, not a solid box", gaps > 20, "transparent pixels on the edge: %d" % gaps)

check("it holds what is inside it", fr.frame_members() == [st],
      str([i.label for i in fr.frame_members()]))

before = st.pos()
fr.setPos(fr.pos() + QPointF(100, 60))
check("moving the frame carries the sticky", st.pos() - before == QPointF(100, 60),
      "%s -> %s" % (before, st.pos()))
check("and leaves the item outside alone", out.pos() == QPointF(900, 700), str(out.pos()))

# nested: the inner frame owns the sticky, so the outer one must not move it twice
sc2 = QGraphicsScene()
outer = zdraw.ShapeItem("frame", "خارجي")
outer.setPos(0, 0)
sc2.addItem(outer)
inner = zdraw.ShapeItem("frame", "داخلي")
inner.w, inner.h = 140, 100
inner.setPos(-100, -60)
sc2.addItem(inner)
st2 = zdraw.ShapeItem("sticky", "في الداخلي")
st2.setPos(-100, -60)
sc2.addItem(st2)
st3 = zdraw.ShapeItem("sticky", "في الخارجي")
st3.setPos(120, 80)
sc2.addItem(st3)
check("the inner frame owns it", inner.frame_members() == [st2],
      str([i.label for i in inner.frame_members()]))
check("the outer frame does not claim it", st2 not in outer.frame_members(),
      str([i.label for i in outer.frame_members()]))
check("the outer frame still owns its own item", outer.frame_members() == [st3],
      str([i.label for i in outer.frame_members()]))
p2, p3 = st2.pos(), st3.pos()
outer.setPos(outer.pos() + QPointF(40, 0))
check("moving the outer frame leaves the inner one's items", st2.pos() == p2, str(st2.pos()))
check("and carries the item it does own", st3.pos() == p3 + QPointF(40, 0), str(st3.pos()))
inner.setPos(inner.pos() + QPointF(0, 30))
check("moving the inner frame carries them", st2.pos() == p2 + QPointF(0, 30), str(st2.pos()))

# save / load round trip through the real panel model
p = zdraw.DrawPanel(lambda: None)
p.resize(900, 600)
fm = zdraw.ShapeItem("frame", "محفوظ")
fm.setPos(0, 0)
p.canvas._scene.addItem(fm)
sm = zdraw.ShapeItem("sticky", "جوه")
sm.setPos(10, 10)
p.canvas._scene.addItem(sm)
model = p.to_model()
p.load_model(model)
loaded = [i.kind for i in p.items()]
check("frame and sticky survive save/load", loaded.count("frame") == 1 and loaded.count("sticky") == 1,
      str(loaded))
p.close()

# the older kinds are drawn exactly as before
n = zdraw.ShapeItem("rect", "box")
img2 = QImage(int(n.w) + 8, int(n.h) + 8, QImage.Format_ARGB32)
img2.fill(0)
pt = QPainter(img2)
pt.translate(n.w / 2 + 4, n.h / 2 + 4)
n.paint(pt, None, None)
pt.end()
check("a plain node keeps its translucent fill", img2.pixelColor(int(n.w / 2) + 4, int(n.h / 2) + 4).alpha() < 200)
s2 = zdraw.ShapeItem("sticky", "ورقة")
img3 = QImage(int(s2.w) + 8, int(s2.h) + 8, QImage.Format_ARGB32)
img3.fill(0)
pt = QPainter(img3)
pt.translate(s2.w / 2 + 4, s2.h / 2 + 4)
s2.paint(pt, None, None)
pt.end()
check("the sticky is still solid paper",
      img3.pixelColor(int(s2.w / 2) + 4, int(s2.h / 2) + 4).name().lower() == "#e8c547")

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
