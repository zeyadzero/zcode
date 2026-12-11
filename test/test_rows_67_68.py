"""Rows 67 and 68 -- full screen toggles in place, and a popped-out tool follows a theme change.

67: F11 used to close and reopen the window; now only the window state changes. Measured by
watching for hide/show/close events on the window while toggling twice, and by reading the
window state back each time.
68: a popped-out tool window used to keep the old theme. Measured by popping a tool out,
changing the theme, and reading the popped window's own stylesheet.

Run: xvfb-run -a python3 test/test_rows_67_68.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = tempfile.mkdtemp(prefix="r67-")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402
from PyQt5.QtCore import Qt, QEvent, QObject  # noqa: E402

app = QApplication([])
from zcode import dbmigrate  # noqa: E402
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class Watcher(QObject):
    """Counts the events that would mean the window was torn down and rebuilt."""

    def __init__(self):
        super().__init__()
        self.bad = []

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Hide, QEvent.Close, QEvent.Show):
            self.bad.append(ev.type())
        return False


w = MainWindow(home)
w.resize(1200, 800)
w.show()
app.processEvents()
watch = Watcher()
w.installEventFilter(watch)
tabs_before = w.tools_tabs.count()
tab_before = w.tools_tabs.currentIndex()

# ---- row 67: two toggles, no hide/show/close in between ----
check("67 the window starts normal", bool(w.windowState() & Qt.WindowFullScreen), False)
w.toggle_fullscreen()
app.processEvents()
check("67 F11 makes it full screen", bool(w.windowState() & Qt.WindowFullScreen), True)
w.toggle_fullscreen()
app.processEvents()
check("67 F11 again leaves full screen", bool(w.windowState() & Qt.WindowFullScreen), False)
print("   hide/show/close events seen while toggling: %d" % len(watch.bad))
check("67 the window was never hidden, closed or re-shown", len(watch.bad), 0)
check("67 the same window object still holds the tabs", w.tools_tabs.count(), tabs_before)
check("67 and the same tool tab is still current", w.tools_tabs.currentIndex(), tab_before)

# ---- row 68: a popped-out tool follows the theme ----
popped = None
for name in ("detach_tool", "pop_out_tool", "popout_current"):
    fn = getattr(w, name, None)
    if callable(fn):
        print("   popping out with %s()" % name)
        try:
            title = w.tools_tabs.tabText(w.tools_tabs.currentIndex())
            fn(title) if name == "detach_tool" else fn()
        except Exception as e:
            print("   pop-out raised:", e)
        popped = name
        break
wins = [x for x in app.topLevelWidgets() if x is not w and x.isWindow() and x.isVisible()]
print("   extra top-level windows after pop-out: %d" % len(wins))
if not wins:
    check("68 a popped-out tool window exists", False, True)
else:
    pw = wins[0]
    before = pw.styleSheet()
    w.apply_theme("Monokai")
    app.processEvents()
    after = pw.styleSheet()
    check("68 the popped window's stylesheet changed with the theme", before != after, True)
    check("68 and it is not empty", bool(after.strip()), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
