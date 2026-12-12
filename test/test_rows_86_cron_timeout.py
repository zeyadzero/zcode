"""Row 86: the Run-now timeout branch, driven for real.

The branch is subprocess.TimeoutExpired inside _CronRunner.run: the command is killed and the
record comes back with no exit code and "timeout after Ns". It is driven here at a 3-second
timeout on a command that would run for ten, so the branch runs for real and quickly.

The 900 seconds themselves cannot be watched in this environment, and that is measured, not
assumed: a detached process started with setsid+nohup at 08:13 was terminated the moment the
tool call returned ("detached child processes were terminated after bash returned"), so a
900-second wait has to be split across rounds and no round can hold it. What is proven here is
the code path, plus the default value that path would use (900).
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.cronpanel import _CronRunner

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


def drive(cmd, timeout):
    """Run one _CronRunner to completion and hand back its record."""
    box = {}
    r = _CronRunner(cmd, timeout=timeout)
    r.done.connect(lambda rec: box.setdefault("rec", rec))
    t0 = time.time()
    r.start()
    while "rec" not in box and time.time() - t0 < timeout + 20:
        app.processEvents()
        time.sleep(0.02)
    return box.get("rec") or {}


check("86 the default timeout is 900 seconds", _CronRunner("true").timeout, 900)

rec = drive("sleep 10", 3)
check("86 a command that outlives the timeout comes back", bool(rec), True)
check("86 with no exit code", rec.get("exit"), None)
check("86 and the error says it timed out after 3s", rec.get("err"), "timeout after 3s")
check("86 after roughly the timeout, not the command's own length",
      2.5 <= rec.get("secs", 0) <= 6.0, True)
check("86 nothing from the killed command is reported as output", rec.get("out"), "")

# the other side: a command that finishes is not reported as a timeout
rec2 = drive("echo hi; sleep 0.2", 30)
check("86 a command inside its timeout keeps its exit code", rec2.get("exit"), 0)
check("86 and its output", (rec2.get("out") or "").strip(), "hi")
check("86 and no timeout error", rec2.get("err"), "")
check("86 a record carries the wall time it took", isinstance(rec2.get("secs"), float) and rec2["secs"] >= 0, True)
check("86 and the moment it started", len(rec2.get("when", "")), 19)

# a command that fails is a failure, not a timeout
rec3 = drive("exit 3", 30)
check("86 a failing command keeps its exit code", rec3.get("exit"), 3)
check("86 and is not called a timeout", "timeout" in (rec3.get("err") or ""), False)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
