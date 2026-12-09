"""The Qt editor draws Arabic the way the buffer holds it.

Both halves have to pass: the buffer round-trip AND where the letters land on
screen. The Scintilla editor passed the first and failed the second.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", "/tmp/xdg-qte")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtGui import QKeyEvent, QTextCursor
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.qteditor import QtCodeEditor

TEXT = "س = 2  # تعليق"
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


def keys(ed, text):
    ed.setFocus()
    for ch in text:
        app.sendEvent(ed, QKeyEvent(QEvent.KeyPress, 0, Qt.NoModifier, ch))
        app.sendEvent(ed, QKeyEvent(QEvent.KeyRelease, 0, Qt.NoModifier, ch))
    app.processEvents()


ed = QtCodeEditor()
ed.resize(900, 500)
ed.show()
app.processEvents()

# 1. the buffer keeps the Arabic exactly
keys(ed, TEXT)
check("the buffer holds the Arabic line exactly", ed.toPlainText() == TEXT,
      repr(ed.toPlainText()))

# 2. the screen lays the Arabic run out right to left: inside the run, each
#    later character sits further left than the one before it
xs = []
for i in range(0, 2):
    cur = ed.textCursor()
    cur.setPosition(i)
    xs.append(ed.cursorRect(cur).x())
check("the Arabic run is drawn right to left (first letter right of the second)",
      xs[0] > xs[1], "x(0)=%d x(1)=%d" % (xs[0], xs[1]))

# 3. the buffer position 0 really is the first Arabic letter
cur = ed.textCursor()
cur.setPosition(0)
check("position 0 is the letter seen (س)", ed.toPlainText()[0] == "س", ed.toPlainText()[:1])

# 4. line numbers exist and grow with the file
w_small = ed.line_number_area_width()
ed.setPlainText("\n".join("x = %d" % i for i in range(1000)))
app.processEvents()
w_big = ed.line_number_area_width()
check("line numbers are drawn and get wider for a 4-digit file", w_big > w_small > 0,
      "%d -> %d" % (w_small, w_big))

# 5. highlighting marks a keyword differently from plain text
ed.setPlainText("def f(): return 1")
app.processEvents()
blk = ed.document().firstBlock()
formats = [(r.start, r.length, r.format.foreground().color().name())
           for r in blk.layout().formats()]
check("a python keyword is highlighted", any(f[0] == 0 and f[1] == 3 for f in formats), str(formats[:3]))

# 6. undo puts the text back
ed.setPlainText("")
keys(ed, "abc")
before = ed.toPlainText()
ed.undo()
app.processEvents()
check("undo restores the previous text", ed.toPlainText() == "" and before == "abc",
      repr(ed.toPlainText()))

# 7. find moves the selection onto an Arabic word
ed.setPlainText("x = 1\n# تعليق\n")
cur = ed.textCursor()
cur.movePosition(QTextCursor.Start)
ed.setTextCursor(cur)
ok = ed.find("تعليق")
check("find selects the Arabic word", ok and ed.textCursor().selectedText() == "تعليق",
      repr(ed.textCursor().selectedText()))

# 8. a large file opens without hanging
big = ("# سطر عربي\nprint('x')\n" * 100000)
t0 = time.time()
ed.setPlainText(big)
app.processEvents()
dt = time.time() - t0
check("a 100k-line file opens in under 5 s", dt < 5.0 and ed.blockCount() in (200000, 200001),
      "%.2f s, %d blocks" % (dt, ed.blockCount()))

# 9. a frame of the real widget with the Arabic line
ed.setPlainText("x = 1\n" + TEXT + "\ny = 2\n")
app.processEvents()
ed.grab().save("/downloads/shots/qte-editor-ar.png")

bad = [c for c in CHECKS if not c[1]]
for name, ok, detail in CHECKS:
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if detail and not ok else ""))
print("--- %d checks, %d failed" % (len(CHECKS), len(bad)))
sys.exit(1 if bad else 0)
