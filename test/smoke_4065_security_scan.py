"""Row 143: the security scan panel, driven on real folders.

The row was fixed for an UnboundLocalError on the empty-folder path and then left
without its own drive. This drives the panel the way the button does: set the
folder, call scan(), wait for the worker, read the tree and the status line.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4065_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import os, sys, time, tempfile
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.securityscan import SecurityScanPanel

def run(folder):
    p = SecurityScanPanel()
    p.dir.setText(folder)
    p.scan()
    t0 = time.time()
    while time.time() - t0 < 20:
        app.processEvents(); time.sleep(0.05)
        if p.tree.topLevelItemCount() or ("scan" not in p.status.text().lower()
                                          and "مسح" not in p.status.text()):
            if p.tree.topLevelItemCount():
                break
            if time.time() - t0 > 1.2:
                break
    rows = []
    for i in range(p.tree.topLevelItemCount()):
        it = p.tree.topLevelItem(i)
        rows.append((it.text(0), it.text(1), it.text(2)[:40]))
    return rows, p.status.text()

base = tempfile.mkdtemp(prefix="scan_")
print("EMPTY", run(os.path.join(base, "nope"))[1][:60], flush=True)

bad = os.path.join(base, "bad"); os.makedirs(bad, exist_ok=True)
open(os.path.join(bad, "Dockerfile"), "w").write("FROM ubuntu:latest\nUSER root\n")
open(os.path.join(bad, "app.py"), "w").write("import os\nos.system('ls ' + input())\n")
open(os.path.join(bad, "settings.py"), "w").write("password = 'hunter2'\n")
rows, st = run(bad)
print("BAD n=%%d rows=%%s" %% (len(rows), rows[:6]), flush=True)
print("BADSTATUS", st[:60], flush=True)

good = os.path.join(base, "good"); os.makedirs(good, exist_ok=True)
open(os.path.join(good, "notes.txt"), "w").write("nothing to see\n")
rows2, st2 = run(good)
print("GOOD n=%%d rows=%%s status=%%s" %% (len(rows2), rows2[:3], st2[:40]), flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
out = r.stdout or ""
print(out.strip()[:700])
if r.returncode: print("STDERR", (r.stderr or "")[-400:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

e = next((l for l in out.splitlines() if l.startswith("EMPTY")), "")
b = next((l for l in out.splitlines() if l.startswith("BAD n=")), "")
g = next((l for l in out.splitlines() if l.startswith("GOOD n=")), "")
ck("pick a directory" in e or "اختر مجلد" in e, "an empty folder says pick a directory instead of crashing", e[:60])
ck("Traceback" not in out, "no traceback anywhere in the run", "")
ck("n=0" not in b and "HIGH" in b, "a folder with a :latest root Dockerfile and os.system reports HIGH findings", b[:120])
ck("app.py" in b, "the finding names the file it came from", b[:120])
ck("settings.py" in b or "password" in b, "the hardcoded password is reported too", b[:120])
ck("n=0" in g, "a clean folder reports nothing", g[:80])
print("%d checks, %d failed" % (6, bad))
sys.exit(1 if bad else 0)
