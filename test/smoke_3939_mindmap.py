"""Row 41: the mind map arranges the neighbours around the selected shape."""
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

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
model = {"items": [{"kind": "cloud", "label": "C", "x": 100, "y": 50},
                   {"kind": "service", "label": "a", "x": -800, "y": -500},
                   {"kind": "service", "label": "b", "x": 800, "y": -500},
                   {"kind": "database", "label": "c", "x": 900, "y": 600},
                   {"kind": "rect", "label": "a1", "x": 0, "y": 900},
                   {"kind": "rect", "label": "a2", "x": -900, "y": 900}],
         "edges": [{"a": 0, "b": 1}, {"a": 0, "b": 2}, {"a": 0, "b": 3},
                   {"a": 1, "b": 4}, {"a": 1, "b": 5}]}
p.load_model(model)
by = {i.label: i for i in p.items()}
centre_pos = by["C"].pos()
by["C"].setSelected(True)
p.mind_map()

check("the centre does not move", by["C"].pos() == centre_pos, str(by["C"].pos()))


def dist(item):
    return math.hypot(item.pos().x() - centre_pos.x(), item.pos().y() - centre_pos.y())


ring1 = [by[k] for k in ("a", "b", "c")]
check("the direct neighbours sit on the first ring",
      all(abs(dist(i) - 260) < 6 for i in ring1), str([round(dist(i)) for i in ring1]))
check("evenly spread, not stacked on one side",
      len({round(math.atan2(i.pos().y() - centre_pos.y(), i.pos().x() - centre_pos.x()), 2)
           for i in ring1}) == 3,
      str([round(dist(i)) for i in ring1]))
ring2 = [by["a1"], by["a2"]]
check("the second hop sits on the wider ring",
      all(abs(dist(i) - 520) < 6 for i in ring2), str([round(dist(i)) for i in ring2]))
check("the second hop leans toward its parent",
      all(math.cos(math.atan2(i.pos().y() - centre_pos.y(), i.pos().x() - centre_pos.x())) < 0
          for i in ring2),
      str([round(i.pos().x()) for i in ring2]))
pos = [(round(i.pos().x()), round(i.pos().y())) for i in p.items()]
check("no two shapes share a spot", len(set(pos)) == len(pos), str(pos))
check("the status counts what it placed", "5" in p.status.text(), p.status.text())

# with nothing selected the busiest shape becomes the centre, same rule as auto layout
p.load_model(model)
loose = zdraw.ShapeItem("rect", "سايب")
loose.setPos(1500, 1500)
p.canvas._scene.addItem(loose)
by = {i.label: i for i in p.items()}
centre_pos = by["C"].pos()
p.canvas._scene.clearSelection()
before = {i.label: (i.pos().x(), i.pos().y()) for i in p.items()}
p.mind_map()
moved = {k for k, v in before.items() if (by[k].pos().x(), by[k].pos().y()) != v}
deg = {}
for e in p.edges():
    deg[id(e.a)] = deg.get(id(e.a), 0) + 1
    deg[id(e.b)] = deg.get(id(e.b), 0) + 1
stayed = [k for k in before if k not in moved and deg.get(id(by[k]), 0) > 0]
check("with nothing selected exactly one connected shape stays put as the centre",
      len(stayed) == 1, str(stayed))
check("and it is one of the busiest shapes",
      stayed and deg.get(id(by[stayed[0]]), 0) == max(deg.values()),
      "%s deg %s vs max %s" % (stayed, deg.get(id(by[stayed[0]]), 0) if stayed else None, max(deg.values())))
cpos = by[stayed[0]].pos()
check("the ring still forms around it",
      all(abs(math.hypot(by[k].pos().x() - cpos.x(), by[k].pos().y() - cpos.y()) - 260) < 6
          or abs(math.hypot(by[k].pos().x() - cpos.x(), by[k].pos().y() - cpos.y()) - 520) < 6
          for k in moved),
      str([(k, round(math.hypot(by[k].pos().x() - cpos.x(), by[k].pos().y() - cpos.y()))) for k in moved]))
check("a shape with no connector is left out of the ring", loose.pos().x() == 1500 and loose.pos().y() == 1500,
      str(loose.pos()))
check("and every placed shape is inside the canvas",
      all(p.canvas._scene.sceneRect().contains(i.pos()) for i in p.items()))
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
