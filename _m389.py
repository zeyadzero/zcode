import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import zcode.mainwindow as MW
mw = MW.MainWindow(); mw.apply_theme("Z Dark"); mw.resize(1348, 852); mw.show()
app.processEvents(); app.processEvents()
t = mw.tools_tabs
print("dock width:", t.width(), "count:", t.count())
worst = []
for i in range(t.count()):
    w = t.widget(i)
    worst.append((w.sizeHint().width(), t.tabText(i), w.minimumSizeHint().width(), w.width()))
for sh, txt, msh, wd in sorted(worst, reverse=True)[:8]:
    print("%-22s sizeHint=%4d minHint=%4d width=%4d" % (txt[:22], sh, msh, wd))
