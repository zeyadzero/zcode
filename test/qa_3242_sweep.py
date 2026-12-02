"""QA sweep: every tools/bottom/editor tab selected in 3 themes, at laptop size; no exceptions."""
import sys, os, tempfile, time, traceback
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWebEngineWidgets import QWebEngineView  # noqa
from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog, QMenu
from PyQt5.QtCore import Qt
errs = []
sys.excepthook = lambda t, v, tb: errs.append("".join(traceback.format_exception(t, v, tb))[-600:])
import faulthandler; faulthandler.dump_traceback_later(80, exit=True)
app = QApplication([])
for cls in (QMessageBox,):
    for n in ("question", "information", "warning", "critical"):
        setattr(cls, n, staticmethod(lambda *a, **k: QMessageBox.No))
QDialog.exec_ = lambda self: 0
from PyQt5.QtWidgets import QInputDialog, QFileDialog, QColorDialog
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
for n in ("getOpenFileName", "getSaveFileName", "getExistingDirectory", "getOpenFileNames"):
    setattr(QFileDialog, n, staticmethod(lambda *a, **k: ("", "")))
QColorDialog.getColor = staticmethod(lambda *a, **k: __import__("PyQt5.QtGui", fromlist=["QColor"]).QColor())
QMenu.exec_ = lambda self, *a, **k: None
from zcode.mainwindow import MainWindow
w = MainWindow(None); w.resize(1280, 700); w.show()
def pump(s=.3):
    t = time.time()
    while time.time() - t < s: app.processEvents()
pump(1)
shots = sys.argv[1:] and sys.argv[1] == "shots"
n = 0
for th in ("Z Dark", "Nord", "Z Light"):
    w.apply_theme(th); pump()
    for tabs in (w.tools_tabs, w.bottom_tabs, w.tabs):
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i); pump(.05); n += 1
            cur = tabs.currentWidget()
            if cur is not None and hasattr(cur, "refresh_theme"):
                try: cur.refresh_theme()
                except Exception: errs.append("refresh_theme " + tabs.tabText(i))
    if shots:
        w.tools_tabs.setCurrentIndex(0); pump(.4)
        w.grab().save("/downloads/qa-small-%s.png" % th.replace(" ", "_"))
if "noactions" in sys.argv:
    print("tabs visited", n); print("FAILS:", errs or "none"); sys.exit(0)
# every menu action that is not modal-by-design: trigger and make sure nothing raises
skip = ("Quit", "Exit", "Close", "Open", "Save", "New", "Run", "Debug", "Lint")
trig = 0
for m in w.menuBar().findChildren(QMenu):
    for a in m.actions():
        t = a.text().replace("&", "")
        if a.menu() or a.isSeparator() or not a.isEnabled() or any(t.startswith(x) for x in skip) or a.isCheckable() and False:
            continue
        try:
            a.trigger(); pump(.05); trig += 1
        except Exception:
            errs.append("action " + t + "\n" + traceback.format_exc()[-400:])
print("tabs visited", n, "actions triggered", trig)
for e in errs[:8]: print("ERR", e)
print("FAILS:", errs and ["%d errors" % len(errs)] or "none")
