"""Row 207 (the delete half) -- deleting a row from the data grid can be undone.

The row's open half said «حذف صف وإضافة صف لسه بلا رجعة». The code keeps the whole deleted row
(every column as it was read) and undo inserts it back; nothing tested it, so this drives the
real `delete_row` and `undo_last_edit` against a real SQLite file, with a NULL in the deleted
row so a restore that loses a column or turns a NULL into '' shows up.

Red on the old code: drop the `self._undo = {"deleted": ...}` line from delete_row and the
first undo check fails, because there is nothing left to put back.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton

app = QApplication([])
from zcode.dbclient import DBBackend, DataTab as _DT

fails = []


def check(name, got, want):
    ok = got == want
    print("%-60s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


path = os.path.join(tempfile.mkdtemp(prefix="r207d-"), "t.db")
b = DBBackend({"name": "t", "type": "SQLite", "path": path})
b.connect()
b.execute("CREATE TABLE t (id int primary key, name text, note text)")
b.execute("INSERT INTO t VALUES (1,'alpha','a')")
b.execute("INSERT INTO t VALUES (2,'beta',NULL)")
b.execute("INSERT INTO t VALUES (3,'gamma','c')")


def rows():
    return b.execute("SELECT id, name, note FROM t ORDER BY id")[1]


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
    """The bits of the data tab that delete + undo touch."""
    def __init__(self, backend, read_rows):
        self.backend = backend
        self.table = "t"
        self._cols = ["id", "name", "note"]
        self._pk = ["id"]
        self._read = read_rows
        self.grid = Grid(1)                 # the second row on screen: id=2
        self.msg = QLabel("")
        self.panel = Panel()
        self.undo_b = QPushButton()
        self.undo_b.setEnabled(False)
        self._undo = None
        self._redo = None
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


me = FakeSelf(b, rows())
me.delete_row = _DT.delete_row.__get__(me, FakeSelf)
me.undo_last_edit = _DT.undo_last_edit.__get__(me, FakeSelf)
me._undo_deleted = _DT._undo_deleted.__get__(me, FakeSelf)
me._undo_where = _DT._undo_where.__get__(me, FakeSelf)

before = rows()
check("207 three rows before the delete", len(before), 3)

me.delete_row()
check("207 the row is gone from the server", len(rows()), 2)
check("207 the right row went", [r[0] for r in rows()], [1, 3])
check("207 the delete is remembered whole (a NULL stays a NULL)",
      me._undo is not None and list(me._undo["deleted"][1]), list(before[1]))
check("207 undo is armed after a delete", me.undo_b.isEnabled(), True)

me.undo_last_edit()
check("207 the row is back on the server", len(rows()), 3)
check("207 and it is the same row, column for column", rows()[1], before[1])
check("207 the status says restored", "restored" in me.msg.text(), True)
check("207 the undo record is spent", me._undo, None)
check("207 and undo is disabled again", me.undo_b.isEnabled(), False)
check("207 the history line names the undo", [h for h in me.panel.hist if "undo delete" in h], ["-- undo delete t"])

# a second undo must not insert the row twice
me.undo_last_edit()
check("207 a second undo does not duplicate the row", len(rows()), 3)

# the primary-key branch: the deleted row keeps its key, so the insert cannot collide
b.execute("DELETE FROM t WHERE id=1")
b.execute("INSERT INTO t VALUES (1,'alpha','a')")
me2 = FakeSelf(b, rows())
me2.grid = Grid(0)
me2.delete_row = _DT.delete_row.__get__(me2, FakeSelf)
me2.undo_last_edit = _DT.undo_last_edit.__get__(me2, FakeSelf)
me2._undo_deleted = _DT._undo_deleted.__get__(me2, FakeSelf)
me2._undo_where = _DT._undo_where.__get__(me2, FakeSelf)
me2.delete_row()
me2.undo_last_edit()
check("207 a row with its primary key comes back too", rows(), before)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
