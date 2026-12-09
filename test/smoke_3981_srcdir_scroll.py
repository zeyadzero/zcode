"""Row 227: scrolling in the drawn source, with the caret always in sight.

Long text: 60 lines in a 420px window. Every position claim is checked against
the scroll area's own viewport, and the last part of the test reads the frame.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint, QPointF
from PyQt5.QtGui import QWheelEvent
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.srcdir import SourceViewDialog
from zcode.theme import qss, set_root_qss

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

LINES = ["- سطر عربي رقم %d" % i if i % 2 else "- line number %d" % i for i in range(60)]
TEXT = "\n".join(LINES) + "\n"
dlg = SourceViewDialog(TEXT)
set_root_qss(dlg, qss())
dlg.resize(760, 420); dlg.move(0, 0); dlg.show()
QTest.qWaitForWindowActive(dlg, 1500)
v, scroll = dlg.view, dlg.scroll
v.activateWindow(); v.setFocus(); QTest.qWait(200)
bar = scroll.verticalScrollBar()
fm = v.fontMetrics()

def in_viewport(pos):
    """Where a text position lands inside the visible part, in viewport pixels."""
    return v.mapTo(scroll.viewport(), v.pos_to_point(pos).toPoint())

check("the text is taller than the window", bar.maximum() > 0,
      "range 0..%d" % bar.maximum())
check("the view starts at the top", bar.value() == 0, str(bar.value()))
check("the first line is visible at the start", 0 <= in_viewport(0).y() <= scroll.viewport().height(),
      str(in_viewport(0).y()))

# ---- ctrl+end goes to the end and brings it into sight --------------
v.set_caret(0); QTest.qWait(80)
QTest.keyClick(v, Qt.Key_End, Qt.ControlModifier)
QTest.qWait(150)
check("ctrl+end puts the caret at the end of the text", v.caret() == len(TEXT), str(v.caret()))
check("the window scrolled down to follow it", bar.value() > 0, str(bar.value()))
y_end = in_viewport(v.caret()).y()
check("the caret at the end is inside the visible part",
      0 <= y_end <= scroll.viewport().height(), "%d of %d" % (y_end, scroll.viewport().height()))
check("the first line is now out of sight", in_viewport(0).y() < 0, str(in_viewport(0).y()))

# ---- page up moves a page and keeps the caret visible ---------------
before = v.caret()
QTest.keyClick(v, Qt.Key_PageUp)
QTest.qWait(150)
check("page up moves the caret up", v.caret() < before, "%d -> %d" % (before, v.caret()))
check("page up moves about one window of lines",
      before - v.caret() >= 10, "%d characters back" % (before - v.caret()))
check("the caret is still inside the visible part",
      0 <= in_viewport(v.caret()).y() <= scroll.viewport().height(),
      str(in_viewport(v.caret()).y()))

# ---- the wheel scrolls ---------------------------------------------
start = bar.value()
try:
    ev = QWheelEvent(QPointF(100, 100), QPointF(100, 100), QPoint(0, 0), QPoint(0, -120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
except TypeError:
    ev = QWheelEvent(QPointF(100, 100), QPoint(0, -120), Qt.NoButton, Qt.NoModifier)
QApplication.sendEvent(scroll.viewport(), ev)
QTest.qWait(150)
check("the mouse wheel scrolls the source", bar.value() != start, "%d -> %d" % (start, bar.value()))

# ---- home and end still work inside a line -------------------------
row_start = TEXT.index("\n") + 1          # the start of the second line
v.set_caret(row_start + 3); QTest.qWait(80)
QTest.keyClick(v, Qt.Key_End); QTest.qWait(80)
check("end goes to the end of the line", v.caret() > row_start, "%d -> %d" % (row_start, v.caret()))
QTest.keyClick(v, Qt.Key_Home); QTest.qWait(80)
check("home comes back to its start", v.caret() == row_start, str(v.caret()))

# ---- the frame: the top of the text is gone, the bottom is there ----
v.set_caret(0); QTest.qWait(100)
top = scroll.viewport().grab().toImage()
QTest.keyClick(v, Qt.Key_End, Qt.ControlModifier); QTest.qWait(200)
bottom = scroll.viewport().grab().toImage()
check("scrolling changes what is drawn", top != bottom)
def ink_rows(img, y0, y1):
    return [y for y in range(y0, y1)
            if any(img.pixelColor(x, y).lightness() < 130 for x in range(1, img.width() - 1))]
h = scroll.viewport().height()
check("the top row has ink at the start", bool(ink_rows(top, 0, fm.height())))
# at the very bottom the window shows the end of the text, so the last ink row
# must sit within one line of the bottom edge
last_ink = max(ink_rows(bottom, 0, h)) if ink_rows(bottom, 0, h) else None
check("the last line of the text sits at the bottom of the window at the end",
      last_ink is not None and last_ink > h - 2 * fm.height(),
      "last ink row %s of %d" % (last_ink, h))
check("the last row has ink at the end", bool(ink_rows(bottom, h - fm.height(), h)))

print("smoke_3981_srcdir_scroll: 16 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
