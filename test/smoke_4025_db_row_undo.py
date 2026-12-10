"""Row 41 / database grid: a deleted row can be put back.

Delete used to be final -- the DELETE ran and the values were gone. The row is now
kept whole (every column as it was read) and the tab's undo button inserts it back.
The test drives the real DataTab against a real SQLite file, not a stub.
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


tmp = tempfile.mkdtemp(prefix="dbundo-")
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
ck(len(rows()) == 2, "two rows to start with")
ck(tab.undo_b.isEnabled() is False, "nothing to undo yet -> undo button disabled")

tab.grid.selectRow(1)
tab.delete_row()
pump()
ck(len(rows()) == 1, "the row is gone after delete")
ck(rows()[0][0] == 1, "the right row was deleted")
ck(tab.undo_b.isEnabled() is True, "after a delete -> undo button enabled")

tab.undo_last_edit()
pump()
back = rows()
ck(len(back) == 2, "undo put the row back")
ck((2, "beta", 20) in back, "the row came back with every value it had")
ck(tab.undo_b.isEnabled() is False, "after the undo there is nothing left to undo")
ck("row restored" in tab.msg.text(), "the status line says the row came back, not just a row count")
ck(any("undo delete" in h for h in panel.history), "the undo is written into the SQL history")

tab.undo_last_edit()
pump()
ck(len(rows()) == 2, "pressing undo twice does not duplicate the row")

b._db.executescript("CREATE TABLE u (code TEXT PRIMARY KEY, n INT);")
b._db.commit()
b.insert_row("u", ["code", "n"], ["x", 5])
b.insert_row("u", ["code", "n"], ["y", 6])
b._db.commit()
tab2 = DataTab(panel, b, "u")
pump()
tab2.grid.selectRow(0)
tab2.delete_row()
pump()
ck(len(b.execute("SELECT code, n FROM u")[1]) == 1, "text primary key: row deleted")
tab2.undo_last_edit()
pump()
ck(sorted(b.execute("SELECT code, n FROM u")[1]) == [("x", 5), ("y", 6)],
   "text primary key: the row came back with its key")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
