"""Where the first seconds of startup go, by name.

Row 307: the Windows window answered nothing for 15 seconds on one run and fine
on the next. The startup marks in main.py say which phase pays; this says which
call inside the window build pays, with its own number, so the fix has a target
instead of a symptom.

Run it on the machine you want to know about:

    QT_QPA_PLATFORM=offscreen python3 tools/startup_profile.py

It prints the total build time and the direct callees of MainWindow.__init__
sorted by the time they cost, so the same list comes out on Windows and Linux.
Offscreen is a measurement of the build, not of what a user sees: it never opens
a window, so treat the numbers as the cost of construction only.
"""
import cProfile
import io
import os
import pstats
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(["zcode-profile"])
from zcode.mainwindow import MainWindow  # noqa: E402

pr = cProfile.Profile()
pr.enable()
w = MainWindow(None)
pr.disable()

buf = io.StringIO()
st = pstats.Stats(pr, stream=buf)
key = None
for k in st.stats:
    if k[0].endswith("mainwindow.py") and k[2] == "__init__" and k[1] == 251:
        key = k
        break
total = st.stats[key][3] if key else 0.0
st.print_callees("mainwindow.py:251")

rows = []
for line in buf.getvalue().splitlines():
    parts = line.split()
    if len(parts) < 4 or "(" not in parts[-1] or ":" not in parts[-1]:
        continue
    try:
        ncalls = int(parts[0])
        cumtime = float(parts[2])
    except ValueError:
        continue
    where = parts[-1]
    path, _, rest = where.rpartition(":")
    line_no, _, fn = rest.partition("(")
    rows.append((cumtime, ncalls, fn.rstrip(")"), path.split("/")[-1], line_no))
rows.sort(reverse=True)

print("MainWindow build: %.2fs total" % total)
print("%9s %6s  %-32s %s" % ("cumtime", "calls", "function", "where"))
for ct, nc, fn, f, ln in rows[:14]:
    print("%8.2fs %6d  %-32s %s:%s" % (ct, nc, fn, f, ln))
print("sum of all direct callees: %.2fs" % sum(r[0] for r in rows))
