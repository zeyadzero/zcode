"""Row 40 / option (ب): in the drawn page an Arabic list item puts its marker on
the right and an English item keeps its marker on the left.

Measured in pixels off a real screen grab: for each line the test finds the ink
columns and checks which end the marker sits on. It fails if the order flips.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication, QTextBrowser
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
from zcode import notepreview
from zcode.mdvault import Vault

fails, ran = [], [0]
def check(name, ok, extra=""):
    ran[0] += 1
    if not ok:
        fails.append("%s %s" % (name, extra))

root = tempfile.mkdtemp(prefix="prev-rtl-")
body = "# عنوان عربي\n\n- نقطة أولى\n- نقطة تانية\n\n- item one\n- item two\n"
open(os.path.join(root, "n.md"), "w", encoding="utf-8").write(body)
v = Vault(root)
html = notepreview.render(v, "n.md")

W, H = 700, 400
b = QTextBrowser(); b.resize(W, H); b.move(0, 0); b.show()
b.setHtml("<style>%s</style>%s" % (notepreview.stylesheet(True), html))
b.setLayoutDirection(Qt.RightToLeft)
app.processEvents()
# grab the widget itself, not the screen: a screen grab on a headless root window
# comes back as one black rectangle, and every row then reads as a single run of
# ink from edge to edge - which is what made this test fail with x=697 for
# everything, Arabic and English alike.
img = b.viewport().grab().toImage()
ox, oy = 0, 0

def runs(y0, y1):
    out, inside, start = [], False, 0
    for x in range(2, img.width() - 2):
        ink = any(img.pixelColor(x, y).lightness() < 120 for y in range(y0, y1))
        if ink and not inside:
            inside, start = True, x
        elif not ink and inside:
            inside = False
            out.append((start, x - 1))
    if inside:
        out.append((start, img.width() - 3))
    return out

layout = b.document().documentLayout()
blk = b.document().begin()
seen = {}
while blk.isValid():
    t = blk.text().strip()
    for name in ("عنوان عربي", "نقطة أولى", "نقطة تانية", "item one", "item two"):
        if name in t and name not in seen:
            r = layout.blockBoundingRect(blk)
            y0, y1 = oy + int(r.top()), oy + int(r.bottom())
            seen[name] = runs(y0, y1)
    blk = blk.next()

# the pixels alone do not pin the decision: the Arabic bullet keeps its marker on
# the right even when the paragraph loses dir=rtl (measured), so the rendered
# markup is checked too - that is the thing the pixels are supposed to follow.
_ar_line = [l for l in html.splitlines() if "نقطة أولى" in l]
_en_line = [l for l in html.splitlines() if "item one" in l]
check("the Arabic bullet is rendered right to left",
      bool(_ar_line) and "dir=rtl" in _ar_line[0], (_ar_line[0][:80] if _ar_line else "missing"))
check("the English bullet is not",
      bool(_en_line) and "dir=rtl" not in _en_line[0], (_en_line[0][:80] if _en_line else "missing"))


def marker_is_right(rr):
    return len(rr) >= 2 and (rr[-1][1] - rr[-1][0]) <= 8 and rr[-1][1] > img.width() - 40

def marker_is_left(rr):
    return len(rr) >= 2 and (rr[0][1] - rr[0][0]) <= 8 and rr[0][0] < 40

for name in ("نقطة أولى", "نقطة تانية"):
    check("Arabic item drawn: " + name, name in seen)
    if name in seen:
        print(name, seen[name][:6], "rightmost", seen[name][-1] if seen[name] else None)
        check("Arabic marker sits at the right: " + name, marker_is_right(seen[name]), str(seen[name][:6]))
for name in ("item one", "item two"):
    check("English item drawn: " + name, name in seen)
    if name in seen:
        print(name, seen[name][:6], "leftmost", seen[name][0] if seen[name] else None)
        check("English marker stays at the left: " + name, marker_is_left(seen[name]), str(seen[name][:6]))

# the Arabic heading is right-aligned, the English one is not drawn here
print("smoke_3974_preview_rtl_items: %d checks, %d failed" % (ran[0], len(fails)))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
