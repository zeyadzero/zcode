# -*- coding: utf-8 -*-
"""Row 276: grab the picker screen for the master's frame."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from PyQt5.QtCore import QSettings
from zcode.mainwindow import MainWindow
from zcode.tabiconpick import TabIconPicker
from zcode import tabicons

st = QSettings("Zeyad", "Z Code")
before = st.value(tabicons.SETTINGS_KEY)
w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()
w.set_language("ar")
app.processEvents()
label = w.tools_tabs.tabText(0)
d = TabIconPicker(label, w)
d.resize(1000, 720)
d.show()
app.processEvents()
app.processEvents()
pm = d.grab()
pm.save("/downloads/reports/r276-picker-ar.png")
print("saved %dx%d" % (pm.width(), pm.height()))
d.close()
w.close()
if before is None:
    st.remove(tabicons.SETTINGS_KEY)
else:
    st.setValue(tabicons.SETTINGS_KEY, before)
