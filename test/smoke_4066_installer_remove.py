"""Row 117: removing a tool Z Code installed itself.

The removal path was the part of the row nobody had driven. It only ever touches
the user's own ~/.local/bin - no root, no apt - and it says so when the tool is
not there.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4066_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import os, sys
sys.path.insert(0, %r)
from zcode import toolinstaller as ti
print("LOCAL_BIN", ti.LOCAL_BIN, flush=True)
os.makedirs(ti.LOCAL_BIN, exist_ok=True)
exe = os.path.join(ti.LOCAL_BIN, "kubectl")
open(exe, "w").write("#!/bin/sh\necho fake\n"); os.chmod(exe, 0o755)
log = []
ok, msg = ti.user_remove("kubectl", log.append)
print("FIRST ok=%%s msg=%%s exists=%%s log=%%s" %% (ok, msg, os.path.exists(exe), log), flush=True)
log2 = []
ok2, msg2 = ti.user_remove("kubectl", log2.append)
print("SECOND ok=%%s msg=%%s log=%%s" %% (ok2, msg2, log2), flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=120)
out = r.stdout or ""
print(out.strip()[:500])
if r.returncode: print("STDERR", (r.stderr or "")[-300:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

lb = next((l for l in out.splitlines() if l.startswith("LOCAL_BIN")), "")
f = next((l for l in out.splitlines() if l.startswith("FIRST")), "")
s = next((l for l in out.splitlines() if l.startswith("SECOND")), "")
ck(home in lb, "the removal target is the user's own ~/.local/bin, not a system path", lb)
ck("ok=True" in f and "msg=removed" in f, "an installed tool is removed and the call reports removed", f[:110])
ck("exists=False" in f, "the file really is gone from disk", f[:110])
ck("removed /" in f or "اتشال /" in f, "the log names the file it removed, with a space before the path", f[:140])
ck("ok=True" in s, "removing a tool that is not there is not an error", s[:110])
ck("not in" in s, "and it says the tool is not in that folder instead of pretending", s[:160])
print("%d checks, %d failed" % (6, bad))
sys.exit(1 if bad else 0)
