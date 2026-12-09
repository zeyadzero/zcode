"""Row 227: caret, click, keyboard, selection and copy in the drawn source.

Measured: the caret position is checked as a character index AND as the point on
screen, so a caret that is in the right index but drawn at the wrong end fails.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint, QPointF
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode import srcdir

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

TEXT = "- نقطة أولى\n- item one\n- 123\n"
v = srcdir.SourceDirView(TEXT)
v.resize(600, 120); v.move(0, 0); v.show()
QTest.qWaitForWindowActive(v, 1500)
v.setFocus(); QTest.qWait(100)
fm = v.fontMetrics()
row_y = lambda i: srcdir.MARGIN + i * fm.height() + fm.ascent() // 2

# ---- 1. click in a right-to-left line: far right = start of the line ----
QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(596, row_y(0)))
check("a click at the right edge of the Arabic line is its start", v.caret() == 0, str(v.caret()))
p = v.pos_to_point(0)
check("the caret of the Arabic line is drawn at the right", p.x() > 500, "x=%.0f" % p.x())

# ---- 2. click in a left-to-right line: far left = start of the line ----
QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(9, row_y(1)))
start1 = len("- نقطة أولى") + 1
check("a click at the left edge of the English line is its start",
      abs(v.caret() - start1) <= 1, "%d vs %d" % (v.caret(), start1))
p1 = v.pos_to_point(start1)
check("the caret of the English line is drawn at the left", p1.x() < 40, "x=%.0f" % p1.x())

# ---- 3. keyboard inside the Arabic line moves in text order ----
v.set_caret(0)
QTest.keyClick(v, Qt.Key_Left)
check("left inside an Arabic line moves forward in the text", v.caret() == 1, str(v.caret()))
QTest.keyClick(v, Qt.Key_Right)
check("right inside an Arabic line moves back in the text", v.caret() == 0, str(v.caret()))

# ---- 4. shift extends, ctrl+a selects all, ctrl+c copies ----
v.set_caret(0)
QTest.keyClick(v, Qt.Key_Left, Qt.ShiftModifier)
check("shift+left selects one character", v.selection() == (0, 1), str(v.selection()))
QTest.keyClick(v, Qt.Key_A, Qt.ControlModifier)
check("ctrl+a selects everything", v.selection() == (0, len(TEXT)), str(v.selection()))
QTest.keyClick(v, Qt.Key_C, Qt.ControlModifier)
check("ctrl+c copies the whole selection",
      QApplication.clipboard().text() == TEXT, repr(QApplication.clipboard().text()[:20]))
# a partial selection proves ctrl+c copies the selection, not the whole document
QApplication.clipboard().setText("")
v.set_caret(start1)
QTest.keyClick(v, Qt.Key_End, Qt.ShiftModifier)
QTest.keyClick(v, Qt.Key_C, Qt.ControlModifier)
check("ctrl+c copies only the selected line",
      QApplication.clipboard().text() == "- item one",
      repr(QApplication.clipboard().text()))

# ---- 5. a mouse drag selects a range across two lines ------------------
v.set_caret(0)
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtCore import QEvent
QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, QPoint(596, row_y(0)))
ev = QMouseEvent(QEvent.MouseMove, QPointF(40, row_y(1)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
QApplication.sendEvent(v, ev)
QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, QPoint(40, row_y(1)))
sel = v.selection()
check("dragging selects across lines", sel is not None and sel[0] == 0 and sel[1] > len("- نقطة أولى"),
      str(sel))
check("the selected text starts at the first character",
      v.selected_text().startswith("- نقطة أولى"), repr(v.selected_text()[:20]))

# ---- 6. End / Home follow the line's own text --------------------------
v.set_caret(start1)
QTest.keyClick(v, Qt.Key_End)
check("end goes to the end of the English line",
      v.caret() == start1 + len("- item one"), str(v.caret()))
QTest.keyClick(v, Qt.Key_Home)
check("home goes to its start", v.caret() == start1, str(v.caret()))

# ---- 7. the highlight is really painted (measured pixels) ---------------
def ink_rows(img, x0, x1):
    rows = []
    for y in range(img.height()):
        for x in range(x0, x1):
            c = img.pixelColor(x, y)
            if c.alpha() > 0 and (c.red() + c.green() + c.blue()) < 600:
                rows.append(y); break
    return rows

v.set_caret(0)
QTest.qWait(60)
plain = v.grab().toImage()
v.set_caret(len(TEXT), keep_anchor=True)   # same range ctrl+a makes
QTest.qWait(60)
marked = v.grab().toImage()
diff = [y for y in range(plain.height())
        if any(plain.pixel(x, y) != marked.pixel(x, y) for x in range(0, plain.width(), 3))]
check("selecting all changes pixels in the text band", len(diff) >= fm.height() * 2,
      "changed rows=%d" % len(diff))
check("the changed pixels sit on the three text lines",
      diff and min(diff) <= row_y(0) + fm.height() and max(diff) >= row_y(2) - fm.height(),
      "y=%s..%s" % (min(diff) if diff else -1, max(diff) if diff else -1))

# ---- 8. the caret line really moves on screen (measured pixels) --------
v.activateWindow(); v.setFocus(); QTest.qWait(200)
print("  focus=%s caret0.x=%.0f caret4.x=%.0f" % (v.hasFocus(), v.pos_to_point(0).x(), v.pos_to_point(4).x()))
v.set_caret(0); QTest.qWait(80)
a0 = v.grab().toImage()
v.set_caret(4); QTest.qWait(80)
a4 = v.grab().toImage()
band = range(max(0, row_y(0) - fm.ascent()), min(a0.height(), row_y(0) + fm.descent()))
cols = sorted({x for y in band for x in range(0, a0.width(), 1) if a0.pixel(x, y) != a4.pixel(x, y)})
check("moving the caret changes pixels in the Arabic line", len(cols) >= 2, "cols=%s" % cols[:6])
if cols:
    check("the caret of the Arabic line starts at the right edge",
          max(cols) > 500, "rightmost changed x=%d" % max(cols))
    check("moving 4 characters right in the text moves the caret left on screen",
          max(cols) - min(cols) > 15, "moved %d px" % (max(cols) - min(cols)))

print("smoke_3977_srcdir_caret: 20 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
