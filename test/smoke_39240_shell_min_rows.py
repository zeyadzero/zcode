# -*- coding: utf-8 -*-
"""3.92.40: a zeroshell tab is tall enough for the rows the shell needs to start.

Measured 15 Dec on Rocky 9.9: zeroshell 1.21.272 needs nine rows at startup. At eight it
paints "Window too small" when it gets an answer to its cursor query and the CPR warning
when it does not; at nine and ten rows it is clean. Debian's pane is nine rows, which is
why the same build was fine there. The tab now holds its view to that height.

Red on the code before the fix: the view has no minimum height at all.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.terminal import PtyTerminal

needed = getattr(PtyTerminal, "MIN_SHELL_ROWS", 9)
zs = PtyTerminal(shell="zeroshell", shell_path="/usr/bin/zeroshell")
cell = zs.view.ch
have = zs.view.minimumHeight()
print("zeroshell tab: cell %dpx, minimum height %dpx, nine rows need %dpx"
      % (cell, have, needed * cell))
if have < needed * cell:
    print("FAIL: the zeroshell tab can be shorter than %d rows" % needed)
    raise SystemExit(1)

sh = PtyTerminal(shell="bash", shell_path="/bin/bash")
print("bash tab minimum height:", sh.view.minimumHeight())
if sh.view.minimumHeight() >= needed * cell:
    print("FAIL: the minimum height was applied to every shell, not just zeroshell")
    raise SystemExit(1)
print("PASS: the zeroshell tab holds %d rows and other shells are untouched" % needed)
