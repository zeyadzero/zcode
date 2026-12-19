#!/usr/bin/env python3
"""smoke_3908_hints: prove every fixed "silent" button now says something.

For each case: open the panel, click the button with nothing filled in, then
read what the panel told the user (status label, hint label, toast, or a
recorded dialog) and save a screenshot of that panel as evidence.

Writes <OUTDIR>/hints.json plus one PNG per case. Exit code 0 only when every
case spoke.
"""
import os, sys, tempfile, json, time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QMessageBox, QDialog, QFileDialog, QInputDialog, QMenu,
                             QWidget, QLabel, QPushButton, QToolButton, QDockWidget, QTabWidget,
                             QPlainTextEdit, QTextEdit, QLineEdit)
from PyQt5.QtCore import QProcess
from PyQt5.QtGui import QDesktopServices

dialogs = []
QMessageBox.information = staticmethod(lambda *a, **k: (dialogs.append(str(a[2]) if len(a) > 2 else ""), 0)[1])
QMessageBox.warning = staticmethod(lambda *a, **k: (dialogs.append(str(a[2]) if len(a) > 2 else ""), 0)[1])
QMessageBox.critical = staticmethod(lambda *a, **k: (dialogs.append(str(a[2]) if len(a) > 2 else ""), 0)[1])
QMessageBox.question = staticmethod(lambda *a, **k: (dialogs.append("question"), QMessageBox.No)[1])
QMessageBox.exec_ = lambda self: (dialogs.append(self.text()), 0)[1]
QDialog.exec_ = lambda self: 0
QMenu.exec_ = lambda self, *a, **k: None
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
QDesktopServices.openUrl = staticmethod(lambda u: True)
QProcess.startDetached = staticmethod(lambda *a, **k: True)

class FakeP:
    def __init__(self, *a, **k): self.pid = 0; self.returncode = 0
    def __getattr__(self, n): return lambda *a, **k: (None if n != "communicate" else (b"", b""))
import subprocess
subprocess.Popen = FakeP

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

w = MainWindow(); w.show(); w.resize(1366, 768)
app.processEvents()

def pump(t=.3):
    e = time.time() + t
    while time.time() < e:
        app.processEvents(); time.sleep(.01)

pump(1.5)

panels = []
for i in range(w.tools_tabs.count()):
    panels.append(("tool", w.tools_tabs.tabText(i), w.tools_tabs, w.tools_tabs.widget(i)))
for d in w.findChildren(QDockWidget):
    inner = d.widget(); tabs = inner if isinstance(inner, QTabWidget) else (inner.findChild(QTabWidget) if inner else None)
    if tabs is not None and tabs is not w.tools_tabs:
        for i in range(tabs.count()):
            panels.append(("dock", tabs.tabText(i), tabs, tabs.widget(i)))

CASES = [
    ("Git", "Diff", "Pick a changed file"),
    ("Search", "Search", "Type what to search"),
    ("Search", "Replace all", "Type what to find"),
    ("JSON⇄YAML", "JSON → YAML", "Paste JSON or YAML"),
    ("JSON⇄YAML", "YAML → JSON", "Paste JSON or YAML"),
    ("JSON⇄YAML", "Pretty JSON", "Paste JSON or YAML"),
    ("Crypto", "Decode", "Paste a token"),
    ("Crypto", "Verify", "Paste a token"),
    ("Mermaid", "Render", "Write or paste a diagram", "mermaid_empty"),
    ("AI", "Send", "Type a question"),
    ("Runbook", "Preview", "Pick a runbook entry"),
    ("Runbook", "Open in IDE", "Pick a runbook entry"),
    ("Servers", "add", "Type the server address"),
    ("Servers", "ping all", "Add a server first"),
    ("Servers", "remove", "Pick a server row"),
    (".env", "Save", "Type the .env file path"),
    ("Web Servers", "Enable site", "Pick a site file"),
    ("Z Draw", "rename", "Select a shape"),
    ("Debug", "remove", "Pick a breakpoint"),
    ("Debug", "remove all", "No breakpoints"),
    ("Commands", "Stop (Ctrl+C)", "No terminal tab"),
    ("Metrics", "Generate prometheus.yml", "rebuilt"),
    ("Tools", "Copy", "nothing to copy", "tools_base64"),
    ("Remote", "Delete", "Pick a saved connection"),
    ("Workspace", "Reload", "connect first"),
]

