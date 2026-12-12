"""Row 203 -- deleting a remote file asks first, names what goes, and a No leaves it alone.

The defect this row records was already fixed (the toolbar button was bound to delete_selected,
whose bool arrived as the confirm argument, so Delete skipped its own question). What the row
keeps open is the proof: the question must name the file, say it cannot be undone, a No must
leave the file, and a Yes must remove exactly that one path. There is no trash on the far machine
and that is the recorded decision (no recycle bin on the server), not an open item.

Run: xvfb-run -a python3 test/test_rows_203_remote_delete_confirm.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication([])
from zcode import remotepanel, remotefs  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


tmp = tempfile.mkdtemp(prefix="r203-")
victim = os.path.join(tmp, "doomed.txt")
open(victim, "w").write("x")
bystander = os.path.join(tmp, "keep.txt")
open(bystander, "w").write("y")

asked = []
answer = [False]


class FakeTarget(object):
    def label(self):
        return "rig:/tmp"


class FakeSelf(QWidget):
    """The bits of RemotePanel that delete_selected touches."""
    def __init__(self):
        super().__init__()
        self.target = FakeTarget()
        self.cwd = tmp
        self.removed = []
    def _selected(self):
        return ["doomed.txt"]
    def _need_target(self):
        return True
    def _need_write(self, msg):
        return True
    def _bg(self, work, after):
        work()
    def _after(self, ok, bad, path):
        return lambda: None


# the real delete path runs through remotefs; record it and do it for real on this temp dir
real_remove = remotefs.remove_path


def fake_remove(target, path):
    removed_paths.append(path)
    os.remove(path)


removed_paths = []
remotefs.remove_path = fake_remove
remotepanel.remotefs.remove_path = fake_remove


def fake_ask(parent, title, text):
    asked.append(text)
    return answer[0]


remotepanel._confirm_mod.ask = fake_ask

me = FakeSelf()

# 1. answering No leaves the file alone
answer[0] = False
remotepanel.WorkspacePanel.delete_selected(me)
check("203 the question was asked", len(asked), 1)
check("203 it names the file", "doomed.txt" in asked[0], True, extra=asked[0][:70])
check("203 and says it cannot be undone", "cannot be undone" in asked[0] or "لا يمكن التراجع" in asked[0], True)
check("203 No leaves the file on disk", os.path.exists(victim), True)
check("203 and nothing was removed", removed_paths, [])

# 2. answering Yes removes exactly that path
answer[0] = True
remotepanel.WorkspacePanel.delete_selected(me)
check("203 Yes removes the file", os.path.exists(victim), False)
check("203 the path removed is the selected one", removed_paths, [os.path.join(tmp, "doomed.txt")])
check("203 the other file is untouched", os.path.exists(bystander), True)

# 3. the toolbar button goes through the question, not around it
src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "remotepanel.py"), encoding="utf-8").read()
check("203 the Delete button calls it with the question on",
      'self.del_btn.clicked.connect(lambda: self.delete_selected())' in src, True)
check("203 the button is not wired straight to the slot", 'self.del_btn.clicked.connect(self.delete_selected)' in src, False)

# 4. there is no trash on the far machine: the confirmation is the only guard, and it says so
check("203 the far delete is a real remove_path, not a move to a bin", "remove_path(t, p)" in src, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
