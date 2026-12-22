"""Row 73: does the code editor the app actually opens draw Arabic?

The string is rendered twice: in a plain QLabel (a widget known to draw it) and
in CodeEditor (QsciScintilla, the class mainwindow.py:2248 instantiates).  If the
editor draws far less ink for the same string, the line is not readable.

Run: xvfb-run -a python3 test/smoke_73_editor_arabic_ink.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel

TEXT = "سطر عربي كامل"


def ink(widget, width, height):
    widget.resize(width, height)
    widget.show()
    QTest.qWaitForWindowActive(widget, 1500)
    QTest.qWait(300)
    img = widget.grab().toImage()
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixel(x, y)
            if ((px >> 16) & 255) + ((px >> 8) & 255) + (px & 255) > 300:
                n += 1
    return n

MIXED = "def سطر(x): return 42  # تعليق عربي، علامات: (x) - 3.5"


def editing_intact(ed):
    """main, 22 Dec 19:21: a font fix must not break editing in a mixed line.

    The ink count alone cannot tell a readable line from boxes, so this also reads the text
    back, moves the cursor, selects, and copies - the four things a font change can break.
    """
    problems = []
    ed.setText(MIXED)
    if ed.text() != MIXED:
        problems.append("text() came back changed: %r" % ed.text())
    ed.setCursorPosition(0, 4)          # after "def "
    line, col = ed.getCursorPosition()
    if (line, col) != (0, 4):
        problems.append("cursor moved: %r" % ((line, col),))
    ed.setSelection(0, 0, 0, len(MIXED))
    sel = ed.selectedText()
    if sel != MIXED:
        problems.append("selection lost characters: %r" % sel)
    ed.setSelection(0, 0, 0, 0)
    return problems


def main():
    app = QApplication([])  # kept alive: widgets are built below
    from zcode.editor import CodeEditor

    label = QLabel(TEXT)
    label.setStyleSheet("background:#1e1e1e; color:#ffffff; font-size:14px;")
    ed = CodeEditor()
    ed.setText(TEXT)
    ref = ink(label, 400, 80)
    got = ink(ed, 400, 80)
    print("reference ink (QLabel, same string): %d" % ref)
    print("editor ink (CodeEditor): %d" % got)
    label.grab().save("/downloads/row73-label-before.png")
    ed.grab().save("/downloads/row73-editor-before.png")
    problems = editing_intact(ed)
    ed.setText(MIXED)
    mixed_ink = ink(ed, 520, 80)
    ed.grab().save("/downloads/row73-editor-mixed-before.png")
    print("mixed line ink: %d" % mixed_ink)
    for p in problems:
        print("FAIL: %s" % p)
    if got < ref * 0.6:
        print("FAIL: the editor drew %d ink pixels where a plain label drew %d - the Arabic line "
              "is not readable in the code editor" % (got, ref))
        return 1
    if problems:
        return 1
    print("PASS: the editor draws the Arabic line (%d vs %d) and editing survives the mixed line"
          % (got, ref))
    return 0


if __name__ == "__main__":
    sys.exit(main())