def find_btn(pg, label):
    """Prefer a button the user can actually see in the panel's current tab."""
    best = None
    for vis in (True, False):
        for b in pg.findChildren(QPushButton) + pg.findChildren(QToolButton):
            if b.objectName().startswith("qt_"): continue
            if vis and not b.isVisibleTo(pg): continue
            t = (b.text() or b.toolTip() or "").replace("&", "").strip()
            if not t: continue
            if t == label: return b
            if best is None and (t.startswith(label) or label.startswith(t.split(" | ")[0])):
                best = b
    return best

def said(pg):
    """Everything the panel currently tells the user, joined."""
    bits = []
    for c in pg.findChildren(QLabel):
        if c.text().strip(): bits.append(c.text().strip())
    for name in ("toast",):
        t = getattr(pg, name, None)
        if t is not None and getattr(t, "isVisible", lambda: False)() and t.text().strip():
            bits.insert(0, t.text().strip())
    for c in pg.findChildren(QPlainTextEdit) + pg.findChildren(QTextEdit):
        txt = c.toPlainText().strip()
        if txt and len(txt) < 400: bits.append(txt)
    return "\n".join(bits)

OUT = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/fix_shots"
os.makedirs(OUT, exist_ok=True)
rows = []
row_prep = {}
for _c in CASES:
    if len(_c) > 3:
        row_prep[_c[0]] = _c[3]
for title, label, expect, *_ in CASES:
    pg = None
    for kind, t, tabs, widget in panels:
        if t == title: pg = widget; tabs_ = tabs; break
    if pg is None:
        rows.append({"panel": title, "button": label, "ok": False, "why": "panel not found"}); continue
    try: w.tool_groups.reveal(pg)
    except Exception: pass
    tabs_.setCurrentWidget(pg); pump(.25)
    # row 313: a tool page that has not been opened is a _LazyToolPage placeholder, and the
    # real page replaces it when the tab becomes current. The test kept the placeholder, so
    # every button in those panels read "button not found". Re-read the tab after the swap.
    if os.environ.get("ZC_HINTS_LAZY") != "keep":   # mutation: keep the placeholder, the old bug
        _cur = tabs_.currentWidget()
        if _cur is not None and _cur is not pg:
            pg = _cur
            pump(.15)
    prep = row_prep.get(title)
    if prep == "mermaid_empty":
        try: pg.src.setPlainText("")
        except Exception: pass
        pump(.1)
    elif prep == "tools_base64":
        try:
            inner = pg.findChild(QTabWidget)
            inner.setCurrentIndex(0)
        except Exception: pass
        pump(.1)
    dialogs.clear()
    b = find_btn(pg, label)
    if b is None:
        rows.append({"panel": title, "button": label, "ok": False, "why": "button not found"}); continue
    try: b.click()
    except BaseException as e:
        rows.append({"panel": title, "button": label, "ok": False, "why": "exception " + repr(e)[:120]}); continue
    pump(.6)
    text = said(pg) + "\n" + "\n".join(dialogs)
    ok = expect.lower() in text.lower()
    slug = "".join(ch if ch.isalnum() else "_" for ch in "%s_%s" % (title, label))[:50]
    try: w.grab().save(os.path.join(OUT, slug + ".png"))
    except Exception: pass
    rows.append({"panel": title, "button": label, "ok": ok, "expect": expect,
                 "saw": text.replace("\n", " / ")[:220], "shot": slug + ".png"})
    print(("PASS " if ok else "FAIL ") + "%-14s %-26s %s" % (title, label, text.replace("\n", " / ")[:100]), flush=True)

json.dump(rows, open(os.path.join(OUT, "hints.json"), "w"), ensure_ascii=False, indent=1)
bad = [r for r in rows if not r["ok"]]
print("CASES", len(rows), "pass", len(rows) - len(bad), "fail", len(bad), flush=True)
for r in bad: print("  FAIL", r["panel"], "|", r["button"], "|", r.get("saw", r.get("why"))[:150], flush=True)
os._exit(0 if not bad else 1)
