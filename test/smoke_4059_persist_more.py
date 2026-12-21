"""Row 64: font size, panel state and window geometry survive a hard kill too.

Two processes, no clean close: the first sets the three, then SIGKILLs itself;
the second starts and reads them back from the live widgets, not the file.

Run under a real display: xvfb-run -a python3 test/smoke_4059_persist_more.py
The offscreen plugin forces its own minimum-size hint, so a 1234 px window is impossible there and
the width check cannot pass for the right reason. DISPLAY alone is enough to switch the children off
offscreen, so the runner's xvfb-run is picked up without another flag.
"""
import os, sys, tempfile, subprocess, time, signal
home = tempfile.mkdtemp(prefix="zc_4059_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
# HOME is redirected so QSettings starts empty; PyQt5 lives in the real user
# site-packages, so it is put back on the path for the two child processes.
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE)
if os.environ.get("ZC_X11") or os.environ.get("DISPLAY"):
    # real X (Xvfb + a window manager): the offscreen plugin forces its own
    # minimum-size hint, so a 1234 px window is impossible there.
    env.pop("QT_QPA_PLATFORM", None)
else:
    env["QT_QPA_PLATFORM"] = "offscreen"

SET = r'''
import os, sys, time, signal
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
w.resize(1234, 777); w.move(40, 30); w.show()
for _ in range(40): app.processEvents(); time.sleep(0.01)
w.set_editor_pref("size", 17)
w.tools_dock.hide()
for _ in range(40): app.processEvents(); time.sleep(0.01)
time.sleep(1.6)   # the layout write is debounced; a second is the exposure window
for _ in range(20): app.processEvents(); time.sleep(0.01)
print("SET size=%%s geo=%%s tools=%%s" %% (17, w.size().width(), w.tools_dock.isVisible()), flush=True)
os.kill(os.getpid(), signal.SIGKILL)
''' % SRC

CHK = r'''
import os, sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode import editor as _ed
w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
w.show()
for _ in range(60): app.processEvents(); time.sleep(0.01)
print("RESULT size=%%s width=%%s tools=%%s"
      %% (_ed.PREFS.get("size"), w.size().width(), w.tools_dock.isVisible()), flush=True)
''' % SRC

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

sp = os.path.join(home, "set.py"); cp = os.path.join(home, "check.py")
open(sp, "w").write(SET); open(cp, "w").write(CHK)
r1 = subprocess.run([sys.executable, sp], env=env, capture_output=True, text=True, timeout=120)
print("SET:", (r1.stdout or "").strip()[:120], "rc=", r1.returncode)
ck("SET size=17" in r1.stdout, "the first process set the three values", (r1.stdout or "")[:60])
ck(r1.returncode == -signal.SIGKILL, "it was killed hard, not closed", str(r1.returncode))

r2 = subprocess.run([sys.executable, cp], env=env, capture_output=True, text=True, timeout=120)
out = (r2.stdout or "").strip()
line = next((l for l in out.splitlines() if l.startswith("RESULT ")), "")
print("CHECK:", line)
# the applied font on the real editor widget, not the setting that was written
ck("size=17" in line, "the editor font size was read back after the hard kill", line)
ck("tools=False" in line, "the tools panel came back closed, as it was left", line)
ck("width=1234" in line, "the window width came back", line)

print("%d checks, %d failed" % (4, bad))
sys.exit(1 if bad else 0)
