#!/usr/bin/env python3
"""sweep_panels (3.90.8): open every tool panel and bottom-dock panel, screenshot it, click every enabled QPushButton/QToolButton with dialogs intercepted; report exceptions and no-effect."""
import os, sys, tempfile, traceback, json
import os, sys, tempfile, traceback, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
# This sweep clicks every enabled button, so it must never run against the real tree: git and file
# actions work on a throwaway repo in /tmp that has a commit and one uncommitted change.
import subprocess as _sp
_repo = os.path.join(tempfile.mkdtemp(), "repo")
os.makedirs(_repo)
_sp.run(["git", "init", "-q"], cwd=_repo)
_sp.run(["git", "config", "user.email", "t@example.com"], cwd=_repo)
_sp.run(["git", "config", "user.name", "t"], cwd=_repo)
open(os.path.join(_repo, "a.txt"), "w").write("one\n")
_sp.run(["git", "add", "."], cwd=_repo)
_sp.run(["git", "commit", "-qm", "init"], cwd=_repo)
open(os.path.join(_repo, "a.txt"), "w").write("one\ntwo\n")     # an uncommitted change to stash
open(os.path.join(_repo, "b.txt"), "w").write("new\n")            # an untracked file to clean
os.chdir(_repo)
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
w = MainWindow(); w.show(); app.processEvents()
if os.environ.get("SWEEP_EDITOR"):
    f = os.path.join(home, "demo.py"); open(f, "w").write("import os\nprint('hi')\nx = 1\n")
    w.open_path(f); app.processEvents()
from PyQt5.QtWidgets import QPushButton, QToolButton, QWidget, QDockWidget, QTabWidget, QLabel, QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTreeWidget, QTableWidget
import time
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

OUT = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/panels"
os.makedirs(OUT, exist_ok=True)
w.resize(1366, 768)
def pump(t=.15):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1.5)
def sig(p):
    st = []
    for c in p.findChildren(QWidget):
        if isinstance(c, QLabel): st.append(c.text())
        elif isinstance(c, QLineEdit): st.append(c.text())
        elif isinstance(c, (QTextEdit, QPlainTextEdit)): st.append(c.toPlainText())
        elif isinstance(c, QComboBox): st.append((c.currentText(), c.count()))
        elif isinstance(c, QListWidget): st.append(c.count())
        elif isinstance(c, QTreeWidget): st.append(c.topLevelItemCount())
        elif isinstance(c, QTableWidget): st.append((c.rowCount(), c.columnCount()))
        st.append(c.isVisible()); st.append(c.isEnabled())
    # a preview pane is often a web view, and its text never shows up in the widgets above:
    # without it a button that renders a diagram looks inert
    for wv in p.findChildren(QWidget):
        if hasattr(wv, "page") and hasattr(wv.page(), "toPlainText"):
            try: st.append(wv.page().toPlainText()[:1500])
            except Exception: pass
    return (tuple(map(str, st)), w.statusBar().currentMessage(), len(w.findChildren(QDialog)))
panels = []
for i in range(w.tools_tabs.count()): panels.append(("tool", w.tools_tabs.tabText(i), w.tools_tabs, w.tools_tabs.widget(i)))
for d in w.findChildren(QDockWidget):
    inner = d.widget(); tabs = inner if isinstance(inner, QTabWidget) else (inner.findChild(QTabWidget) if inner else None)
    if tabs is not None and tabs is not w.tools_tabs:
        for i in range(tabs.count()): panels.append(("dock", tabs.tabText(i), tabs, tabs.widget(i)))
# A full sweep is minutes long, so it can run in slices: SWEEP_PANELS="0:20" takes panels [0:20]
# and writes panels-0-20.json, which keeps one call inside a sane wall clock.
_slice = os.environ.get("SWEEP_PANELS")
_idx = list(range(len(panels)))
if _slice:
    _a, _, _b = _slice.partition(":")
    _idx = list(range(int(_a), int(_b) if _b else len(panels)))
