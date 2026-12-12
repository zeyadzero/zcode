"""Row 109 -- the saved line says both numbers when steps and logged commands differ.

The oddity recorded on the row: two recorded commands reported as "(1 steps)". The cause is
that a full-screen program is logged twice (a tui row by the program, a shell row by the shell)
and the two coalesce into one step, so the step count is right and reads like a bug. The line now
carries the command count whenever it differs from the step count.

Run: xvfb-run -a python3 test/test_rows_109_steps_counter.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import runbookpanel as rp  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


# two plain commands -> two steps, two commands, no extra wording
two = [{"type": "cmd", "cmd": "echo one", "exit": 0, "cwd": "/tmp", "t": 1.0},
       {"type": "cmd", "cmd": "pwd", "exit": 0, "cwd": "/tmp", "t": 2.0}]
steps, cmds = rp.count_steps(two)
check("109 two commands are two steps", (steps, cmds), (2, 2))
check("109 and the line says nothing extra", rp.steps_status(steps, cmds), "")

# the recorded case: a full-screen program logged twice, coalesced into one step
tui = [{"type": "tui", "prog": "nano", "argv": ["notes.txt"], "cwd": "/tmp", "t": 10.0, "end": 20.0},
       {"type": "cmd", "cmd": "nano notes.txt", "exit": 0, "cwd": "/tmp", "t": 10.5}]
steps, cmds = rp.count_steps(tui)
check("109 the double-logged launch is one step", steps, 1)
check("109 but two commands were recorded", cmds, 2)
check("109 so the line names both", rp.steps_status(steps, cmds),
      " · 2 أمر مسجّل | 2 recorded commands")

# one command, one step: still quiet
one = [{"type": "cmd", "cmd": "ls", "exit": 0, "cwd": "/tmp", "t": 1.0}]
steps, cmds = rp.count_steps(one)
check("109 one command is one step", (steps, cmds), (1, 1))
check("109 nothing extra on a matching count", rp.steps_status(steps, cmds), "")

# an empty session does not invent a count
check("109 an empty log is zero and zero", rp.count_steps([]), (0, 0))
check("109 and says nothing", rp.steps_status(0, 0), "")

# the panel really uses it: the saved line is built from the helper's two numbers
import inspect  # noqa: E402
src = inspect.getsource(rp.RunbookPanel)
check("109 the saved line uses count_steps", "count_steps(" in src, True)
check("109 and appends the tail", "steps_status(" in src, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
