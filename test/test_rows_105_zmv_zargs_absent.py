"""Row 105 -- zmv and zargs are absent from the bundled zeroshell, measured, not assumed.

The row kept two commands as "unproven" because the bundled shell (1.21.11) does not carry
them. This turns that into a measurement against the shell that ships inside Z Code: the two
names are not commands there, so the honest state is "not in this shell", not "not yet tested".

Run: python3 test/test_rows_105_zmv_zargs_absent.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHELL = os.path.join(ROOT, "vendor", "tree", "usr", "lib", "zeroshell", "zeroshell.py")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


check("105 the bundled shell is in the tree", os.path.exists(SHELL), True)
if not os.path.exists(SHELL):
    print("\nFAILED: shell missing")
    sys.exit(1)


def run(cmd):
    r = subprocess.run([sys.executable, SHELL, "-c", cmd], cwd=os.path.dirname(SHELL),
                       capture_output=True, text=True, timeout=120)
    return (r.stdout or "") + (r.stderr or "")


out = run("echo probe-ok")
check("105 the bundled shell runs", "probe-ok" in out, True, extra=out.strip()[:60])

out = run("zmv -n '*.txt' 'x_$1'")
check("105 zmv is not a command in the bundled shell", "command not found" in out, True,
      extra=out.strip()[:70])

out = run("zargs -- echo hi")
check("105 zargs is not a command in the bundled shell", "command not found" in out, True,
      extra=out.strip()[:70])

# and it is the version the row names: the banner, not an assumption
r = subprocess.run([sys.executable, SHELL, "--version"], cwd=os.path.dirname(SHELL),
                   capture_output=True, text=True, timeout=120)
banner = (r.stdout or "") + (r.stderr or "")
check("105 the shell is 1.21.11 as recorded", "1.21.11" in banner, True, extra=banner.strip()[:60])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
