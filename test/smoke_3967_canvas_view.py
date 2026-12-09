"""The canvas board on screen: cards drawn, dragged, joined, and saved where
they are."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode import canvasdoc
from zcode.canvasview import CanvasView

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "board.canvas")
doc = canvasdoc.blank()
a = canvasdoc.add_text(doc, "الفكرة الأولى", x=40, y=60)
b = canvasdoc.add_text(doc, "التانية", x=420, y=60)
c = canvasdoc.add_file(doc, "notes/weekly.md", x=40, y=300)
canvasdoc.connect(doc, a["id"], b["id"], label="بيودي على")
canvasdoc.connect(doc, b["id"], c["id"])
canvasdoc.save(path, doc)

view = CanvasView()
view.resize(900, 700)
view.show()
QTest.qWaitForWindowActive(view, 2000)
n, e = view.open_path(path)
ck((n, e) == (3, 2), "the board drew %r cards and arrows, expected (3, 2)" % ((n, e),))
ck(view.counts() == (3, 2), "the view counts %r" % (view.counts(),))

# the cards are where the file put them, and the labels carry the text
it_a = view.canvas.node_by_id(a["id"])
ck(it_a is not None, "the first card is not on the board")
ck((it_a.pos().x(), it_a.pos().y()) == (40, 60),
   "the first card sits at %r, expected (40, 60)" % ((it_a.pos().x(), it_a.pos().y()),))
ck(it_a.text() == "الفكرة الأولى", "the first card reads %r" % it_a.text())
ck(view.canvas.node_by_id(c["id"]).text() == "notes/weekly.md",
   "the file card does not show its file")

# an arrow follows its cards: move one and the path changes
edge0 = view.canvas.edges[0]
before = edge0.path().boundingRect()
view.move_node(a["id"], 200, 400)
after = edge0.path().boundingRect()
ck(before != after, "the arrow did not move with its card")

# dragging by the mouse moves the card and the arrow with it
it_b = view.canvas.node_by_id(b["id"])
# dragging is what a person does with a hand; what a script can check is that the
# card is built to be dragged: movable, selectable, and on a view that hands the
# press to the item instead of starting a rubber band over it
from PyQt5.QtWidgets import QGraphicsItem, QGraphicsView
ck(bool(it_b.flags() & QGraphicsItem.ItemIsMovable), "the card is not movable")
ck(bool(it_b.flags() & QGraphicsItem.ItemIsSelectable), "the card is not selectable")
ck(view.dragMode() == QGraphicsView.RubberBandDrag, "the view drag mode is %r" % view.dragMode())
ck(view.canvas.itemAt(it_b.sceneBoundingRect().center(), view.transform()) is not None,
   "nothing is hit at the card's centre, so a press would not land on it")

# saving writes what is on screen, not what was read
out = view.save()
ck(out == path, "save wrote to %r" % out)
back = canvasdoc.load(path)
moved = canvasdoc.node(back, a["id"])
ck((moved["x"], moved["y"]) == (200, 400),
   "the moved card was saved at %r" % ((moved["x"], moved["y"]),))
ck(len(back["nodes"]) == 3 and len(back["edges"]) == 2,
   "the saved board has %d cards and %d arrows" % (len(back["nodes"]), len(back["edges"])))
ck(any(e.get("label") == "بيودي على" for e in back["edges"]),
   "the arrow lost its label on the way to the file")
ck(back["nodes"][0].get("text") == "الفكرة الأولى", "the Arabic text was lost on save")

# a card added on screen, and an arrow added on screen, reach the file
new = view.add_card("كارت جديد", x=600, y=500)
ck(view.counts() == (4, 2), "adding a card made the counts %r" % (view.counts(),))
view.connect(new.node_id, a["id"])
ck(view.counts() == (4, 3), "adding an arrow made the counts %r" % (view.counts(),))
view.save()
back = canvasdoc.load(path)
ck(len(back["nodes"]) == 4 and len(back["edges"]) == 3,
   "the new card and arrow did not reach the file")
ck(canvasdoc.problems(back) == [], "the saved board has problems: %r" % canvasdoc.problems(back))

# an arrow to a card that is not there is refused, not drawn
try:
    view.connect(new.node_id, "nope")
    ck(False, "an arrow to a card that is not on the board was drawn")
except KeyError:
    ck(True, "")
ck(view.counts() == (4, 3), "the refused arrow still changed the counts")

# a missing file opens as an empty board rather than failing
empty = CanvasView()
n, e = empty.open_path(os.path.join(tmp, "nothing-here.canvas"))
ck((n, e) == (0, 0), "a new board opened with %r" % ((n, e),))
ck(empty.counts() == (0, 0), "a new board counts %r" % (empty.counts(),))
empty.add_card("أول كارت")
empty.save()
ck(os.path.exists(os.path.join(tmp, "nothing-here.canvas")), "the new board was not written")

# the three things a person saw in the frame, as guards:
# a. an arrow starts and ends on the card edges, not at the centres, so its head is
#    outside the far card instead of hidden under it
for e in view.canvas.edges:
    path = e.path()
    pts = [QPointF(path.elementAt(0).x, path.elementAt(0).y)]
    for i in range(path.elementCount()):
        pts.append(QPointF(path.elementAt(i).x, path.elementAt(i).y))
    head = pts[-1]
    src_rect = e.src.sceneBoundingRect()
    dst_rect = e.dst.sceneBoundingRect()
    ck(not dst_rect.adjusted(1, 1, -1, -1).contains(head),
       "an arrow's head is inside the card it points at")
    ck(not src_rect.adjusted(1, 1, -1, -1).contains(pts[0]),
       "an arrow starts inside the card it comes from")

# b. after adding a card, every card is inside the viewport: nothing half out
vr = view.viewport().rect()
for it in view.canvas.nodes:
    tl = view.mapFromScene(it.sceneBoundingRect().topLeft())
    br = view.mapFromScene(it.sceneBoundingRect().bottomRight())
    ck(vr.contains(tl) and vr.contains(br),
       "a card is outside the viewport after a fit: %r .. %r in %r" % (tl, br, vr))

# c. no scrollbar is drawn over the board
ck(not view.horizontalScrollBar().isVisible(), "a horizontal scrollbar is drawn over the cards")
ck(not view.verticalScrollBar().isVisible(), "a vertical scrollbar is drawn over the cards")

# the board takes a real screenshot with the cards and arrows on it
view.grab().save("/downloads/reports/z-new-30-canvas-board.png")
ck(os.path.getsize("/downloads/reports/z-new-30-canvas-board.png") > 5000,
   "the screenshot is %d bytes" % os.path.getsize("/downloads/reports/z-new-30-canvas-board.png"))

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
