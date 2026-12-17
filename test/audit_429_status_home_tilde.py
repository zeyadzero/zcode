#!/usr/bin/env python3
"""Row 429: the status bar showed the full home path; it must show the home directory as `~`.

Owner, 17 Dec 13:34: the frame carried `/home/sandbox/projects/demo/main.py`, which names the
shooting account and reads like no real editor. Every editor shows the path relative to the
project or with `~`. This is a product change, not a frame workaround.
"""
import os, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

home = tempfile.mkdtemp(prefix="zc429_home_")
proj = os.path.join(home, "projects", "demo")
os.makedirs(proj)
f = os.path.join(proj, "main.py")
with open(f, "w", encoding="utf-8") as fh:
    fh.write("print('x')\n")
os.environ["HOME"] = home            # expanduser reads HOME on POSIX, per call

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import mainwindow as MW

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

w = MW.MainWindow()
w.new_tab(path=f)
for _ in range(10):
    app.processEvents()
shown = w.sb_file.text()
check("the status bar names the file", shown.endswith("main.py"), "shown=%r" % shown)
check("the home directory shows as ~", shown.startswith("~"), "shown=%r" % shown)
check("the shooting account name is gone", "zc429_home" not in shown and home not in shown, "shown=%r" % shown)

# a path outside the home directory keeps its own shape
other = tempfile.mkdtemp(prefix="zc429_out_")
f2 = os.path.join(other, "a.py")
open(f2, "w").write("x = 1\n")
w.new_tab(path=f2)
for _ in range(10):
    app.processEvents()
shown2 = w.sb_file.text()
check("a path outside home is unchanged", shown2 == f2, "shown=%r want %r" % (shown2, f2))

# the explorer's path box shows the same shape (row 429 covers both places)
shown3 = w.explorer.path_edit.text()
check("the explorer path box shows ~/ (a bare ~ reads as an empty box)", shown3 == "~/", "shown=%r" % shown3)
check("the explorer path box has no account name", "zc429_home" not in shown3, "shown=%r" % shown3)

print("RESULT:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(0 if not fails else 1)