rows = []
for _pi in _idx:
    kind, title, tabs, pg = panels[_pi]
    safe = "".join(ch if ch.isalnum() else "_" for ch in title)[:40] or "x"
    rec_ = {"kind": kind, "title": title, "class": type(pg).__name__, "buttons": 0, "ok": 0, "noeffect": [], "errors": []}
    errors.clear()
    try:
        # open directly in whichever group holds it
        try: w.tool_groups.reveal(pg)
        except Exception: pass
        tabs.setCurrentWidget(pg); pump(.3)
        try: w.grab() .save(os.path.join(OUT, "%s_%s.png" % (kind, safe)))
        except Exception: pass
        # isVisibleTo() is true for a widget that is hidden inside a shown parent (the find bar's
# replace-all button, for instance), and clicking one of those proves nothing: it is not on
# screen. isVisible() is the question the sweep is asking.
        btns = [b for b in pg.findChildren(QPushButton) + pg.findChildren(QToolButton) if b.isEnabled() and b.isVisible() and not b.objectName().startswith("qt_")]
        rec_["buttons"] = len(btns)
        for b in btns:
            label = (b.text() or b.toolTip() or b.objectName() or "?").replace("&", "")[:40]
            _DESTRUCTIVE = ("stash", "reset", "clean", "delete", "drop", "prune", "remove", "format", "purge")
            if any(w in label.lower() for w in _DESTRUCTIVE):
                # never press these: a sweep is not allowed to change anything for real (main, 07:24)
                rec_.setdefault("skipped", []).append(label + " [destructive]"); continue
            if "terminal" in label.lower() or (title == "Command" and label == "+") or (kind == "dock" and title == "Terminal"): rec_.setdefault("skipped", []).append(label); continue
            print("  click", title, "/", label, flush=True); shown.clear(); errors.clear(); s0 = sig(pg)
            # a click can act and be done before the state is compared: a command runs, the status
            # bar says so, and by the time we look it is back to idle. Watch the status line during
            # the pump instead of only before and after.
            _seen = set()
            def _watch(sec):
                t_end = time.time() + sec
                while time.time() < t_end:
                    app.processEvents(); time.sleep(.01)
                    _seen.add(w.statusBar().currentMessage())
            try: b.click(); _watch(1.2)
            except BaseException as e: errors.append(repr(e))
            s1 = sig(pg)
            eff = bool(shown) or s0 != s1 or len(_seen) > 1
            if errors: rec_["errors"].append("%s: %s" % (label, errors[0].strip().splitlines()[-1][:150]))
            elif not eff: rec_["noeffect"].append(label)
            else: rec_["ok"] += 1
            for d in w.findChildren(QDialog):
                if d.isVisible(): d.close()
            try: tabs.setCurrentWidget(pg)
            except Exception: pass
    except BaseException as e:
        rec_["errors"].append("PANEL: " + repr(e)[:200])
    rows.append(rec_)
    print("%-5s %-28s %-22s btn=%d ok=%d noeffect=%d err=%d" % (kind, title[:28], rec_["class"][:22], rec_["buttons"], rec_["ok"], len(rec_["noeffect"]), len(rec_["errors"])), flush=True)
json.dump(rows, open(os.path.join(OUT, "panels%s.json" % ("-" + _slice.replace(":", "-") if _slice else "")), "w"), ensure_ascii=False, indent=1)
for r in rows:
    for e in r["errors"]: print("ERROR", r["title"], "|", e)
    if r["noeffect"]: print("NOEFFECT", r["title"], "|", ", ".join(r["noeffect"]))
print("PANELS", len(rows), "buttons", sum(r["buttons"] for r in rows), "ok", sum(r["ok"] for r in rows), "errors", sum(len(r["errors"]) for r in rows), "noeffect", sum(len(r["noeffect"]) for r in rows))
os._exit(0)
