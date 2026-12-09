#!/usr/bin/env python3
"""smoke_3954: no menu may be taller than a laptop screen (row 226).

Zeyad's report: submenus come up partly shown and he has to hold the side to
scroll, or enter another menu and come back. Measured cause candidate: the two
longest menus need 880 px, so on a 1366x768 laptop they cannot fit and Qt
clips/scrolls them.

This pins the invariant: every menu and submenu in the real menu bar must fit
inside 720 px (768 minus the title bar and a margin). It is a design limit, not
a screen measurement, so it gives the same answer on any machine.
"""
import os
import sys
import tempfile
import time

os.environ["HOME"] = tempfile.mkdtemp(prefix="/tmp/menufit-")
os.environ.pop("QT_QPA_PLATFORM", None)   # real font metrics: offscreen reports smaller menus
os.environ.setdefault("DISPLAY", ":99")
os.environ.setdefault("ZCODE_GUIDE_MODE", "0")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []
LAPTOP_MENU_ROOM = 720          # 768 px screen minus window chrome and margin


def check(name, cond, detail=""):
    print(("ok  " if cond else "FAIL") + " " + name + ((" :: " + detail) if detail else ""))
    if not cond:
        FAIL.append(name)


from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1200, 800)
w.show()


def pump(sec):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.processEvents()
        time.sleep(0.03)


pump(1.0)
try:
    w._lazy_extras()
except Exception:
    pass
pump(0.6)

offenders = []
seen = 0


def probe(menu, name):
    global seen
    seen += 1
    hint = menu.sizeHint().height()
    acts = len([a for a in menu.actions() if not a.isSeparator()])
    if hint > LAPTOP_MENU_ROOM:
        offenders.append((name, acts, hint))
    for a in menu.actions():
        if a.menu() is not None:
            probe(a.menu(), name + " > " + a.text().split("|")[0].strip())


for act in w.menuBar().actions():
    if act.menu() is not None:
        probe(act.menu(), act.text().split("|")[0].strip())

check("the menu bar was walked", seen >= 6, "%d menus" % seen)
check("every menu fits a laptop screen (%d px)" % LAPTOP_MENU_ROOM, not offenders,
      "; ".join("%s: %d actions need %d px" % o for o in offenders))

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
