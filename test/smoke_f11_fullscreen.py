"""R54: F11 toggles fullscreen in place: same window object, no hide/show, tabs and scroll intact; Esc leaves."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode.mainwindow import MainWindow
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtTest import QTest
out = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/f11"
os.makedirs(out, exist_ok=True)
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1400, 900); w.show(); app.processEvents()
w._lazy_extras(); w._offer_recovery = lambda: None
d = tempfile.mkdtemp()
for n in ("a.py", "b.py", "c.py"):
    p = os.path.join(d, n); open(p, "w").write("".join("line %d of %s\n" % (i, n) for i in range(300))); w.open_path(p)
ed = w.current_editor(); ed.SendScintilla(ed.SCI_SETFIRSTVISIBLELINE, 120); ed.setCursorPosition(130, 3)
events = []
from PyQt5.QtCore import QObject
class F(QObject):
    def eventFilter(self, o, e):
        if o is w and e.type() in (QEvent.Hide, QEvent.Show, QEvent.Close):
            events.append(int(e.type()))
        return False
f = F(); w.installEventFilter(f)
import subprocess
def xkey(k):
    subprocess.run(["xdotool", "key", "--clearmodifiers", k], check=False)

def snap(n):
    for _ in range(25): app.processEvents(); time.sleep(0.04)
    w.grab().save(os.path.join(out, n + ".png"))
def state():
    return (w.isFullScreen(), w.tabs.count() if hasattr(w, "tabs") else None, w.current_editor().SendScintilla(w.current_editor().SCI_GETFIRSTVISIBLELINE), w.current_editor().getCursorPosition())
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
w.activateWindow(); w.raise_(); w.current_editor().setFocus()
for _ in range(40): app.processEvents(); time.sleep(0.05)
print("active", w.isActiveWindow(), "focus", type(QApplication.focusWidget()).__name__)
wid = w.winId(); before = state(); print("before", before); snap("1_normal")
xkey("F11"); snap("2_f11_on"); print("winid after on", w.winId() == wid); on = state(); print("on", on)
chk("F11 enters full screen", on[0])
chk("same tabs, scroll and cursor", on[1:] == before[1:])
xkey("F11"); snap("3_f11_off"); off = state(); print("off", off)
chk("F11 leaves full screen", not off[0])
chk("same tabs, scroll and cursor after leaving", off[1:] == before[1:])
xkey("F11"); snap("4_on_again")
xkey("Escape"); snap("5_esc_off")
chk("Esc leaves full screen", not w.isFullScreen())
chk("window was never hidden, shown or closed (events: %s)" % events, events == [])
# xcb gives the native window a new id for a full-screen state change (measured), so the
# guarantee is the same QWidget with no hide/show/close, not the same native id
print("winid now", w.winId() == wid, "(informational: xcb may recreate the native window)")
chk("same window object, still visible", w.isVisible() and not w.isHidden())
w.showMaximized(); snap("6_maximized"); xkey("F11"); snap("7_max_f11")
xkey("F11"); snap("8_max_back"); chk("maximised state kept after toggling", w.isMaximized() and not w.isFullScreen())
print("FAILS", fails); os._exit(1 if fails else 0)
