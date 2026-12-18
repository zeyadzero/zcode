"""Row 434: the ERD export covers every item, not only the boxes.

Measured 17 Dec 19:26 on a four-table schema: the scene ran x -20..300 while the export
carried viewBox 10 10 260 468 - 30 units clipped from each side - because the export rect
was the union of the boxes plus a margin, and a relationship label stood outside the boxes.

  a  the export rect contains everything the scene draws
  b  a label standing outside the boxes is inside the export rect (the case that was clipped)

    xvfb-run -a python3 test/smoke_434_erd_export_bounds.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_434_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QGraphicsRectItem          # noqa: E402
from PyQt5.QtCore import QRectF                                      # noqa: E402

app = QApplication([])
from zcode.erdcanvas import ErdScene                                 # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


sc = ErdScene()
box = QGraphicsRectItem(QRectF(0, 0, 200, 300))       # the boxes: x 0..200, y 0..300
sc.addItem(box)
label = QGraphicsRectItem(QRectF(-20, -8, 60, 16))    # a label standing left of every box
sc.addItem(label)

rect = sc._target_rect()
items = sc.itemsBoundingRect()
ck(rect.contains(items), "a  the export rect contains everything the scene draws",
   "rect %.0f,%.0f %.0fx%.0f · items %.0f,%.0f %.0fx%.0f"
   % (rect.x(), rect.y(), rect.width(), rect.height(),
      items.x(), items.y(), items.width(), items.height()))
ck(rect.contains(label.sceneBoundingRect()), "b  the outside label is inside the export rect",
   "label x %.0f..%.0f, rect x %.0f..%.0f"
   % (label.sceneBoundingRect().left(), label.sceneBoundingRect().right(),
      rect.left(), rect.right()))

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
