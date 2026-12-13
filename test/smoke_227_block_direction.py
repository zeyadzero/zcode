# -*- coding: utf-8 -*-
"""Row 227: each block carries the direction its own text carries.

Reads the direction back from the block format the widget actually holds after
the text is set - not from the function that computes it. A page with an Arabic
line, a Latin line, and a line of digits under the Arabic one: the digits have no
strong character, so they must inherit the Arabic direction instead of flipping.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtCore import Qt  # noqa: E402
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


PAGE = "\n".join([
    "سطر عربي بيبدأ بحرف عربي",          # 0 rtl
    "def main():  # تعليق عربي",           # 1 ltr - starts Latin
    "1234 5678",                          # 2 no strong char -> inherits ltr
    "خط تاني بالعربي",                     # 3 rtl
    "9876",                               # 4 no strong char -> inherits rtl
    "plain english line",                  # 5 ltr
])

ed = _NoteEditor()
ed.resize(700, 400)
ed.show()
ed.setPlainText(PAGE)

doc = ed.document()
got = []
for i in range(doc.blockCount()):
    b = doc.findBlockByNumber(i)
    d = b.blockFormat().layoutDirection()
    got.append("rtl" if d == Qt.RightToLeft else ("ltr" if d == Qt.LeftToRight else "unset"))

check("an Arabic line is a right-to-left block", got[0] == "rtl", got[0])
check("a line that starts Latin stays left-to-right", got[1] == "ltr", got[1])
check("a digits line under a Latin line inherits left-to-right", got[2] == "ltr", got[2])
check("a later Arabic line is right-to-left again", got[3] == "rtl", got[3])
check("a digits line under an Arabic line inherits right-to-left", got[4] == "rtl", got[4])
check("the last Latin line is left-to-right", got[5] == "ltr", got[5])

# the direction follows an edit, not only the first fill
cur = ed.textCursor()
cur.movePosition(cur.End)
cur.insertText("\nسطر اتكتب دلوقتي")
last = doc.findBlockByNumber(doc.blockCount() - 1)
check("a line typed after the fact gets its direction too",
      last.blockFormat().layoutDirection() == Qt.RightToLeft,
      last.blockFormat().layoutDirection())

# a line that had no strong character and gains one flips
ed.setPlainText("1234")
check("a lone digits line has no direction of its own to inherit",
      doc.findBlockByNumber(0).blockFormat().layoutDirection() == Qt.LeftToRight,
      doc.findBlockByNumber(0).blockFormat().layoutDirection())
cur = ed.textCursor()
cur.movePosition(cur.Start)
cur.insertText("عربي ")
check("the same line flips to right-to-left once Arabic is typed into it",
      doc.findBlockByNumber(0).blockFormat().layoutDirection() == Qt.RightToLeft,
      doc.findBlockByNumber(0).blockFormat().layoutDirection())

print("\n%d checks, %d failed" % (seen[0], len(fails)))
sys.exit(1 if fails else 0)
