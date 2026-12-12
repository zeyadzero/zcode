"""Row 207 (the multi-level half) -- undo walks back more than one edit, and redo still works.

The row's open half said «التراجع مستوى واحد بس». The record was a single slot, so a second
undo said «nothing saved to undo» even though the user had made two edits. The slot is a stack
now: using a record pops it and the edit before it becomes the next thing to undo.

Driven against a real SQLite file through the real delete_row/undo_last_edit, with the tab's
own properties (`_undo`/`_redo`) bound to the fake so the stack logic under test is the
shipping one, not a copy of it.

Red on the old code: a second undo finds an empty slot and restores nothing.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

app = QApplication([])
from zcode.dbclient import DBBackend, DataTab as _DT  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-62s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


path = os.path.join(tempfile.mkdtemp(prefix="r207m-"), "t.db")
b = DBBackend({"name": "t", "type": "SQLite", "path": path})
b.connect()
b.execute("CREATE TABLE t (id int primary key, name text)")
for i, n in ((1, "alpha"), (2, "beta"), (3, "gamma")):
    b.execute("INSERT INTO t VALUES (%d,'%s')" % (i, n))


def rows():
    return b.execute("SELECT id, name FROM t ORDER BY id")[1]


class Panel(object):
    def __init__(self):
        self.hist = []

    def record_history(self, line):
        self.hist.append(line)


class Grid(object):
    def __init__(self, row):
        self.row = row

    def currentRow(self):
        return self.row


class FakeSelf(object):
    """The bits of the data tab that delete + undo touch, with the tab's own stack properties."""
    _undo = _DT._undo
    _redo = _DT._redo

    def __init__(self, backend, read_rows, row):
        self.backend = backend
        self.table = "t"
        self._cols = ["id", "name"]
        self._pk = ["id"]
        self._read = read_rows
        self.grid = Grid(row)
        self.msg = QLabel("")
        self.panel = Panel()
        self.undo_b = QPushButton()
        self.undo_b.setEnabled(False)
        self.redo_b = QPushButton()
        self.redo_b.setEnabled(False)
        self._undo_hist = []
        self._redo_hist = []
        self._pending_msg = ""
        self.reloads = 0

    def _row_orig(self, row):
        return list(self._read[row])

    def _bg_run(self, work, done):
        try:
            done("ok", work())
        except Exception as e:
            done("err", str(e))

    def reload(self):
        self.reloads += 1
        if self._pending_msg:
            self.msg.setText(self._pending_msg)


for m in ("delete_row", "undo_last_edit", "_undo_deleted", "_undo_where"):
    setattr(FakeSelf, m, getattr(_DT, m))


me = FakeSelf(b, rows(), 1)          # the middle row on screen: id=2
me.delete_row()
check("207 one row deleted", [r[0] for r in rows()], [1, 3])
me._read = rows()
me.grid = Grid(1)                    # id=3 is now the second row
me.delete_row()
check("207 a second row deleted", [r[0] for r in rows()], [1])
check("207 two records are on the stack", len(me._undo_hist), 2)

me.undo_last_edit()
check("207 the first undo brings back the second row", [r[0] for r in rows()], [1, 3])
check("207 undo is still armed (one record left)", me.undo_b.isEnabled(), True)
check("207 the stack went from two to one", len(me._undo_hist), 1)

me._read = rows()
me.undo_last_edit()
check("207 the second undo brings back the first row too", [r[0] for r in rows()], [1, 2, 3])
check("207 the stack is empty", len(me._undo_hist), 0)
check("207 undo is disabled at the bottom of the stack", me.undo_b.isEnabled(), False)

me._read = rows()
me.undo_last_edit()
check("207 a third undo restores nothing and duplicates nothing", rows(), [(1, "alpha"), (2, "beta"), (3, "gamma")])
check("207 and it says there is nothing to undo", "nothing saved to undo" in me.msg.text(), True)

# a new edit clears the redo chain, because replaying it would write over a different state
me._read = rows()
me.grid = Grid(0)
me.delete_row()
check("207 a fresh delete leaves one record", len(me._undo_hist), 1)
check("207 and clears anything a redo could have replayed", len(me._redo_hist), 0)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
