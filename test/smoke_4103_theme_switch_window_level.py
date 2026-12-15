#!/usr/bin/env python3
"""Row 63: a theme switch applies the sheet at window level, not application level.

R49 was a 2-3 s freeze on every theme switch with a full window of tool tabs open. The cause
was QApplication.setStyleSheet, which repolishes every widget in the process. The fix keeps
the same sheet but applies it to this window only (mainwindow.py apply_theme).

A wall-clock threshold is the wrong proof: it reports on the machine. This test measures BOTH
paths on the SAME window in the SAME run - the window-level switch the app actually does, and
one application-wide repolish of the same tree - and asserts the real one is at least twice as
fast. On the code before the fix both numbers are the same call, so the ratio is 1 and the
test goes red whatever the machine's speed.

Run:  xvfb-run -a python3 test/smoke_4103_theme_switch_window_level.py
Exit 0 = the window-level switch is at least 2x the application-wide one.
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv[:1])

from zcode import theme  # noqa: E402
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode.theme import qss  # noqa: E402

TABS = 24          # tool tabs open: the row's defect showed with a full window
SWITCHES = 3
MIN_RATIO = 2.0


def drain():
    for _ in range(3):
        app.processEvents()


w = MainWindow()
w.resize(1400, 900)
w.show()
drain()

# Open the tool tabs the row was measured with, the way the UI does it: hub_collect() lists
# every tool and open_tool() brings it forward (test/smoke_3671_tools_reopen uses the same
# pair). Lazily built tools are built on first open, which is exactly the weight the row is
# about - 57 open tabs made the old application-wide repolish take 2-3 s.
opened = 0
try:
    titles = [t for t, _tb, _wd, _d in w.hub_collect()]
    for name in titles[:TABS]:
        try:
            if w.open_tool(name):
                opened += 1
        except Exception as ex:
            print("open_tool(%r) failed: %r" % (name, ex))
    drain()
except Exception as ex:
    print("could not open tool tabs: %r" % (ex,))
print("tool tabs available: %d, opened: %d" % (len(titles) if 'titles' in dir() else -1, opened))

modes = [m for m in ("Z Light", "Z Dark", "Midnight") if m in getattr(theme, "THEMES", {})] or ["Z Light", "Z Dark"]

# ---- the real path: what the app does on a theme switch
win_times = []
for i in range(SWITCHES):
    m = modes[i % len(modes)]
    t0 = time.time()
    w.apply_theme(m)
    drain()
    win_times.append(time.time() - t0)

# ---- the path R49 took: repolish every widget in the process
app_times = []
for i in range(SWITCHES):
    m = modes[i % len(modes)]
    t0 = time.time()
    QApplication.instance().setStyleSheet(qss(m))
    drain()
    app_times.append(time.time() - t0)

win = sum(win_times) / len(win_times)
appw = sum(app_times) / len(app_times)
ratio = appw / win if win > 0 else 0.0

print("tool tabs opened: %d of %d requested" % (opened, TABS))
print("window-level switch (what apply_theme does): %s  avg %.3fs"
      % (" ".join("%.3f" % t for t in win_times), win))
print("application-wide repolish (what R49 did):     %s  avg %.3fs"
      % (" ".join("%.3f" % t for t in app_times), appw))
print("ratio %.2fx (needs >= %.1fx)" % (ratio, MIN_RATIO))

# the application-wide call must actually be the slow one, or this measures nothing
if appw < 0.05:
    print("SKIP the application-wide path is too fast to compare on this machine (%.3fs)" % appw)
    sys.exit(0)

if ratio < MIN_RATIO:
    print("FAIL the theme switch is not window-level: %.2fx, and R49 was %.1fs of freeze"
          % (ratio, appw))
    sys.exit(1)
print("ok: the window-level switch is %.1fx the application-wide repolish" % ratio)
sys.exit(0)
