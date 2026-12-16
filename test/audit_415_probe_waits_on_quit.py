"""Row 415: the dashboard's probe is waited for before the app exits.

The gate kept going red on a passing smoke with "QThread: Destroyed while thread is still running"
and exit 134. The scan added to smoke_boot pointed at dashboard._Probe: it starts a thread that
runs docker and git, and nothing waited for it, so an app that quits while it is running destroys a
live QThread and Qt aborts the process.

  a  the probe really is running right after the dashboard is built
  b  when the app says it is quitting, the probe is no longer running
  c  a second quit is harmless (the object may already be gone)

    xvfb-run -a python3 test/audit_415_probe_waits_on_quit.py
    ZC415_MUTATION=noconnect xvfb-run -a python3 test/audit_415_probe_waits_on_quit.py   (must go red)
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_415_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication                    # noqa: E402

app = QApplication([])
from zcode import dashboard, todopanel                       # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=10):
    for _ in range(k):
        app.processEvents()


MUT = os.environ.get("ZC415_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

# a probe that takes long enough to still be running when the app quits - docker and git are not
# on this box, so the real one finishes in microseconds and the window is a coin toss
_orig_run = dashboard._Probe.run


def _slow_run(self):
    time.sleep(1.2)
    self.done.emit("Docker: 0 running | Docker: الحاويات قيد التشغيل: 0",
                   "⎇ Git: clean | ⎇ Git: نظيف")


dashboard._Probe.run = _slow_run

if MUT == "noconnect":
    # the behaviour this row was filed against: nothing waited for the probe
    _orig_init = dashboard.Dashboard.__init__

    def _init_no_connect(self, *a, **k):
        _orig_init(self, *a, **k)
        try:
            app.aboutToQuit.disconnect(self.shutdown)
        except TypeError:
            pass
    dashboard.Dashboard.__init__ = _init_no_connect

def _running(probe):
    """True while the thread runs. A C++ object already deleted means the thread is gone."""
    try:
        return probe is not None and probe.isRunning()
    except RuntimeError:
        return False


d = dashboard.Dashboard(lambda p: None, lambda: [])
pump(30)
ck(_running(d._probe), "the probe is running right after the dashboard is built")

app.aboutToQuit.emit()          # what Qt does when the window closes and the app exits
pump(10)
ck(not _running(d._probe), "and it is not running once the app says it is quitting")

d.shutdown()                    # a second call must not raise on a gone C++ object
ck(True, "a second shutdown is harmless")

# the thread the smoke's own scan named: the todo panel's project scan
_orig_scan_run = todopanel._ScanWorker.run


def _slow_scan(self):
    time.sleep(1.2)
    self.done.emit([])


todopanel._ScanWorker.run = _slow_scan
project = os.path.join(os.environ["HOME"], "proj")
os.makedirs(project, exist_ok=True)
open(os.path.join(project, "a.py"), "w").write("# TODO: one\n")
tp = todopanel.TodoPanel(lambda: project, lambda *a: None)
pump(30)
ck(_running(tp._worker), "the todo scan is running right after the panel is built")
app.aboutToQuit.emit()
pump(10)
ck(not _running(tp._worker), "and the todo scan is waited for too when the app quits")
todopanel._ScanWorker.run = _orig_scan_run

dashboard._Probe.run = _orig_run
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
