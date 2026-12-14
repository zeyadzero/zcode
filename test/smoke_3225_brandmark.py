import os
import sys, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-bm-"))
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.theme import THEMES
from zcode import zmark
w = MainWindow(None); w.show(); app.processEvents()
f = []
bm = w.brand_mark
if bm.text(): f.append("brand has text")
cols = {}
for name in THEMES:
    w.apply_theme(name); app.processEvents()
    img = bm.pixmap().toImage()
    c = img.pixelColor(img.width() // 2, int(img.height() * 0.12)).name()   # top bar
    if img.pixelColor(img.width() // 2, int(img.height() * 0.12)).alpha() < 200: f.append((name, "top bar not painted"))
    cols[name] = c
if len(set(cols.values())) < len(cols) - 1: f.append(("colors not theme-specific", cols))
p2 = zmark.mark_pixmap("Z Dark", 26, 2.0)
if p2.height() != 52 or p2.width() < 50 or p2.devicePixelRatio() != 2.0: f.append("hidpi")
print("FAILS:", f or "none", cols)
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if f else 0)
