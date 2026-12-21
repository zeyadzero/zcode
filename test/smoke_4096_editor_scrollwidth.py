"""Row 336: the editor draws a horizontal scrollbar for a file that has nothing to scroll.

Scintilla starts with a scroll width of 2000 px and SCI_SETSCROLLWIDTHTRACKING only
ever grows that number, so a three-line file still reported a 1539 px horizontal
range (2000 px minus a 461 px viewport) and the frame for the book showed a scrollbar
with nothing under it. The editor never set the scroll width, so tracking had a floor
it could not go below.

Measured on the real CodeEditor: SCI_GETSCROLLWIDTH was 2000 with tracking already on
and horizontalScrollBar().maximum() 1539; after SCI_SETSCROLLWIDTH(1) the width
tracked the text (202 px) and the bar's range went to 0.

The second check keeps the fix honest: a genuinely long line must still scroll.
"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.Qsci import QsciScintilla
app = QApplication.instance() or QApplication([])
from zcode.editor import CodeEditor

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


e = CodeEditor()
e.resize(565, 500)
e.show()
pump(0.6)

SHORT = 'def main():\n    print("hello from demo")\n\n'
e.setText(SHORT)
pump(0.6)
sw = e.SendScintilla(QsciScintilla.SCI_GETSCROLLWIDTH)
vp = e.viewport().width()
hmax = e.horizontalScrollBar().maximum()
print("measured: lines=%d scrollwidth=%d viewport=%d hmax=%d" % (e.lines(), sw, vp, hmax))
ck(hmax == 0, "a three-line file has nothing to scroll sideways (hmax %d, was 1539)" % hmax)
ck(sw <= vp, "the scroll width follows the longest line (%d px) not Scintilla's 2000 px default" % sw)
ck(not e.horizontalScrollBar().isVisible(), "and the horizontal bar is not on screen")

LONG = "x = '" + ("a" * 400) + "'\n"
e.setText(LONG)
pump(0.6)
hmax2 = e.horizontalScrollBar().maximum()
print("long line: scrollwidth=%d viewport=%d hmax=%d" % (e.SendScintilla(QsciScintilla.SCI_GETSCROLLWIDTH), e.viewport().width(), hmax2))
ck(hmax2 > 0, "a 400-character line still scrolls (hmax %d)" % hmax2)

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
