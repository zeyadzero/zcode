#!/usr/bin/env python3
"""Smoke for row 356: the explorer's Databases node follows set_language.

apply_language() walks widgets, but a QTreeWidgetItem's text is set once when
the item is built, so the node kept the language it was built in.
"""
import os, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="row356home")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QTreeWidget

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def chk(cond, name):
    if cond:
        print("PASS", name)
    else:
        fails.append(name)
        print("FAIL", name)


def heads(needle):
    """Every top-level tree item in the window whose text carries `needle`."""
    out = []
    for tw in w.findChildren(QTreeWidget):
        for i in range(tw.topLevelItemCount()):
            if needle in tw.topLevelItem(i).text(0):
                out.append((tw.objectName(), tw.topLevelItem(i).text(0)))
    return out


w = MainWindow()
w.set_language("ar")
app.processEvents()
ar = heads("قواعد")
en_before = heads("Databases")

w.set_language("en")
app.processEvents()
ar_after = heads("قواعد")
en_after = heads("Databases")

chk(bool(ar) and not en_before, "the node reads Arabic after set_language('ar')")
chk(bool(en_after) and not ar_after, "the node reads English after set_language('en')")

w.close()
print("RESULT", "PASS" if not fails else "FAIL " + ",".join(fails))
sys.exit(0 if not fails else 1)
