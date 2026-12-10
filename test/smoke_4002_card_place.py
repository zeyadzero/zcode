#!/usr/bin/env python3
"""Two cards added one after the other do not land on top of each other.

Measured 10 Dec 05:10 on the board: add_card defaulted to (40, 40) every time, so a
second card was drawn exactly over the first - the frame showed one card while the
counter said two. This checks the geometry, not the look: after two adds the two
corners must be at least one card width apart.
"""
import os
import sys
import tempfile

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.canvasview import CanvasDialog

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


root = tempfile.mkdtemp()
d = CanvasDialog(os.path.join(root, "board.canvas"))
view = d.view
view.add_card("أول كارت")
view.add_card("تاني كارت")
view.add_card("تالت كارت")
nodes = view.doc.get("nodes", [])
ck(len(nodes) == 3, "expected 3 cards, got %d" % len(nodes))
spots = [(n.get("x", 0), n.get("y", 0)) for n in nodes]
ck(len(set(spots)) == 3, "two cards share a corner: %r" % (spots,))
for i in range(len(nodes)):
    for j in range(i + 1, len(nodes)):
        a, b = nodes[i], nodes[j]
        ax, ay, aw = a.get("x", 0), a.get("y", 0), a.get("width", 250)
        bx, by, bw = b.get("x", 0), b.get("y", 0), b.get("width", 250)
        overlap = abs(ax - bx) < aw and abs(ay - by) < a.get("height", 140)
        ck(not overlap, "cards %d and %d overlap: (%d,%d) vs (%d,%d)" % (i, j, ax, ay, bx, by))

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
