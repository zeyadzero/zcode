#!/usr/bin/env python3
"""An area on the board is a floor: titled, under the cards, saved with the board.

Row 41 / Miro's second item. A frame is a node of type "frame" with a title and a
rectangle. It is drawn behind every card, so the cards on it are unchanged to the
pixel - measured by comparing the same pixels before and after the area is made.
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
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtCore import QRectF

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


root = tempfile.mkdtemp(prefix="frame-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()
view = dlg.view

dlg.box.setText("كارت أول")
a = dlg.add_from_box()
dlg.box.setText("كارت تاني")
b = dlg.add_from_box()
pump()

def card_pixels(it, inset=5):
    """The inside of a card, rendered from the scene itself.

    Rendered from the scene, not grabbed from the view: selecting a card makes the
    view scroll to it, and then the same screen pixel is a different scene point
    (measured: 1631 pixels "changed" that way, none of them the card)."""
    r = it.sceneBoundingRect().adjusted(inset, inset, -inset, -inset)
    w, h = int(r.width()), int(r.height())
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    view.canvas.render(p, QRectF(0, 0, w, h), r)
    p.end()
    return img


view.canvas.clearSelection()
pump()
a_before = card_pixels(a)
ck(a_before.width() > 100 and a_before.height() > 50,
   "the first card renders too small to judge: %dx%d" % (a_before.width(), a_before.height()))

# select both cards, then make the area around them
view.canvas.clearSelection()
a.setSelected(True)
b.setSelected(True)
pump()
dlg.box.setText("مرحلة النشر")
fr = dlg.add_frame_from_box()
pump()

node = canvasdoc.node(view.doc, fr.node_id)
ck(node is not None and node.get("type") == "frame", "the area is not a frame node: %r" % (node,))
ck(node.get("title") == "مرحلة النشر", "the area lost its title: %r" % (node,))
# the area has to hold both cards, not one of them
frect = fr.sceneBoundingRect()
ck(frect.contains(a.sceneBoundingRect()), "the area does not hold the first card")
ck(frect.contains(b.sceneBoundingRect()), "the area does not hold the second card")
ck(fr.zValue() < a.zValue() and fr.zValue() < b.zValue(), "the area is drawn over the cards")

# the cards on the area are unchanged to the pixel: it is a floor, not a cover
view.canvas.clearSelection()
pump()
a_after = card_pixels(a)
ck(a_after.size() == a_before.size(), "the card changed size when the area was made")
diff = 0
for y in range(a_before.height()):
    for x in range(a_before.width()):
        if a_before.pixel(x, y) != a_after.pixel(x, y):
            diff += 1
total = a_before.width() * a_before.height()
ck(diff == 0, "the area changed the card under it: %d of %d pixels differ" % (diff, total))

img_after = view.grab().toImage()

# the area's own border is on screen, dashed and blue-grey
edge = 0
want = QColor("#3d5273")
tl = view.mapFromScene(frect.topLeft())
br = view.mapFromScene(frect.bottomRight())
for x in range(max(tl.x(), 0), min(br.x(), img_after.width())):
    for y in (tl.y(), br.y() - 1):
        if 0 <= y < img_after.height():
            c = QColor(img_after.pixel(x, y))
            if abs(c.red() - want.red()) < 40 and abs(c.green() - want.green()) < 40:
                edge += 1
ck(edge > 100, "the area's own border is not on screen: %d border pixels" % edge)

# saved with the board, title and all
dlg.save()
pump()
saved = canvasdoc.load(path)
frames = [n for n in saved["nodes"] if n.get("type") == "frame"]
ck(len(frames) == 1 and frames[0].get("title") == "مرحلة النشر",
   "the saved board does not hold the area: %r" % (frames,))
ck(not canvasdoc.problems(saved), "the saved board has problems: %r" % (canvasdoc.problems(saved),))

# an area with no title of its own still gets a name instead of an empty label
dlg.box.setText("")
fr2 = dlg.add_frame_from_box()
pump()
ck(canvasdoc.node(view.doc, fr2.node_id).get("title"), "a nameless area was made with no title")

dlg.close()
print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
