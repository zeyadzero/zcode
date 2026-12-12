"""Row 162 (the vault half) -- the snapshot, template and block menus can be driven.

All three ended in exec_, so a rig that went through them waited for a click. Each now has a
`_build_*_menu()` that returns the menu, and the handler only places it.

Red on the old code: none of the three builders exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QWidget, QToolButton, QPlainTextEdit

app = QApplication([])
from zcode.vaultui import VaultPage as _VP
from zcode import pages as _pages

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeVault(object):
    def __init__(self, snaps):
        self.snaps = snaps

    def snapshots(self, cur):
        return list(self.snaps)


class FakeSelf(QWidget):
    def __init__(self, snaps=()):
        super().__init__()
        self.snap_btn = QToolButton(self)
        self.tpl_menu_btn = QToolButton(self)
        self.editor = QPlainTextEdit(self)
        self.current = "notes/a.md"
        self.vault = FakeVault(snaps)
        self.calls = []

    def take_snapshot(self):
        self.calls.append("snap")

    def restore_snapshot(self, row):
        self.calls.append(("restore", row))

    def save_as_template(self):
        self.calls.append("keep")

    def edit_template(self):
        self.calls.append("edit")


me = FakeSelf()
me._build_snapshot_menu = _VP._build_snapshot_menu.__get__(me, FakeSelf)
m = me._build_snapshot_menu()
check("162 the snapshot menu is a QMenu", isinstance(m, QMenu), True)
check("162 with no snapshots it offers only a new one", len(m.actions()), 1)
m.actions()[0].trigger()
check("162 pressing it takes a snapshot", me.calls, ["snap"])

me2 = FakeSelf([("s1", "a"), ("s2", "b")])
me2._build_snapshot_menu = _VP._build_snapshot_menu.__get__(me2, FakeSelf)
m2 = me2._build_snapshot_menu()
check("162 two snapshots add the two restores", len(m2.actions()), 3)
m2.actions()[1].trigger()
check("162 the newest one is what gets put back", me2.calls, [("restore", ("s1", "a"))])
m2.actions()[2].trigger()
check("162 and the one before it", me2.calls[-1], ("restore", ("s2", "b")))

me3 = FakeSelf()
me3._build_templates_menu = _VP._build_templates_menu.__get__(me3, FakeSelf)
m3 = me3._build_templates_menu()
check("162 the template menu has keep and edit", [a.data() for a in m3.actions()], ["keep", "edit"])
check("162 and it carries no pair to the screen", [a.text() for a in m3.actions() if " | " in a.text()], [])

me4 = FakeSelf()
me4._build_slash_menu = _VP._build_slash_menu.__get__(me4, FakeSelf)
m4 = me4._build_slash_menu()
check("162 the block menu lists every block", [a.data() for a in m4.actions()], [n for n, _l, _t, _c in _pages.SLASH])
check("162 every block action knows its own name", all(a.data() for a in m4.actions()), True)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
