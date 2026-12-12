"""Row 162 (the two canvas context menus) -- netlab and the drawing canvas.

Both contextMenuEvent methods built the menu inline and ended in exec_ at the event's global
position, so a rig that right-clicked there waited for a click. `_build_context_menu(item)`
now returns the menu and the event only shows it.

Red on the old code: neither builder exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu

app = QApplication([])
from zcode.netlab import NetCanvas, DeviceItem, LinkItem
from zcode.zdraw import DrawCanvas, ShapeItem

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


def labels(m):
    return [a.text() for a in m.actions() if a.text()]


class FakePanel(object):
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def rec(*a, **k):
            self.calls.append(name)
            return None
        return rec

    def layer_names(self):
        return ["layer 1", "layer 2"]

    def items(self):
        return []


panel = FakePanel()
nc = NetCanvas(panel)
m = nc._build_context_menu(DeviceItem("r1", "router"))
check("162 the device menu is a QMenu", isinstance(m, QMenu), True)
check("162 a device offers CLI and delete",
      any("CLI" in x for x in labels(m)) and any("delete" in x for x in labels(m)), True)
for a in m.actions():
    if a.text() and "CLI" in a.text():
        a.trigger()
check("162 pressing CLI opens that device's cli", panel.calls, ["open_cli"])

panel.calls[:] = []
link = LinkItem(panel, "r1", "gi0", "r2", "gi1")
panel.calls[:] = []          # building the cable asks the panel for its two nodes
m = nc._build_context_menu(link)
check("162 a link offers up/down and delete cable", len(labels(m)), 2)
m.actions()[0].trigger()
check("162 pressing it toggles that link", panel.calls, ["toggle_link"])

panel.calls[:] = []
m = nc._build_context_menu(None)
check("162 empty space offers only delete selected", labels(m), [x for x in labels(m) if "delete" in x])

panel2 = FakePanel()
dc = DrawCanvas(panel2)
m = dc._build_context_menu(ShapeItem("rect", "box"))
ls = labels(m)
check("162 a shape menu carries the align submenu", any(x.startswith("align") for x in ls), True)
check("162 and the layer submenu", any(x.startswith("layer") for x in ls), True)
for a in m.actions():
    if a.text() and "rename" in a.text():
        a.trigger()
check("162 pressing rename renames that shape", panel2.calls, ["rename_item"])

panel2.calls[:] = []
m = dc._build_context_menu(None)
check("162 empty canvas offers paste and zoom fit",
      any("paste" in x for x in labels(m)) and any("zoom fit" in x for x in labels(m)), True)
for a in m.actions():
    if a.text() and "paste" in a.text():
        a.trigger()
check("162 pressing paste pastes", panel2.calls, ["paste"])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
