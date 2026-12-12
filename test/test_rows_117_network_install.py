"""Row 117: a real download really installs a tool (not a stubbed one).

The row's open item said the real network install had not been proved on his machine: Remove
was driven, install was not. This runs the shipping `user_install` against the live URL it
uses in production, into a throwaway LOCAL_BIN, and then executes the thing it installed.

kubectl is the smallest single-binary case: one GET, no archive. No network -> exit 2 with a
plain sentence, because a silent skip proves nothing.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import toolinstaller as TI  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


D = tempfile.mkdtemp(prefix="r117-")
TI.LOCAL_BIN = D                       # everything lands here, nothing touches his ~/.local/bin
TI.STATE_DIR = os.path.join(D, "state")

lines = []
def log(s):
    lines.append(str(s))
    print("   log: " + str(s)[:120])


check("kubectl is not on PATH before the install", shutil.which("kubectl") is None)

ok, msg = TI.user_install("kubectl", log)
if not ok and ("URLError" in msg or "timed out" in msg or "Temporary failure" in msg
               or "Name or service" in msg or "Connection" in msg):
    print("no network: %s - this check needs the live URL the installer uses" % msg[:120])
    sys.exit(2)
check("user_install reported success (%s)" % msg[:60], ok, msg)

exe = os.path.join(D, "kubectl")
check("the binary is in the installer's own bin dir", os.path.exists(exe), D)
check("it is executable", os.access(exe, os.X_OK))
check("it is not empty", os.path.getsize(exe) > 1_000_000 if os.path.exists(exe) else False,
      os.path.getsize(exe) if os.path.exists(exe) else 0)

if os.path.exists(exe):
    r = subprocess.run([exe, "version", "--client"], capture_output=True, text=True, timeout=60)
    out = (r.stdout + r.stderr).strip()
    check("the installed kubectl runs and names a version", r.returncode == 0 and "v1." in out, out[:120])
    check("the version came from the binary we just installed, not from a system copy",
          os.path.realpath(exe).startswith(os.path.realpath(D)), os.path.realpath(exe))
    check("the download log names the URL it used",
          any("dl.k8s.io/release" in l for l in lines), lines[:3])

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
