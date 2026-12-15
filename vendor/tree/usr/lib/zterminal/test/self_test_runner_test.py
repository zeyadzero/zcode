#!/usr/bin/env python3
"""`zterminal --self-test` runs the gate the package carries (row 200).

The tests ship in the package on purpose - the proof is made on the unpacked
package - but a user had to know to look in /usr/lib/zterminal/test and run
each file by hand. `--self-test` runs them all, prints one line per test and a
total, and exits non-zero when something is red.

The rules this pins:
  - a green test is PASS, a red one is FAIL, and FAIL makes the exit code 1
  - a SKIP is neither: a machine that cannot measure something (no poppler, no
    fzf) must not turn the user's copy red
  - a package with no test folder says so and exits 2, it does not pretend
  - --json prints the same verdict as data

It runs against throw-away test folders, never the real one, so it cannot
recurse into the gate it is part of.

exit 0 = every check holds, 1 = one does not.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ZT = "/usr/lib/zterminal/zterminal.py"
fails = 0
checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def make_dir(spec):
    """spec: {name: (exit_code, body)} -> a temp test folder."""
    d = tempfile.mkdtemp(prefix="zt-selftest-")
    for name, (code, body) in spec.items():
        with open(os.path.join(d, name), "w") as f:
            f.write("#!/usr/bin/env python3\nimport sys\nprint(%r)\n"
                    "sys.exit(%d)\n" % (body, code))
    return d


ANSI = re.compile(r"\x1b\[[0-9;]*m")


def plain(txt):
    """The runner colours PASS/FAIL/SKIP; the checks read the words."""
    return ANSI.sub("", txt or "")


def run(tdir, *extra):
    env = dict(os.environ)
    env["ZTERMINAL_TEST_DIR"] = tdir
    return subprocess.run([sys.executable, ZT, "--self-test"] + list(extra),
                          capture_output=True, text=True, timeout=120, env=env)


d = make_dir({
    "aaa_green_test.py": (0, "aaa: 3 check(s), 0 failed, exit 0"),
    "bbb_red_test.py": (1, "FAIL something is broken\nbbb: 2 check(s), 1 failed"),
    "ccc_skip_test.py": (0, "SKIP: no tool here, nothing to measure"),
})
r = run(d)
out = plain(r.stdout)
check(r.returncode == 1,
      "a red test makes the run exit 1 (exit %d)" % r.returncode)
check("PASS aaa_green_test.py" in out,
      "a green test reads PASS (%r)" % (out.strip().splitlines()[:1],))
check("FAIL bbb_red_test.py" in out,
      "a red test reads FAIL (%r)"
      % ([l for l in out.splitlines() if "bbb" in l][:1],))
check("SKIP ccc_skip_test.py" in out,
      "a skipping test reads SKIP, not FAIL (%r)"
      % ([l for l in out.splitlines() if "ccc" in l][:1],))
check("1 pass, 1 fail, 1 skip" in out,
      "the total counts the three apart (%r)"
      % ([l for l in out.splitlines() if "skip" in l][:1],))

r = run(d, "--json")
data = json.loads(r.stdout)
check(data["pass"] == 1 and data["fail"] == 1 and data["skip"] == 1,
      "--json reports the same three verdicts (%r)"
      % ({k: data[k] for k in ("pass", "fail", "skip")},))
check(r.returncode == 1, "--json keeps the exit code honest (exit %d)"
      % r.returncode)

# green + skip only: a machine that cannot measure is not a broken copy
d2 = make_dir({
    "aaa_green_test.py": (0, "aaa: 1 check(s), 0 failed, exit 0"),
    "ccc_skip_test.py": (0, "SKIP: poppler is not installed on this machine"),
})
r2 = run(d2)
check(r2.returncode == 0,
      "green plus skip exits 0 - a skip is not a failure (exit %d)"
      % r2.returncode)
check("0 fail" in plain(r2.stdout) and "1 skip" in plain(r2.stdout),
      "and the total says 0 fail (%r)"
      % ([l for l in plain(r2.stdout).splitlines() if "fail" in l][:1],))

# a package built without the tests: say so, do not claim anything ran
r3 = run(os.path.join(tempfile.mkdtemp(prefix="zt-none-"), "absent"))
check(r3.returncode == 2,
      "a missing test folder exits 2 (exit %d)" % r3.returncode)
check("nothing to run" in plain(r3.stderr + r3.stdout),
      "and says there is nothing to run (%r)"
      % ((r3.stderr or r3.stdout).strip()[:80],))

for path in (d, d2):
    for f in os.listdir(path):
        os.unlink(os.path.join(path, f))
    os.rmdir(path)

print("self_test_runner: %d check(s), %d failed, exit %d"
      % (checks, fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
