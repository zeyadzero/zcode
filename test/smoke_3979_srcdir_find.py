"""Row 227: the find bar in the drawn source, measured in pixels.

The current match and the other matches are drawn in different strengths, so the
test reads the colour inside each match box off the rendered image and checks
that the strong one moves when the search moves.
"""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode import srcdir

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

TEXT = "- نقطة first\n- second first\n- لا شيء\n"
dlg = srcdir.SourceViewDialog(TEXT)
dlg.resize(700, 320); dlg.show()
QTest.qWaitForWindowActive(dlg, 1500)
v = dlg.view
v.setFocus(); QTest.qWait(200)
dlg.activateWindow(); QTest.qWait(100)
fm = v.fontMetrics()

def box_colour(img, box):
    """The most common colour in the top two rows inside a match box."""
    cells = [(x, y) for y in range(int(box.y()) + 1, int(box.y()) + 3)
             for x in range(int(box.x()) + 1, int(box.x() + box.width()))]
    if not cells:
        return None
    return Counter(img.pixel(x, y) for x, y in cells).most_common(1)[0][0]

def boxes_of(index):
    keep = v._match_i
    v._match_i = index
    b = v.match_boxes()
    v._match_i = keep
    return b

v.clearFocus(); QTest.qWait(120)
baseline = v.grab().toImage()
v.setFocus(); QTest.qWait(100)

# ---- 1. ctrl+F opens the bar ----------------------------------------
check("the find bar starts hidden", not dlg.bar.isVisible())
QTest.keyClick(v, Qt.Key_F, Qt.ControlModifier)
QTest.qWait(120)
check("ctrl+F opens the find bar", dlg.bar.isVisible())
check("the caret goes into the find field", dlg.field.hasFocus())

# ---- 2. typing a needle finds every place ---------------------------
dlg.field.setText("first")
QTest.qWait(150)
check("two matches are reported", dlg.count.text() == "1 / 2", repr(dlg.count.text()))
check("the view knows both matches", v.matches() == [(7, 12), (22, 27)], str(v.matches()))
b0, b1 = boxes_of(0), boxes_of(1)
check("the current match has a box", bool(b0))
check("the second match has a box", bool(b1))
if not b0 or not b1:
    print("smoke_3979_srcdir_find: stopped, a match has no box to measure")
    for f in fails:
        print("  FAIL", f)
    sys.exit(1)
img = v.grab().toImage()
c_cur, c_other = box_colour(img, b0[0]), box_colour(img, b1[0])
base = box_colour(baseline, b0[0])
print("  colours: current=%08x other=%08x plain=%08x" % (c_cur, c_other, base))
check("the current match is drawn stronger than the other", c_cur != c_other,
      "%08x vs %08x" % (c_cur, c_other))
check("both matches differ from the plain text", c_cur != base and c_other != base)

# ---- 3. Enter moves to the next match -------------------------------
QTest.keyClick(dlg.field, Qt.Key_Return)
QTest.qWait(150)
check("enter moves to the second match", dlg.count.text() == "2 / 2", repr(dlg.count.text()))
img2 = v.grab().toImage()
check("the strong box moved to the second match",
      box_colour(img2, b1[0]) == c_cur and box_colour(img2, b0[0]) == c_other,
      "%08x/%08x" % (box_colour(img2, b0[0]), box_colour(img2, b1[0])))
check("the caret sits at the match it moved to", v.caret() == 22, str(v.caret()))

# ---- 4. F3 in the view goes on to the next match --------------------
v.setFocus(); QTest.keyClick(v, Qt.Key_F3)
QTest.qWait(120)
check("F3 wraps back to the first match", dlg.count.text() == "1 / 2", repr(dlg.count.text()))

# ---- 5. an Arabic needle, and case does not matter ------------------
dlg.field.setText("نقطة")
QTest.qWait(150)
check("an Arabic needle finds the Arabic word", dlg.count.text() == "1 / 1", repr(dlg.count.text()))
dlg.field.setText("FIRST")
QTest.qWait(150)
check("the search ignores case", dlg.count.text() == "1 / 2", repr(dlg.count.text()))

# ---- 6. no match: nothing is highlighted ---------------------------
dlg.field.setText("zzz")
QTest.qWait(150)
check("no match reports 0 / 0", dlg.count.text() == "0 / 0", repr(dlg.count.text()))
img3 = v.grab().toImage()
diff = [x for y in range(0, img3.height(), 2) for x in range(0, img3.width(), 2)
        if img3.pixel(x, y) != baseline.pixel(x, y)]
check("nothing is highlighted when nothing matches", len(diff) <= 4, "changed=%d" % len(diff))

# ---- 7. Esc closes the bar and clears the highlight ----------------
dlg.field.setText("first")
QTest.qWait(120)
v.setFocus(); QTest.keyClick(v, Qt.Key_Escape)
QTest.qWait(150)
check("escape closes the find bar", not dlg.bar.isVisible())
check("closing the search clears the matches", v.matches() == [])
v.set_caret(0); v.clearFocus(); QTest.qWait(150)
img4 = v.grab().toImage()
diff4 = [x for y in range(0, img4.height(), 2) for x in range(0, img4.width(), 2)
         if img4.pixel(x, y) != baseline.pixel(x, y)]
check("no highlight is left behind", len(diff4) <= 4, "changed=%d" % len(diff4))

print("smoke_3979_srcdir_find: 18 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
