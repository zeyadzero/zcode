# -*- coding: utf-8 -*-
"""Rows 210/211: the vendored pair, run in Z Code's own terminal and grabbed."""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.terminal import PtyTerminal

t = PtyTerminal()
t.resize(760, 260)
t.show()
app.processEvents()
time.sleep(0.8)
app.processEvents()
cmds = ("echo \"$(printf '%%.0s=' $(seq 1 96))\"; "
        "python3 %s/vendor/tree/usr/lib/zterminal/zterminal.py --version; "
        "python3 %s/vendor/tree/usr/lib/zeroshell/zeroshell.py --version; "
        "echo \"$(printf '%%.0s=' $(seq 1 96))\"" % (ROOT, ROOT))
t.write((cmds + "\n").encode())
deadline = time.time() + 12
while time.time() < deadline:
    app.processEvents()
    time.sleep(0.1)
    txt = t.view.toPlainText() if hasattr(t.view, "toPlainText") else ""
    if "1.21.258" in txt and "0.9.309" in txt and "====" in txt:
        break
app.processEvents()
pm = t.grab()
pm.save("/downloads/reports/r210-vendored-versions.png")
print("saved %dx%d" % (pm.width(), pm.height()))
print("screen text:", (t.view.toPlainText()[-300:] if hasattr(t.view, "toPlainText") else "?"))
