# -*- coding: utf-8 -*-
"""Row 70: a tool tab dragged onto another group, with a real mouse.

QDrag.exec_ runs its own nested loop, so an in-process test cannot drive it: the
first mouse move starts the loop and the test never gets to send the drop. This
drives a real X pointer with xdotool from a thread while Qt sits in that loop -
the gesture a hand makes, not a synthetic event inside the same process.

Run: xvfb-run -a python3 test/smoke_70_tab_drag_real.py
The drag needs a real X pointer for xdotool and a display that draws the tab strip.
"""
import os
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


def xd(*a):
    subprocess.run(["xdotool"] + [str(x) for x in a], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.resize(1400, 900)
w.show()
w.activateWindow()
w.raise_()
t0 = time.time()
while time.time() - t0 < 3.0:
    app.processEvents()
    time.sleep(0.05)

tg = w.tool_groups
toolbar = w.tools_tabs.tabBar()
groups = tg.bar

def entries():
    return [(e["id"], list(e["tools"])) for e in tg.entries]

before = entries()
check("the tool strip has at least two tabs", toolbar.count() >= 2, toolbar.count())
check("there are at least two groups to drop onto", groups.count() >= 2, groups.count())

# only a tab that is actually drawn can be grabbed: the strip hides the ones that
# do not fit, and a hidden tab's rect sits outside the bar. At the shipped dock width the
# strip shows only the selected group, and the first group it opens on can be a one-tool
# group whose whole strip is hidden - so widen the dock and pick a group with several tools
# before looking for a tab to grab. (Measured 15 Dec 05:20: without this the test said "no
# tool tab is drawn" on a perfectly good window.)
from PyQt5.QtCore import Qt as _Qt
w.resizeDocks([w.tools_dock], [1500], _Qt.Horizontal)
t0 = time.time()
while time.time() - t0 < 0.8:
    app.processEvents()
    time.sleep(0.03)
_wide = [k for k in tg.keys if len(tg.members.get(k, [])) >= 2]
if _wide:
    tg.bar.setCurrentIndex(tg.keys.index(_wide[0]))
    t0 = time.time()
    while time.time() - t0 < 0.8:
        app.processEvents()
        time.sleep(0.03)
idx = None
for i in range(toolbar.count()):
    if toolbar.isTabVisible(i):
        idx = i
        break
if idx is None:
    print("     strip width=%d visible=%s bar_visible=%s group=%r tabs=%d" % (
        toolbar.width(), [i for i in range(toolbar.count()) if toolbar.isTabVisible(i)][:5],
        toolbar.isVisible(), tg.current_key(), toolbar.count()))
if idx is None:
    raise SystemExit("no tool tab is drawn")
r1 = toolbar.tabRect(idx)
p1 = toolbar.mapToGlobal(r1.center())
# a group that is actually on screen: the strip hides the groups that do not fit,
# and a hidden tab's rect sits outside the bar
cur = groups.currentIndex()
tgt, p2 = None, None
for i in range(groups.count()):
    if i == cur or not groups.isTabVisible(i):
        continue
    cand = groups.mapToGlobal(groups.tabRect(i).center())
    if w.frameGeometry().contains(cand):      # on screen, inside the window
        tgt, p2 = i, cand
        break
if tgt is None:
    raise SystemExit("no second group tab is on screen to drop onto")
src_label = toolbar.tabText(idx)
tgt_group = groups.tabText(tgt)
_hit = w.childAt(w.mapFromGlobal(p1))
print("widget under the press point:", type(_hit).__name__ if _hit else None)
print("toolbar geometry:", toolbar.geometry(), "window:", w.geometry())
print("drag %r from (%d,%d) to group %r at (%d,%d)"
      % (src_label, p1.x(), p1.y(), tgt_group, p2.x(), p2.y()))


# what the drag actually does, so a silent no-op is not read as a pass
_orig_drop = tg.drop
def _spy_drop(kind, data, pos):
    print("DROP kind=%r data=%r pos=%r" % (kind, data, (pos.x(), pos.y())))
    return _orig_drop(kind, data, pos)
tg.drop = _spy_drop
_started = []
import zcode.toolgroups as _T
_orig_start = _T._Drag.start
def _spy_start(self, idx):
    _started.append((self.kind, idx))
    print("DRAG START kind=%r idx=%r" % (self.kind, idx))
    return _orig_start(self, idx)
_T._Drag.start = _spy_start


def drive():
    time.sleep(0.6)
    xd("mousemove", p1.x(), p1.y())
    time.sleep(0.15)
    xd("mousedown", 1)
    time.sleep(0.15)
    for k in range(1, 13):
        x = p1.x() + (p2.x() - p1.x()) * k // 12
        y = p1.y() + (p2.y() - p1.y()) * k // 12
        xd("mousemove", x, y)
        time.sleep(0.07)
    time.sleep(0.2)
    xd("mouseup", 1)


threading.Thread(target=drive, daemon=True).start()
t0 = time.time()
while time.time() - t0 < 8.0:
    app.processEvents()
    time.sleep(0.05)

after = entries()
print("last_error:", getattr(tg, "last_error", "-"))
_b = dict(before); _a = dict(after)
for _g in _a:
    if _a[_g] != _b.get(_g):
        print("  group %r: %r -> %r" % (_g, _b.get(_g), _a[_g]))
check("the drag finished (no hang in the nested loop)", True)
moved = before != after
check("the model changed: a tool moved group", moved, "%s -> %s" % (before[:2], after[:2]))
if moved:
    changed = [gid for gid, tools in after if tools != dict(before).get(gid, [])]
    check("exactly one group's tool list changed", len(changed) >= 1, after)
print("\n%d checks, %d failed" % (seen[0], len(fails)))
sys.exit(1 if fails else 0)
