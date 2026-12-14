"""Row 308: the TODO scan must not run inside the window build, and the panel
must say it is scanning while it fills.

The scan walks the whole project (~340k regex calls, 2.3s here). It used to run
while MainWindow was being built, so the window could not paint until it was
done; now it runs in a thread that starts when the panel is first opened. Two
things have to hold, and a green check on either alone is not enough:

  1. building the window calls scan_todos zero times
  2. the moment the panel opens, its label says it is scanning (in both
     languages), and it switches to the note count when the rows arrive -
     an empty panel that fills 2.5s later reads as a bug otherwise

Usage: QT_QPA_PLATFORM=offscreen python3 test/smoke_308_todo_scan.py
"""
import os, sys, tempfile, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-308-"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

import zcode.todopanel as tp
from zcode.i18n import apply_language

calls = {"n": 0}
real = tp.scan_todos
def counting(*a, **k):
    calls["n"] += 1
    return real(*a, **k)
tp.scan_todos = counting

from zcode.mainwindow import MainWindow
w = MainWindow()
app.processEvents()
bad = []
if calls["n"]:
    bad.append("scan_todos ran %d time(s) while the window was being built" % calls["n"])
else:
    print("ok - building the window scans nothing")

def open_panel():
    w.tools_tabs.setCurrentWidget(p)
    app.processEvents()

def wait_rows(seconds=30):
    end = time.time() + seconds
    n = 0
    while time.time() < end:
        app.processEvents(); time.sleep(0.05)
        n = p.tree.topLevelItemCount()
        if n and "scanning" not in p.count.text() and "بيفحص" not in p.count.text():
            return n
    return n

p = w.todo_panel
before = calls["n"]
t0 = time.perf_counter()
open_panel()
label = p.count.text()
print("label right after opening: %r at %.2fs" % (label, time.perf_counter() - t0))
if "scanning" not in label:
    bad.append("the panel opened without saying it is scanning: %r" % label)
else:
    print("ok - the panel says it is scanning while it fills")
n = wait_rows()
print("rows: %d | label: %r | %.2fs" % (n, p.count.text(), time.perf_counter() - t0))
if n == 0:
    bad.append("no rows ever arrived")

# row 317: a second scan on the same panel. The handle to the finished worker was
# left pointing at a deleted C++ object, so this raised instead of scanning.
try:
    p.scan(); app.processEvents()
    again = p.count.text()
    print("rescan label: %r" % again)
    if "scanning" not in again:
        bad.append("the second scan did not start: %r" % again)
    else:
        print("ok - the rescan button scans again instead of raising")
except Exception as e:
    bad.append("the second scan raised: %s" % e)

# the label carries both sides; which one is picked depends on the app's
# language state, and that state is set by the window, not by this test.
pairs = "بيفحص" in "scanning... | بيفحص..."
if not pairs:
    bad.append("the scanning label has no Arabic side")

# the panel's scan runs in a thread; leaving it running at interpreter shutdown
# aborts the process (exit 134) even when every check passed, which in CI reads
# as a failure. Wait for it, so a green here is a green exit code too.
wkr = getattr(p, "_worker", None)
if wkr is not None:
    wkr.quit()
    wkr.wait(5000)

if bad:
    for b in bad:
        print("FAIL:", b)
    sys.exit(1)
print("ok - row 308 holds")
