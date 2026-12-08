"""Row 41: auto layout puts the drawing in columns by its own connectors."""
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
model = {
    "items": [
        {"kind": "cloud", "label": "A", "x": 900, "y": 700},
        {"kind": "service", "label": "B", "x": -900, "y": -700},
        {"kind": "service", "label": "C", "x": 400, "y": 900},
        {"kind": "database", "label": "D", "x": -500, "y": 300},
        {"kind": "database", "label": "E", "x": 700, "y": -400},
        {"kind": "rect", "label": "L", "x": 0, "y": 0},
    ],
    "edges": [{"a": 0, "b": 1}, {"a": 0, "b": 2}, {"a": 1, "b": 3}, {"a": 1, "b": 4}],
}
p.load_model(model)
by_label = {i.label: i for i in p.items()}

p.auto_layout()
x = {k: v.pos().x() for k, v in by_label.items()}
# B has three connectors, so it is the busiest shape and becomes the root
check("the busiest shape becomes the root", x["B"] < min(x["A"], x["D"], x["E"]), str(x))
check("a hop deeper is one column further", x["A"] < x["C"], str(x))
check("siblings share a column", abs(x["A"] - x["D"]) < 1 and abs(x["D"] - x["E"]) < 1, str(x))
check("the loose shape is not left in the middle", x["L"] > x["B"], str(x))

pos = [(round(i.pos().x()), round(i.pos().y())) for i in p.items()]
check("no two shapes land on the same spot", len(set(pos)) == len(pos), str(pos))
check("the layout stays inside the canvas", all(
    p.canvas._scene.sceneRect().contains(i.pos()) for i in p.items()))
check("the status says what it did", "6" in p.status.text(), p.status.text())

# the selected shape becomes the root
p.load_model(model)
by_label = {i.label: i for i in p.items()}
by_label["D"].setSelected(True)
p.auto_layout()
check("the selected shape can be the root", by_label["D"].pos().x() < by_label["B"].pos().x(),
      "%.0f vs %.0f" % (by_label["D"].pos().x(), by_label["B"].pos().x()))

# one shape alone: it refuses instead of pretending
q = zdraw.DrawPanel(lambda: None)
q.resize(800, 500)
q.canvas._scene.addItem(zdraw.ShapeItem("rect", "واحد"))
q.auto_layout()
check("with one shape it says so", "عنصرين" in q.status.text() or "two items" in q.status.text(),
      q.status.text())
q.close()
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
