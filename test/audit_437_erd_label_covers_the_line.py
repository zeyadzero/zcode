#!/usr/bin/env python3
"""Row 437: the relationship line must not run through its own label's text.

Owner, 17 Dec 20:17, on the 4x crop of the ERD frame: `org_id -> id` and `user_id -> id` had the
orange line drawn through the words - readable only by squinting. The label needs a patch in the
board colour behind it (or a gap in the line) so the line stops where the words start.

The check reads pixels: inside the label's own box, no pixel may carry the line's colour.
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtCore import QRectF
app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage
from zcode.erdcanvas import Edge, TableBox, _pal

DSL = """Table orgs {
  id integer [pk]
  name varchar(120)
}

Table users {
  id integer [pk]
  email varchar(255)
  org_id integer [ref: > orgs.id]
}

Table orders {
  id integer [pk]
  user_id integer [ref: > users.id]
  total numeric(10,2)
  status varchar(20)
}
"""

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

p = ErdDslPage()
p.text.setPlainText(DSL)
p.draw()
for _ in range(5):
    app.processEvents()
sc = p.scene
edges = [it for it in sc.items() if isinstance(it, Edge)]
boxes = [it for it in sc.items() if isinstance(it, TableBox)]
check("the scene has the two relationships", len(edges) == 2, "edges=%d" % len(edges))

rect = sc.itemsBoundingRect().adjusted(-10, -10, 10, 10)
img = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
img.fill(_pal()["bg"])
painter = QPainter(img)
painter.setRenderHint(QPainter.Antialiasing)
sc.render(painter, QRectF(0, 0, img.width(), img.height()), rect)
painter.end()

line = _pal()["hi"]
def near(c, ref, tol=40):
    return abs(c.red() - ref.red()) < tol and abs(c.green() - ref.green()) < tol \
        and abs(c.blue() - ref.blue()) < tol

def render(with_text):
    """The board as painted, with or without the label text (the patch is drawn either way)."""
    saved = [(e, e.label, e.label()) for e in edges]
    if not with_text:
        # blank of the same length: the patch keeps its real size (an empty string shrank it to
        # 10px and the line showed through the rest - measured 17 Dec 20:20)
        for e, _fn, txt in saved:
            e.label = lambda t=txt: " " * len(t)
    try:
        img = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
        img.fill(_pal()["bg"])
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        sc.render(painter, QRectF(0, 0, img.width(), img.height()), rect)
        painter.end()
        return img
    finally:
        for e, fn, _txt in saved:
            e.label = fn

img1 = render(True)      # normal
img2 = render(False)     # same board, label text removed: whatever the line shows here is the line

bad = []
checked = 0
for e in edges:
    r = e.label_rect()
    a, b = e.drawn_ends()
    for i in range(401):                       # walk this edge's own line
        t = i / 400.0
        pt = a + (b - a) * t
        if not r.adjusted(2, 2, -2, -2).contains(pt):
            continue
        # a box behind the label is row 433's business; here the question is the line only.
        # (the accent colour is used by the line, by the label text and by a box title band)
        if any(bx.sceneBoundingRect().contains(pt) for bx in boxes):
            continue
        x = int(pt.x() - rect.left()); y = int(pt.y() - rect.top())
        if 0 <= x < img2.width() and 0 <= y < img2.height():
            checked += 1
            if near(img2.pixelColor(x, y), line):
                bad.append((e.col, x, y))
# Row 441 moved the label BESIDE the line, so zero samples inside is the good outcome now: the
# line never reaches the words at all. When it does (a layout that leaves no room), the patch
# below still has to stop it showing through the text.
check("the line either misses its label or is covered by its patch", checked == 0 or checked >= 5,
      "samples inside=%d" % checked)
check("no line shows through its own label patch", not bad,
      "line pixels inside=%d e.g. %r (ZC437_NOPATCH=1 draws without the patch)" % (len(bad), bad[:3]))

# the words are still there: the normal render must differ from the one without text
diff = sum(1 for x in range(0, img1.width(), 3) for y in range(0, img1.height(), 3)
           if img1.pixel(x, y) != img2.pixel(x, y))
check("the label text is painted", diff > 60, "pixels that changed with the text=%d" % diff)

print()
print("%d checks, %d failed" % (4, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
