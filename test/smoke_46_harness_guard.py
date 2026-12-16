#!/usr/bin/env python3
"""The harness rule itself: a child that died is HARNESS ERROR, not a failed measurement.

smoke_4060 read a dead child as eight failed checks, and a row's proof was written on that.
test/harness_guard.py is the one place the rule lives now, and this test proves it: a child
that prints nothing makes the guard exit 2 with the child's stderr, and a child that prints
its measurement line passes through.

The suite's own classifier (test/full_suite_run.py) applies the same rule to every test that
does not use the guard: non-zero exit with no measurement line is counted as HARNESS.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from harness_guard import require_lines  # noqa: E402

DIES = "import sys\nraise AttributeError('no such attribute')\n"
MEASURES = "print('WIDE cut=[] empty=0')\nprint('NARROW cut=[] empty=0')\n"

fails = 0
checked = 0


def check(ok, what, got, want):
    global fails, checked
    checked += 1
    print("  %-56s %-28s %s" % (what, got, "OK" if ok else "FAIL (want %s)" % want))
    if not ok:
        fails += 1


def run_child(src):
    path = os.path.join(tempfile.mkdtemp(), "child.py")
    open(path, "w").write(src)
    return subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=60)


# 1) a child that dies: the guard must leave with 2 and say HARNESS ERROR with the stderr
probe = os.path.join(tempfile.mkdtemp(), "probe.py")
open(probe, "w").write(
    "import sys, subprocess\n"
    "sys.path.insert(0, %r)\n"
    "from harness_guard import require_lines\n"
    "r = subprocess.run([sys.executable, '-c', %r], capture_output=True, text=True)\n"
    "require_lines(r.stdout, r, ('WIDE', 'NARROW'), 'the child died before reporting')\n"
    "print('GUARD DID NOT FIRE')\n" % (HERE, DIES))
g = subprocess.run([sys.executable, probe], capture_output=True, text=True, timeout=60)
out = (g.stdout or "") + (g.stderr or "")
check(g.returncode == 2, "a dead child leaves with code 2", g.returncode, 2)
check("HARNESS ERROR" in out, "it says HARNESS ERROR", "HARNESS ERROR" in out, True)
check("AttributeError" in out, "it prints the child's stderr", "AttributeError" in out, True)
check("GUARD DID NOT FIRE" not in out, "the test never reaches its checks", "GUARD DID NOT FIRE" in out, False)

# 2) a child that measures: the guard passes the output through and the test goes on
r = run_child(MEASURES)
try:
    got = require_lines(r.stdout, r, ("WIDE", "NARROW"))
    ok = "WIDE" in got and "NARROW" in got
except SystemExit:
    ok = False
check(ok, "a child that measured passes through", ok, True)

# 3) the suite's classifier counts the same case as HARNESS, not FAIL
src = open(os.path.join(HERE, "full_suite_run.py"), encoding="utf-8").read()
check('state = "HARNESS"' in src and "_MEASURED.search(out" in src,
      "the suite classifies it as HARNESS", 'state = "HARNESS"' in src, True)

print("checked %d measurements" % checked)
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.stdout.flush()
sys.exit(0 if not fails else 1)
