"""Row 41: presentation walks the frames, one at a time, and leaves the canvas as it found it."""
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


def visible_labels(p):
    return sorted(i.label for i in p.items() if i.isVisible())


p = zdraw.DrawPanel(lambda: None)
p.resize(1100, 700)
fa = zdraw.ShapeItem("frame", "فريم أول")
fa.setPos(-450, 0)
p.canvas._scene.addItem(fa)
a1 = zdraw.ShapeItem("sticky", "جوه الأول")
a1.setPos(-450, 0)
p.canvas._scene.addItem(a1)
fb = zdraw.ShapeItem("frame", "فريم تاني")
fb.setPos(450, 0)
p.canvas._scene.addItem(fb)
b1 = zdraw.ShapeItem("sticky", "جوه التاني")
b1.setPos(450, 0)
p.canvas._scene.addItem(b1)
outside = zdraw.ShapeItem("rect", "بره")
outside.setPos(0, 600)
p.canvas._scene.addItem(outside)

# isHidden, not isVisible: the panel itself is never shown in this test
check("nothing is presenting at start", p.present_bar.isHidden() is True)
check("everything is visible before presenting", len(visible_labels(p)) == 5, str(visible_labels(p)))

p.start_present()
check("the bar appears", p.present_bar.isHidden() is False)
check("the first frame is shown alone", visible_labels(p) == sorted(["فريم أول", "جوه الأول"]),
      str(visible_labels(p)))
check("the label counts the frames", "1" in p.present_label.text() and "2" in p.present_label.text(),
      p.present_label.text())

p.present_next()
check("next goes to the second frame", visible_labels(p) == sorted(["فريم تاني", "جوه التاني"]),
      str(visible_labels(p)))
p.present_next()
check("past the last frame it stays on the last",
      visible_labels(p) == sorted(["فريم تاني", "جوه التاني"]), str(visible_labels(p)))
p.present_prev()
check("prev comes back to the first", visible_labels(p) == sorted(["فريم أول", "جوه الأول"]),
      str(visible_labels(p)))
p.present_prev()
check("before the first it stays on the first",
      visible_labels(p) == sorted(["فريم أول", "جوه الأول"]), str(visible_labels(p)))

p.present_exit()
check("leaving the presentation hides the bar", p.present_bar.isHidden() is True)
check("and everything is visible again", len(visible_labels(p)) == 5, str(visible_labels(p)))

# no frames at all: it says so instead of presenting an empty canvas
q = zdraw.DrawPanel(lambda: None)
q.resize(900, 600)
q.canvas._scene.addItem(zdraw.ShapeItem("rect", "لوحده"))
q.start_present()
check("with no frames it refuses", q.present_bar.isHidden() is True)
check("and says why", "فريم" in q.status.text() or "frame" in q.status.text(), q.status.text())
q.close()
p.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
