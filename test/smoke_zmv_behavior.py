"""zmv in the bundled shell: does it rename, and does -n leave the files alone?

The name being registered as a builtin is not the same as the builtin working. This drives the
shipped shell (vendor/tree/usr/lib/zeroshell/zeroshell.py, the file the deb carries) in a temp
directory and looks at the directory afterwards.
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
for n in ("a.txt", "b.txt"):
    open(os.path.join(d, n), "w").write(n)

out = run("zmv -n '(*).txt' 'x_$1.txt'", d)
left = sorted(os.listdir(d))
ck("zmv -n reports what it would do", "x_a.txt" in out, out.strip()[:60])
ck("zmv -n moves nothing", left == ["a.txt", "b.txt"], str(left))

out = run("zmv '(*).txt' 'x_$1.txt'", d)
left = sorted(os.listdir(d))
ck("zmv renames every file it matched", left == ["x_a.txt", "x_b.txt"], str(left))

d2 = tempfile.mkdtemp()
for n in ("a.txt", "b.txt"):
    open(os.path.join(d2, n), "w").write(n)
out = run("zmv '*.txt' 'same'", d2)
left = sorted(os.listdir(d2))
ck("a pattern that collides moves nothing and says so",
   left == ["a.txt", "b.txt"] and "same name" in out, str(left) + " " + out.strip()[:50])

print("\n%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("FAIL", f)
print("smoke_zmv", "OK" if not fails else "RED")
sys.exit(1 if fails else 0)
