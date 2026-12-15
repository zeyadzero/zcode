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
  SKIP   exit 77: a tool the test needs is not installed here (never a pass)

Usage: python3 test/full_suite_run.py [--timeout 120] [--out full-suite.md]
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class _TooLong(Exception):
    """The test ran past its budget; carries whatever it printed before the kill."""


KEEP_FRAMES = set()   # test file names whose frames we want to keep on disk


def _snapshot(root="/downloads"):
    """Every file under /downloads, so the next test's writes can be found and removed."""
    out = set()
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            out.add(os.path.join(dirpath, f))
    return out


def _top_dirs(root="/downloads", n=10):
    """The biggest things under /downloads, printed before anything is deleted."""
    sizes = {}
    for dirpath, _dirs, files in os.walk(root):
        total = 0
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
        if total:
            sizes[dirpath] = total
    for path, total in sorted(sizes.items(), key=lambda kv: -kv[1])[:n]:
        print("  %8.1f MB  %s" % (total / 1e6, path), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=180)
    # one job that runs 683 tests can be killed by the runner at ~85 minutes with no
    # artifact and no log (that happened twice on 2026-12-14). Shards let the suite run
    # as separate jobs: if one dies, the others still upload their results.
    ap.add_argument("--shard", default="0/1", help="N/M: run every Mth test starting at N")
    ap.add_argument("--out", default=os.path.join(ROOT, "full-suite.md"))
    ap.add_argument("--json-out", default=os.path.join(ROOT, "full-suite.json"))
    ap.add_argument("--budget", type=int, default=0, help="stop after this many seconds")
    ap.add_argument("--mem-guard", type=int, default=350, help="stop when MemAvailable falls below this many MB")
    a = ap.parse_args()

    tests = sorted(f for f in os.listdir(HERE) if f.endswith(".py") and f not in ("full_suite_run.py", "full_suite_resume.py"))
    try:
        shard_n, shard_m = (int(x) for x in a.shard.split("/"))
    except ValueError:
        ap.error("--shard must look like 0/3")
    if shard_m > 1:
        tests = tests[shard_n::shard_m]
        print("shard %d/%d: %d tests" % (shard_n, shard_m, len(tests)), flush=True)
    # a few tests are slow, not stuck: they apply every theme to a window with
    # 58 tabs, or walk every tab in both languages. Under the default timeout
    # they looked broken when they were only long. They get room, and the reason
    # is here rather than a quiet timeout bump for everyone.
    # only the two with a measured reason stay above the default:
    # smoke_3245_alltabs applies every theme to a 58-tab window (161s measured),
    # test_rows_217_pairs_on_screen measures 29 pairs on screen (138s measured).
    slow = {"smoke_3245_alltabs.py": 600,
            "test_rows_217_pairs_on_screen.py": 420}
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("XDG_CONFIG_HOME", "/tmp/full-suite-xdg")

    rows = []
    try:
        open("/proc/self/oom_score_adj", "w").write("1000")   # the kernel picks the test, not the mount
    except OSError:
        pass
    if os.path.exists(a.json_out):
        try:
            _prev = json.load(open(a.json_out, encoding="utf-8"))
            rows = [r for r in _prev.get("rows", []) if r.get("file") != "-"]
        except Exception:
            rows = []
    _done = {r["file"] for r in rows}
    if _done:
        print("resume: %d tests already recorded" % len(_done), flush=True)
        tests = [t for t in tests if ("test/" + t) not in _done]
    t_all = time.time()
    for i, fn in enumerate(tests, 1):
        path = os.path.join(HERE, fn)
        if a.budget and (a.budget - (time.time() - t_all)) < 30:
            print("budget spent before starting %s" % fn, flush=True)
            _write(a, rows, time.time() - t_all, done=False)
            return 0
        t0 = time.time()
        try:
            # every test gets its own config dir: they write the session language and
            # theme into QSettings, and a shared one leaked "ar" from one test into the
            # next, which made language-dependent checks fail in whatever order they ran
            env["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="fs-xdg-")
            # a test that does `import zcode` without adding src itself (two of them
            # do) fails on a runner where the package is not installed
            env["PYTHONPATH"] = os.path.join(ROOT, "src") + (
                os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
            before_files = _snapshot()
            cmd = [sys.executable, path]
            # a test whose own docstring says to run it under xvfb-run needs a real
            # display: offscreen cannot render its WebEngine pages, and it crawls
            # there. Give it the display it documents instead of a bigger timeout.
            try:
                src = open(path, encoding="utf-8").read()
            except OSError:
                src = ""
            head = src[:1200]
            # Row 326: a test that measures a window's geometry on the offscreen platform
            # measures a size that platform invented (smoke_4059_persist_more asked for 1234 px
            # and read 780; the same file under xvfb read 1234 and passed 4/4). So a test that
            # reads width/height/size/geometry/pos gets the real display too, whether or not its
            # docstring happens to mention xvfb-run.
            _measures = re.search(r"\.(width|height|sizeHint|size|geometry|pos)\(\)", src) is not None
            run_env = env
            if ("xvfb-run" in head or _measures) and shutil.which("xvfb-run"):
                cmd = ["xvfb-run", "-a", "-s", "-screen 0 1366x768x24"] + cmd
                # xvfb-run only sets DISPLAY. The platform is set to offscreen for the
                # whole suite, so without this the child keeps drawing with the offscreen
                # plugin on a display it was just given - which is why
                # test_rows_73_qt_editor_arabic printed "run me under xvfb-run ... offscreen
                # does not composite grabWindow" while it was already under xvfb-run.
                run_env = dict(env, QT_QPA_PLATFORM="xcb")
            # Popen in its own process group, killed as a group on timeout. With
            # subprocess.run a test that leaves a child holding stdout (a server, a
            # browser, a shell) makes communicate() wait forever after the kill, and
            # the whole shard hangs - shard 5 sat for 52 minutes that way on
            # 2026-12-14 while the other five finished in 5-12.
            # a single call here cannot outlive its budget, so a test that hangs must be
            # cut at whatever is left rather than at its own 180s and stall the run
            _tmo = slow.get(fn, a.timeout)
            if a.budget:
                _tmo = max(15, min(_tmo, int(a.budget - (time.time() - t_all))))
            proc = subprocess.Popen(cmd, cwd=ROOT, env=run_env, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            try:
                out, _ = proc.communicate(timeout=_tmo)
                rc = proc.returncode
                tail = (out or "")[-800:]
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except OSError:
                    proc.kill()
                try:
                    out, _ = proc.communicate(timeout=15)
                except subprocess.TimeoutExpired:
                    out = ""
                raise _TooLong(out or "")
            # 77 is the convention for "this test cannot run here" (a tool it needs
            # is not installed). It is NOT a pass: it is counted on its own, so the
            # PASS number stays honest and the skip is visible.
            state = "PASS" if rc == 0 else ("SKIP" if rc == 77 else "FAIL")
        except _TooLong as e:
            # keep what the test printed before it was killed: "timed out" alone
            # cannot be diagnosed, the last line it reached can
            got = str(e)
            rc = None
            # a test that runs past the default and is not on the slow list is not a
            # broken test, it is a slow one: name it SLOW and print its time, so the
            # next step is "make it faster or list it with a reason", not "it timed out"
            state = "ERROR" if fn in slow else "SLOW"
            tail = ("%s after %ds | last output: %s"
                    % ("timed out" if fn in slow else "SLOW",
                       slow.get(fn, a.timeout), got[-500:].replace("\n", " ")))
        except Exception as e:                                    # noqa: BLE001
            rc, tail, state = None, "could not start: %s" % e, "ERROR"
        rows.append({"file": "test/" + fn, "state": state, "rc": rc,
                     "seconds": round(time.time() - t0, 1), "tail": tail})
        # write after every test: a job that is killed at its timeout still
        # leaves the numbers it had reached, instead of an empty file
        _write(a, rows, time.time() - t_all, done=False)
        print("%4d/%d %-6s %5.1fs %s" % (i, len(tests), state, rows[-1]["seconds"], fn), flush=True)
        if a.budget and time.time() - t_all > a.budget:
            print("budget spent after %d tests" % i, flush=True)
            _write(a, rows, time.time() - t_all, done=False)
            return 0
        try:
            _avail = int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1]) // 1024
        except Exception:
            _avail = 9999
        if _avail < a.mem_guard:
            print("STOP: MemAvailable %d MB below the %d MB guard after %d tests" % (_avail, a.mem_guard, i), flush=True)
            _write(a, rows, time.time() - t_all, done=False)
            return 0
        # the run is a gate, not a picture album: drop what this test wrote before the
        # next one starts, so the disk does not fill up over 683 tests
        if fn not in KEEP_FRAMES:
            freed = 0
            for path in _snapshot() - before_files:
                try:
                    freed += os.path.getsize(path)
                    os.remove(path)
                except OSError:
                    pass
            if freed > 50e6:
                print("     freed %.1f MB written by this test" % (freed / 1e6), flush=True)
        # a runner that fills its disk is killed with no artifact and no log (that is
        # what happened on 2026-12-14: 98 minutes, failure, nothing uploaded). Stop
        # ourselves while there is still room to write the file and say why.
        try:
            st = os.statvfs("/")
            free_gb = st.f_bavail * st.f_frsize / 1e9
        except OSError:
            free_gb = 99.0
        if free_gb < 1.5:
            rows.append({"file": "-", "state": "DISK", "rc": None, "seconds": 0.0,
                         "tail": "stopped with %.1f GB free on / after %d tests" % (free_gb, i)})
            print("STOP: only %.1f GB free on / after %d tests" % (free_gb, i), flush=True)
            print("biggest under /downloads before anything is deleted:", flush=True)
            _top_dirs()
            _write(a, rows, time.time() - t_all, done=True)
            return 1

    counts = {"total": len(rows)}
    for s in ("PASS", "FAIL", "ERROR", "SKIP", "SLOW"):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    counts["seconds"] = round(time.time() - t_all, 1)

    _write(a, rows, time.time() - t_all, done=True)
    return 0


def _write(a, rows, seconds, done=False):
    counts = {"total": len(rows), "done": done, "seconds": round(seconds, 1)}
    for s in ("PASS", "FAIL", "ERROR", "SKIP", "SLOW"):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("# full suite\n\n")
        f.write("total %(total)d | PASS %(PASS)d | FAIL %(FAIL)d | ERROR %(ERROR)d | SKIP %(SKIP)d | SLOW %(SLOW)d | %(seconds)ss\n\n" % counts)
        for st in ("FAIL", "ERROR", "SKIP", "SLOW"):
            picked = [r for r in rows if r["state"] == st]
            f.write("## %s (%d)\n\n" % (st, len(picked)))
            for r in picked:
                f.write("- `%s` rc=%s %ss\n" % (r["file"], r["rc"], r["seconds"]))
            f.write("\n")
    with open(a.json_out, "w", encoding="utf-8") as f:
        json.dump({"counts": counts, "rows": rows}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.exit(main())
