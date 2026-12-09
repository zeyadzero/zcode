"""Row 227: a line longer than the pane scrolls sideways and the caret stays in sight.

Every claim is measured inside the real dialog, on the widget that is on screen:
the content width against the line's own natural text width, the horizontal bar's
range, and where a text position lands inside the viewport. The frame part reads
one row that carries a single block of ink, so a change in where the text is
drawn fails the test instead of passing on a coordinate.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint, QPointF
from PyQt5.QtGui import QWheelEvent, QTextLayout, QTextOption, QColor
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

LONG_EN = "- " + "abcdefghij" * 40           # 402 characters, one line
LONG_AR = "- " + "نص عربي طويل جدا " * 18     # 325 characters, right to left
TARGET = " " * 60 + "TARGET"                 # one small block of ink, 60 spaces in
ROWS = [LONG_EN, "- سطر قصير", LONG_AR, TARGET, "- short line", "- آخر سطر"]
TARGET_ROW = 3
TEXT = "\n".join(ROWS) + "\n"

dlg = SourceViewDialog(TEXT)
set_root_qss(dlg, qss())
dlg.resize(760, 420); dlg.move(0, 0); dlg.show()
QTest.qWaitForWindowActive(dlg, 1500)
v, scroll = dlg.view, dlg.scroll
v.activateWindow(); v.setFocus(); QTest.qWait(200)
hbar, vbar = scroll.horizontalScrollBar(), scroll.verticalScrollBar()
vp = scroll.viewport()
fm = v.fontMetrics()


def natural(raw):
    """The width the line asks for, measured with the widget's own font."""
    lay = QTextLayout(raw, v.font())
    opt = QTextOption(); opt.setWrapMode(QTextOption.NoWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    ln = lay.createLine()
    if ln.isValid():
        ln.setLineWidth(10 ** 6)
    lay.endLayout()
    return lay.lineAt(0).naturalTextWidth()


def in_viewport(pos):
    """Where a text position lands inside the visible part, in viewport pixels."""
    return v.mapTo(vp, v.pos_to_point(pos).toPoint())


widest = max(natural(r) for r in ROWS)
want_w = widest + 2 * MARGIN
print("longest line natural width %.1f, content width %d, viewport %d, hbar 0..%d"
      % (widest, v.minimumWidth(), vp.width(), hbar.maximum()))

check("a long line makes the source wider than the pane", hbar.maximum() > 0,
      "range 0..%d" % hbar.maximum())
check("the widget asks for its longest line plus the two margins",
      v.minimumWidth() == int(want_w) + (1 if want_w % 1 else 0),
      "%d vs %.1f" % (v.minimumWidth(), want_w))

# ---- at the left end the tail of the long line is off the pane -------
check("the view starts at the left end", hbar.value() == 0, str(hbar.value()))
check("the first line starts inside the pane", 0 <= in_viewport(0).x() <= vp.width(),
      str(in_viewport(0).x()))
tail_x = in_viewport(len(LONG_EN)).x()
check("the end of the long line is past the right edge", tail_x > vp.width(),
      "%d of %d" % (tail_x, vp.width()))

# ---- the end of the long line comes into the pane ---------------------
v.set_caret(0); QTest.qWait(80)
QTest.keyClick(v, Qt.Key_End)
QTest.qWait(250)
check("end goes to the end of the long line", v.caret() == len(LONG_EN), str(v.caret()))
check("the pane scrolled sideways to follow it", hbar.value() > 0, str(hbar.value()))
line_end_x = in_viewport(v.caret()).x()
check("the end of the long line is inside the visible part", 0 <= line_end_x <= vp.width(),
      "%d of %d" % (line_end_x, vp.width()))
check("the start of the text is now off the left edge", in_viewport(0).x() < 0,
      str(in_viewport(0).x()))

# ---- home on that line comes back ------------------------------------
QTest.keyClick(v, Qt.Key_Home)
QTest.qWait(250)
check("home comes back to the start of the line", v.caret() == 0, str(v.caret()))
check("and the pane follows it back", hbar.value() == 0, str(hbar.value()))

# ---- the long Arabic line: its start is reachable by scrolling --------
ar_start = TEXT.index(LONG_AR)
ar_end = ar_start + len(LONG_AR)
QTest.keyClick(v, Qt.Key_Home, Qt.ControlModifier)
QTest.qWait(250)
start_x_at_left = in_viewport(ar_start).x()
check("a right-to-left line starts off the right edge at the left end",
      start_x_at_left > vp.width(), "%d of %d" % (start_x_at_left, vp.width()))
hbar.setValue(hbar.maximum()); QTest.qWait(250)
start_x_at_right = in_viewport(ar_start).x()
check("scrolling right brings the start of the Arabic line into the pane",
      0 <= start_x_at_right <= vp.width(), "%d of %d" % (start_x_at_right, vp.width()))
check("and its end is then off the left edge", in_viewport(ar_end).x() < 0,
      str(in_viewport(ar_end).x()))

# ---- shift+wheel scrolls sideways, not up and down -------------------
hbar.setValue(0); QTest.qWait(150)
v_before, h_before = vbar.value(), hbar.value()


def wheel(mods, dy=-120):
    try:
        ev = QWheelEvent(QPointF(100, 100), QPointF(100, 100), QPoint(0, 0), QPoint(0, dy),
                         Qt.NoButton, mods, Qt.NoScrollPhase, False)
    except TypeError:
        ev = QWheelEvent(QPointF(100, 100), QPoint(0, dy), Qt.NoButton, mods)
    QApplication.sendEvent(vp, ev)


wheel(Qt.ShiftModifier)
QTest.qWait(250)
check("shift+wheel moves the source sideways", hbar.value() != h_before,
      "%d -> %d" % (h_before, hbar.value()))
check("shift+wheel leaves the vertical position alone", vbar.value() == v_before,
      "%d -> %d" % (v_before, vbar.value()))

# ---- the frame: the target block moves by the scroll distance --------
def ink_bbox(img, row):
    """The columns that carry ink on one row, against that row's own background.

    The theme can be light or dark, so ink is whatever differs from the row's most
    common lightness by a wide margin. A fixed threshold measured the whole pane
    on this theme and reported ink from edge to edge, which hid every movement.
    """
    y0 = MARGIN + row * fm.height()
    band = [(x, y) for y in range(y0, y0 + fm.height()) for x in range(img.width())]
    ls = sorted(QColor(img.pixel(x, y)).lightness() for x, y in band)
    bg = ls[len(ls) // 2]
    xs = [x for x, y in band if abs(QColor(img.pixel(x, y)).lightness() - bg) > 60]
    return (min(xs), max(xs)) if xs else (None, None)


STEP = 150
hbar.setValue(0); QTest.qWait(300)
img0 = vp.grab().toImage()
b0 = ink_bbox(img0, TARGET_ROW)
hbar.setValue(STEP); QTest.qWait(300)
img1 = vp.grab().toImage()
b1 = ink_bbox(img1, TARGET_ROW)
print("target block: at 0 ink %s, at %d ink %s" % (b0, STEP, b1))
check("scrolling sideways changes the frame", img0 != img1)
check("the target row has one block of ink in both frames",
      b0[0] is not None and b1[0] is not None and (b0[1] - b0[0]) < 120 and (b1[1] - b1[0]) < 120,
      "%s %s" % (b0, b1))
if b0[0] is not None and b1[0] is not None:
    moved = b0[0] - b1[0]
    print("ink left edge %d -> %d, moved %d for a scroll of %d" % (b0[0], b1[0], moved, STEP))
    check("the drawn text moved left by the scroll distance", abs(moved - STEP) <= 4,
          "moved %d for %d" % (moved, STEP))

# ---- opening on a wide text puts the caret in sight -----------------
ar_first = "- " + "نص عربي طويل جدا " * 18 + "\n- " + "abcdefghij" * 40 + "\n"
wide = SourceViewDialog(ar_first)
set_root_qss(wide, qss())
wide.resize(760, 420); wide.show()
QTest.qWaitForWindowActive(wide, 1500)
QTest.qWait(300)
wvp = wide.scroll.viewport()
wpt = wide.view.mapTo(wvp, wide.view.pos_to_point(0).toPoint())
print("opened on a wide text: hbar value=%d max=%d, caret at x=%d of %d"
      % (wide.scroll.horizontalScrollBar().value(),
         wide.scroll.horizontalScrollBar().maximum(), wpt.x(), wvp.width()))
check("the caret is in sight as soon as a wide text opens",
      0 <= wpt.x() <= wvp.width(), "%d of %d" % (wpt.x(), wvp.width()))
wide.close()

# ---- a short text asks for no horizontal bar at all ------------------
short = SourceViewDialog("- سطر\n- line\n")
set_root_qss(short, qss())
short.resize(760, 420); short.show()
QTest.qWaitForWindowActive(short, 1200)
check("a short text has no sideways scroll range",
      short.scroll.horizontalScrollBar().maximum() == 0,
      str(short.scroll.horizontalScrollBar().maximum()))
short.close()

print("smoke_3982_srcdir_hscroll: %d checks, %d failed" % (ran[0], len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
