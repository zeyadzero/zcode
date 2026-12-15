"""Row 352: a pane that is too short says so in a widget, and the shell cannot repaint it away.

Row 351 made the shell start at any height. The line that explains the cramped pane was
first written into the terminal stream, and the shell's own prompt repainted it every time
(measured 2026-12-15: fed before the first read, after it, and on a timer - gone in all
three). It is a label above the terminal now: it shows while the pane is short and hides
when the pane grows.

Run: python3 test/smoke_352_short_pane_label.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" | " + str(detail)) if not ok else ""))
    if not ok:
        fails.append(name)


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.05)


w = MainWindow()
w.resize(1200, 780)
w.show()
app.processEvents()
w.tools_dock.show()
w.tools_dock.raise_()
pump(1.5)

term = w.terminal
t = term.new_tab()
app.processEvents()
t.view.setFixedHeight(max(20, t.view.ch * 3))
pump(1.0)

# the shell has to have printed before the label is judged: a line written before the
# prompt is a line the prompt can paint over
t.view.setFocus()
t.write(b"echo ZC352\r")
end = time.time() + 8
while time.time() < end:
    app.processEvents()
    time.sleep(0.1)
    if "ZC352" in t.view.toPlainText():
        break
check("the shell printed in the short pane", "ZC352" in t.view.toPlainText(), t.view.toPlainText()[-120:])
print("DBG rows", t.view.rows, "text", repr(t.short_pane.text()[:60]), "hidden", t.short_pane.isHidden())
check("the label is there after the shell printed", t.short_pane.isVisible(), t.short_pane.isVisible())
check("the label says what to do about it",
      ("صفوف" in t.short_pane.text() or "rows" in t.short_pane.text()) and
      ("اسحب" in t.short_pane.text() or "drag" in t.short_pane.text()), t.short_pane.text())

# and it goes away when the pane has room again
t.view.setFixedHeight(max(120, t.view.ch * 20))
pump(1.0)
check("the label hides when the pane is tall enough", not t.short_pane.isVisible(), t.short_pane.isVisible())

if fails:
    print("checks failed:", len(fails))
    sys.exit(1)
print("ok - the short-pane line is a widget the shell cannot repaint away")
