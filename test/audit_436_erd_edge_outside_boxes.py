#!/usr/bin/env python3
"""Row 436: a relationship line must not run across a table's own rows.

Measured 17 Dec 20:09 in the ERD frame at 4x: the orange line entered the `users` box and cut
`PK id integer` before leaving it, because the line was drawn from the middle of a row to the
middle of another row. A relationship is drawn between tables, so it starts where it leaves the
box. `ZC436_OLD=1` draws with the old ends (`_ends`), which is the red for this check.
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
OLD = os.environ.get("ZC436_OLD") == "1"
SAMPLES = 200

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
boxes = [it for it in sc.items() if isinstance(it, TableBox)]
edges = [it for it in sc.items() if isinstance(it, Edge)]
check("the scene has the three tables", len(boxes) == 3, "boxes=%d" % len(boxes))
check("the scene has the two relationships", len(edges) == 2, "edges=%d" % len(edges))

inside = []
sampled = 0
for e in edges:
    a, b = e._ends() if OLD else e.drawn_ends()
    for i in range(SAMPLES + 1):
        t = i / float(SAMPLES)
        pt = a + (b - a) * t
        sampled += 1
        for box in boxes:
            r = box.sceneBoundingRect().adjusted(0.5, 0.5, -0.5, -0.5)
            if r.contains(pt):
                inside.append((e.col, round(pt.x(), 1), round(pt.y(), 1)))
                break
check("every point of the line is outside every table box", not inside,
      "points inside=%d of %d, e.g. %r" % (len(inside), sampled, inside[:3]))
check("the line was sampled along its whole length", sampled == (SAMPLES + 1) * len(edges),
      "sampled=%d" % sampled)

# the line still has to reach both tables: an end that stops short would pass the check above.
# "on the border" is measured as "not well inside the box", which the old row-centre ends fail.
on_border = 0
for e in edges:
    a, b = e._ends() if OLD else e.drawn_ends()
    for end, box in ((a, e.src), (b, e.dst)):
        r = box.sceneBoundingRect().adjusted(2, 2, -2, -2)
        if not r.contains(end):
            on_border += 1
check("each line end sits on a box border, not inside it", on_border == 2 * len(edges),
      "on a border=%d of %d" % (on_border, 2 * len(edges)))

print()
print("%d checks, %d failed" % (5, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
