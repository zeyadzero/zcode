"""Row 368: after a cancel the tab still sends the next statement, and the note does not lie.

Measured by the guide on 67797c44 with psql sampling pg_stat_activity every 0.5 s: after a
cancel, the follow-up statement never reached the server, while the tab reported "1 rows" whose
only cell was the app's own note saying "the connection is fine and ready for the next query".
A user reads that as an answer. The four assertions here are the ones that catch it:

  1. the next statement reaches the backend (recorded by a fake backend, the same idea as the
     guide's sampler: assert on what the server received, not on what the tab draws);
  2. after a successful run the cancel note is gone from the result pane;
  3. the status cannot read "done" while the note is displayed;
  4. the note cannot outlive the run it describes.

    python3 test/audit_cancel_tab_alive.py
    CANCEL_MUTATION=old python3 test/audit_cancel_tab_alive.py   # must go red
"""
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_cancel_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.dbclient import DBPanel            # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


import sqlite3                                  # noqa: E402


class _Cursor:
    """Records every statement and blocks on "sleep" the way a cancelled server statement does."""

    def __init__(self, backend, real):
        self.b, self.c = backend, real

    def execute(self, sql, args=None):
        if self.b.aborted and sql.strip().lower() not in ("rollback", "commit"):
            # a cancelled psycopg2 connection sits in an aborted transaction: the next command is
            # refused instead of running, which is why the server never sees it
            raise RuntimeError("current transaction is aborted, commands ignored until end of "
                               "transaction block")
        self.b.calls.append(sql)
        if "sleep" in sql:
            self.b._release.wait(10)
            self.b.aborted = True
            raise RuntimeError("canceling statement due to user request")
        return self.c.execute(sql, args) if args else self.c.execute(sql)

    @property
    def description(self):
        return self.c.description

    def fetchmany(self, n):
        return self.c.fetchmany(n)

    @property
    def rowcount(self):
        return self.c.rowcount

    def nextset(self):
        raise RuntimeError("not supported")

    def close(self):
        pass


class _DB:
    """The connection object the runner talks to: every cursor it hands out records its SQL."""

    def __init__(self, backend, real):
        self.b, self.r = backend, real

    def cursor(self):
        return _Cursor(self.b, self.r.cursor())

    def commit(self):
        return self.r.commit()

    def rollback(self):
        self.b.aborted = False          # a rollback ends the aborted transaction, as on a server
        return self.r.rollback()

    def close(self):
        return self.r.close()


class FakeBackend:
    """A server that records every statement it is asked to run, and can be cancelled."""

    kind = "PostgreSQL"
    is_sql = True
    _cancelled = False

    def __init__(self):
        self.calls = []
        self._release = threading.Event()
        self._lock = threading.RLock()
        self.aborted = False
        self._db = _DB(self, sqlite3.connect(":memory:", check_same_thread=False))
        self._db.cursor().execute("create table ok(x integer)")
        self._db.commit()

    def list_tables(self):
        return []

    def list_columns(self, table):
        return []

    def execute(self, q):
        cur = _Cursor(self, self._db.cursor())
        cur.execute(q)
        rows = cur.fetchmany(1000) if cur.description else []
        return ([d[0] for d in cur.description] if cur.description else []), rows, ""

    def cancel(self):
        self._cancelled = True
        self._release.set()
        return True, ""


def plain(t):
    return "".join(ch for ch in t if ch not in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2069")


def pump(panel, sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


panel = DBPanel()
panel.resize(1100, 700)
panel.show()
app.processEvents()
fake = FakeBackend()
panel._backends["fake"] = fake
tab = panel.open_query("fake", "select pg_sleep(20)")
pump(panel, 0.3)

panel.run_query(tab)
pump(panel, 0.6)
ck("select pg_sleep(20)" in fake.calls, "the first statement reached the server", "calls=%s" % fake.calls)
panel.cancel_query(tab)
pump(panel, 1.2)

note_shown = tab.results.count() > 0 and plain(tab.results.tabText(0)).startswith(("أُلغي", "cancelled"))
ck(note_shown, "after the cancel the pane shows the cancel note",
   "tabs=%s" % [plain(tab.results.tabText(i)) for i in range(tab.results.count())])
ck(plain(panel.status.text()).strip() != "done", "the status does not read done while the note is displayed",
   "status=%r" % plain(panel.status.text())[:60])

before = len(fake.calls)
tab.sql.setText("select 1 as ok")
panel.run_query(tab)
pump(panel, 1.5)
ck(len(fake.calls) > before and "select 1 as ok" in fake.calls,
   "the statement after the cancel reached the server",
   "calls since the cancel: %s" % fake.calls[before:])

titles = [plain(tab.results.tabText(i)) for i in range(tab.results.count())]
ck(not any(t.startswith(("أُلغي", "cancelled")) for t in titles), "the cancel note is gone from the pane after a successful run",
   "tabs=%s" % titles)
ck("1" in plain(tab.count.text()), "the count belongs to the run that actually happened",
   "count=%r" % plain(tab.count.text()))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
