#!/usr/bin/env python3
"""A sticky note is a note on the board: its own colour, square, dark words, saved.

Row 41 / Miro's first item. A sticky is a node of type "sticky" with a colour, so
the board file keeps one shape and a reader that does not know the type still reads
the card. Measured on the widget's own pixels: the note's colour is on the board
only after it is added, two notes are two colours, and the words are dark enough to
read on the light fill.
"""
import io
import json
import os
import sys
import tempfile
import time

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QColor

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


def count_color(img, hexcol, tol=26):
    """Pixels on screen within `tol` of that colour, on any channel."""
    want = QColor(hexcol)
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = QColor(img.pixel(x, y))
            if (abs(c.red() - want.red()) < tol and abs(c.green() - want.green()) < tol
                    and abs(c.blue() - want.blue()) < tol):
                n += 1
    return n


root = tempfile.mkdtemp(prefix="sticky-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()

view = dlg.view
yellow, pink = canvasdoc.STICKY_COLORS[0], canvasdoc.STICKY_COLORS[1]
before = count_color(view.grab().toImage(), yellow)
ck(before < 30, "the sticky colour was already on the board before anything was added: %d" % before)

# an empty box must not put a blank note on the board
dlg.box.setText("   ")
ck(dlg.add_sticky_from_box() is None, "an empty box still put a note on the board")
ck(view.counts()[0] == 0, "the empty box added a node anyway")
ck("الخانة" in dlg.hint.text() or "the box" in dlg.hint.text(),
   "the empty box said nothing: %r" % dlg.hint.text())

dlg.box.setText("جرّب النشر على staging")
it = dlg.add_sticky_from_box()
pump()
ck(it is not None, "the note was not added")
node = canvasdoc.node(view.doc, it.node_id)
ck(node is not None and node.get("type") == "sticky", "the node is not a sticky: %r" % (node,))
ck(node.get("color") == yellow, "the first note did not take the first colour: %r" % (node,))
ck(node.get("text") == "جرّب النشر على staging", "the note lost its text")
ck(view.counts()[0] == 1, "the board counts %d cards" % view.counts()[0])

after = count_color(view.grab().toImage(), yellow)
ck(after > before + 400, "the note's colour is not on screen: %d -> %d" % (before, after))

# the words have to be readable on the light fill: dark ink inside the note's rect
img = view.grab().toImage()
r = it.sceneBoundingRect()
tl = view.mapFromScene(r.topLeft())
br = view.mapFromScene(r.bottomRight())
# the interior only, inset past the border: the border is dark on purpose, so
# counting it would pass even with light words (that check passed while broken)
dark = 0
for y in range(max(tl.y() + 10, 0), min(br.y() - 10, img.height()), 2):
    for x in range(max(tl.x() + 10, 0), min(br.x() - 10, img.width()), 2):
        c = QColor(img.pixel(x, y))
        if c.lightness() < 90:
            dark += 1
ck(dark > 20, "no dark words on the note: %d dark pixels in its interior" % dark)

# a second note is a second colour, and it does not land on the first
dlg.box.setText("بعد ما التستات تعدّي")
it2 = dlg.add_sticky_from_box()
pump()
node2 = canvasdoc.node(view.doc, it2.node_id)
ck(node2.get("color") == pink, "the second note did not take the next colour: %r" % (node2,))
ck((node.get("x"), node.get("y")) != (node2.get("x"), node2.get("y")),
   "the second note landed on the first: %r %r" % ((node.get("x"), node.get("y")), (node2.get("x"), node2.get("y"))))
ck(count_color(view.grab().toImage(), pink) > 300, "the second colour is not on screen")

# the board keeps the notes as they are, colour included
dlg.save()
pump()
saved = canvasdoc.load(path)
kinds = [n.get("type") for n in saved["nodes"]]
ck(kinds.count("sticky") == 2, "the saved board does not hold two notes: %r" % (kinds,))
cols = [n.get("color") for n in saved["nodes"] if n.get("type") == "sticky"]
ck(cols == [yellow, pink], "the colours were not saved: %r" % (cols,))
raw = io.open(path, encoding="utf-8").read()
ck(json.loads(raw).get("nodes"), "the saved file is not a canvas")
ck(not canvasdoc.problems(saved), "the saved board has problems: %r" % (canvasdoc.problems(saved),))

dlg.close()
print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
