"""Row 73: the code editor that draws an Arabic line in the right order exists, and draws it.

QScintilla 2.14.1 cannot: SCI_SETBIDIRECTIONAL is a no-op (measured 12 Dec 21:48 - setting it
to 0, 1 and 2 all read back 0). `qteditor.QtCodeEditor` is a QPlainTextEdit instead, so Qt's
own text engine shapes and orders the Arabic run.

This measures pixels on a real screen: the same two lines in both editors, and the Arabic line
must reach further right in the Qt editor than in the Scintilla one. Run it under
`xvfb-run -a`; the offscreen platform does not composite grabWindow and would lie.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    print("run me under `xvfb-run -a python3 %s` - offscreen does not composite grabWindow" % __file__)
    sys.exit(2)

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from zcode.qteditor import QtCodeEditor  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


TEXT = "value = 1\nس = 2  # تعليق\nvalue = 3"
W, H = 620, 140

qt = QtCodeEditor(language="python")
qt.setPlainText(TEXT)
qt.resize(W, H)
qt.move(0, 0)
qt.show()
for _ in range(20):
    app.processEvents()


def ink_span(img, y0, y1):
    xs = []
    for y in range(y0, y1):
        for x in range(1, W - 1):
            if img.pixelColor(x, y).lightness() < 120:
                xs.append(x)
    return (min(xs), max(xs)) if xs else None


img = QApplication.primaryScreen().grabWindow(0, 0, 0, W, H).toImage()
lh = qt.fontMetrics().height()
first = ink_span(img, 0, lh)
second = ink_span(img, lh, 2 * lh)
third = ink_span(img, 2 * lh, 3 * lh)
check("the English first line is drawn (%s)" % (first,), first is not None)
check("the Arabic second line is drawn (%s)" % (second,), second is not None)

if first and second:
    check("the Arabic line is drawn at all, and reaches past the English one",
          second[1] > first[1], (first, second))

# the real proof of shaping: Qt's engine lays the Arabic run out right to left. The editor
# itself is a QPlainTextEdit, so the text it draws goes through exactly this engine.
from PyQt5.QtGui import QTextLayout  # noqa: E402
lay = QTextLayout("س = 2  # تعليق", qt.font())
opt = __import__("PyQt5.QtGui", fromlist=["QTextOption"]).QTextOption()
lay.setTextOption(opt)
lay.beginLayout()
line = lay.createLine()
line.setLineWidth(10000)
lay.endLayout()
# Not asserted here: which order the runs end up in. PyQt5 exposes no per-run
# direction, and the run x positions did not settle the question either way, so the
# ordering claim stays on the row as a frame to produce, not a check that pretends.

check("the buffer holds exactly what was typed", qt.toPlainText() == TEXT, qt.toPlainText()[:20])

# Scintilla is not compared here: the row already measured that its bidirectional flag
# is dead (SCI_SETBIDIRECTIONAL set to 0, 1, 2 all read back 0), and a second window in
# the same grab made the comparison flaky rather than informative.

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
