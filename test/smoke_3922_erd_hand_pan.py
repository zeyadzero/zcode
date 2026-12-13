# -*- coding: utf-8 -*-
"""Row 197: the canvas can be panned with the hand, and a box still moves itself.

The register said panning was the scrollbars only. This test asks the view: press
on empty space and the drag mode is hand-drag; press on a box and the drag mode is
no-drag, so the box moves and the view does not. Without that split, a "draggable"
box could never be dragged.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtCore import QPoint, Qt  # noqa: E402
from PyQt5.QtGui import QMouseEvent  # noqa: E402
from PyQt5.QtWidgets import QApplication, QGraphicsView  # noqa: E402

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.resize(900, 700)
page.text.setPlainText("Table users {\n  id int [pk]\n}\n")
check("the page draws", bool(page.draw()), page.status.text())
view = page.view
view.resize(700, 500)

box = page.scene.boxes.get("users")
check("the box exists", box is not None, list(page.scene.boxes))

# a point on the box, in view coordinates
on_box = view.mapFromScene(box.sceneBoundingRect().center())
# a point far from every item
empty = QPoint(8, view.height() - 8)
check("the empty point is really empty", view.itemAt(empty) is None, view.itemAt(empty))


def press(view, pos):
    ev = QMouseEvent(QMouseEvent.MouseButtonPress, pos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    view.mousePressEvent(ev)


press(view, empty)
check("pressing empty space arms the hand", view.dragMode() == QGraphicsView.ScrollHandDrag,
      view.dragMode())
press(view, on_box)
check("pressing a box does not pan the view", view.dragMode() == QGraphicsView.NoDrag, view.dragMode())
check("the box under the cursor is the one that moves",
      view.itemAt(on_box) is box, type(view.itemAt(on_box)).__name__)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
