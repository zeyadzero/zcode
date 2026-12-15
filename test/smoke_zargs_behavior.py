"""zargs in the bundled shell: does it run the command, or print its arguments?

Measured on the shipped file, in a temp directory. The row for zargs stays open until this
passes; the check is a whole output line, because the shell echoes what was typed.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL = os.path.join(ROOT, "vendor", "tree", "usr", "lib", "zeroshell", "zeroshell.py")
checks, fails = [], []


def ck(name, ok, detail=""):
    checks.append(name)
    print("%-58s %s %s" % (name, "OK " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


def run(cmd, cwd):
    r = subprocess.run([sys.executable, SHELL, "-c", cmd], cwd=cwd,
                       capture_output=True, text=True, timeout=120)
    return (r.stdout or "") + (r.stderr or "")


d = tempfile.mkdtemp()
out = run("zargs -- echo hi", d)
lines = [l.strip() for l in out.replace("\r", "").split("\n") if l.strip()]
ck("zargs runs the command it is given (a line of 'hi', not 'echo hi')",
   "hi" in lines and "echo hi" not in lines, str(lines[:4]))

out = run("zargs -n 1 -- echo -- a b", d)
lines = [l.strip() for l in out.replace("\r", "").split("\n") if l.strip()]
ck("zargs splits the list into batches of -n and runs the command on each",
   "a" in lines and "b" in lines, str(lines[:4]))

print("\n%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("FAIL", f)
print("smoke_zargs", "OK" if not fails else "RED")
sys.exit(1 if fails else 0)
