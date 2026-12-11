"""ports_kill_real: start a REAL listener, find it in the Ports table, kill it through the panel's button."""
import os, sys, time, tempfile, json, subprocess, signal
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QPushButton, QMessageBox
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
app = QApplication(sys.argv)
from zcode.portspanel import PortsPanel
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

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
p = PortsPanel(); p.resize(900, 600); p.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
res = {"listener_pid": srv.pid}
btn = [b for b in p.findChildren(QPushButton) if b.text().startswith("Kill selected port")][0]
btn.click(); pump(.3)
res["no_selection_says"] = p.status.text()
row = None
for r in range(p.ptable.rowCount()):
    if p.ptable.item(r, 1).text() == "8765": row = r
res["row_found"] = row is not None
if row is not None:
    res["row_pid"] = p.ptable.item(row, 2).text()
    p.ptable.setCurrentCell(row, 0); pump(.2)
    res["status_after_select"] = p.status.text()
    assert p.status.text() == "", "stale hint"
    p.grab().save("/downloads/review/fix_shots/ports_selected.png")
    btn.click(); pump(1.5)
    res["after_kill_says"] = p.status.text()
    p.grab().save("/downloads/review/fix_shots/ports_killed.png")
time.sleep(1)
res["process_dead"] = srv.poll() is not None
res["port_gone"] = all(p.ptable.item(r, 1).text() != "8765" for r in range(p.ptable.rowCount()))
if srv.poll() is None: srv.kill()
json.dump(res, open("/downloads/review/ports_kill.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, ensure_ascii=False), flush=True)
os._exit(0)
