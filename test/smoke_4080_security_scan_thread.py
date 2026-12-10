"""Row 144: the security scan does all of its walking off the GUI thread.

The scan was moved to a worker thread earlier, but the panel then walked the whole
folder a second time on the GUI thread just to count the files for the status line,
so on a big project the window still froze -- after the findings were already in.
This test watches every os.walk call the scan makes and records which thread made
it. Any walk on the main thread is the freeze, whatever the status line says.

Red on the code before the fix: _show() called os.walk on the main thread.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4080_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import os, sys, time, tempfile, threading
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import securityscan as ss

real_walk = os.walk
calls = []
def watched_walk(top, *a, **kw):
    calls.append(threading.current_thread() is threading.main_thread())
    return real_walk(top, *a, **kw)
ss.os.walk = watched_walk

base = tempfile.mkdtemp(prefix="scan4080_")
open(os.path.join(base, "Dockerfile"), "w").write("FROM node:latest\nUSER root\n")
open(os.path.join(base, "app.py"), "w").write("import os\nos.system('id')\n")
for i in range(40):
    open(os.path.join(base, "mod%%d.py" %% i), "w").write("x = %%d\n" %% i)

p = ss.SecurityScanPanel()
p.dir.setText(base)
p.scan()
t0 = time.time()
while time.time() - t0 < 25:
    app.processEvents(); time.sleep(0.02)
    st = p.status.text()
    if p.tree.topLevelItemCount() and "جار" not in st and "scanning" not in st.lower():
        break
time.sleep(0.2); app.processEvents()

print("WALKS main=%%d worker=%%d" %% (sum(1 for c in calls if c), sum(1 for c in calls if not c)), flush=True)
print("ROWS %%d" %% p.tree.topLevelItemCount(), flush=True)
print("STATUS %%s" %% p.status.text()[:150], flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=100)
out = r.stdout or ""
print(out.strip()[:800])
if r.returncode: print("STDERR", (r.stderr or "")[-400:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

w = next((l for l in out.splitlines() if l.startswith("WALKS")), "")
rows = next((l for l in out.splitlines() if l.startswith("ROWS")), "")
st = next((l for l in out.splitlines() if l.startswith("STATUS")), "")
main = int(w.split("main=")[1].split()[0]) if "main=" in w else -1
worker = int(w.split("worker=")[1].split()[0]) if "worker=" in w else -1
ck(main == 0, "no walk of the folder happens on the GUI thread", w)
ck(worker >= 1, "the walking happens on a worker thread", w)
ck("ROWS 0" not in rows and rows, "the scan still reports its findings", rows)
ck("43" in st or "42" in st, "the status line still states how many files were checked", st[:90])
print("%d checks, %d failed" % (4, bad))
sys.exit(1 if bad else 0)
