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


def main():
    app = QApplication([])  # kept alive: widgets are built below
    from zcode.editor import CodeEditor

    label = QLabel(TEXT)
    label.setStyleSheet("background:#1e1e1e; color:#ffffff; font-size:14px;")
    reference = ink(label, 300, 60)
    print("reference ink (QLabel, same string):", reference)
    if reference <= 100:
        print("INCONCLUSIVE: this sandbox draws no Arabic at all (missing font)")
        return 2

    ed = CodeEditor(None)
    ed.setText(TEXT)
    drawn = ink(ed, 400, 120)
    print("editor ink (CodeEditor):", drawn)
    if drawn <= reference * 0.5:
        print(f"FAIL: the editor drew {drawn} ink pixels where a plain label drew "
              f"{reference} - the Arabic line is not readable in the code editor")
        return 1
    print("PASS: the editor draws the Arabic line")
    return 0


if __name__ == "__main__":
    sys.exit(main())
