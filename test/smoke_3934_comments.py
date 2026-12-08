"""Row 41: a comment sits on an item, shows as a bubble while open, and travels with the file."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtGui import QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication, QTabWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import zdraw  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def badge_pixel(item):
    img = QImage(int(item.w) + 48, int(item.h) + 48, QImage.Format_ARGB32)
    img.fill(0)
    pt = QPainter(img)
    pt.translate(item.w / 2 + 24, item.h / 2 + 24)
    item.paint(pt, None, None)
    pt.end()
    # inside the bubble, a few pixels above the shape's own top edge
    # the bubble sits above the shape's own top edge, which is at image y=24
    return img.pixelColor(int(item.w) + 19, 18)


s = zdraw.ShapeItem("rect", "خدمة")
check("a new item has no comments", s.comments == [])
check("so it shows no bubble", badge_pixel(s).alpha() == 0, str(badge_pixel(s).alpha()))

s.comments.append({"author": "zeyad", "text": "لازم نظبط الاسم", "resolved": False,
                   "ts": "2026-12-08 12:00"})
p1 = badge_pixel(s)
check("an open comment shows a bubble", p1.alpha() > 200, str(p1.alpha()))

s.comments[0]["resolved"] = True
check("a resolved one leaves no mark", badge_pixel(s).alpha() == 0, str(badge_pixel(s).alpha()))
s.comments[0]["resolved"] = False

p = zdraw.DrawPanel(lambda: None)
p.resize(1100, 700)
it = zdraw.ShapeItem("sticky", "ورقة")
p.canvas._scene.addItem(it)
it.setSelected(True)


def fake(parent, title, label, text):
    return ("جرب كده تظبط الكلام", True)


real = zdraw.QInputDialog.getMultiLineText
zdraw.QInputDialog.getMultiLineText = fake
try:
    p.add_comment_to(it)
finally:
    zdraw.QInputDialog.getMultiLineText = real
check("adding a comment through the dialog lands on the item",
      len(it.comments) == 1 and it.comments[0]["text"] == "جرب كده تظبط الكلام", str(it.comments))
check("with an author and unresolved", it.comments[0]["resolved"] is False and it.comments[0]["author"])
check("the status line says it was added", "comment" in p.status.text().lower() or "تعليق" in p.status.text(),
      p.status.text())

titles = []
for tw in p.findChildren(QTabWidget):
    titles += [tw.tabText(i) for i in range(tw.count())]
check("there is a comments tab", any("تعليقات" in t or "Comments" in t for t in titles), str(titles))

p._refresh_comments()
check("the tab lists the comment", p.cmt_list.count() == 1 and "جرب كده" in p.cmt_list.item(0).text(),
      p.cmt_list.item(0).text() if p.cmt_list.count() else "empty")

p.cmt_list.setCurrentRow(0)
p._resolve_comment()
check("resolving marks it done", it.comments[0]["resolved"] is True)
check("and the list shows it", p.cmt_list.item(0).text().startswith("✓"), p.cmt_list.item(0).text())
check("the bubble is gone once resolved", badge_pixel(it).alpha() == 0)

model = p.to_model()
p.load_model(model)
loaded = [i for i in p.items() if i.kind == "sticky"]
check("the comment survives save/load",
      len(loaded) == 1 and loaded[0].comments and loaded[0].comments[0]["text"] == "جرب كده تظبط الكلام"
      and loaded[0].comments[0]["resolved"] is True, str(loaded[0].comments if loaded else "no sticky"))
p.close()

n = zdraw.ShapeItem("rect", "box")
img = QImage(int(n.w) + 8, int(n.h) + 8, QImage.Format_ARGB32)
img.fill(0)
pt = QPainter(img)
pt.translate(n.w / 2 + 4, n.h / 2 + 4)
n.paint(pt, None, None)
pt.end()
check("a plain node is still translucent", img.pixelColor(int(n.w / 2) + 4, int(n.h / 2) + 4).alpha() < 200)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
