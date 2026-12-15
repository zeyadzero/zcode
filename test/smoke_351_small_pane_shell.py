"""Row 351: a terminal pane shorter than the real-rows minimum must still start a shell.

Measured 2026-12-15: the dock was 787px but the terminal got 94px, the view 56px, ch 17,
so rows=3. _start deferred the spawn until rows >= MIN_REAL_ROWS, nothing ever grew the
view in that layout, and the tab stayed empty for ever with no message - the user sees a
dead terminal. The shell starts at any height now, and a short pane says why it looks
cramped instead of staying silent.

Run: python3 test/smoke_351_small_pane_shell.py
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
# squeeze the pane to three rows: this is the layout that produced the empty tab
t.view.setFixedHeight(max(20, t.view.ch * 3))
pump(1.5)
check("the pane is short (under the real-rows minimum)", t.view.rows < t.MIN_REAL_ROWS, t.view.rows)
check("the shell was started anyway", t.master_fd is not None, t.master_fd)
t.view.setFocus()
t.write(b"echo ZC351-IN-SHORT-PANE\r")
end = time.time() + 8
txt = ""
while time.time() < end:
    app.processEvents()
    time.sleep(0.1)
    txt = t.view.toPlainText()
    if "ZC351-IN-SHORT-PANE" in txt:
        break
check("a command typed into the short pane comes back", "ZC351-IN-SHORT-PANE" in txt, txt[-200:])
# the visible "pane is short" line is not asserted here yet: terminal text is repainted by the
# shell's own prompt, so it needs a UI element rather than a feed - that is still open on row 351

if fails:
    print("checks failed:", len(fails))
    sys.exit(1)
print("ok - a short terminal pane still runs a shell")
