#!/usr/bin/env python3
"""Smoke for 3.49: crash recovery store, mainwindow wiring, restore flow."""
import os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox

from zcode.i18n import install_guards
install_guards()

fails = []


def chk(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# --- store roundtrip -------------------------------------------------------
from zcode.recovery import RecoveryStore

root = tempfile.mkdtemp()
store = RecoveryStore(root)
store.save("/tmp/a.py", "print(1)\n", cursor_line=3)
store.save("/tmp/b.py", "print(2)\n")
backs = store.backups()
chk([b["path"] for b in backs] == ["/tmp/a.py", "/tmp/b.py"], "store saves and lists backups")
chk(backs[0]["cursor"] == 3, "cursor line recorded")
store.clear("/tmp/a.py")
chk([b["path"] for b in store.backups()] == ["/tmp/b.py"], "clear removes one backup")
store.clear_all()
chk(store.backups() == [], "clear_all empties the store")

# --- mainwindow wiring ------------------------------------------------------
app = QApplication([])
from zcode.mainwindow import MainWindow

home = tempfile.mkdtemp()
w = MainWindow(tempfile.mkdtemp())
w.recovery = RecoveryStore(tempfile.mkdtemp())  # keep the test out of ~/.cache

demo = os.path.join(home, "work.py")
with open(demo, "w") as fh:
    fh.write("x = 1\n")
ed = w.new_tab(demo)
ed.setText("x = 1\nunsaved = True\n")
w._backup_editor(ed)
chk(len(w.recovery.backups()) == 1, "modified buffer backed up")
chk("unsaved = True" in open(w.recovery.backups()[0]["backup"]).read(), "backup holds the edit")

# clean save clears the backup
w.save_current()
chk(w.recovery.backups() == [], "save clears the backup")

# re-edit, backup, then discard via close_tab (answer Yes) -> backup dropped
ed.setText("x = 1\ndiscard me\n")
w._backup_editor(ed)
chk(len(w.recovery.backups()) == 1, "backup returns after re-edit")
real_q = QMessageBox.question
QMessageBox.question = lambda *a, **k: QMessageBox.Yes
w.close_tab()
QMessageBox.question = real_q
chk(w.recovery.backups() == [], "intentional discard drops the backup")

# --- restore flow: leftover backups + a fresh window ------------------------
root2 = tempfile.mkdtemp()
dead = os.path.join(home, "dead.py")
with open(dead, "w") as fh:
    fh.write("old = 1\n")
store2 = RecoveryStore(root2)
store2.save(dead, "old = 1\nrecovered = 2\n", cursor_line=1)
gone = os.path.join(home, "gone.py")  # original file no longer exists
store2.save(gone, "orphan = True\n")

w2 = MainWindow(tempfile.mkdtemp())
w2.recovery = RecoveryStore(root2)
# the restore prompt is not a QMessageBox: _offer_recovery goes through
# i18n.ask_yes_no -> confirm.AskDialog, so patching QMessageBox.exec_ patched a seam
# nothing calls, and under offscreen the dialog auto-answers 'no' anyway. Patch the
# seam production actually uses, and record what it was asked.
import zcode.i18n as _i18n
seen = {}
_real_ask = _i18n.ask_yes_no


def _fake_ask(parent, title, text):
    seen["asked"] = True
    seen["text"] = text
    return True


_i18n.ask_yes_no = _fake_ask
w2._offer_recovery()
_i18n.ask_yes_no = _real_ask
chk(seen.get("asked") is True, "leftover backups trigger the restore prompt")
texts = []
from zcode.editor import CodeEditor
for ed2 in w2._all_editors():
    texts.append(ed2.text())
chk(any("recovered = 2" in t for t in texts), "edited content restored for existing file")
chk(any("orphan = True" in t for t in texts), "orphaned buffer restored as a tab")
_restored = [e for e in w2._all_editors() if "recovered = 2" in e.text()]
chk(bool(_restored), "the restored buffer exists at all")
restored_ed = _restored[0] if _restored else None
chk(restored_ed is not None and restored_ed.isModified(), "restored buffer is marked modified (not silently saved)")
chk(w2.recovery.backups() == [], "backups cleared after restore")

# discard path: answering No clears without restoring
store2.save(dead, "old = 1\nnope\n")
# the recovery offer is modal and it runs INSIDE MainWindow.__init__ (mainwindow.py:650),
# so the answer has to be patched before the window is built, not after: patching it
# afterwards left a modal box open with nobody to answer it and the test hung here.
_i18n.ask_yes_no = lambda parent, title, text: False
w3 = MainWindow(tempfile.mkdtemp())
w3.recovery = RecoveryStore(root2)
w3._offer_recovery()
_i18n.ask_yes_no = _real_ask
chk(w3.recovery.backups() == [] and not any("nope" in e.text() for e in w3._all_editors()),
    "answering No discards the backups")

# clean exit clears leftovers
store2.save(dead, "x\n")
w3.recovery = store2
w3._clean_exit()
chk(store2.backups() == [], "clean exit clears all backups")

# crash log: the excepthook writes to the crash log file
import importlib
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

main_mod = importlib.import_module("zcode.main")
crash_dir = tempfile.mkdtemp()
main_mod.CRASH_LOG = os.path.join(crash_dir, "crash.log")
main_mod._install_crash_log()
try:
    raise ValueError("boom-349")
except ValueError:
    sys.excepthook(*sys.exc_info())
log = open(main_mod.CRASH_LOG).read()
chk("boom-349" in log, "uncaught error lands in crash.log")

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
