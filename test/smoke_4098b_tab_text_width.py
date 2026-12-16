#!/usr/bin/env python3
"""smoke_4098b (row 398): a visible tab's label is drawn whole, not cut to a stub.

The 66 px cap plus elide cut every dock label to a letter or two ('fil', 'ti', '() f') while the
full name existed. This measures the drawn tab width against the width of its own text.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication([])
import zcode.mainwindow as MW
mw = MW.MainWindow(); mw.apply_theme("Z Dark"); mw.resize(1348, 852); mw.show()
app.processEvents(); app.processEvents()
bar = mw.tools_tabs.tabBar()
fm = bar.fontMetrics()
bad = 0; checked = 0
print("elide mode:", bar.elideMode(), "(0 = none)")
if bar.elideMode() != Qt.ElideNone:
    print("FAIL the bar elides labels"); bad += 1
for i in range(mw.tools_tabs.count()):
    if not bar.isTabVisible(i):
        continue
    txt = mw.tools_tabs.tabText(i)
    need = fm.width(txt) + 8
    got = bar.tabRect(i).width()
    checked += 1
    if got < need:
        if bad < 5:
            print("FAIL tab %d %r drawn %d px, its text needs %d" % (i, txt[:16], got, need))
        bad += 1
print("checked %d visible tabs, %d cut" % (checked, bad))
print("FAILS: none" if not bad else "FAILS: %d" % bad)
sys.exit(0 if not bad else 1)
