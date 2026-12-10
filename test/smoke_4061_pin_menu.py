"""Row 127: the tool-tab right-click menu itself - opened, read and acted on.

The menu runs with exec_(), so the drive schedules a shot that finds the live popup,
reads its entries and triggers one, the way a hand would.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_4061_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE)
env.pop("QT_QPA_PLATFORM", None)

CHILD = r'''
import sys, time
sys.path.insert(0, %r)
from PyQt5.QtCore import Qt, QTimer, QPoint
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
w.show()
for _ in range(80): app.processEvents(); time.sleep(0.01)
pm = w.pin_mgr
tabs = w.tools_tabs
g = w.tool_groups
pick = list(g.shown).index("ops") if "ops" in list(g.shown) else 0
g.bar.setCurrentIndex(pick)
for _ in range(60): app.processEvents(); time.sleep(0.01)
bar = tabs.tabBar()
# a tool tab that is on the strip right now
vis = [i for i in range(tabs.count()) if bar.isTabVisible(i)]
print("VISIBLE", len(vis), flush=True)
idx = vis[0]
key = pm.key_of(tabs.widget(idx))

seen = {}
def shoot(which):
    def go():
        m = QApplication.activePopupWidget()
        if m is None:
            seen[which] = ["NO POPUP"]
            return
        acts = [a.text() for a in m.actions()]
        seen[which] = acts
        pick = None
        for a in m.actions():
            t = a.text()
            if which == "pin" and ("ثبّت" in t or "Pin to" in t): pick = a
            if which == "unpin" and ("شيل التثبيت" in t or "Unpin" in t): pick = a
            if which == "window" and ("نافذة" in t or "separate window" in t): pick = a
        if pick is not None:
            pick.trigger()
        m.close()
    return go

def open_menu(pos):
    QTimer.singleShot(150, shoot(open_menu.which))
    bar.customContextMenuRequested.emit(pos)
    for _ in range(20): app.processEvents(); time.sleep(0.01)

open_menu.which = "pin"
open_menu(bar.tabRect(idx).center())
print("MENU1", seen.get("pin"), "pinned=", pm.is_pinned(key), flush=True)

open_menu.which = "unpin"
open_menu(bar.tabRect(idx).center())
print("MENU2", seen.get("unpin"), "pinned=", pm.is_pinned(key), flush=True)

open_menu.which = "window"
open_menu(bar.tabRect(idx).center())
for _ in range(60): app.processEvents(); time.sleep(0.01)
wins = getattr(pm, "windows", {})
print("WINDOW", list(wins.keys()), "same=", key in wins, flush=True)
if key in wins:
    print("WINTITLE", wins[key].windowTitle(), flush=True)
    wins[key].close()
    for _ in range(40): app.processEvents(); time.sleep(0.01)
    print("BACK", tabs.count(), flush=True)
''' % SRC

import subprocess
p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
out = (r.stdout or "")
print(out.strip()[:600])
if r.returncode: print("STDERR", (r.stderr or "")[-400:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

m1 = next((l for l in out.splitlines() if l.startswith("MENU1")), "")
m2 = next((l for l in out.splitlines() if l.startswith("MENU2")), "")
wd = next((l for l in out.splitlines() if l.startswith("WINDOW")), "")
ck("ثبّت" in m1 or "Pin to" in m1, "the right-click menu opened on a tool tab and offered pin", m1[:90])
ck("pinned= True" in m1, "the pin entry really pinned the tool", m1[-40:])
ck("شيل التثبيت" in m2 or "Unpin" in m2, "the menu reads unpin once the tool is pinned", m2[:90])
ck("pinned= False" in m2, "the unpin entry really unpinned it", m2[-40:])
ck("same= True" in wd, "the separate-window entry opened that tool in its own window", wd[:90])
print("%d checks, %d failed" % (5, bad))
sys.exit(1 if bad else 0)
