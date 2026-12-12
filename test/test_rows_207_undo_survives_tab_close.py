"""Row 207, the last gap: closing the data tab threw the undo history away.

The record lived in the tab widget, so a user who closed the tab and opened the table again
could not undo the delete they had just made. The history now sits in a module-level store
keyed by connection + table (memory only: the records carry row values, and nothing about a
password goes in the key).

Driven through the real delete_row/undo_last_edit against a real SQLite file, with the tab's
own `_undo`/`_redo` properties bound to the fakes so the shipping stack logic is what runs.

Red on the old code: the second tab starts with an empty history, so its undo says there is
nothing to undo and the deleted row stays gone.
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
from zcode import dbclient as _dbc  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


path = os.path.join(tempfile.mkdtemp(prefix="r207t-"), "t.db")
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


class Tab(object):
    """A data tab as far as delete + undo are concerned, with the shipping stack properties."""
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
        # exactly what DataTab.__init__ does now
        self._hist_key = _dbc._hist_key(backend, self.table)
        self._undo_hist, self._redo_hist = _dbc._hist_get(self._hist_key)
        self.undo_b.setEnabled(self._undo is not None)
        self.redo_b.setEnabled(self._redo is not None)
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
    setattr(Tab, m, getattr(_DT, m))

first = Tab(b, rows(), 1)              # the middle row: id=2
first.delete_row()
check("the row is gone", [r[0] for r in rows()], [1, 3])
check("the first tab has the record", len(first._undo_hist), 1)

# the tab closes here: nothing else touches `first`
second = Tab(b, rows(), 0)             # a new tab on the same table
check("the reopened tab loads the history", len(second._undo_hist), 1)
check("and its undo button is armed", second.undo_b.isEnabled(), True)

second.undo_last_edit()
check("the undo from the reopened tab brings the row back", [r[0] for r in rows()], [1, 2, 3])
check("and the shared history is empty again", len(second._undo_hist) == 0, second._undo_hist)

third = Tab(b, rows(), 0)
check("a third tab starts empty, because the undo was used", len(third._undo_hist) == 0, third._undo_hist)
check("and its undo button is off", third.undo_b.isEnabled() is False)

# a different table must not see this history
other = Tab(b, rows(), 0)
other.table = "t2"
other._hist_key = _dbc._hist_key(b, "t2")
other._undo_hist, other._redo_hist = _dbc._hist_get(other._hist_key)
check("another table starts with its own empty history", other._undo_hist == [], other._undo_hist)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
