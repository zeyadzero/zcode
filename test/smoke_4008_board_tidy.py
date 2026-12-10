#!/usr/bin/env python3
"""Tidying a board squares the cards up without shuffling them.

Row 41 / Miro's fourth item. The order is the one the reader already sees: top to
bottom, then left to right. Measured on the document and on the widgets: every card
lands on a grid cell, no two cards share a cell, and the first card on screen is the
first card the reader saw.
"""
import os
import sys
import tempfile
import time

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode import i18n, canvasdoc
from zcode.canvasview import CanvasDialog

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def pump(n=25):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.01)


# the pure document: a hand-arranged board keeps its reading order
doc = canvasdoc.blank()
a = canvasdoc.add_text(doc, "أول", 400, 10)
b = canvasdoc.add_text(doc, "تاني", 20, 300)
c = canvasdoc.add_text(doc, "تالت", 900, 12)
d = canvasdoc.add_text(doc, "رابع", 60, 620)
n = canvasdoc.tidy(doc, gap=24, per_row=2)
ck(n == 4, "tidy moved %d cards, not four" % n)
# order seen before tidying: (10,y) a and c first by y then x -> a(400,10), c(900,12), b(20,300), d(60,620)
order = [x["text"] for x in sorted(doc["nodes"], key=lambda x: (x["y"], x["x"]))]
ck(order == ["أول", "تالت", "تاني", "رابع"],
   "the reading order was not kept: %r" % ([(x["text"], x["x"], x["y"]) for x in doc["nodes"]],))
cells = [(x["x"], x["y"]) for x in doc["nodes"]]
ck(len(set(cells)) == 4, "two cards landed on one grid cell: %r" % (cells,))
first, second = sorted(doc["nodes"], key=lambda x: (x["y"], x["x"]))[:2]
ck(first["y"] == second["y"], "the first two cards are not on one row")
third = sorted(doc["nodes"], key=lambda x: (x["y"], x["x"]))[2]
ck(third["y"] > first["y"], "the third card did not move to the next row")
# no card overlaps another
rects = [(x["x"], x["y"], x["width"], x["height"]) for x in doc["nodes"]]
overlap = 0
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        ax, ay, aw, ah = rects[i]
        bx, by, bw, bh = rects[j]
        if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            overlap += 1
ck(overlap == 0, "%d pairs of cards still overlap after tidying" % overlap)

# areas are floors: they stay where they are
doc2 = canvasdoc.blank()
f = canvasdoc.add_frame(doc2, "منطقة", 500, 500, 400, 300)
canvasdoc.add_text(doc2, "كارت", 10, 10)
canvasdoc.tidy(doc2)
ck((f["x"], f["y"]) == (500, 500), "tidying moved the area: %r" % ((f["x"], f["y"]),))

# on a real board the widgets move with the document, and the board saves that way
root = tempfile.mkdtemp(prefix="tidy-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()
view = dlg.view
for t, (x, y) in (("واحد", (700, 40)), ("اتنين", (30, 300)), ("تلاتة", (420, 120))):
    it = view.add_card(t)
    it.setPos(x, y)
pump()
before_order = [it.data.get("text") for it in sorted(view.canvas.nodes, key=lambda i: (i.pos().y(), i.pos().x()))]
n = dlg.tidy_board()
pump()
ck(n == 3, "the board tidied %d cards, not three" % n)
after_order = [it.data.get("text") for it in sorted(view.canvas.nodes, key=lambda i: (i.pos().y(), i.pos().x()))]
ck(before_order == after_order, "tidying shuffled the cards: %r -> %r" % (before_order, after_order))
positions = [(it.pos().x(), it.pos().y()) for it in view.canvas.nodes]
ck(len(set(positions)) == 3, "two widgets stand on the same spot: %r" % (positions,))
# the widgets are where the document says, not only the document
for it in view.canvas.nodes:
    d = canvasdoc.node(view.doc, it.node_id)
    ck(int(it.pos().x()) == int(d.get("x")) and int(it.pos().y()) == int(d.get("y")),
       "the widget and the document disagree about %r" % (it.data.get("text"),))

dlg.save()
pump()
saved = canvasdoc.load(path)
ck(len(saved["nodes"]) == 3, "the saved board lost a card")
ck(not canvasdoc.problems(saved), "the saved board has problems: %r" % (canvasdoc.problems(saved),))

# an empty board is not an error
dlg2 = CanvasDialog(os.path.join(root, "empty.canvas"))
ck(canvasdoc.tidy(canvasdoc.blank()) == 0, "tidying an empty board did something")
dlg.close()
dlg2.close()

print("checks: %d, failed: %d" % (checks, len(fails)))
for f2 in fails:
    print("FAIL", f2)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
