"""Row 162 (the hub half) -- the tool-tile menu can be driven.

It ended in exec_ on the list viewport, so a rig hung on it. `_build_tile_menu(title)` now
returns the menu and `_tile_menu` only places it.

Red on the old code: there is no `_build_tile_menu`.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QListWidget

app = QApplication([])
from zcode.hub import HubDialog as _HD

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeHost(object):
    def __init__(self, detached=()):
        self._detached = {t: 1 for t in detached}


class FakeSelf(object):
    def __init__(self, detached=()):
        self.list = QListWidget()
        self.host = FakeHost(detached)
        self.calls = []

    def _open(self, *_):
        self.calls.append("open")

    def _detach(self, *_):
        self.calls.append("detach")


me = FakeSelf()
me._build_tile_menu = _HD._build_tile_menu.__get__(me, FakeSelf)

m = me._build_tile_menu("Docker")
check("162 the tile menu is a QMenu", isinstance(m, QMenu), True)
labels = [a.text() for a in m.actions()]
check("162 it offers the page and a window", len(labels), 2)
check("162 an attached tool is offered as its own window",
      [x for x in labels if "own window" in x or "خارجية" in x] != [], True)
m.actions()[0].trigger()
check("162 pressing the first opens it as a page", me.calls, ["open"])
m.actions()[1].trigger()
check("162 pressing the second detaches it", me.calls, ["open", "detach"])

me2 = FakeSelf(detached=["Docker"])
me2._build_tile_menu = _HD._build_tile_menu.__get__(me2, FakeSelf)
labels2 = [a.text() for a in me2._build_tile_menu("Docker").actions()]
check("162 a detached tool is offered as re-dock",
      [x for x in labels2 if "Re-dock" in x or "إرجاع" in x] != [], True)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
