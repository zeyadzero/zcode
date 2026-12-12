"""Row 207 -- after an undo, the edit can be re-applied (redo), and undo works again.

The row: undo was one level and there was no redo at all, so Ctrl+Z was a one-way door. Now the
undo keeps what it reversed, redo writes the typed values back, and the undo record is rebuilt so
the same edit can be undone again.

Run: xvfb-run -a python3 test/test_rows_207_redo.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

app = QApplication([])
from zcode.dbclient import DBBackend  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


path = os.path.join(tempfile.mkdtemp(prefix="r207-"), "t.db")
b = DBBackend({"name": "t", "type": "SQLite", "path": path})
b.connect()
b.execute("CREATE TABLE t (id int primary key, name text)")
b.execute("INSERT INTO t VALUES (1,'a')")


class Panel(object):
    def __init__(self):
        self.hist = []
    def record_history(self, line):
        self.hist.append(line)


from zcode.dbclient import DataTab as _DT  # noqa: E402


class FakeSelf(object):
    """The bits of the data tab that undo/redo touch."""
    def __init__(self, backend):
        self.backend = backend
        self.table = "t"
        self.msg = QLabel("")
        self.panel = Panel()
        self.undo_b = QPushButton()
        self._undo = None
        self._redo = None
        self._pending_msg = ""
        self.reloads = 0
    def _bg_run(self, work, done):
        try:
            done("ok", work())
        except Exception as e:
            done("err", str(e))
    def reload(self):
        # the real tab puts the pending line back on the status bar once the reload finishes
        self.reloads += 1
        if self._pending_msg:
            self.msg.setText(self._pending_msg)


def name():
    return b.execute("SELECT name FROM t WHERE id=1")[1][0][0]


me = FakeSelf(b)
me.undo_last_edit = _DT.undo_last_edit.__get__(me, FakeSelf)
me._undo_where = _DT._undo_where.__get__(me, FakeSelf)
me.redo_last_undo = _DT.redo_last_undo.__get__(me, FakeSelf)
# the edit the user saved: name a -> b
b.execute("UPDATE t SET name='b' WHERE id=1")
me._undo = {"rows": [([("id", 1)], [("name", "a")], [("name", "b")])]}
me.undo_b.setEnabled(True)

me.undo_last_edit()
check("207 undo puts the old value back", name(), "a")
check("207 and the undo record is spent", me._undo, None)
check("207 but the redo record holds what it reversed", bool(me._redo), True)
check("207 the status says undone", "undone" in me.msg.text() or "تم التراجع" in me.msg.text(), True,
      extra=me.msg.text()[:60])

me.redo_last_undo()
check("207 redo writes the typed value again", name(), "b")
check("207 the redo record is spent too", me._redo, None)
check("207 and undo is armed again on the same edit", bool(me._undo), True)
check("207 the status says redone", "redone" in me.msg.text() or "تمت الإعادة" in me.msg.text(), True,
      extra=me.msg.text()[:60])

# a second undo still works, which is what "armed again" means
me.undo_last_edit()
check("207 the second undo puts it back again", name(), "a")

# redo with nothing undone says so instead of doing something
me2 = FakeSelf(b)
me2.undo_last_edit = _DT.undo_last_edit.__get__(me2, FakeSelf)
me2._undo_where = _DT._undo_where.__get__(me2, FakeSelf)
me2.redo_last_undo = _DT.redo_last_undo.__get__(me2, FakeSelf)
me2.redo_last_undo()
check("207 redo with nothing undone says so", "nothing undone" in me2.msg.text() or "لا يوجد" in me2.msg.text(), True,
      extra=me2.msg.text()[:50])
check("207 and changes no data", name(), "a")

b.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
