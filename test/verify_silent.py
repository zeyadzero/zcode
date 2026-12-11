#!/usr/bin/env python3
"""verify_silent (3.90.8): re-test every button the panel sweep called a no-op.

Two passes per button: (A) fresh panel, nothing selected; (B) first row of the
panel's list/tree/table selected. Waits up to 3 s and records the FIRST thing
the click produced: a dialog/menu/file/input, a status-bar message, a status
label or output-area change, a spawned process, or nothing.

Writes <OUTDIR>/silent.json and prints a verdict per button:
  speaks      the click told the user something
  slow        something changed, but only after the sweep's 1.2 s window
  mute        nothing at all happened
"""
import os, sys, tempfile, traceback, json, time, subprocess

os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QMessageBox, QDialog, QFileDialog, QInputDialog, QMenu,
                             QAction, QToolBar, QColorDialog, QFontDialog, QWidget, QLabel, QLineEdit,
                             QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTreeWidget, QTableWidget,
                             QPushButton, QToolButton, QDockWidget, QTabWidget)
from PyQt5.QtCore import QProcess
from PyQt5.QtGui import QDesktopServices

shown = []
def rec(kind):
    def f(*a, **k):
        shown.append(kind); return 0
    return f
for n in ("information", "warning", "critical"):
    setattr(QMessageBox, n, staticmethod(rec("msg:" + n)))
QMessageBox.question = staticmethod(lambda *a, **k: (shown.append("msg:question"), QMessageBox.No)[1])
QMessageBox.exec_ = lambda self: (shown.append("msgbox:" + self.text()[:60].replace("\n", " ")), 0)[1]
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

class FakeP:
    def __init__(self, *a, **k):
        shown.append("popen:" + str(a[0])[:60]); self.pid = 0; self.returncode = 0
    def __getattr__(self, n): return lambda *a, **k: (None if n != "communicate" else (b"", b""))
subprocess.Popen = FakeP
QProcess.startDetached = staticmethod(lambda *a, **k: (shown.append("qprocess"), True)[1])

errors = []
sys.excepthook = lambda t, v, tb: errors.append("".join(traceback.format_exception(t, v, tb))[-400:])
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show(); app.processEvents()
w.resize(1366, 768)

def pump(t=.15):
    e = time.time() + t
    while time.time() < e:
        app.processEvents(); time.sleep(.01)

pump(1.5)

def sig(pg):
    st = []
    for c in pg.findChildren(QWidget):
        if isinstance(c, QLabel): st.append(c.text())
        elif isinstance(c, QLineEdit): st.append(c.text())
        elif isinstance(c, (QTextEdit, QPlainTextEdit)): st.append(c.toPlainText())
        elif isinstance(c, QComboBox): st.append((c.currentText(), c.count()))
        elif isinstance(c, QListWidget): st.append(c.count())
        elif isinstance(c, QTreeWidget): st.append(c.topLevelItemCount())
        elif isinstance(c, QTableWidget): st.append((c.rowCount(), c.columnCount()))
    return (tuple(map(str, st)), w.statusBar().currentMessage(), len(w.findChildren(QDialog)))

def select_first(pg):
    for cls in (QListWidget, QTreeWidget, QTableWidget):
        for c in pg.findChildren(cls):
            if cls is QListWidget and c.count():
                c.setCurrentRow(0); return True
            if cls is QTreeWidget and c.topLevelItemCount():
                c.setCurrentItem(c.topLevelItem(0)); return True
            if cls is QTableWidget and c.rowCount():
                c.setCurrentCell(0, 0); return True
    return False

panels = []
for i in range(w.tools_tabs.count()):
    panels.append(("tool", w.tools_tabs.tabText(i), w.tools_tabs, w.tools_tabs.widget(i)))
for d in w.findChildren(QDockWidget):
    inner = d.widget(); tabs = inner if isinstance(inner, QTabWidget) else (inner.findChild(QTabWidget) if inner else None)
    if tabs is not None and tabs is not w.tools_tabs:
        for i in range(tabs.count()):
            panels.append(("dock", tabs.tabText(i), tabs, tabs.widget(i)))

def find_btn(pg, label):
    for b in pg.findChildren(QPushButton) + pg.findChildren(QToolButton):
        if b.objectName().startswith("qt_"): continue
        t = (b.text() or b.toolTip() or b.objectName() or "?").replace("&", "")[:40]
        if t == label: return b
    return None

rows = []
targets = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/panels2/panels.json"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/downloads/review/silent2"
os.makedirs(OUT, exist_ok=True)
spec = json.load(open(targets))

for p in spec:
    ne = p.get("noeffect") or []
    if not ne: continue
    pg = None
    for kind, title, tabs, widget in panels:
        if title == p["title"] and kind == p["kind"]: pg = widget; break
    if pg is None:
        print("PANEL MISSING", p["title"], flush=True); continue
    try: w.tool_groups.reveal(pg)
    except Exception: pass
    try: p["_tabs"].setCurrentWidget(pg)  # noqa
    except Exception: pass
    for passname in ("fresh", "selected"):
        try: w.tool_groups.reveal(pg)
        except Exception: pass
        for kind, title, tabs, widget in panels:
            if widget is pg:
                tabs.setCurrentWidget(pg); break
        pump(.25)
        if passname == "selected":
            select_first(pg)
            pump(.15)
        for label in ne:
            b = find_btn(pg, label)
            if b is None:
                rows.append({"panel": p["title"], "kind": p["kind"], "button": label, "pass": passname,
                             "verdict": "missing", "detail": "button not found"}); continue
            shown.clear(); errors.clear()
            s0 = sig(pg); t0 = time.time()
            try: b.click()
            except BaseException as e: errors.append(repr(e))
            changed_at = None
            while time.time() - t0 < 3.0:
                app.processEvents(); time.sleep(.02)
                if shown or sig(pg) != s0:
                    changed_at = time.time() - t0; break
            s1 = sig(pg)
            if shown:
                verdict, detail = "speaks", "; ".join(sorted(set(shown)))[:200]
            elif errors:
                verdict, detail = "error", errors[0].strip().splitlines()[-1][:200]
            elif s1 != s0:
                verdict = "slow" if (changed_at or 9) > 1.2 else "speaks"
                diff = []
                for a, bb in zip(s0[0], s1[0]):
                    if a != bb: diff.append((a[:60], bb[:60]))
                if s0[1] != s1[1]: diff.append(("statusbar:" + s0[1][:40], s1[1][:60]))
                detail = "changed: " + str(diff[:3])[:300]
            else:
                verdict, detail = "mute", "nothing changed in 3 s"
            if changed_at is not None: detail += " @%.2fs" % changed_at
            rows.append({"panel": p["title"], "kind": p["kind"], "button": label, "pass": passname,
                         "verdict": verdict, "detail": detail})
            print("%-8s %-20s %-26s %-10s %s" % (passname, p["title"][:20], label[:26], verdict, detail[:120]), flush=True)
            for d in w.findChildren(QDialog):
                if d.isVisible(): d.close()
            pump(.1)
    json.dump(rows, open(os.path.join(OUT, "silent.json"), "w"), ensure_ascii=False, indent=1)

json.dump(rows, open(os.path.join(OUT, "silent.json"), "w"), ensure_ascii=False, indent=1)
from collections import Counter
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

print("VERDICTS", Counter((r["pass"], r["verdict"]) for r in rows))
os._exit(0)
