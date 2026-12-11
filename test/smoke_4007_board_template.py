#!/usr/bin/env python3
"""A board can start from a template, and what it puts down is ordinary nodes.

Row 41 / Miro's third item. A template is data in canvasdoc: the same node shapes a
hand-made board holds, so a board made from one saves, reopens and reads the same.
Measured: the nodes land on the board (counted and typed), the arrows of the flow
template point at the cards that exist, and the notes' colours are on the screen.
"""
import io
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
    want = QColor(hexcol)
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = QColor(img.pixel(x, y))
            if (abs(c.red() - want.red()) < tol and abs(c.green() - want.green()) < tol
                    and abs(c.blue() - want.blue()) < tol):
                n += 1
    return n


names = canvasdoc.template_names()
ck(len(names) >= 3, "there are fewer than three templates: %r" % (names,))

# every template, on a plain document, with nothing wrong left behind
for name in names:
    doc = canvasdoc.blank()
    made = canvasdoc.apply_template(doc, name)
    ck(len(made) >= 3, "the template %r put down %d nodes" % (name, len(made)))
    ck(not canvasdoc.problems(doc), "the template %r made a broken board: %r"
       % (name, canvasdoc.problems(doc)))

# the flow template really joins its three cards
doc = canvasdoc.blank()
canvasdoc.apply_template(doc, "مخطط سير | flow")
ck(len(doc["edges"]) == 2, "the flow template has %d arrows, not two" % len(doc["edges"]))
ids = set(n["id"] for n in doc["nodes"])
ck(all(e["fromNode"] in ids and e["toNode"] in ids for e in doc["edges"]),
   "an arrow of the flow template points at a card that is not there")

# on a real board: the notes' colours are on the screen, and the board saves whole
root = tempfile.mkdtemp(prefix="tmpl-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()
view = dlg.view
dlg.add_template("مراجعة | retro")
pump()
ck(view.counts()[0] == 3, "the board shows %d cards after the retro template" % view.counts()[0])
# the pair is resolved on the way in: a note that reads "أخد وقت | went well" is a
# note with the UI's plumbing left in it (seen on the frame, 10 Dec 05:21)
bad = [n.get("text") for n in view.doc["nodes"] if " | " in (n.get("text") or "")]
ck(not bad, "the template left the ar | en pair on the board: %r" % (bad,))
img = view.grab().toImage()
for col in ("#9ee7a0", "#ff9e9e", "#ffd966"):
    ck(count_color(img, col) > 200, "the colour %s of the retro template is not on screen" % col)

# a second template lands beside the first, not on it
before = [(n.get("x"), n.get("y")) for n in view.doc["nodes"]]
dlg.add_template("خطة إطلاق | launch plan")
pump()
after = [(n.get("x"), n.get("y")) for n in view.doc["nodes"]]
ck(len(after) > len(before), "the second template added nothing")
ck(len(set(after)) == len(after), "two nodes stand on the same corner: %r" % (after,))
frames = [n for n in view.doc["nodes"] if n.get("type") == "frame"]
ck(len(frames) == 1 and frames[0].get("title") == "مرحلة النشر",
   "the launch template's area is missing: %r" % (frames,))

dlg.save()
pump()
saved = canvasdoc.load(path)
ck(not canvasdoc.problems(saved), "the saved board has problems: %r" % (canvasdoc.problems(saved),))
ck(len([n for n in saved["nodes"] if n.get("type") == "sticky"]) == 6,
   "the saved board does not hold the six notes: %r" % ([n.get("type") for n in saved["nodes"]],))

# a template nobody defined is refused, not half drawn
try:
    canvasdoc.apply_template(canvasdoc.blank(), "no such template")
    ck(False, "an unknown template was accepted")
except KeyError:
    ck(True, "an unknown template is refused, not half drawn")

dlg.close()
print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
