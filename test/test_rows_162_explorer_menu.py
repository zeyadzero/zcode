"""Row 162 (the explorer half) -- the project tree's right-click menu can be driven.

Same defect as the connection tree and the data grid: the menu was built inline and ended in
QMenu.exec_, so anything driving it waited for a click nobody makes. `_build_menu(path)` now
returns the menu and `_menu` only shows it. These checks build the real menu on a real
FileExplorer over a temp folder and press the real actions.

Red on the old code: there is no `_build_menu`, so the first check raises.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu

app = QApplication([])
from zcode.explorer import FileExplorer

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


root = tempfile.mkdtemp(prefix="r162e-")
os.makedirs(os.path.join(root, "sub"))
f = os.path.join(root, "deploy.sh")
open(f, "w").write("#!/bin/sh\necho hi\n")

ex = FileExplorer(root)
ex.show()
app.processEvents()

calls = []
ex.new_file = lambda d: calls.append(("new_file", d))
ex.new_folder = lambda d: calls.append(("new_folder", d))
ex.rename = lambda p: calls.append(("rename", p))
ex.delete = lambda p: calls.append(("delete", p))
ex.properties = lambda p: calls.append(("props", p))
opened, terminals = [], []
ex.file_open.connect(lambda p: opened.append(p))
ex.terminal_here.connect(lambda p: terminals.append(p))


def labels(m):
    return [a.text() for a in m.actions() if a.text()]


def press(m, needle):
    for a in m.actions():
        if a.text() and needle in a.text():
            a.trigger()
            return True
    return False


m = ex._build_menu(f)
check("162 the file menu is a QMenu", isinstance(m, QMenu), True)
check("162 a file gets Open", "Open" in labels(m)[0], True)
check("162 pressing Open emits the path", press(m, "Open") and opened, [f])

m = ex._build_menu(f)
check("162 a file can be renamed", press(m, "Rename") and calls[-1], ("rename", f))
m = ex._build_menu(f)
check("162 and deleted", press(m, "Delete") and calls[-1], ("delete", f))
m = ex._build_menu(f)
check("162 and its properties shown", press(m, "Properties") and calls[-1], ("props", f))

m = ex._build_menu(f)
press(m, "Copy relative path")
check("162 the relative path is what gets copied", QApplication.clipboard().text(), os.path.relpath(f, root))

m = ex._build_menu(f)
check("162 a terminal opens in the folder that holds the file",
      press(m, "Open terminal") and terminals, [root])

m = ex._build_menu(os.path.join(root, "sub"))
check("162 a folder has no Open action of its own", [x for x in labels(m) if x == "Open"], [])
check("162 a folder can get a new file inside it",
      press(m, "New file") and calls[-1], ("new_file", os.path.join(root, "sub")))

m = ex._build_menu(None)
# nothing is selected, so nothing that acts on a path may appear - but the two "new ..."
# entries are the ones that work without a selection, and Refresh is always there
check("162 a click on empty space offers no per-path action",
      [x for x in labels(m) if x in ("Open", "Rename...", "Delete...", "Properties", "Copy path")], [])
check("162 but it does offer Refresh", "Refresh" in labels(m), True)

# the language walk rewrites every label, so a pair must never reach the screen whole
leaked = [x for x in labels(ex._build_menu(f)) if " | " in x]
check("162 no label carries both languages", leaked, [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
