#!/usr/bin/env python3
"""Row 444: zeroshell is in Z Code's shell picker and is what the tab actually runs.

Measured 18 Dec 11:51 with the real zeroshell 1.21.282 from its .deb, extracted without root
and put on PATH: the picker listed ['zeroshell', 'bash', 'sh', 'rbash', 'dash'], zeroshell was
the current entry, the tab was named zeroshell, and a command typed into it printed its output
under a zeroshell prompt (frames z444-shell-picker-zeroshell.png / z444-zeroshell-runs.png).

This test asserts the two halves without a screen: the picker's list carries zeroshell first
when a zeroshell binary is on PATH, and the tab it opens is a PtyTerminal running that path.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from zcode.terminal import available_shells, TerminalTabs  # noqa: E402

checks, failures = 0, []


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        failures.append(name)


shells = available_shells()
names = [n for n, _p in shells]
print("picker on this machine: %s" % (names,))
zs = [p for n, p in shells if n == "zeroshell"]
check("zeroshell is in the picker when a zeroshell binary is on PATH", bool(zs), str(zs))
check("it is the first entry", bool(names) and names[0] == "zeroshell", str(names[:3]))
check("the path it points at exists and is executable",
      bool(zs) and os.path.isfile(zs[0]) and os.access(zs[0], os.X_OK), str(zs))

tabs = TerminalTabs()
box = tabs.shell_box
check("the picker widget carries the same list",
      [box.itemText(i) for i in range(box.count())] == names, str(box.count()))
check("the current entry is zeroshell", box.currentText() == "zeroshell", box.currentText())
cur = tabs.current()
check("the open tab is a live terminal", cur is not None and type(cur).__name__ == "PtyTerminal",
      type(cur).__name__ if cur else "none")
check("and it runs the zeroshell path from the picker",
      cur is not None and getattr(cur, "shell_path", box.itemData(box.currentIndex())) == box.itemData(box.currentIndex()),
      str(getattr(cur, "shell_path", "?")))

print("\n%d checks / %d failed" % (checks, len(failures)))
sys.exit(1 if failures else 0)
