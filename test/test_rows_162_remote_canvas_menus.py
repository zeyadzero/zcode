"""Row 162 (the remote-files and note-canvas halves) -- both menus can be driven.

RemotePanel._menu and CanvasView.template_menu both ended in exec_, so a rig that went through
them waited for a click. `_build_menu()` and `_build_template_menu()` now return the menu and
the callers only place it.

Red on the old code: neither builder exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QListWidget, QWidget, QToolButton

app = QApplication([])
from zcode.remotepanel import WorkspacePanel as _RP
from zcode.canvasview import CanvasDialog as _CV
from zcode import canvasdoc

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeRemote(QWidget):
    def __init__(self):
        super().__init__()
        self.list = QListWidget(self)
        self.calls = []

    def _open_item(self, it):
        self.calls.append("open")

    def toggle_current(self):
        self.calls.append("toggle")

    def new_folder(self):
        self.calls.append("newfolder")

    def rename_selected(self):
        self.calls.append("rename")

    def delete_selected(self):
        self.calls.append("delete")

    def download(self):
        self.calls.append("download")

    def copy_path(self):
        self.calls.append("copypath")


me = FakeRemote()
me._build_menu = _RP._build_menu.__get__(me, FakeRemote)
m = me._build_menu()
check("162 the remote-files menu is a QMenu", isinstance(m, QMenu), True)
labels = [a.text() for a in m.actions()]
check("162 it carries the seven file actions", len(labels), 7)
check("162 each action carries its pair until the walk picks a side", all(" | " in x for x in labels), True)
for i, want in ((0, "open"), (2, "newfolder"), (3, "rename"), (4, "delete"), (5, "download"), (6, "copypath")):
    m.actions()[i].trigger()
check("162 pressing each one runs that action", me.calls,
      ["open", "newfolder", "rename", "delete", "download", "copypath"])


class FakeCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.tmpl_btn = QToolButton(self)
        self.picked = []

    def add_template(self, name):
        self.picked.append(name)
        return name


cv = FakeCanvas()
cv._build_template_menu = _CV._build_template_menu.__get__(cv, FakeCanvas)
mc = cv._build_template_menu()
names = [a.data() for a in mc.actions()]
check("162 the template menu lists every template", names, list(canvasdoc.template_names()))
check("162 and it is not empty", len(names) > 0, True)
mc.actions()[0].trigger()
check("162 the action knows which template it is", mc.actions()[0].data(), names[0])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
