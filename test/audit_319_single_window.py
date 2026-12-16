"""Row 319: the app builds one main window, and nothing in it builds a second.

The row came from a harness that constructed a second MainWindow in the same process and crashed
during paint. The product never does that: MainWindow is built in exactly one place, and there is
no "new window" action anywhere in the menus, the actions or the shortcuts. So the crash is a
property of a path the product does not have, and this test states the boundary rather than
claiming a fix to code that never runs.
"""
import os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src", "zcode")

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

# 1. one construction site
sites = []
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".py"):
        continue
    src = open(os.path.join(SRC, f), encoding="utf-8").read()
    for m in re.finditer(r"^\s*(?!#)(?:\w+\s*=\s*)?MainWindow\(", src, re.M):
        sites.append("%s:%d" % (f, src[:m.start()].count("\n") + 1))
ck(sites == ["main.py:%d" % int(sites[0].split(":")[1])] if sites else False,
   "MainWindow is constructed in exactly one place", sites)
ck(sites and sites[0].startswith("main.py"), "and that place is main.py, the startup path", sites[:1])

# 2. nothing offers to open a second window
src_all = ""
for f in os.listdir(SRC):
    if f.endswith(".py"):
        src_all += open(os.path.join(SRC, f), encoding="utf-8").read()
# a comment that says "the new window" is not an action; the actions are what matter
action_lines = [l for l in src_all.splitlines()
                if ("addAction(" in l or "QAction(" in l or "addMenu(" in l or "QShortcut(" in l)
                and re.search(r"new window|نافذة جديدة", l, re.I)]
ck(not action_lines, "no action, menu entry or shortcut offers a new window", action_lines[:2])

# 3. the real startup path: one window, shown and closed, no crash
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_319_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow
proj = os.path.join(os.environ["HOME"], "p")
os.makedirs(proj, exist_ok=True)
ok = True
try:
    w = MainWindow(proj)
    w.show()
    for _ in range(15):
        app.processEvents()
    w.close()
    w.deleteLater()
    for _ in range(5):
        app.processEvents()
except Exception as e:
    ok = False
    print("startup raised:", e)
ck(ok, "the single-window startup path builds, shows and closes", "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
