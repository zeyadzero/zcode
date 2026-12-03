import os, sys, tempfile, re
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QDialog, QMessageBox
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode.mainwindow import MainWindow
out = "/downloads/shots3903"
w = MainWindow(); w.resize(1500, 900); w.show(); app.processEvents()
f = os.path.join(os.environ["HOME"], "demo.py"); open(f, "w").write("import os\n\ndef main():\n    print('hello')\n\nif __name__ == '__main__':\n    main()\n")
w.open_path(f); app.processEvents(); w.reset_dock_sizes(); app.processEvents()
def snap(name, widget=None):
    app.processEvents(); (widget or w).grab().save("%s/%s.png" % (out, name))
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower().split("|")[0].strip())[:24].strip("-") or "tab"
snap("00-main")
tt = w.tools_tabs
for i in range(tt.count()):
    tt.setCurrentIndex(i); snap("tool-%02d-%s" % (i, slug(tt.tabText(i))))
bt = w.bottom_tabs
for i in range(bt.count()):
    bt.setCurrentIndex(i); snap("bottom-%02d-%s" % (i, slug(bt.tabText(i))))
for th in ("Z Light", "Dracula"):
    w.apply_theme(th); snap("theme-" + slug(th))
w.apply_theme("Z Dark")
for fn, nm in ((w._about, "about"), (w._shortcuts_help, "shortcuts"), (w.open_settings if hasattr(w, "open_settings") else None, "settings")):
    if fn is None: continue
    def grab_top(nm=nm):
        for d in app.topLevelWidgets():
            if d.isVisible() and d is not w and (isinstance(d, (QDialog, QMessageBox))):
                d.grab().save("%s/dialog-%s.png" % (out, nm)); d.close(); return
    QTimer.singleShot(400, grab_top); fn(); app.processEvents()
print(len(os.listdir(out)), "screenshots")
