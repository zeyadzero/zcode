"""Row 105 -- what the bundled shell carries, measured on the file the package ships.

The old name said "absent": the test that asserted zmv and zargs were missing is gone, because a
test that measures a feature is missing becomes a trap the day the feature lands.

The row was opened when the bundled shell (1.21.11) had neither zmv nor zargs. The shell now
ships both as builtins (1.21.272, zeroshell.py registers them in the builtin table), so a test
that asserts their absence would be asserting a product state that no longer exists. This
measures the state that does: the shell runs, both names resolve as commands, and the version
the file declares is a real one.

Run: python3 test/test_rows_105_zmv_zargs_absent.py
"""
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHELL = os.path.join(ROOT, "vendor", "tree", "usr", "lib", "zeroshell", "zeroshell.py")

fails = []
checks = []


def check(name, got, want, extra=""):
    checks.append(name)
    ok = got == want
    print("%-62s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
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

for _name in ("zmv", "zargs"):
    out = run("type %s" % _name)
    check("105 %s resolves as a command in the bundled shell" % _name,
          (_name in out) and ("not found" not in out), True, extra=out.strip()[:70])

src = io.open(SHELL, encoding="utf-8").read()
ver = re.search(r'VERSION = "([0-9.]+)"', src)
check("105 the shell file declares a real version", bool(ver and ver.group(1).count(".") >= 2),
      True, extra=ver.group(1) if ver else "no VERSION line")
check("105 both names are registered in the builtin table",
      bool(re.search(r"'zmv':\s*self\.builtin_zmv", src)) and
      bool(re.search(r"'zargs':\s*self\.builtin_zargs", src)), True)

print("\n%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("FAIL", f)
print("smoke_105", "OK" if not fails else "RED")
sys.exit(1 if fails else 0)
