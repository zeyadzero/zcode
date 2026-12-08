"""Row 41: present hides the editing chrome, restores it and the zoom, and holds up at 20 frames."""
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
p.resize(1200, 760)
p.show()
app.processEvents()

# 20 frames in a 5x4 grid, each holding one sticky
for row in range(4):
    for col in range(5):
        x, y = -800 + col * 400, -600 + row * 400
        f = zdraw.ShapeItem("frame", "f%d-%d" % (row, col), x, y)
        p.canvas._scene.addItem(f)
        st = zdraw.ShapeItem("sticky", "s%d-%d" % (row, col), x, y)
        p.canvas._scene.addItem(st)

p.canvas.scale(1.5)
zoom_before = p.canvas.transform().m11()
chrome_before = [w.isVisible() for w in p._chrome]
bars_before = (p.canvas.horizontalScrollBarPolicy(), p.canvas.verticalScrollBarPolicy())
check("the chrome is on before presenting", all(chrome_before), str(chrome_before))

p.start_present()
check("presenting hides the toolbar, the shape tabs and the right panels",
      not any(w.isVisible() for w in p._chrome), str([w.isVisible() for w in p._chrome]))
check("the present bar is the only bar left", p.present_bar.isVisible() is True)
from PyQt5.QtCore import Qt  # noqa: E402
check("the scrollbars are gone too",
      p.canvas.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff
      and p.canvas.verticalScrollBarPolicy() == Qt.ScrollBarAlwaysOff,
      "%s / %s" % (p.canvas.horizontalScrollBarPolicy(), p.canvas.verticalScrollBarPolicy()))

check("the counter knows there are 20", "20" in p.present_label.text(), p.present_label.text())
seen = []
for _ in range(25):
    vis = [i.label for i in p.items() if i.isVisible() and i.kind == "frame"]
    seen.append(vis[0] if len(vis) == 1 else "(%d frames)" % len(vis))
    p.present_next()
check("every frame is shown once, in canvas order (row by row, left to right)",
      seen[:20] == ["f%d-%d" % (r, c) for r in range(4) for c in range(5)], str(seen[:21]))
check("and it stops at the last one", seen[20:] == ["f3-4"] * 5, str(seen[20:]))

p.present_exit()
check("leaving brings the chrome back", [w.isVisible() for w in p._chrome] == chrome_before,
      str([w.isVisible() for w in p._chrome]))
check("and the zoom comes back too", abs(p.canvas.transform().m11() - zoom_before) < 1e-6,
      "%.3f vs %.3f" % (p.canvas.transform().m11(), zoom_before))
check("the scrollbars come back as they were",
      p.canvas.horizontalScrollBarPolicy() == bars_before[0]
      and p.canvas.verticalScrollBarPolicy() == bars_before[1],
      "%s / %s" % (p.canvas.horizontalScrollBarPolicy(), p.canvas.verticalScrollBarPolicy()))
check("every item is visible again", len([i for i in p.items() if i.isVisible()]) == 40,
      str(len([i for i in p.items() if i.isVisible()])))

# a panel the user had already hidden must stay hidden after the presentation
p._chrome[1].setVisible(False)
p.start_present()
p.present_exit()
check("a panel that was already hidden stays hidden", p._chrome[1].isVisible() is False)
check("while the others come back", p._chrome[0].isVisible() is True and p._chrome[2].isVisible() is True)
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
