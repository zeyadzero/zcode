#!/usr/bin/env python3
"""Row 342: a view can be dropped, and the journal says what happened.

dbundo.run refuses any destructive statement unless the journal holds a line recorded for it.
The view paths recorded the view's CREATE first - but that read fails (SHOW CREATE VIEW is
MySQL's syntax, and PostgreSQL and SQLite answer it differently), so no line was recorded and
the drop raised "destructive statement with no journal line recorded for it". The user could
not drop a view at all.

This builds a real sqlite view, drops it through view_drop, and asks two things: the call
returns, and the journal grew by one line. On the code before the fix the call raises.
"""
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import dbstudio  # noqa: E402

fails = []


class FakeBackend:
    """The smallest backend view_drop needs: a kind, execute(), and run()."""

    kind = "SQLite"

    def __init__(self, con):
        self.con = con

    def execute(self, sql):
        cur = self.con.execute(sql)
        rows = cur.fetchall() if cur.description else []
        cols = [d[0] for d in cur.description] if cur.description else []
        return cols, rows, cur

    def run(self, sql):
        return self.execute(sql)


path = os.path.join(tempfile.mkdtemp(prefix="zc-4106-"), "v.db")
con = sqlite3.connect(path)
con.execute("CREATE TABLE t (a INTEGER)")
con.execute("CREATE VIEW v AS SELECT a FROM t")
con.commit()

b = FakeBackend(con)
before = len(dbstudio.UNDO_LOG)
try:
    dbstudio.view_drop(b, "v")
    print("ok   the view dropped without raising")
except Exception as ex:
    print("FAIL view_drop raised: %r" % (ex,))
    fails.append("raised")

after = len(dbstudio.UNDO_LOG)
print("journal lines before %d, after %d" % (before, after))
if after != before + 1:
    print("FAIL the drop left no journal line, so the undo tab shows nothing")
    fails.append("no line")

left = con.execute("SELECT name FROM sqlite_master WHERE type='view'").fetchall()
print("views left: %r" % (left,))
if left:
    print("FAIL the view is still there")
    fails.append("still there")

print("%d failed" % len(fails))
sys.exit(0 if not fails else 1)
