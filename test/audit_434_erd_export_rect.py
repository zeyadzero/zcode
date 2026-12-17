#!/usr/bin/env python3
"""Row 434: the ERD export must cover every item, not only the boxes.

Measured 17 Dec 19:26 on 3.92.53: `_target_rect()` united `boxes.values()` and added 30px, so a
relationship label further than 30px from the boxes was cut. On a four-table schema the scene
ran x -20..300 (320 wide) while the SVG carried viewBox="10 10 260 468" and the PNG was
520x936 - 30 units cut from the left and 30 from the right, with zero items outside the scene
rect. The export clipped content; the drawing was fine.
"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QImage
app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage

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
items = sc.items()
check("the scene has items to export", len(items) >= 5, "items=%d" % len(items))

target = sc._target_rect()
every = sc.itemsBoundingRect()
check("the export rect holds every item",
      target.contains(every),
      "target=(%s,%s,%s,%s) items=(%s,%s,%s,%s)" % (round(target.left(), 1), round(target.top(), 1),
                                                    round(target.right(), 1), round(target.bottom(), 1),
                                                    round(every.left(), 1), round(every.top(), 1),
                                                    round(every.right(), 1), round(every.bottom(), 1)))
outside = [it for it in items if not target.contains(it.sceneBoundingRect())]
check("no item falls outside the export rect", not outside, "outside=%d" % len(outside))

# the image the user gets: every item's own coordinates must land inside its pixels
png = os.path.join(tempfile.mkdtemp(prefix="zc434_"), "erd.png")
sc.export_png(png, scale=2)
img = QImage(png)
W, H = img.width(), img.height()
check("the PNG was written", W > 0 and H > 0, "size=%dx%d" % (W, H))
check("the PNG is the export rect at scale 2",
      (W, H) == (int(target.width() * 2), int(target.height() * 2)),
      "png=%dx%d rect=%sx%s" % (W, H, round(target.width() * 2, 1), round(target.height() * 2, 1)))

mapped_out = []
for it in items:
    r = it.sceneBoundingRect()
    x0 = (r.left() - target.left()) * 2
    x1 = (r.right() - target.left()) * 2
    y0 = (r.top() - target.top()) * 2
    y1 = (r.bottom() - target.top()) * 2
    if x0 < -0.5 or y0 < -0.5 or x1 > W + 0.5 or y1 > H + 0.5:
        mapped_out.append((round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1)))
check("every item maps inside the image pixels", not mapped_out, "outside=%r" % (mapped_out[:3],))

# the boxes-only rect is what the old code used: the fix has to be bigger than it
boxes_only = None
for b in getattr(sc, "boxes", {}).values():
    boxes_only = b.sceneBoundingRect() if boxes_only is None else boxes_only.united(b.sceneBoundingRect())
if boxes_only is not None:
    old = boxes_only.adjusted(-30, -30, 30, 30)
    check("the export rect grew past the boxes-only rect", target.width() > old.width() + 1,
          "old w=%s new w=%s" % (round(old.width(), 1), round(target.width(), 1)))
else:
    fails.append("no boxes to compare")

print()
print("%d checks, %d failed" % (8, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
