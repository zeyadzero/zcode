#!/usr/bin/env python3
"""Smoke for 3.52: local history snapshots + unified diff view."""
import os, stat, sys, tempfile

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


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


app = QApplication([])

# --- store ---------------------------------------------------------------------
from zcode.localhistory import HistoryStore

old_umask = os.umask(0o022)
try:
    root = tempfile.mkdtemp()
    st = HistoryStore(os.path.join(root, "history"), keep=3)
    f = os.path.join(root, "a.py")
    st.snapshot(f, "v1\n", now=1000.0)
    st.snapshot(f, "v2\n", now=1001.0)
    chk(len(st.entries(f)) == 2, "two snapshots stored")
    st.snapshot(f, "v2\n", now=1002.0)
    chk(len(st.entries(f)) == 2, "identical save does not duplicate")
    for i, v in enumerate(("v3\n", "v4\n")):
        st.snapshot(f, v, now=1003.0 + i)
    chk(len(st.entries(f)) == 3, "pruned to keep=3")
    chk(st.read(st.entries(f)[-1][1]) == "v4\n", "newest content readable")
    chk(mode(os.path.join(root, "history")) == 0o700, "history dir 0700 under umask 022")
    chk(all(mode(p) == 0o600 for _t, p in st.entries(f)), "snapshots 0600")
finally:
    os.umask(old_umask)

# --- diff html -------------------------------------------------------------------
from zcode.historypanel import diff_html, HistoryDialog, DiffDialog

h = diff_html("a\nb\nc\n", "a\nX\nc\n", "old", "new")
chk(h is not None and "+X" in h and "-b" in h and "@@" in h, "diff marks the change")
chk(diff_html("same\n", "same\n", "a", "b") is None, "identical texts -> no diff")
chk("style=" in h, "colored output")

# --- save hook + dialog -----------------------------------------------------------
from zcode.mainwindow import MainWindow

w = MainWindow(tempfile.mkdtemp())
w.history = HistoryStore(tempfile.mkdtemp())
target = os.path.join(tempfile.mkdtemp(), "m.py")
with open(target, "w") as fh:
    fh.write("one\n")
w.open_path(target)
ed = w.current_editor()
ed.setText("one\ntwo\n")
w.save_current()
chk(len(w.history.entries(target)) == 1, "save snapshots the new content")
ed.setText("one\ntwo\nthree\n")
w.save_current()
chk(len(w.history.entries(target)) == 2, "second save adds a snapshot")

dlg = HistoryDialog(w, target, w.history)
chk(dlg.list.count() == 2, "dialog lists both snapshots")
chk(dlg.b_restore.isEnabled() and dlg.b_diff.isEnabled(), "actions enabled")
empty = HistoryDialog(w, os.path.join(tempfile.mkdtemp(), "never.py"), w.history)
chk(not empty.b_restore.isEnabled(), "empty history disables actions")

# restore path (confirm monkeypatched to yes)
import zcode.historypanel as hp
hp.ask_yes_no = lambda *a, **k: True
dlg.list.setCurrentRow(1)  # the older snapshot
dlg._restore()
chk(ed.text() == "one\ntwo\n" and ed.isModified(), "restore replaces the buffer, marked modified")

# menu actions exist
if getattr(w, "lang", "en") != "en":
    w.toggle_language()          # the menu is built in the app's current language
    app.processEvents()
def _all_actions(menu, out):
    for a in menu.actions():
        out.append(a.text())
        if a.menu() is not None:
            _all_actions(a.menu(), out)   # View -> Document holds the history entries
    return out
acts = []
for m in w.menuBar().actions():
    if m.menu() is not None:
        _all_actions(m.menu(), acts)
chk("Local History" in acts and "Diff with saved file" in acts, "menu entries exist")

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
