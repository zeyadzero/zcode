"""Row 441 -- the relationship label must not hide the relationship's line.

Row 437 put the label on top of every line with a patch in the board colour, which made the words
readable and, on a short gap, hid almost the whole line: the relationship showed as text with two
stubs. The label now sits beside the line. This measures the pixels: along the straight stretch
between the two boxes, at least 60% of the samples must be line, not board.

Run: xvfb-run -a python3 test/audit_441_erd_label_beside_the_line.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QRectF  # noqa: E402
from PyQt5.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import erdcanvas  # noqa: E402
from zcode.erddiagram import ErdDslPage  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%-64s %s  %s" % (name, "OK  " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


SCHEMA = """Table orgs {
  id integer [pk, increment]
  name varchar(120) [not null]
}

Table users {
  id integer [pk]
  email varchar(255) [not null, unique]
  org_id integer [ref: > orgs.id]
}

Table orders {
  id integer [pk]
  user_id integer [ref: > users.id]
  total numeric(10,2)
  status varchar(20)
}
"""

page = ErdDslPage()   # the tab the video scene uses: text in, diagram out
page.resize(1200, 800)
page.text.setPlainText(SCHEMA)
page.draw()
app.processEvents()

scene = page.scene
check("441 the diagram drew the three boxes", len(getattr(scene, "boxes", {})) == 3,
      "%d boxes" % len(getattr(scene, "boxes", {})))
edges = getattr(scene, "edges", [])
check("441 it drew both relationships", len(edges) == 2, "%d edges" % len(edges))

for e in edges:
    a, b = e._ends()
    sc = scene.sceneRect()
    scale = 2.0
    img = QImage(int(sc.width() * scale) + 4, int(sc.height() * scale) + 4, QImage.Format_RGB32)
    img.fill(QColor(erdcanvas._pal()["bg"]))
    p = QPainter(img)
    scene.render(p, QRectF(0, 0, img.width(), img.height()), QRectF(sc))
    p.end()

    bg = QColor(erdcanvas._pal()["bg"]).rgb() & 0xFFFFFF
    total = 0
    seen = 0
    N = 200
    for i in range(N + 1):
        t = i / float(N)
        pt = a + (b - a) * t
        x = int((pt.x() - sc.left()) * scale)
        y = int((pt.y() - sc.top()) * scale)
        if not (0 <= x < img.width() and 0 <= y < img.height()):
            continue
        total += 1
        if (img.pixel(x, y) & 0xFFFFFF) != bg:
            seen += 1
    # the sharper check: the line must not pass THROUGH the label's own rectangle
    lab = e.label_rect()
    inside = 0
    for i in range(N + 1):
        t = i / float(N)
        pt = a + (b - a) * t
        if lab.adjusted(1, 1, -1, -1).contains(pt):
            inside += 1
    check("441 the line does not pass through the label", inside == 0,
          "%d of %d samples inside the label" % (inside, N + 1))

    ratio = seen / float(total or 1)
    check("441 at least 60% of the line between the boxes is visible", ratio >= 0.60,
          "%.0f%% visible (%d/%d samples)" % (ratio * 100, seen, total))

print("\n%s" % ("FAILED: %d" % len(fails) if fails else "all checks passed"))
sys.exit(1 if fails else 0)
