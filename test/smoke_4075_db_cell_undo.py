"""Rows 2/4/5 / database grid: a saved cell edit can be put back.

The grid writes a cell with an UPDATE and commits as soon as exactly one row
matched, so the old value is gone from the server the moment Save is pressed. The
tab keeps the old value of the rows it wrote and the undo button writes them back.
That was built for row 207 and had no test of its own: the cell-undo test in the
suite (smoke_4024) is about notebook cells, so removing the undo record left every
test green. This one drives the real DataTab against a real SQLite file.
"""
import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.dbclient import DBBackend, DataTab

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def pump(sec=3.0):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


class _Panel(object):
    def __init__(self):
        self.history = []

    def record_history(self, line):
        self.history.append(line)


tmp = tempfile.mkdtemp(prefix="dbcellundo-")
b = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()
b._db.executescript("CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT, n INT);")
b._db.commit()
b.insert_row("t", ["id", "code", "n"], [1, "alpha", 10])
b.insert_row("t", ["id", "code", "n"], [2, "beta", 20])
b._db.commit()


def rows():
    return sorted(b.execute("SELECT id, code, n FROM t")[1])


panel = _Panel()
tab = DataTab(panel, b, "t")
pump()
ck(rows() == [(1, "alpha", 10), (2, "beta", 20)], "two rows to start with")
ck(tab.undo_b.isEnabled() is False, "nothing to undo yet -> undo button disabled")


def edit(row, col, text):
    it = tab.grid.item(row, col)
    it.setText(text)
    tab._mark(it)
    tab.save_edits()
    pump()


# ---- 1. the save really writes, and keeps what it wrote over ------------------
edit(0, 1, "gamma")
ck(rows()[0] == (1, "gamma", 10), "the edit reached the database (no undo point before that)")
ck(tab.undo_b.isEnabled() is True, "after a save -> undo button enabled")
ck(tab._undo and tab._undo.get("rows"), "the old values are kept on the tab, not only in the status line")

# ---- 2. undo writes the old value back --------------------------------------
tab.undo_last_edit()
pump()
ck(rows()[0] == (1, "alpha", 10), "undo put the old value back on the server")
ck(tab.undo_b.isEnabled() is False, "after the undo there is nothing left to undo")
ck(any("undo edit" in h for h in panel.history), "the undo is written into the SQL history")

# ---- 3. one level: a second edit replaces the first, it does not stack ------
edit(1, 1, "delta")
edit(1, 1, "epsilon")
ck(rows()[1] == (2, "epsilon", 20), "the second edit wrote")
tab.undo_last_edit()
pump()
ck(rows()[1] == (2, "delta", 20), "undo goes back one step, to delta, not to beta")
ck(rows()[1] != (2, "beta", 20), "and the row says plainly that it is one level, not a history")

# ---- 4. an undo with nothing saved says so ---------------------------------
tab._undo = None
tab.undo_b.setEnabled(False)
before = tab.msg.text()
tab.undo_last_edit()
pump()
ck(rows() == [(1, "alpha", 10), (2, "delta", 20)], "undo with nothing saved writes nothing")
ck(tab.msg.text() != before, "and the status line changes to say there is nothing to undo")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
