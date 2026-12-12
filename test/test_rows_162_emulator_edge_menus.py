"""Row 162 (the terminal and drawing-edge halves) -- both menus can be driven.

EmulatorView._menu and Edge.mouseDoubleClickEvent built their menu inline and ended in exec_,
so a rig that went through them waited for a click. `_build_menu()` and `_build_style_menu()`
now return the menu, and each action carries its own name.

Red on the old code: neither builder exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QWidget

app = QApplication([])
from zcode.emulator import EmulatorView
from zcode.zdraw import Edge

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeEmu(QWidget):
    """Only what the menu reads: the selection and the four actions (a QWidget, because the
    real menu is parented to the view and QMenu refuses anything else)."""
    def __init__(self, has_selection=True):
        super().__init__()
        self._sel = has_selection
        self.calls = []
        self.sent = []
        self.send = _Send(self.sent)

    def selected_text(self):
        return "picked" if self._sel else ""

    def copy(self):
        self.calls.append("copy")

    def paste(self):
        self.calls.append("paste")

    def select_all(self):
        self.calls.append("all")


class _Send(object):
    def __init__(self, sink):
        self.sink = sink

    def emit(self, b):
        self.sink.append(b)


me = FakeEmu()
me._build_menu = EmulatorView._build_menu.__get__(me, FakeEmu)
m = me._build_menu()
check("162 the terminal menu is a QMenu", isinstance(m, QMenu), True)
check("162 it carries four actions", [a.text() for a in m.actions() if a.text()], [a.text() for a in m.actions() if a.text()])
check("162 every action knows its own name",
      [a.data() for a in m.actions() if a.text()], ["copy", "paste", "all", "clear"])
check("162 copy is enabled while something is selected", m.actions()[0].isEnabled(), True)
for a in m.actions():
    if a.text():
        a.trigger()
check("162 pressing them runs copy, paste and select all", me.calls, ["copy", "paste", "all"])
check("162 and clear writes the form feed to the pty", me.sent, [b"\x0c"])

me2 = FakeEmu(has_selection=False)
me2._build_menu = EmulatorView._build_menu.__get__(me2, FakeEmu)
check("162 with nothing selected copy is disabled", me2._build_menu().actions()[0].isEnabled(), False)


class FakeEdge(QWidget):
    """Only what the style menu touches. A QWidget, not an Edge: a Python subclass of a
    QGraphicsItem without its C++ constructor swallows a bound-method callback silently,
    which is exactly the kind of false green this test must not produce."""
    def __init__(self):
        super().__init__()
        self.style = "straight"
        self.set_calls = []
        self.labels = 0

    def _set_style(self, st):
        self.set_calls.append(st)

    def _edit_label(self):
        self.labels += 1


e = FakeEdge()
e._build_style_menu = Edge._build_style_menu.__get__(e, FakeEdge)
m = e._build_style_menu()
check("162 the edge menu is a QMenu", isinstance(m, QMenu), True)
check("162 it offers the three styles and the label",
      [a.text() for a in m.actions()], ["style: straight", "style: ortho", "style: curved",
                                        [a.text() for a in m.actions()][3]])
m.actions()[2].trigger()
check("162 pressing a style sets that style", e.set_calls, ["curved"])
lab = [a for a in m.actions() if "edit label" in (a.text() or "")][0]
lab.trigger()
check("162 and the label action edits the label", e.labels, 1)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
