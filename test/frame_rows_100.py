"""Frame for row 100: the Link map in sample mode, Arabic, with the label on the canvas."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = "/tmp/zeyad"; os.makedirs(home, exist_ok=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg"); os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
open(os.path.join(home, ".bashrc"), "w").write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QSettings
app = QApplication([])
s = QSettings("Zeyad", "Z Code"); s.setValue("lang", "ar"); s.sync()
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow
proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj, exist_ok=True)
w = MainWindow(proj); w.recents = []; w._recent_roots = lambda: []
w.resize(1360, 840); w.show()
panel = None
for attr in dir(w):
    try:
        o = getattr(w, attr)
    except Exception:
        continue
    if type(o).__name__ == "LinkPanel":
        panel = o; break
print("link panel:", panel is not None)
if panel is not None:
    panel.demo = True
    panel._ui()
    try:
        panel.refresh() if hasattr(panel, "refresh") else None
    except Exception as e:
        print("refresh:", e)
    idx = w.tools_tabs.indexOf(panel)
    if idx >= 0:
        w.tools_tabs.setCurrentIndex(idx)
for _ in range(50):
    app.processEvents(); time.sleep(0.03)
w.statusBar().clearMessage(); app.processEvents(); time.sleep(0.4)
out = "/downloads/reports/r176-link-sample-ar.png"
print("frame" if os.system("scrot -o -q 95 '%s'" % out) == 0 else "scrot failed", out)
print("sample label visible:", panel.sample_tag.isVisible() if panel else None)
