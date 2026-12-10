"""Row 71 / command palette: every command in the menu bar is reachable from the
palette, and a command added to a menu after startup shows up without editing a list.

Measured on the palette the window itself builds: the entries are captured from the
real call, and the menu bar is walked independently, so a hand-typed subset fails.
"""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="zc-4022-home-")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication, QAction
app = QApplication([])
from zcode.mainwindow import MainWindow

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


w = MainWindow()
w._offer_recovery = lambda: None
w.recovery.clear_all()
cap = {}


class Stub:
    def __init__(self, parent, commands):
        cap["cmds"] = list(commands)


MainWindow.command_palette.__globals__["CommandPalette"] = Stub


def open_palette():
    cap.clear()
    w.command_palette()
    return list(cap.get("cmds", []))


def key(t):
    return (t or "").split(" | ")[0].strip().lower()


def menu_actions():
    out = []

    def walk(m):
        for a in m.actions():
            if a.menu() is not None:
                walk(a.menu())
            elif (a.text() or "").strip() and (a.text() or "").strip() != "(empty)":
                out.append(a.text())
    walk(w.menuBar())
    return out


cmds = open_palette()
labels = [c[0] for c in cmds]
mb = menu_actions()
ck(len(labels) > 100, "the palette carries the menu's commands, not a hand-typed subset (%d entries)" % len(labels))
ck(len(mb) > 50, "the menu bar really has that many commands (%d)" % len(mb))
pk = {key(l) for l in labels}
missing = [m for m in mb if key(m) not in pk]
ck(missing == [], "every menu-bar command has a palette entry; missing: %r" % (missing[:5],))
ck(len(labels) == len(set(labels)), "no label appears twice")
ck(all(len(c) == 3 and callable(c[2]) for c in cmds), "every entry carries a label, a key string and something to run")
ck(all(isinstance(c[1], str) for c in cmds), "the shortcut column is always text, never None")

# a command added to a menu after startup is picked up on the next open
menus = [a.menu() for a in w.menuBar().actions() if a.menu() is not None]
target = menus[0]
probe = QAction("Probe command | أمر تجربة", w)
target.addAction(probe)
cmds2 = open_palette()
ck(any(key(c[0]) == key("Probe command | أمر تجربة") for c in cmds2),
   "a command added to a menu after startup appears in the palette")
target.removeAction(probe)
cmds3 = open_palette()
ck(not any(key(c[0]) == key("Probe command | أمر تجربة") for c in cmds3),
   "and it goes away again when the menu action is removed (so the list is live, not a snapshot)")

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
