"""Row 113: the physical drag of a tool tab into another group, with a real mouse.

The move itself was already proven through the app's own drop handler; what was never proven
is the gesture - a real press, move and release on the strip. Two earlier attempts failed for a
reason that had nothing to do with the app: they grabbed at a tab in a group that holds a
single tool, and a single-tool group hides the whole strip, so tabRect() was empty and there
was nothing under the pointer. This picks a group with two or more tools, so the strip is on
screen, then drives X with xdotool: press on the tab, three moves past the drag threshold, drop
on another group's tab on the group bar.

Needs a display and xdotool; it says so and exits 2 (not a pass) when they are missing.
"""
import os
import sys
import tempfile
import time
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

if not os.environ.get("DISPLAY") or subprocess.run(["which", "xdotool"],
                                                   capture_output=True).returncode != 0:
    print("SKIP: this one needs a display and xdotool (run it under xvfb-run)")
    sys.exit(77)   # the suite's "not measured" code: 2 read as a failure on a box with no display
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-113-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


w = MainWindow(None)
w.resize(1900, 1000)
w.show()


def pump(sec=0.6):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.01)


pump(2.0)
tg = w.tool_groups
bar = w.tools_tabs.tabBar()

# a group with two or more tools: a one-tool group hides the strip, so there is no tab to grab
multi = sorted(((len(tg.present(e)), e["id"]) for e in tg.entries), reverse=True)
n, src_key = multi[0]
check("113 the source group has a strip to grab", n >= 2, True)
src_page = tg.pages[tg.present(tg.entry(src_key))[0]]
before = tg.group_of(src_page)
tg.bar.setCurrentIndex(tg.shown.index(src_key))
pump(0.8)
tg._select(src_page)
pump(0.8)

i = w.tools_tabs.indexOf(src_page)
r = bar.tabRect(i)
check("113 the tab to drag is on screen", bar.isTabVisible(i) and r.width() > 0, True)
src = bar.mapToGlobal(r.center())
dst_key = next(k for k in tg.shown if k != src_key)
j = tg.shown.index(dst_key)
dst = tg.bar.mapToGlobal(tg.bar.tabRect(j).center())
print("   dragging %r (group %s) at %d,%d onto group %r at %d,%d"
      % (tg.key_of(src_page), before, src.x(), src.y(), dst_key, dst.x(), dst.y()))

for cmd in (["mousemove", str(src.x()), str(src.y())],
            ["mousedown", "1"],
            ["mousemove", str(src.x() + 3), str(src.y() + 2)],
            ["mousemove", str(src.x() + 40), str(src.y() + 6)],
            ["mousemove", str(dst.x()), str(dst.y())],
            ["mousemove", str(dst.x()), str(dst.y())],
            ["mouseup", "1"]):
    subprocess.run(["xdotool"] + cmd, capture_output=True)
    time.sleep(0.25)
pump(2.0)

after = tg.group_of(src_page)
check("113 the real gesture moved the tool to the other group", after, dst_key)
check("113 and it is the same page object, not a copy", tg.pages[tg.key_of(src_page)] is src_page, True)
check("113 the app recorded no drop error", getattr(tg, "last_error", ""), "")

# the frame: the strip after the drop, taken with scrot from the running window
w.statusBar().clearMessage()
pump(0.4)
subprocess.run(["scrot", "/downloads/reports/r113-drag-real.png"], capture_output=True)
print("   frame: /downloads/reports/r113-drag-real.png")

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
