"""Row 227: paste, typing, undo, arrows and selection across a bidi boundary.

Every claim about where something is drawn is measured off the rendered image:
the glyph ink is found by its distance from the background colour of that row,
and the highlight is found by diffing two grabs (the text does not move between
them), so "the box sits on the letters" is a pixel comparison, not an opinion.
"""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint, QPointF, QEvent
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode import srcdir

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

MIXED = "- نقطة first\n- second نقطة\n"
v = srcdir.SourceDirView(MIXED)
v.resize(600, 140); v.move(0, 0); v.show()
QTest.qWaitForWindowActive(v, 1500)
v.activateWindow(); v.setFocus(); QTest.qWait(150)
fm = v.fontMetrics()

def band(i):
    y0 = srcdir.MARGIN + i * fm.height()
    return [(x, y) for y in range(y0 + 2, y0 + fm.height() - 2) for x in range(1, 600 - 1)]

def ink_columns(img, i):
    """Columns in row i whose colour is far from that row's background."""
    cells = band(i)
    bg = Counter(img.pixel(x, y) for x, y in cells).most_common(1)[0][0]
    out = set()
    for x, y in cells:
        p = img.pixel(x, y)
        d = (abs((p >> 16 & 255) - (bg >> 16 & 255)) + abs((p >> 8 & 255) - (bg >> 8 & 255))
             + abs((p & 255) - (bg & 255)))
        if d > 90:
            out.add(x)
    return out

# ---------- 1. paste into an Arabic line ------------------------------
n_ar = MIXED.index("نقطة") + len("نقطة")
v.set_caret(n_ar)
QApplication.clipboard().setText("XYZ")
QTest.keyClick(v, Qt.Key_V, Qt.ControlModifier)
check("paste inserts at the caret in an Arabic line",
      "نقطةXYZ" in v.text(), repr(v.text()[:24]))
check("the caret lands after the pasted text",
      v.text()[v.caret() - 3:v.caret()] == "XYZ", str(v.caret()))
v.clearFocus(); QTest.qWait(80)
ink = ink_columns(v.grab().toImage(), 0)
p = v.pos_to_point(v.caret())
check("the caret after pasting stays inside the line's ink",
      bool(ink) and min(ink) - 3 <= p.x() <= max(ink) + 3,
      "caret x=%.0f ink %d..%d" % (p.x(), min(ink or [0]), max(ink or [0])))
v.setFocus(); QTest.qWait(60)

# ---------- 2. paste Arabic into an English line ----------------------
v2 = srcdir.SourceDirView(MIXED)
v2.resize(600, 140); v2.show(); QTest.qWaitForWindowActive(v2, 800)
v2.setFocus(); QTest.qWait(80)
v2.set_caret(MIXED.index("second") + len("second"))
QApplication.clipboard().setText(" عربي")
QTest.keyClick(v2, Qt.Key_V, Qt.ControlModifier)
check("paste inserts Arabic into an English line",
      "second عربي" in v2.text(), repr(v2.text()[:30]))
check("the caret lands after the Arabic paste",
      v2.text()[v2.caret() - 5:v2.caret()] == " عربي", str(v2.caret()))

# ---------- 3. paste replaces a selection -----------------------------
s0 = v2.text().index("second")
v2.set_caret(s0)
v2.set_caret(s0 + 6, keep_anchor=True)
QApplication.clipboard().setText("ثاني")
QTest.keyClick(v2, Qt.Key_V, Qt.ControlModifier)
check("paste over a selection replaces it",
      "ثاني عربي" in v2.text() and "second" not in v2.text(), repr(v2.text()[:30]))

# ---------- 4. typing, Enter and Backspace ----------------------------
v3 = srcdir.SourceDirView("- abc\n")
v3.resize(400, 120); v3.show(); QTest.qWaitForWindowActive(v3, 800)
v3.setFocus(); QTest.qWait(80)
v3.set_caret(2)
QTest.keyClicks(v3, "xy")
check("typing inserts at the caret", v3.text() == "- xyabc\n", repr(v3.text()))
QTest.keyClick(v3, Qt.Key_Return)
check("Enter splits the line", v3.text() == "- xy\nabc\n", repr(v3.text()))
QTest.keyClick(v3, Qt.Key_Backspace)
check("Backspace joins it back", v3.text() == "- xyabc\n", repr(v3.text()))

# ---------- 5. undo and redo restore the exact text -------------------
QTest.keyClick(v3, Qt.Key_Z, Qt.ControlModifier)
check("ctrl+z takes back the last edit", v3.text() == "- xy\nabc\n", repr(v3.text()))
for _ in range(3):
    QTest.keyClick(v3, Qt.Key_Z, Qt.ControlModifier)
check("four undos come back to the original text", v3.text() == "- abc\n", repr(v3.text()))
QTest.keyClick(v3, Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier)
check("ctrl+shift+z puts the first edit back", v3.text() == "- xabc\n", repr(v3.text()))

# ---------- 6. arrows inside a Latin run of a right-to-left line ------
v.set_text(MIXED); v.setFocus(); QTest.qWait(120)
i_f = MIXED.index("first")
v.set_caret(i_f + 1)
QTest.keyClick(v, Qt.Key_Left)
check("left inside the Latin run of an Arabic line goes back through the word",
      v.caret() == i_f, "%d vs %d" % (v.caret(), i_f))
QTest.keyClick(v, Qt.Key_Right)
check("right inside that run comes forward again", v.caret() == i_f + 1, str(v.caret()))
v.set_caret(MIXED.index("نقطة") + 1)
QTest.keyClick(v, Qt.Key_Left)
check("left inside the Arabic run still moves forward in the text",
      v.caret() == MIXED.index("نقطة") + 2, str(v.caret()))

