"""Row 295: the terminal area gets a usable height at a small window size.

On the Windows runner the window was 1024x768 and the terminal tab's view came
out three rows tall (the log said view.rows=3), so a command's answer had nowhere
to appear - which is part of why the tab looked black. This builds the real main
window at that size, offscreen, and asks how many rows the terminal view has.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode.mainwindow import MainWindow  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


w = MainWindow(None)
w.resize(1024, 768)
w.show()
for _ in range(6):
    app.processEvents()
term = w.terminal
view = term.current_tab().view if hasattr(term, "current_tab") else None
if view is None:
    # fall back to the first child terminal view
    from zcode.emulator import EmulatorView
    views = term.findChildren(EmulatorView)
    view = views[0] if views else None
check("the terminal has a view", view is not None)
if view is not None:
    check("the terminal view is at least 8 rows tall at 1024x768", view.rows >= 8,
          "rows=%r height=%r" % (view.rows, view.height()))
    check("and it is at least 60 columns wide", view.cols >= 60, "cols=%r" % (view.cols,))
w.close()

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
