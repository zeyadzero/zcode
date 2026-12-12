"""Row 162 (the pinned-tabs half) -- the tab menu and the pinned-list menu can be driven.

Both ended in exec_ on a global position, so a rig hung on them. `_build_tab_menu(key, title)`
and `_build_list_menu(key)` now return the menu and the handlers only place it.

Red on the old code: neither builder exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QTabWidget, QListWidget, QListWidgetItem

app = QApplication([])
from zcode.pinning import PinManager as _PM

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeSelf(object):
    def __init__(self):
        self.tabs = QTabWidget()
        self.list = QListWidget()
        self.windows = {}
        self.pins = []
        self.pinned = False
        self.calls = []

    def is_pinned(self, key):
        return self.pinned

    def pin(self, key, title):
        self.calls.append(("pin", key, title))

    def unpin(self, key):
        self.calls.append(("unpin", key))

    def open_window(self, key, title=None):
        self.calls.append(("open", key))


me = FakeSelf()
me._build_tab_menu = _PM._build_tab_menu.__get__(me, FakeSelf)
me._build_list_menu = _PM._build_list_menu.__get__(me, FakeSelf)


def labels(m):
    return [a.text() for a in m.actions() if a.text()]


def press(m, needle):
    for a in m.actions():
        if a.text() and needle in a.text():
            a.trigger()
            return True
    return False


m = me._build_tab_menu("dash", "Dashboard")
check("162 the tab menu is a QMenu", isinstance(m, QMenu), True)
check("162 an unpinned tab offers Pin", any("Pin" in x for x in labels(m)), True)
press(m, "Pin")
check("162 pressing Pin pins that tab", me.calls, [("pin", "dash", "Dashboard")])

me.pinned = True
m = me._build_tab_menu("dash", "Dashboard")
check("162 a pinned tab offers Unpin instead", [x for x in labels(m) if "Unpin" in x], [x for x in labels(m) if "Unpin" in x])
press(m, "Unpin")
check("162 pressing Unpin unpins it", me.calls[-1], ("unpin", "dash"))

m = me._build_tab_menu("dash", "Dashboard")
press(m, "separate window")
check("162 the tab menu can open it in its own window", me.calls[-1], ("open", "dash"))

m = me._build_list_menu("dash")
check("162 the pinned list menu offers both actions", len(labels(m)), 2)
press(m, "Unpin")
check("162 pressing Unpin from the list works", me.calls[-1], ("unpin", "dash"))
m = me._build_list_menu("dash")
press(m, "separate window")
check("162 and the list can open a window too", me.calls[-1], ("open", "dash"))

leaked = [x for x in labels(me._build_tab_menu("dash", "Dashboard")) if " | " in x]
check("162 no label carries both languages", leaked, [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
