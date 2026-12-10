#!/usr/bin/env python3
"""Presenting a board: the cards one at a time, in the order the board reads.

Row 41 / Miro's sixth item. The slides are the cards themselves (areas are floors,
not slides), sorted top to bottom then left to right, and each keeps its own colour.
Measured: the order, the counter on screen, and that leaving the presentation puts
the board back as it was.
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
from PyQt5.QtCore import Qt

app = QApplication([])
from zcode import i18n, canvasdoc
from zcode.canvasview import CanvasDialog, Presenter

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


doc = canvasdoc.blank()
canvasdoc.add_text(doc, "الثالث", 40, 400)
canvasdoc.add_text(doc, "الأول", 40, 40)
canvasdoc.add_frame(doc, "منطقة", 0, 0, 800, 600)
canvasdoc.add_sticky(doc, "التاني", 400, 40, "#ffd966")
canvasdoc.add_text(doc, "   ", 40, 800)          # a card with no words is not a slide
sl = canvasdoc.slides(doc)
ck([s["text"] for s in sl] == ["الأول", "التاني", "الثالث"],
   "the slides are not in reading order: %r" % ([s["text"] for s in sl],))
ck(all(s["text"] != "منطقة" for s in sl), "an area became a slide")
ck(len(sl) == 3, "an empty card became a slide: %r" % ([s["text"] for s in sl],))
ck(sl[1].get("color") == "#ffd966", "the sticky lost its colour on the way to the slide")

root = tempfile.mkdtemp(prefix="present-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()
view = dlg.view
for t, (x, y) in (("الثالث", (60, 420)), ("الأول", (60, 60)), ("التاني", (420, 60))):
    it = view.add_card(t)
    it.setPos(x, y)
pump()
before = [(it.data.get("text"), int(it.pos().x()), int(it.pos().y())) for it in view.canvas.nodes]

p = dlg.present()
pump()
ck(p is not None, "the presentation did not open")
ck(p.windowState() & Qt.WindowFullScreen, "the presentation is not full screen")
ck(p.word.text() == "الأول", "the first slide is not the first card: %r" % p.word.text())
ck("1" in p.count.text() and "3" in p.count.text(), "the counter does not say 1 of 3: %r" % p.count.text())

p.next_slide()
pump()
ck(p.word.text() == "التاني", "the second slide is not the second card: %r" % p.word.text())
ck("2" in p.count.text(), "the counter did not follow: %r" % p.count.text())
p.next_slide()
pump()
ck(p.word.text() == "الثالث", "the third slide is not the third card: %r" % p.word.text())
ck(p.next_slide() is None, "the presentation ran past the last slide")
ck(p.word.text() == "الثالث", "the last slide changed when it should have stayed")
p.prev_slide()
pump()
ck(p.word.text() == "التاني", "going back did not go back one slide: %r" % p.word.text())

# the arrow keys do the same thing as the buttons
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtCore import QEvent
p.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
pump()
ck(p.word.text() == "الثالث", "the right arrow did not move on: %r" % p.word.text())

p.close()
pump()
after = [(it.data.get("text"), int(it.pos().x()), int(it.pos().y())) for it in view.canvas.nodes]
ck(before == after, "presenting moved the cards: %r -> %r" % (before, after))

# a board with nothing on it says so instead of opening an empty screen
dlg2 = CanvasDialog(os.path.join(root, "empty.canvas"))
i18n.apply_language(dlg2, "ar", app)
ck(dlg2.present() is None, "an empty board opened a presentation")
ck("مفيش" in dlg2.hint.text() or "nothing" in dlg2.hint.text(),
   "an empty board said nothing: %r" % dlg2.hint.text())
dlg2.close()
dlg.close()

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
