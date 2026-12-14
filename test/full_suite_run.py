"""Run every test in test/ and write one result file.

677 of 683 tests were named by no workflow step, so "we have 683 tests" was a
sentence nobody could back up: they existed, they did not run. This runs them
all once and writes down what happened, so the number becomes real. It does not
judge: pass, fail and could-not-run are all counted and the exit code is 0. The
workflow decides what to do with the numbers.

Classification:
  PASS   exit code 0
  FAIL   exit code not 0 (the test ran and said no)
  ERROR  timed out, or the file could not even start (import/syntax error)

Usage: python3 test/full_suite_run.py [--timeout 120] [--out full-suite.md]
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--out", default=os.path.join(ROOT, "full-suite.md"))
    ap.add_argument("--json-out", default=os.path.join(ROOT, "full-suite.json"))
    a = ap.parse_args()

    tests = sorted(f for f in os.listdir(HERE) if f.endswith(".py") and f != "full_suite_run.py")
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("XDG_CONFIG_HOME", "/tmp/full-suite-xdg")

    rows = []
    t_all = time.time()
    for i, fn in enumerate(tests, 1):
        path = os.path.join(HERE, fn)
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, path], cwd=ROOT, env=env,
                               capture_output=True, text=True, timeout=a.timeout)
            rc = p.returncode
            tail = (p.stdout or "")[-400:] + (p.stderr or "")[-400:]
            state = "PASS" if rc == 0 else "FAIL"
        except subprocess.TimeoutExpired:
            rc, tail, state = None, "timed out after %ds" % a.timeout, "ERROR"
        except Exception as e:                                    # noqa: BLE001
            rc, tail, state = None, "could not start: %s" % e, "ERROR"
        rows.append({"file": "test/" + fn, "state": state, "rc": rc,
                     "seconds": round(time.time() - t0, 1), "tail": tail})
        # write after every test: a job that is killed at its timeout still
        # leaves the numbers it had reached, instead of an empty file
        _write(a, rows, time.time() - t_all, done=False)
        print("%4d/%d %-6s %5.1fs %s" % (i, len(tests), state, rows[-1]["seconds"], fn), flush=True)

    counts = {"total": len(rows)}
    for s in ("PASS", "FAIL", "ERROR"):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    counts["seconds"] = round(time.time() - t_all, 1)

    _write(a, rows, time.time() - t_all, done=True)
    return 0


def _write(a, rows, seconds, done=False):
    counts = {"total": len(rows), "done": done, "seconds": round(seconds, 1)}
    for s in ("PASS", "FAIL", "ERROR"):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("# full suite\n\n")
        f.write("total %(total)d | PASS %(PASS)d | FAIL %(FAIL)d | ERROR %(ERROR)d | %(seconds)ss\n\n" % counts)
        for st in ("FAIL", "ERROR"):
            picked = [r for r in rows if r["state"] == st]
            f.write("## %s (%d)\n\n" % (st, len(picked)))
            for r in picked:
                f.write("- `%s` rc=%s %ss\n" % (r["file"], r["rc"], r["seconds"]))
            f.write("\n")
    with open(a.json_out, "w", encoding="utf-8") as f:
        json.dump({"counts": counts, "rows": rows}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.exit(main())
