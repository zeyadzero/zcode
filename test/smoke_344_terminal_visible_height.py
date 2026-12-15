# -*- coding: utf-8 -*-
"""Row 344: the terminal pane takes the height the dock shows, and the pty follows it.

Measured 15 Dec on the installed packages built from 032ddd13, window 1500x1100:
the terminal view reported 1429x583 while only 176px of it were inside the window, and the
pty was told 178x34. A full-screen program (vi on a 200-line file) drew its status line
outside the window, so it looked cropped.

Cause: the minimum asked of the dock came from a cell height read before the theme font
reached the view (63px instead of 17), so the pane kept a 621px minimum inside a 260px
dock for the rest of the session.

Red on the code before the fix: the view's bottom edge is below the window's bottom edge,
and the pty row count is the widget's rows, not the rows on screen.
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QPoint

app = QApplication(sys.argv[:1])
from zcode.mainwindow import MainWindow            # noqa: E402
from zcode.terminal import TerminalTabs, PtyTerminal  # noqa: E402


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


FAIL = []


def check(name, cond, detail):
    print(("ok   " if cond else "FAIL ") + name + "  " + detail)
    if not cond:
        FAIL.append(name)


w = MainWindow()
w.resize(1500, 1100)
w.show()
pump(4)

tabs = w.findChildren(TerminalTabs)[0]
page = tabs.tabs.widget(0)
view = page.view
p = view.mapTo(w, QPoint(0, 0))
bottom = p.y() + view.height()
visible = max(0, min(view.height(), w.height() - p.y()))
ch = view.ch or 1

print("window=%dx%d view=%dx%d at y=%d bottom=%d visible=%d ch=%d pty=%dx%d tabs.min=%d dock.h=%d"
      % (w.width(), w.height(), view.width(), view.height(), p.y(), bottom, visible, ch,
         view.cols, view.rows, tabs.minimumHeight(), w.terminal_dock.height()))

check("pane is inside the window", bottom <= w.height() + 1,
      "bottom=%d window=%d" % (bottom, w.height()))
check("pty rows match the rows on screen", abs(view.rows - max(3, visible // ch)) <= 1,
      "rows=%d visible=%d ch=%d expected=%d" % (view.rows, visible, ch, max(3, visible // ch)))
check("pty cols match the columns on screen", abs(view.cols - max(20, view.width() // (view.cw or 1))) <= 1,
      "cols=%d width=%d cw=%d" % (view.cols, view.width(), view.cw))

# and it has to survive the user making the dock bigger and smaller again
w.resizeDocks([w.terminal_dock], [int(w.height() * 0.78)], 2)   # Qt.Vertical
pump(1)
p = view.mapTo(w, QPoint(0, 0))
bottom = p.y() + view.height()
visible = max(0, min(view.height(), w.height() - p.y()))
check("pane still inside the window after the dock grows", bottom <= w.height() + 1,
      "bottom=%d window=%d" % (bottom, w.height()))
check("pty follows the taller pane", abs(view.rows - max(3, visible // ch)) <= 1,
      "rows=%d visible=%d expected=%d" % (view.rows, visible, max(3, visible // ch)))

print("FAILURES: %d" % len(FAIL))
raise SystemExit(1 if FAIL else 0)
