#!/usr/bin/env python3
"""sweep_actions (3.90.1): trigger EVERY menu and toolbar action of the real MainWindow with all
modal dialogs / external launches intercepted. Reports: raised exceptions, and actions with no
observable effect (no dialog, no status message, no state change)."""
import os, sys, tempfile, traceback, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import (QApplication, QMessageBox, QDialog, QFileDialog, QInputDialog, QMenu,
                             QAction, QToolBar, QColorDialog, QFontDialog)
from PyQt5.QtCore import QProcess, QTimer
from PyQt5.QtGui import QDesktopServices
import subprocess
shown = []
def rec(kind):
    def f(*a, **k):
        shown.append(kind); return 0
    return f
for n in ("information", "warning", "critical"):
    setattr(QMessageBox, n, staticmethod(rec("msg:" + n)))
QMessageBox.question = staticmethod(lambda *a, **k: (shown.append("msg:question"), QMessageBox.No)[1])
QMessageBox.exec_ = lambda self: (shown.append("msgbox:" + self.text()[:30].replace("\n", " ")), 0)[1]
QDialog.exec_ = lambda self: (shown.append("dialog:" + type(self).__name__), 0)[1]
QDialog.open = lambda self: shown.append("dialog:" + type(self).__name__)
QMenu.exec_ = lambda self, *a, **k: (shown.append("menu"), None)[1]
for n in ("getOpenFileName", "getSaveFileName"):
    setattr(QFileDialog, n, staticmethod(lambda *a, _n=n, **k: (shown.append("file:" + _n), ("", ""))[1]))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: (shown.append("file:dir"), "")[1])
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (shown.append("file:multi"), ([], ""))[1])
for n in ("getText", "getMultiLineText"):
    setattr(QInputDialog, n, staticmethod(lambda *a, **k: (shown.append("input"), ("", False))[1]))
QInputDialog.getItem = staticmethod(lambda *a, **k: (shown.append("input"), ("", False))[1])
QInputDialog.getInt = staticmethod(lambda *a, **k: (shown.append("input"), (0, False))[1])
QDesktopServices.openUrl = staticmethod(lambda u: (shown.append("openUrl:" + u.toString()[:40]), True)[1])
_P = subprocess.Popen
class FakeP:
    def __init__(self, *a, **k): shown.append("popen:" + str(a[0])[:50]); self.pid = 0; self.returncode = 0
    def __getattr__(self, n): return lambda *a, **k: (None if n != "communicate" else (b"", b""))
subprocess.Popen = FakeP
QProcess.startDetached = staticmethod(lambda *a, **k: (shown.append("qprocess"), True)[1])
errors = []
sys.excepthook = lambda t, v, tb: errors.append("".join(traceback.format_exception(t, v, tb))[-600:])
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

w = MainWindow(); w.show(); app.processEvents()
if os.environ.get("SWEEP_EDITOR"):
    f = os.path.join(home, "demo.py"); open(f, "w").write("import os\nprint('hi')\nx = 1\n")
    w.open_path(f); app.processEvents()
SKIP = ("exit", "quit", "إغلاق", "خروج")
def snapshot():
    ed = None
    try: ed = w.current_editor() if hasattr(w, "current_editor") else None
    except Exception: pass
    es = (ed.text(), ed.SendScintilla(ed.SCI_GETZOOM), ed.wrapMode(), ed.getCursorPosition(), ed.hasSelectedText()) if ed is not None else ()
    from PyQt5.QtWidgets import QWidget
    from PyQt5.QtWidgets import QLabel
    vis = tuple(x.isVisible() for x in w.findChildren(QWidget)) + tuple(l.text() for l in w.findChildren(QLabel))
    fw = app.focusWidget()
    return (vis, type(fw).__name__ if fw else '', es, (w.tabs.count(), tuple(w.tabs.tabText(i) for i in range(w.tabs.count()))) if hasattr(w, "tabs") else 0, w.isFullScreen(), w.statusBar().currentMessage(), w.windowTitle(), tuple(d.isVisible() for d in w.findChildren(type(w.findChildren(QDialog)[0])) ) if False else 0,
            tuple(x.isVisible() for x in w.findChildren(QToolBar)), len(w.findChildren(QDialog)))
def walk_menu(menu, path, out):
    for a in menu.actions():
        if a.menu(): walk_menu(a.menu(), path + [a.text()], out)
        elif not a.isSeparator(): out.append((" > ".join(path + [a.text()]), a))
acts = []
for m in w.menuBar().actions():
    if m.menu(): walk_menu(m.menu(), [m.text()], acts)
tb = []
for t in w.findChildren(QToolBar):
    for a in t.actions():
        if not a.isSeparator(): tb.append(("toolbar > " + a.text() + " [" + a.toolTip()[:40] + "]", a))
res = []
seen = set()
for name, a in acts + tb:
    if id(a) in seen: continue
    seen.add(id(a))
    if any(s in name.lower() for s in SKIP) or not a.isEnabled():
        res.append((name, "SKIPPED" if a.isEnabled() else "disabled", "")); continue
    shown.clear(); errors.clear(); w.statusBar().clearMessage(); s0 = snapshot()
    try:
        if a.isCheckable():
            a.toggle(); app.processEvents(); a.toggle()
        else:
            a.trigger()
        app.processEvents()
    except BaseException as e:
        errors.append(repr(e))
    s1 = snapshot()
    eff = list(shown) + (["status/state"] if s0 != s1 else [])
    if a.isCheckable() and not eff: eff = ["checkable-toggled"]
    st = "ERROR" if errors else ("NO-EFFECT" if not eff else "ok")
    res.append((name, st, "; ".join(eff)[:90] + (" | " + errors[0].strip().splitlines()[-1][:120] if errors else "")))
    for d in w.findChildren(QDialog):
        if d.isVisible(): d.close()
for n, st, e in res: print("%-9s %s  %s" % (st, n, e))
bad = [r for r in res if r[1] in ("ERROR", "NO-EFFECT")]
print("TOTAL %d  ok %d  error %d  no-effect %d  skipped/disabled %d" % (
    len(res), sum(r[1] == "ok" for r in res), sum(r[1] == "ERROR" for r in res),
    sum(r[1] == "NO-EFFECT" for r in res), sum(r[1] in ("SKIPPED", "disabled") for r in res)))
