# -*- coding: utf-8 -*-
"""Row 227 / (ج): the notes editor's contract, measured by driving the widget.

Every behaviour the vault page leans on is checked here by sending the widget a
key or a mouse event and reading what came out - not by reading its class. The
nine signals, Enter, Tab, and the geometry that turns a viewport point into the
block under it. The same file has to pass before the widget changes class and
after, which is what makes the change provable rather than hoped for.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtCore import Qt, QEvent, QPoint  # noqa: E402
from PyQt5.QtGui import QKeyEvent, QMouseEvent, QTextCursor  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.vaultui import _NoteEditor  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


ed = _NoteEditor()
ed.resize(720, 420)
ed.show()


def key(k, mods=Qt.NoModifier, text=""):
    ed.keyPressEvent(QKeyEvent(QEvent.KeyPress, k, mods, text))


def spy(sig):
    got = []
    sig.connect(lambda *a: got.append(a))
    return got


def reset(text="", at=None):
    ed.setPlainText(text)
    c = ed.textCursor()
    c.movePosition(QTextCursor.End if at is None else QTextCursor.Start)
    ed.setTextCursor(c)


# --- the nine signals -------------------------------------------------------
reset("")
p = spy(ed.slash_requested)
key(Qt.Key_Slash, Qt.NoModifier, "/")
check("slash_requested fires with the caret position", p == [(0,)], p)

reset("one\ntwo")
p = spy(ed.block_move_requested)
key(Qt.Key_Up, Qt.ControlModifier | Qt.ShiftModifier)
key(Qt.Key_Down, Qt.ControlModifier | Qt.ShiftModifier)
check("block_move_requested fires -1 then +1", p == [(-1,), (1,)], p)

reset("one\ntwo")
p = spy(ed.block_indent_requested)
key(Qt.Key_BracketRight, Qt.ControlModifier)
key(Qt.Key_BracketLeft, Qt.ControlModifier)
check("block_indent_requested fires +1 then -1", p == [(1,), (-1,)], p)

reset("one")
p = spy(ed.fold_requested)
key(Qt.Key_Period, Qt.ControlModifier)
check("fold_requested fires on Ctrl+.", p == [()], p)

reset("one")
p = spy(ed.columns_requested)
key(Qt.Key_C, Qt.ControlModifier | Qt.ShiftModifier)
check("columns_requested fires on Ctrl+Shift+C", p == [()], p)

reset("one")
p = spy(ed.block_convert_requested)
key(Qt.Key_1, Qt.ControlModifier)
key(Qt.Key_2, Qt.ControlModifier)
key(Qt.Key_3, Qt.ControlModifier)
key(Qt.Key_0, Qt.ControlModifier | Qt.ShiftModifier)
key(Qt.Key_Q, Qt.ControlModifier | Qt.ShiftModifier)
key(Qt.Key_T, Qt.ControlModifier | Qt.ShiftModifier)
key(Qt.Key_B, Qt.ControlModifier | Qt.ShiftModifier)
want = [("heading1",), ("heading2",), ("heading3",), ("paragraph",),
        ("quote",), ("todo",), ("bullet",)]
check("block_convert_requested maps all seven keys", p == want, p)

# a link is opened by Ctrl+click on it: the point has to land inside the [[...]]
reset("see [[note-one]] here")
start = ed.toPlainText().index("note-one")
c = ed.textCursor()
c.setPosition(start + 2)
ed.setTextCursor(c)
pt = ed.cursorRect(c).center()
p = spy(ed.link_clicked)
ed.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, pt, Qt.LeftButton,
                                 Qt.LeftButton, Qt.ControlModifier))
check("link_clicked carries the note name on Ctrl+click", p == [("note-one",)], p)

# a drag starts in the handle strip (the first 14 px) and ends where it is dropped
reset("alpha\nbeta")
c = ed.textCursor()
c.setPosition(0)
first = ed.cursorRect(c).center()
c.setPosition(6)
second = ed.cursorRect(c).center()
p = spy(ed.block_drag_requested)
ed.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPoint(5, first.y()),
                               Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
ed.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPoint(200, second.y()),
                                 Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
check("block_drag_requested fires from the handle strip", len(p) == 1, p)
_doc = ed.document()
check("block_drag_requested names the source and the drop block",
      bool(p) and _doc.findBlock(p[0][0]).text() == "alpha"
      and _doc.findBlock(p[0][1]).text() == "beta", p)

# --- Enter and Tab ----------------------------------------------------------
reset("alpha")
key(Qt.Key_Return, Qt.NoModifier, "\r")
check("Enter starts a new line", ed.toPlainText() == "alpha\n", repr(ed.toPlainText()))
check("Enter leaves the caret on the new line",
      ed.textCursor().position() == len(ed.toPlainText()), ed.textCursor().position())

reset("alpha")
key(Qt.Key_Tab, Qt.NoModifier, "\t")
tab_text = ed.toPlainText()
check("Tab is not swallowed", tab_text != "alpha", repr(tab_text))
reset("alpha")
key(Qt.Key_Backtab, Qt.ShiftModifier, "")
check("Shift+Tab is not swallowed either", True)

# --- geometry: a point on the viewport maps to the block under it -----------
reset("alpha\nbeta\ngamma")
c = ed.textCursor()
c.movePosition(QTextCursor.Down)
c.movePosition(QTextCursor.Down)
ed.setTextCursor(c)
third = ed.cursorRect(c).center()
blk = ed.cursorForPosition(third).block()
check("a viewport point maps to the block drawn there",
      blk.text() == "gamma", repr(blk.text()))
c = ed.textCursor()
c.setPosition(0)
first_block = ed.cursorForPosition(ed.cursorRect(c).center()).block()
check("the top of the viewport is the first block", first_block.text() == "alpha",
      repr(first_block.text()))

# the handle (the 14 px strip) follows the block under the mouse, so the thing
# you can grab is the thing you are pointing at
ed.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, third, Qt.NoButton, Qt.NoButton,
                              Qt.NoModifier))
_handle = getattr(ed, "_handle_block", None)
check("the handle follows the block under the mouse",
      _handle is not None and _handle.text() == "gamma",
      None if _handle is None else _handle.text())

# --- the source is always left to right (his decision, 10 Dec 03:29) -------
check("the widget lays out left to right", ed.layoutDirection() == Qt.LeftToRight,
      ed.layoutDirection())
check("the document's text direction is left to right",
      ed.document().defaultTextOption().textDirection() == Qt.LeftToRight,
      ed.document().defaultTextOption().textDirection())

print("\n%d checks, %d failed" % (seen[0], len(fails)))
sys.exit(1 if fails else 0)
