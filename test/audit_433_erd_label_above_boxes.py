#!/usr/bin/env python3
"""Row 433: an ERD relationship label must be drawn above the table boxes, not under them.

Measured 17 Dec 19:23 on 3.92.53: the four boxes sat at zValue 1.0 and every relationship at
zValue 0.0, so a label whose midpoint falls over a box was painted under it - the frame showed
`user_id -> id` cut by the users box. The SVG carried the same order (the three labels are the
first text elements, before all eight rects), so the export is broken the same way.
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage
from zcode.erdcanvas import Edge, TableBox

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

boxes = [it for it in p.scene.items() if isinstance(it, TableBox)]
edges = [it for it in p.scene.items() if isinstance(it, Edge)]
check("the scene has the three tables", len(boxes) == 3, "boxes=%d" % len(boxes))
check("the scene has the two relationships", len(edges) == 2, "edges=%d" % len(edges))

if boxes and edges:
    top_box_z = max(b.zValue() for b in boxes)
    check("every relationship is above every box",
          all(e.zValue() > top_box_z for e in edges),
          "edge z=%r box z=%r" % ([e.zValue() for e in edges], [b.zValue() for b in boxes]))

    # the label patch is drawn at the middle of the line: 40x16 around the midpoint
    from PyQt5.QtCore import QRectF
    covered = []
    for e in edges:
        patch = e.label_rect()
        for box in boxes:
            inter = patch.intersected(box.sceneBoundingRect())
            if inter.width() > 0 and inter.height() > 0:
                covered.append((str(getattr(e, "col", "?")), round(inter.width(), 1), round(inter.height(), 1)))
    check("no label sits over a table box", not covered, "covered=%r" % (covered,))
else:
    fails.append("no items to measure")

print()
print("%d checks, %d failed" % (5, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
