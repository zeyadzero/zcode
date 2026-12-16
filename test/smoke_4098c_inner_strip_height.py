#!/usr/bin/env python3
"""smoke_4098c (row 398): a tool group's inner strip draws its labels at full height.

On a9cf5d9a the Data & AI strip showed letter fragments ('ai', 'ti', 'a', 'q!', 'a'): the 66 px
cap squeezed each tab, so the drawn label was both narrow and short. This measures every visible
tab of the Data & AI group against its own text: the rect must be at least the text's height and
at least its width plus padding.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import zcode.mainwindow as MW
mw = MW.MainWindow(); mw.apply_theme("Z Dark"); mw.resize(1348, 852); mw.show()
app.processEvents(); app.processEvents()
tg = mw.tool_groups
for i, e in enumerate(tg.entries):
    if e["id"] == "data":
        tg.bar.setCurrentIndex(i)
app.processEvents(); app.processEvents()
bar = mw.tools_tabs.tabBar()
fm = bar.fontMetrics()
print("bar height %d, font height %d" % (bar.height(), fm.height()))
bad = 0; checked = 0
for i in range(mw.tools_tabs.count()):
    if not bar.isTabVisible(i):
        continue
    txt = mw.tools_tabs.tabText(i)
    r = bar.tabRect(i)
    need_w = fm.width(txt) + 8
    checked += 1
    ok = r.height() >= fm.height() and r.width() >= need_w
    print("  tab %d %-24r %dx%d, text needs %dx%d %s"
          % (i, txt[:22], r.width(), r.height(), need_w, fm.height(), "ok" if ok else "CUT"))
    if not ok:
        bad += 1
if checked != 5:
    print("FAIL the Data & AI group shows %d tabs, not 5" % checked); bad += 1
print("checked %d visible tabs, %d cut" % (checked, bad))
print("FAILS: none" if not bad else "FAILS: %d" % bad)
sys.exit(0 if not bad else 1)
