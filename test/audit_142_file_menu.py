#!/usr/bin/env python3
"""Row 142: the file tree's right-click menu is alive.

The row's cause was `_menu()` using T(...) above the line that imported it, so every
right-click raised UnboundLocalError and no menu ever appeared. The menu is built by
`_build_menu` (row 162 split it out so a rig can press the real actions), and this
builds it for a file and for a folder and reads the actions back.

    python3 test/audit_142_file_menu.py
    FILEMENU_MUTATION=dead python3 test/audit_142_file_menu.py   # must go red
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.explorer import FileExplorer        # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


MUT = os.environ.get("FILEMENU_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

d = tempfile.mkdtemp(prefix="r142-")
f = os.path.join(d, "notes.txt")
open(f, "w").write("hi\n")

ex = FileExplorer()
ex.resize(900, 600)
ex.show()
app.processEvents()

if MUT == "dead":
    # the old state: the builder raised before it could return a menu
    def _dead(p):
        raise UnboundLocalError("local variable 'T' referenced before assignment")
    ex._build_menu = _dead

menu_file = None
try:
    menu_file = ex._build_menu(f)
    ck(True, "the menu builds for a file without raising")
except Exception as e:
    ck(False, "the menu builds for a file without raising", "%s: %s" % (type(e).__name__, e))

if menu_file is not None:
    acts = [a.text() for a in menu_file.actions() if not a.isSeparator()]
    ck(len(acts) >= 4, "the file menu carries actions", "actions=%r" % (acts[:6],))
    ck(any("فتح" in a or "Open" in a for a in acts), "a file can be opened from the menu", str(acts[:3]))

try:
    menu_dir = ex._build_menu(d)
    acts_d = [a.text() for a in menu_dir.actions() if not a.isSeparator()]
    ck(len(acts_d) >= 2, "the folder menu carries actions", "actions=%r" % (acts_d[:5],))
except Exception as e:
    ck(False, "the menu builds for a folder without raising", "%s: %s" % (type(e).__name__, e))

print()
print("%d checks, %d failed" % (n, bad))
sys.exit(0 if bad == 0 else 1)
