"""Row 227: a find match that is off the pane is scrolled to, and drawn there.

Measured inside the real dialog: the horizontal bar's value, where the current
match's box lands in the viewport, and whether the frame actually shows a filled
highlight at that box. Walking to a match far along a long line is the case that
was never measured on its own.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.srcdir import SourceViewDialog, MARGIN
from zcode.theme import qss, set_root_qss

fails = []
ran = [0]


def check(name, ok, extra=""):
    ran[0] += 1
    if not ok:
        fails.append("%s %s" % (name, extra))


LINE = "- " + "needle " * 60          # 60 matches on one line, far wider than the pane
TEXT = "\n".join(["- سطر عربي", LINE, "- آخر سطر"]) + "\n"

dlg = SourceViewDialog(TEXT)
set_root_qss(dlg, qss())
dlg.resize(760, 420); dlg.move(0, 0); dlg.show()
QApplication.setActiveWindow(dlg); dlg.raise_(); dlg.activateWindow()
QTest.qWaitForWindowActive(dlg, 1500)
v, scroll = dlg.view, dlg.scroll
v.setFocus(); QTest.qWait(200)
hbar = scroll.horizontalScrollBar()
vp = scroll.viewport()
fm = v.fontMetrics()


def in_viewport(pt):
    return v.mapTo(vp, pt)


def box_in_viewport():
    boxes = v.match_boxes()
    if not boxes:
        return None
    r = boxes[0]
    return in_viewport(r.center().toPoint())


# ---- find every match and land on the first ---------------------------
dlg.open_find()
dlg.field.setText("needle")
QTest.qWait(300)
print("matches: %d | hbar 0..%d | viewport %d" % (len(v.matches()), hbar.maximum(), vp.width()))
check("every needle is found", len(v.matches()) == 60, str(len(v.matches())))
check("the line is wider than the pane", hbar.maximum() > 0, str(hbar.maximum()))
first = box_in_viewport()
check("the first match is in sight when the search starts",
      first is not None and 0 <= first.x() <= vp.width(), str(first))

# ---- walk forward to a match that starts off the pane ------------------
for _ in range(25):
    v.goto_match(forward=True)
QTest.qWait(400)
cur = box_in_viewport()
print("match %d of 60: box centre in the viewport at x=%s, hbar value=%d"
      % (v.matches().index(v.current_match()) + 1, cur.x() if cur else None, hbar.value()))
check("the pane scrolled sideways to the match", hbar.value() > 0, str(hbar.value()))
check("the current match is inside the pane", cur is not None and 0 <= cur.x() <= vp.width(),
      str(cur))
first_after = in_viewport(v._boxes_for(*v.matches()[0])[0].center().toPoint())
check("the first match is now off the pane, so this is not a jump to the top",
      first_after.x() < 0, str(first_after.x()))

# ---- the frame shows the highlight at the current match ----------------
# A note on the measure, kept here so nobody puts the first version back: it read
# the background from a coordinate outside the image, got black back, and every
# pixel then "differed" from it — the box scored 100% while the plain text beside
# it also scored high. A check that measures everything as perfect is worse than a
# failing one. The measure is now the box's mean lightness against the text beside
# it, plus the share of pixels lifted above that text.
img = vp.grab().toImage()
r = v.match_boxes()[0]
tl = in_viewport(r.topLeft().toPoint())
x0, x1 = tl.x(), tl.x() + int(r.width())
y0, y1 = tl.y(), tl.y() + int(r.height())
bg = QColor(img.pixel(max(0, x0 - 30), int((y0 + y1) / 2))).lightness()


def stats(xa, xb):
    """Mean lightness and the share sitting on the most common lightness."""
    vals = [QColor(img.pixel(x, y)).lightness()
            for y in range(max(0, y0), min(img.height(), y1))
            for x in range(max(0, xa), min(img.width(), xb))]
    if not vals:
        return 0.0, 0.0
    mean = sum(vals) / float(len(vals))
    mode = max(set(vals), key=vals.count)
    flat = sum(1 for v in vals if abs(v - mode) <= 2) / float(len(vals))
    return mean, flat


inside_mean, inside_flat = stats(x0, x1)
outside_mean, outside_flat = stats(x0 - 100, x0 - 60)
print("box %d..%d x %d..%d: mean lightness %.1f (flat %.0f%%), 60..100px to its left %.1f (flat %.0f%%)"
      % (x0, x1, y0, y1, inside_mean, inside_flat * 100, outside_mean, outside_flat * 100))
check("the match's box is tinted against the text beside it",
      abs(inside_mean - outside_mean) >= 5, "%.1f vs %.1f" % (inside_mean, outside_mean))
lifted = sum(1 for y in range(max(0, y0), min(img.height(), y1))
             for x in range(max(0, x0), min(img.width(), x1))
             if QColor(img.pixel(x, y)).lightness() > outside_mean + 10)
tot = max(1, (min(img.height(), y1) - max(0, y0)) * (min(img.width(), x1) - max(0, x0)))
print("pixels in the box lifted above the text beside it: %.0f%%" % (100.0 * lifted / tot))
check("the whole box is lifted, not only the letters in it", lifted / float(tot) > 0.9,
      "%.0f%%" % (100.0 * lifted / tot))

# ---- walking back to the first match scrolls back ----------------------
steps = len(v.matches()) - v.matches().index(v.current_match())
for _ in range(steps):
    v.goto_match(forward=True)
QTest.qWait(400)
check("wrapping round lands back on the first match",
      v.matches().index(v.current_match()) == 0,
      str(v.matches().index(v.current_match())))
back = box_in_viewport()
check("and the pane scrolls back to it", back is not None and 0 <= back.x() <= vp.width(),
      str(back))

print("smoke_3984_find_offscreen: %d checks, %d failed" % (ran[0], len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
