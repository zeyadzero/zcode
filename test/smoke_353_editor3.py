#!/usr/bin/env python3
"""Smoke for 3.53: fold commands, go-to-bracket, go-to-symbol popup."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

from zcode.i18n import install_guards
install_guards()

fails = []


def chk(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


app = QApplication([])
from zcode.mainwindow import MainWindow

w = MainWindow(tempfile.mkdtemp())

SRC = ("def outer():\n"
       "    x = 1\n"
       "    if x:\n"
       "        y = (x +\n"
       "             1)\n"
       "    return y\n"
       "\n"
       "def second():\n"
       "    return 2\n")

target = os.path.join(tempfile.mkdtemp(), "fold.py")
with open(target, "w") as fh:
    fh.write(SRC)
w.open_path(target)
ed = w.current_editor()
chk(ed is not None, "editor open")

# --- folding ---------------------------------------------------------------------
def visible(line0):
    return bool(ed.SendScintilla(ed.SCI_GETLINEVISIBLE, line0))

ed.fold_all()
chk(not visible(1) and not visible(8), "fold all hides both function bodies")
ed.unfold_all()
chk(visible(1) and visible(8), "unfold all restores")
ed.SendScintilla(ed.SCI_GOTOPOS, ed.SendScintilla(ed.SCI_POSITIONFROMLINE, 1))
ed.fold_toggle_current()
chk(not visible(1) and visible(8), "toggle folds only the caret's block")
ed.fold_toggle_current()
chk(visible(1), "toggle again unfolds")

# --- go to bracket -----------------------------------------------------------------
# line 3: "        y = (x +" ; the "(" pairs with ")" on line 4
open_paren = SRC.index("(x +")
ed.SendScintilla(ed.SCI_GOTOPOS, open_paren + 1)
chk(ed.goto_bracket() is True, "bracket match found")
after = ed.SendScintilla(ed.SCI_GETCURRENTPOS)
close_paren = SRC.index("1)")
chk(after in (close_paren + 1, close_paren + 2), "caret landed at the closing bracket")
ed.SendScintilla(ed.SCI_GOTOPOS, 0)
chk(ed.goto_bracket() is False, "no bracket -> stays put")

# --- go to symbol ------------------------------------------------------------------
grabbed = {}

def _pick():
    dlg = QApplication.activeModalWidget()
    if dlg is None:
        return
    lst = dlg.findChildren(type(ed))[0] if False else None
    from PyQt5.QtWidgets import QListWidget, QLineEdit
    lst = dlg.findChildren(QListWidget)[0]
    filt = dlg.findChildren(QLineEdit)[0]
    grabbed["count"] = lst.count()
    filt.setText("second")
    grabbed["filtered"] = lst.count()
    lst.setCurrentRow(0)
    grabbed["label"] = lst.currentItem().text()
    filt.returnPressed.emit()
    grabbed["closed"] = True

QTimer.singleShot(400, _pick)
w.goto_symbol()
chk(grabbed.get("count") == 2, "popup lists both functions")
chk(grabbed.get("filtered") == 1, "filter narrows to one")
chk(grabbed.get("closed") is True, "enter accepts")
line, _ = ed.getCursorPosition()
chk(line == 7, "jumped to the picked symbol's line")

# --- shortcuts ----------------------------------------------------------------------
for k in ("fold_toggle", "fold_all", "unfold_all", "goto_bracket", "goto_symbol"):
    chk(k in w._shortcut_objs, "shortcut registered: " + k)

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
