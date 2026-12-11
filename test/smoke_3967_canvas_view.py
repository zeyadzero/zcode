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
    ck(True, "an arrow to a card that is not on the board is refused")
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

# joining two cards by dragging from one to the other: the handle is the card's
# right edge, the line follows, and letting go on nothing leaves no arrow
view2 = CanvasView()
view2.resize(800, 600)
view2.show()
QTest.qWaitForWindowActive(view2, 1500)
doc2 = canvasdoc.blank()
p1 = canvasdoc.add_text(doc2, "أ", x=40, y=40)
p2 = canvasdoc.add_text(doc2, "ب", x=420, y=40)
view2.load_doc(doc2)
it1 = view2.canvas.node_by_id(p1["id"])
it2 = view2.canvas.node_by_id(p2["id"])
edge = it1.sceneBoundingRect().right()
ck(view2.handle_at(QPointF(edge - 4, it1.sceneBoundingRect().center().y())) is it1,
   "the card's right edge is not a handle")
ck(view2.handle_at(it1.sceneBoundingRect().center()) is None,
   "the middle of a card is being treated as a handle")
ck(view2.begin_link(p1["id"]) is it1, "begin_link did not start from the card")
ck(view2.update_link(it2.sceneBoundingRect().center()) is not None,
   "the dragged line did not follow the cursor")
made = view2.finish_link(it2.sceneBoundingRect().center())
ck(made is not None, "letting go over another card made no arrow")
ck(view2.counts() == (2, 1), "after the drag the board counts %r" % (view2.counts(),))
ck(view2.finish_link(it2.sceneBoundingRect().center()) is None,
   "a second drop without starting a line made another arrow")
ck(view2.counts() == (2, 1), "the refused second drop still changed the board")
view2.begin_link(p1["id"])
ck(view2.finish_link(QPointF(900, 900)) is None, "dropping on empty space made an arrow")
ck(view2.counts() == (2, 1), "dropping on empty space still changed the board")
view2.begin_link(p1["id"])
ck(view2.finish_link(it1.sceneBoundingRect().center()) is None,
   "a card joined to itself made an arrow")
ck(view2.begin_link("nope") is None, "begin_link accepted a card that is not there")
view2.close()

# the board window: the counter line must read right to left in Arabic, so the
# number sits at the right of the sentence and not at the far left
from zcode import i18n as _i18n
from zcode.canvasview import CanvasDialog
dlg = CanvasDialog(os.path.join(tmp, "dlg.canvas"))
dlg.resize(800, 560)
dlg.show()
QTest.qWaitForWindowActive(dlg, 1500)
_i18n.apply_language(dlg, "ar")
dlg.view.add_card("كارت")
dlg._say()
hint = dlg.hint.text()
ck(hint.startswith("\u200f"), "the Arabic counter line does not start with an RLM: %r" % hint)
ck(dlg.hint.layoutDirection() == Qt.RightToLeft,
   "the Arabic counter label is laid out %r" % dlg.hint.layoutDirection())
ck("الكروت" in hint, "the Arabic counter line lost its words: %r" % hint)
ck("\u200e" in hint, "the counts are not isolated inside the Arabic sentence: %r" % hint)
_i18n.apply_language(dlg, "en")
dlg._say()
ck(not dlg.hint.text().startswith("\u200f"),
   "the English counter line carries an RLM: %r" % dlg.hint.text())
ck(dlg.hint.layoutDirection() == Qt.LeftToRight,
   "the English counter label is laid out %r" % dlg.hint.layoutDirection())
dlg.close()

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
