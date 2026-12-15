#!/usr/bin/env python3
"""Smoke for 3.51: multi-cursor commands + LSP rename over a real stdio server."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication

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
ed = w.current_editor() or (w.new_tab(), w.current_editor())[1]
ed.setText("foo = foo + foo\nfoo\nbar\n")

# --- multi-cursor -------------------------------------------------------------
ed.SendScintilla(ed.SCI_SETEMPTYSELECTION, 1)  # caret inside the first "foo"
ed.select_next_occurrence()
chk(ed.selectedText() == "foo", "empty selection: word at caret selected")
n0 = int(ed.SendScintilla(ed.SCI_GETSELECTIONS))
ed.select_next_occurrence()
n1 = int(ed.SendScintilla(ed.SCI_GETSELECTIONS))
chk(n0 == 1 and n1 == 2, "add next occurrence adds a cursor")
ed.select_next_occurrence()
chk(int(ed.SendScintilla(ed.SCI_GETSELECTIONS)) == 3, "third occurrence")
ed.select_next_occurrence()
chk(int(ed.SendScintilla(ed.SCI_GETSELECTIONS)) == 4, "wrap finds the last one")

ed.SendScintilla(ed.SCI_SETEMPTYSELECTION, 0)
ed2n = ed.select_all_occurrences()
chk(ed2n == 4, "select all occurrences -> 4 cursors")

# typing replaces at every cursor (additional selection typing is on)
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtCore import Qt, QEvent
ed.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Q, Qt.NoModifier, "q"))
chk(ed.text().count("q") == 4 and "foo" not in ed.text(),
    "typing edits all cursors at once")

# --- LSP client over a real stdio server ---------------------------------------
from zcode.lspclient import LSPClient

client = LSPClient([sys.executable, os.path.join(ROOT, "tools", "fake_lsp.py")],
                   root=tempfile.mkdtemp())
caps = client.start()
chk(caps.get("capabilities", {}).get("renameProvider") is True, "server ready")
seen = caps.get("seenClientCapabilities", {})
chk("rename" in seen.get("textDocument", {}), "rename capability advertised")

res = client.rename("file:///tmp/x.py", 0, 1, "bar")
chk(isinstance(res, dict) and len(res.get("changes", {}).get("file:///tmp/x.py", [])) == 4,
    "rename returns a 4-edit WorkspaceEdit")
client.stop()
chk(not client.ready, "clean shutdown")

# --- applying the WorkspaceEdit -----------------------------------------------
target = os.path.join(tempfile.mkdtemp(), "x.py")
with open(target, "w") as fh:
    fh.write("foo = foo + foo\nfoo\n")
w.open_path(target)
ed = w.current_editor()
res_open = {"changes": {"file://" + target: res["changes"]["file:///tmp/x.py"]}}
w._apply_rename(res_open)
chk(ed.text() == "bar = bar + bar\nbar\n", "rename applied to the open editor")
chk(ed.isModified(), "renamed buffer is marked modified")
ed.SendScintilla(ed.SCI_UNDO)
chk(ed.text() == "foo = foo + foo\nfoo\n", "rename is one undo step")

# unopened file on disk
other = os.path.join(tempfile.mkdtemp(), "other.py")
with open(other, "w") as fh:
    fh.write("foo = foo + foo\nfoo\n")
res2 = {"changes": {"file://" + other: res["changes"]["file:///tmp/x.py"]}}
w._apply_rename(res2)
chk(open(other).read() == "bar = bar + bar\nbar\n", "rename applied to a file on disk")

# error path does not crash and reports
w._apply_rename({"__error": "boom"})
chk("rename failed" in w.statusBar().currentMessage() or "التغيير فشل" in w.statusBar().currentMessage(),
    "rename error is surfaced")

# shortcuts registered
chk("add_occurrence" in w._shortcut_objs and "all_occurrences" in w._shortcut_objs
    and "rename_symbol" in w._shortcut_objs, "new shortcuts registered")

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
