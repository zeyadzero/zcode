"""Row 41: the canvas follows the drawing instead of clamping to one fixed rect."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import QPointF  # noqa: E402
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
p.resize(1000, 700)
base = p.canvas._scene.sceneRect()
check("an empty canvas starts at the base rect",
      (base.x(), base.y(), base.width(), base.height()) == (-2400, -1800, 4800, 3600), str(base))

it = zdraw.ShapeItem("rect", "بعيد")
p.canvas._scene.addItem(it)
it.setPos(30000, 20000)
r = p.canvas._scene.sceneRect()
check("an item far outside the old box stretches the canvas", r.contains(QPointF(30000, 20000)), str(r))
check("with a margin around it", r.width() > 30000 + 2400, str(r))

p.canvas.centerOn(30000, 20000)
c = p.canvas.mapToScene(p.canvas.viewport().rect().center())
check("the view can be centred on it", abs(c.x() - 30000) < 40 and abs(c.y() - 20000) < 40,
      "(%.0f, %.0f)" % (c.x(), c.y()))

it.setPos(0, 0)
r2 = p.canvas._scene.sceneRect()
check("moving it back does not shrink the canvas", r2.contains(QPointF(30000, 20000)), str(r2))

p.load_model({"items": [{"kind": "rect", "label": "x", "x": -90000, "y": 0}], "edges": []})
r3 = p.canvas._scene.sceneRect()
check("a loaded item far away stretches it as well", r3.contains(QPointF(-90000, 0)), str(r3))

p.load_model({"items": [{"kind": "rect", "label": "a", "x": -100, "y": 0},
                        {"kind": "rect", "label": "b", "x": 100, "y": 0}], "edges": []})
p.zoom_fit()
check("fit still frames the drawing", 0.1 <= p.canvas.transform().m11() <= 8.0,
      str(p.canvas.transform().m11()))
check("nothing was hidden", len([i for i in p.items() if i.isVisible()]) == 2)
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
