"""One click collapses the whole left sidebar, one click restores it.

Measured, not assumed: the editor's width before and after the click. Hiding the
explorer alone is not enough - the pinned panel shares the dock area and keeps
its 200 px, so the work area never grew.
"""
import os, sys, tempfile, time, subprocess
HOME = tempfile.mkdtemp(prefix="zc_4053_home_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QDockWidget
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
w.resize(1400, 900); w.show(); app.processEvents(); time.sleep(0.4); app.processEvents()
w.explorer_dock.show(); app.processEvents(); time.sleep(0.2); app.processEvents()

left = [d for d in w.findChildren(QDockWidget) if w.dockWidgetArea(d) == Qt.LeftDockWidgetArea]
print("LEFT DOCKS", [d.objectName() for d in left])
ck(len(left) >= 2, "the left area holds more than one dock", str([d.objectName() for d in left]))
open_before = [d for d in left if d.isVisible()]
w0 = w.tabs.width()
ck(w0 > 0 and open_before, "the sidebar starts visible", "%d px editor, %d docks" % (w0, len(open_before)))

# the old single-dock button leaves the width where it was: the pinned panel holds it
w.explorer_dock.toggleViewAction().trigger(); app.processEvents(); time.sleep(0.3); app.processEvents()
w_single = w.tabs.width()
print("EDITOR after the explorer button alone: %d (was %d)" % (w_single, w0))
w.explorer_dock.show(); app.processEvents(); time.sleep(0.2); app.processEvents()

w.toggle_sidebar(); app.processEvents(); time.sleep(0.4); app.processEvents()
w1 = w.tabs.width()
print("EDITOR collapsed: %d (was %d)" % (w1, w0))
ck(not any(d.isVisible() for d in left), "one click hides every dock in the left area")
ck(w1 >= w0 + 150, "the editor takes the freed width", "+%d px" % (w1 - w0))
ck(w.act_side in w.act_bar.actions(), "the button stays in the icon bar to bring it back")
if os.environ.get("SHOT_A"): subprocess.run(["scrot", "-o", os.environ["SHOT_A"]])

w.toggle_sidebar(); app.processEvents(); time.sleep(0.4); app.processEvents()
w2 = w.tabs.width()
ck(all(d.isVisible() for d in open_before), "a second click restores the docks that were open")
ck(w2 == w0, "the editor gives the width back exactly", "%d vs %d" % (w2, w0))
if os.environ.get("SHOT_B"): subprocess.run(["scrot", "-o", os.environ["SHOT_B"]])
print("%d checks, %d failed" % (7, bad))
sys.exit(1 if bad else 0)
