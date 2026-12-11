#!/usr/bin/env python3
"""smoke_3757 (3.90.1): same-name SQLite files, new-table dialog, visible errors,
runbook Start failure path, vagrant libvirt console argv, standalone-first suite tools."""
import os, sys, tempfile, sqlite3, time, stat
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QMessageBox, QFileDialog, QDialog
app = QApplication([])
warns = []
QMessageBox.warning = staticmethod(lambda *a, **k: warns.append(a[2]))
QMessageBox.information = staticmethod(lambda *a, **k: 0)
from zcode import dbclient as D, pinning, terminal, vagrantpanel, zrunbook, main as M

# --- two SQLite files named app.db in different folders ---
paths = []
for d in ("a", "b"):
    p = os.path.join(home, d); os.makedirs(p); f = os.path.join(p, "app.db")
    c = sqlite3.connect(f); c.execute("create table t_%s(id integer primary key, v text)" % d); c.commit(); c.close()
    paths.append(f)
panel = D.DBPanel()
for f in paths:
    QFileDialog.getOpenFileName = staticmethod(lambda *a, f=f, **k: (f, ""))
    panel._open_db()
names = [r["name"] for r in D.load_conns()]
check("two same-named files are two connections", len(names) == 2 and len(set(names)) == 2)
check("both connected, each shows its own table",
      len(panel._backends) == 2 and {"t_a", "t_b"} == {t for b in panel._backends.values() for t in b.list_tables()})
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (paths[0], ""))
panel._open_db()
check("reopening the same path adds no duplicate", len(D.load_conns()) == 2)
junk = os.path.join(home, "x.db"); open(junk, "w").write("not a database at all")
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (junk, ""))
n = len(warns); panel._open_db()
check("non-SQLite file refused with a message", len(warns) == n + 1 and len(D.load_conns()) == 2)

# --- visible errors: excepthook surfaces ---
shown = []
from PyQt5.QtWidgets import QMainWindow
mw = QMainWindow(); mw.show()
M._SHOWN.clear()
try:
    raise ValueError("boom-test")
except ValueError:
    M._surface_error(ValueError, ValueError("boom-test"), "trace")
t0 = time.time()
while time.time() - t0 < 1: app.processEvents()
check("uncaught error shows in the status bar", "boom-test" in mw.statusBar().currentMessage())

# --- runbook Start: failure becomes visible, button recovers ---
from zcode.runbookpanel import RunbookPanel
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

def bad_term(): raise RuntimeError("terminal-gone")
rp = RunbookPanel(bad_term, lambda p: None, None)
rp.start_btn.click()
check("runbook Start failure is shown, button re-enabled",
      rp.start_btn.isEnabled() and "terminal-gone" in rp.state.text() and any("terminal-gone" in w for w in warns))
a = zrunbook.record("same"); b = zrunbook.record("same")
check("two recordings with the same title never share a log", len([x for x in zrunbook.list_sessions()]) >= 2 and len(set(zrunbook.list_sessions())) == len(zrunbook.list_sessions()))

# --- vagrant libvirt console ---
td = tempfile.mkdtemp(); os.makedirs(os.path.join(td, ".vagrant/machines/m/libvirt")); open(os.path.join(td, ".vagrant/machines/m/libvirt/id"), "w").write("dom-1")
argv, det, note = vagrantpanel.machine_console(td, "m", "libvirt", "running", which=lambda n: "/x/" + n if n == "virt-manager" else None)
check("virt-manager console passes --connect before --show-domain-console", argv[:3] == ["virt-manager", "--connect", "qemu:///system"] and "--show-domain-console" in argv)

# --- standalone first ---
sa = tempfile.mkdtemp(); vend = tempfile.mkdtemp()
for d_, ver in ((sa, "standalone"), (vend, "vendor")):
    p = os.path.join(d_, "zeroshell"); open(p, "w").write("#!/bin/sh\necho %s\n" % ver); os.chmod(p, 0o755)
pinning._SUITE_BIN = vend
check("PATH tool wins over the fallback dir", pinning.suite_tool("zeroshell", which=lambda n: os.path.join(sa, n)) == os.path.join(sa, "zeroshell"))
check("fallback dir only when nothing installed", pinning.suite_tool("zeroshell", which=lambda n: None) in ("/usr/bin/zeroshell", os.path.join(vend, "zeroshell")))
print("FAILS:", FAIL or "none")
sys.exit(1 if FAIL else 0)
