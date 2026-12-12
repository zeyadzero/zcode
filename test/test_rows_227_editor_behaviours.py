"""Row 227: the per-behaviour checklist the row demands before the note editor is swapped.

The row says the swap is "not before saving, finding, Ctrl+Z, scrolling and mouse selection
are each checked on the old editor and the new one". Scrolling, find and the panel button are
covered by test_rows_227_source_editor.py; this covers the editing itself on the new editor:
typing at the caret, one-character delete, undo/redo, the change signal, and a real mouse
press putting the caret on the line that was clicked.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QPointF, Qt  # noqa: E402
from PyQt5.QtGui import QMouseEvent  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import srcdir  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


def typed(view, ch):
    """Type one character through a real key event, the way the panel would."""
    from PyQt5.QtGui import QKeyEvent
    ev = QKeyEvent(QKeyEvent.KeyPress, ord(ch), Qt.NoModifier, ch)
    view.keyPressEvent(ev)
    app.processEvents()


v = srcdir.SourceDirView("- one\n- two")
v.resize(500, 200)
v.show()
for _ in range(5):
    app.processEvents()

v.set_caret(0)
seen = []
v.text_changed.connect(seen.append)
typed(v, "X")
check("typing lands at the caret", v.text().startswith("X- one"), v.text()[:12])
check("the change signal carries the new text", seen and seen[-1].startswith("X- one"), seen[-1:])

from PyQt5.QtGui import QKeyEvent  # noqa: E402
v.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
app.processEvents()
check("backspace removes exactly one character", v.text() == "- one\n- two", v.text()[:14])

ctrl_z = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Z, Qt.ControlModifier)
v.keyPressEvent(ctrl_z)
app.processEvents()
after_undo = v.text()
v.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier))
app.processEvents()
check("Ctrl+Z and Ctrl+Shift+Z move between two different texts", after_undo != v.text(),
      (after_undo[:12], v.text()[:12]))

# a real mouse press on the second line puts the caret there
fm = v.fontMetrics()
y = srcdir.MARGIN + fm.height() + fm.height() // 2
pos = QPointF(20, y)
ev = QMouseEvent(QMouseEvent.MouseButtonPress, pos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
v.mousePressEvent(ev)
app.processEvents()
line = v._line_of(v._caret)
check("a click on the second line puts the caret on it", line == 1, line)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
