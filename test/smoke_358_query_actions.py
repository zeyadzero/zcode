#!/usr/bin/env python3
"""Smoke for row 358: the query actions row keeps its height in a short pane.

The row was wrapped in a scroll area that was only capped, never floored, so a
short pane shrank it below the buttons and the scroll area's horizontal
scrollbar drew on top of them.
"""
import os, sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QScrollArea, QWidget, QVBoxLayout

app = QApplication([])
from zcode.dbclient import QueryTab

fails = []


def chk(cond, name):
    if cond:
        print("PASS", name)
    else:
        fails.append(name)
        print("FAIL", name)


class _Panel:
    """Only the hooks QueryTab reaches for while it is being built."""
    def run_query(self, *a): pass
    def cancel_query(self, *a): pass
    def explain_query(self, *a): pass
    def save_query(self, *a): pass
    def export(self, *a): pass
    def plan_tree(self, *a): pass


host = QWidget()
lay = QVBoxLayout(host)
tab = QueryTab(_Panel(), "shop #1")
lay.addWidget(tab)
host.resize(620, 240)
host.show()
app.processEvents()

# find the row's scroll area by shape, so this test also runs on the code before the fix
scroll = None
for sc in tab.findChildren(QScrollArea):
    if sc.widget() is not None and sc.widget().layout() is not None:
        scroll = sc
        break
chk(scroll is not None, "the actions row is inside a scroll area")
if scroll is not None:
    bar = scroll.widget()
    hbar = scroll.horizontalScrollBar().sizeHint().height()
    chk(scroll.height() >= bar.sizeHint().height() + hbar,
        "the actions row keeps its full height in a short pane (%s of %s px)"
        % (scroll.height(), bar.sizeHint().height() + hbar))

host.close()
print("RESULT", "PASS" if not fails else "FAIL " + ",".join(fails))
sys.exit(0 if not fails else 1)
