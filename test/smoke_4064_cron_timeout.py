"""Row 50: the Run-now timeout branch of the cron runner, driven for real.

A command that outlives the timeout must come back as a timeout record, not hang
the dock; a command that finishes must not be reported as a timeout.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4064_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.cronpanel import _CronRunner

def drive(cmd, timeout):
    box = {}
    r = _CronRunner(cmd, timeout=timeout)
    r.done.connect(lambda rec: box.update(rec))
    r.start()
    t0 = time.time()
    while not box and time.time() - t0 < 30:
        app.processEvents(); time.sleep(0.02)
    r.wait(5000)
    return box

print("DEFAULT", _CronRunner.__init__.__defaults__, flush=True)
slow = drive("sleep 4", 1)
print("SLOW err=%%s exit=%%s secs=%%s" %% (slow.get("err"), slow.get("exit"), slow.get("secs")), flush=True)
fast = drive("echo zc-ok", 900)
print("FAST out=%%s exit=%%s err=%%r" %% ((fast.get("out") or "").strip(), fast.get("exit"), fast.get("err")), flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
out = r.stdout or ""
print(out.strip()[:400])
if r.returncode: print("STDERR", (r.stderr or "")[-300:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

d = next((l for l in out.splitlines() if l.startswith("DEFAULT")), "")
s = next((l for l in out.splitlines() if l.startswith("SLOW")), "")
f = next((l for l in out.splitlines() if l.startswith("FAST")), "")
ck("900" in d, "the runner's own timeout is 900 s", d)
ck("timeout after 1s" in s, "a command that outlives the timeout comes back as a timeout", s)
ck("exit=None" in s, "and carries no exit code, so it is not mistaken for a failure", s)
ck("out=zc-ok" in f and "exit=0" in f, "a command that finishes is not reported as a timeout", f)
print("%d checks, %d failed" % (4, bad))
sys.exit(1 if bad else 0)
