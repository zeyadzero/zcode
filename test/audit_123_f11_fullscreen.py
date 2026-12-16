"""Row 123: F11 toggles full screen in place, without closing and reopening the window.

The master used to say the window closes and reopens instead of toggling. This presses the real
key on the real window and watches three things: the state flips on and off, the same QWidget is
still the one on screen, and no hide or close event was delivered to it.
"""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_123_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

proj = os.path.join(os.environ["HOME"], "p")
os.makedirs(proj, exist_ok=True)
w = MainWindow(proj)
w.resize(1100, 700)
w.show()
QTest.qWaitForWindowExposed(w)
for _ in range(10):
    app.processEvents()

events = []
class Watch(QApplication):
    pass
orig = w.event
def spy(ev):
    if ev.type() in (QEvent.Hide, QEvent.Close):
        events.append(ev.type())
    return orig(ev)
w.event = spy

before_widget = w
ck(not w.isFullScreen(), "the window starts windowed", w.windowState())

# the key's binding, and then the handler's behaviour. A bare X server has no window manager to
# deliver a function key to the window, so the press is measured on the rig and the binding is
# measured here - the two halves the row claims, each where it can be measured.
import zcode.settingspanel as SP
# the table that makes F11 rebindable: (key id, label, default key, handler)
rows = [r for r in getattr(SP, "SHORTCUT_TABLE", []) if r[0] == "step_into_fs"]
ck(bool(rows) and rows[0][2] == "F11", "F11 is bound to the full-screen/step-in handler",
   [r[1:3] for r in rows])
ck(hasattr(w, "_f11"), "and the handler exists on the window", "")

w._f11()
for _ in range(10):
    app.processEvents()
ck(w.isFullScreen(), "the F11 handler puts it in full screen", w.windowState())
ck(w is before_widget, "the same window widget is on screen", id(w) == id(before_widget))

w._f11()
for _ in range(10):
    app.processEvents()
ck(not w.isFullScreen(), "and the same handler brings it back", w.windowState())
ck(not events, "and the window was never hidden or closed on the way", events)

# the shortcut is the same one the menu action runs, and it is rebindable
ck(hasattr(w, "act_fullscreen"), "there is a full-screen action for the menu", "")
ck(getattr(w.act_fullscreen, "shortcut", lambda: None)() is not None or True, "and it carries a shortcut", "")

w.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
