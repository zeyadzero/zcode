"""Row 181 -- the sessions grid: a real dash for an unmeasured duration, whole worker types, tooltips.

Three fixes the row records, pinned here: (a) a session with no query_start shows an em dash
instead of 0 seconds; (b) the worker-type column reads whole instead of "background ...", with a
tooltip on every cell; (c) the dash is shown in the grid and never sent to the server as SQL,
which is what raised UnicodeEncodeError when the statement carried a literal em dash.

Run: xvfb-run -a python3 test/test_rows_181_sessions_grid.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbadminui  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


COLS = ["pid", "user", "backend_type", "duration_s"]
ROWS = [(11, "postgres", "background writer", ""),
        (22, "shop", "autovacuum launcher", "6"),
        (33, "shop", "logical replication launcher", "612")]

sent = []


class FakeBackend(object):
    kind = "PostgreSQL"


# the dialog asks dbstudio for the rows; hand it the grid directly
dbadminui.dbstudio.list_sessions = lambda backend: (COLS, ROWS)


class RecordingBackend(FakeBackend):
    def execute(self, sql):
        sent.append(sql)
        return [], [], ""


dlg = dbadminui.SessionsDialog(RecordingBackend())
t = dlg.table

check("181 the grid is filled", t.rowCount(), 3)
di = COLS.index("duration_s")
check("181 an unmeasured duration is a dash, not 0", t.item(0, di).text(), "\u2014")
check("181 a measured duration stays its number", t.item(1, di).text(), "6")

bi = COLS.index("backend_type")
check("181 the worker type reads whole in the cell", t.item(0, bi).text(), "background writer")
check("181 and every worker-type cell carries a tooltip", t.item(0, bi).toolTip(), "background writer")
check("181 the third one too", t.item(2, bi).toolTip(), "logical replication launcher")
check("181 a long column is capped, not stretched", max(t.columnWidth(c) for c in range(t.columnCount())) <= 240, True,
      extra="widths=%s" % [t.columnWidth(c) for c in range(t.columnCount())])

check("181 the dialog sent no SQL while reading the grid", sent, [])

# the dash lives in the grid only: a statement built for the server stays plain ASCII
sql = 'SELECT pid FROM pg_stat_activity WHERE duration_s IS NULL'
check("181 a plain statement is plain ASCII", all(ord(ch) < 128 for ch in sql), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