# ---------- 7. a selection that crosses the bidi boundary -------------
v.set_caret(0); v.clearFocus(); QTest.qWait(120)
plain = v.grab().toImage()
ink0 = ink_columns(plain, 0)
check("the first line has ink to measure against", bool(ink0), "ink columns=%d" % len(ink0))
if not ink0:
    print("smoke_3978_srcdir_edit: stopped, the line drew no ink")
    for f in fails:
        print("  FAIL", f)
    sys.exit(1)
a0 = MIXED.index("نقطة")
a1 = MIXED.index("first") + len("first")
v.set_caret(a0)
v.set_caret(a1, keep_anchor=True)
v.setFocus(); QTest.qWait(120)
marked = v.grab().toImage()
check("the selection covers both scripts",
      any("\u0600" <= c <= "\u06ff" for c in v.selected_text())
      and any(c.isascii() and c.isalpha() for c in v.selected_text()),
      repr(v.selected_text()))
cols = sorted({x for y in range(srcdir.MARGIN + 2, srcdir.MARGIN + fm.height() - 2)
               for x in range(1, 599) if plain.pixel(x, y) != marked.pixel(x, y)})
on_ink = [x for x in cols if x in ink0]
print("  crossing selection: highlight %d..%d (%d cols), %d on ink (%.0f%%), ink %d..%d"
      % (min(cols or [0]), max(cols or [0]), len(cols), len(on_ink),
         100.0 * len(on_ink) / max(1, len(cols)), min(ink0 or [0]), max(ink0 or [0])))
check("the crossing selection paints pixels", len(cols) > 20, "cols=%d" % len(cols))
check("the crossing highlight sits on the letters", len(on_ink) >= 0.6 * len(cols),
      "%d of %d" % (len(on_ink), len(cols)))
check("no highlighted pixel falls outside the line's ink",
      not cols or (min(cols) >= min(ink0) - 6 and max(cols) <= max(ink0) + 6),
      "cols %d..%d ink %d..%d" % (min(cols or [0]), max(cols or [0]),
                                  min(ink0 or [0]), max(ink0 or [0])))

# ---------- 7b. a selection that is two pieces on screen --------------
# text[5:8] is one letter of the Arabic word plus a space and a letter of the
# Latin word. On screen those sit at opposite ends of the line with the whole
# Latin word between them, so the highlight must come out as two pieces with a
# real gap, not one band painted over text that is not selected.
v.set_caret(0); v.clearFocus(); QTest.qWait(100)
plain2 = v.grab().toImage()
v.set_caret(5)
v.set_caret(8, keep_anchor=True)
v.setFocus(); QTest.qWait(120)
marked2 = v.grab().toImage()
check("the split selection is the expected text", v.selected_text() == "\u0629 f",
      repr(v.selected_text()))
scols = sorted({x for y in range(srcdir.MARGIN + 2, srcdir.MARGIN + fm.height() - 2)
                for x in range(1, 599) if plain2.pixel(x, y) != marked2.pixel(x, y)})
groups = []
for x in scols:
    if groups and x - groups[-1][-1] <= 2:
        groups[-1].append(x)
    else:
        groups.append([x])
print("  split selection: %d groups %s" % (len(groups),
      [(g[0], g[-1]) for g in groups]))
check("the highlight comes out as two separate pieces", len(groups) == 2,
      str([(g[0], g[-1]) for g in groups]))
check("the two pieces are far apart on screen",
      len(groups) == 2 and groups[1][0] - groups[0][-1] > 15,
      "%d px apart" % (groups[1][0] - groups[0][-1] if len(groups) == 2 else -1))
ink2 = ink_columns(plain2, 0)
check("both pieces sit on ink",
      len(groups) == 2 and all(sum(1 for x in g if x in ink2) >= 0.5 * len(g) for g in groups),
      str([(sum(1 for x in g if x in ink2), len(g)) for g in groups]))

# ---------- 8. shift and the mouse across the boundary ----------------
v.set_caret(a1)
for _ in range(5):
    QTest.keyClick(v, Qt.Key_Left, Qt.ShiftModifier)
sel = v.selection()
check("shift+left walks back through the Latin run only",
      sel == (a1 - 5, a1), "%s a1=%d" % (str(sel), a1))
# the Arabic run is drawn to the RIGHT of the Latin run in this paragraph, so
# walking right from inside the Arabic word crosses into the Latin word
v.set_caret(a0 + 2)
for _ in range(3):
    QTest.keyClick(v, Qt.Key_Left, Qt.ShiftModifier)
sel = v.selection()
check("shift+left carries the selection across the boundary",
      sel == (a0 + 2, a1)
      and any("\u0600" <= c <= "\u06ff" for c in v.selected_text())
      and any(c.isascii() and c.isalpha() for c in v.selected_text()),
      "%s %r" % (str(sel), v.selected_text()))

y = srcdir.MARGIN + fm.height() // 2
QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, QPoint(max(ink0) + 2, y))
ev = QMouseEvent(QEvent.MouseMove, QPointF(min(ink0) - 2, y), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
QApplication.sendEvent(v, ev)
QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, QPoint(min(ink0) - 2, y))
# in a right-to-left paragraph the Latin run is drawn at the far left, reading
# left to right, so the far-left edge is the position BEFORE "first", not after it
check("a drag from the right edge to the left edge selects up to the Latin run",
      v.selected_text() == "- نقطة ", repr(v.selected_text()))

print("smoke_3978_srcdir_edit: 28 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
