"""Row 11 / database: the cancel button really asks the server to kill the statement.

The first connection is busy inside the statement, so the kill has to come from a
second connection: KILL QUERY <thread id> on MySQL, SELECT pg_cancel_backend(<pid>)
on PostgreSQL, with the pid taken from pg_backend_pid() on that same connection.

This test needs no server: it swaps the driver module for a recorder and checks the
exact SQL that leaves the app, the pid it carries, and what cancel() reports. It
cannot prove that the server honours the kill -- that needs a real server, and the
row says so.
"""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode import dbclient, drivers
from zcode.dbclient import DBBackend

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


class _Cur:
    def __init__(self, log, reply=None):
        self.log, self.reply = log, reply

    def execute(self, sql, *a):
        self.log.append(sql)

    def fetchone(self):
        return (self.reply,)

    def close(self):
        pass


class _Conn:
    def __init__(self, log, reply=None):
        self.log, self.reply = log, reply

    def cursor(self):
        return _Cur(self.log, self.reply)

    def commit(self):
        pass

    def close(self):
        self.log.append("<closed>")

    def thread_id(self):
        return 9911


class _Mod:
    """A driver module whose connect() hands back a recorder."""
    def __init__(self, log, reply=None):
        self.log, self.reply = log, reply
        self.connects = 0

    def connect(self, **kw):
        self.connects += 1
        return _Conn(self.log, self.reply)


real_use = drivers.use
logs = {}


def fake_use(name):
    if name in logs:
        return logs[name]
    return real_use(name)


# ---- 1. the pid comes from pg_backend_pid() on the same connection -----------
log = []
logs["psycopg2"] = _Mod(log, reply=7777)
dbclient.drivers.use = fake_use
b = DBBackend({"type": "PostgreSQL", "host": "h", "port": 5432, "user": "u", "db": "postgres"})
b._db = _Conn(log, reply=7777)
b._capture_pid()
ck(b._server_pid == 7777, "the PostgreSQL session id is read from pg_backend_pid() (got %r)" % (b._server_pid,))

# ---- 2. cancel opens a SECOND connection and sends pg_cancel_backend(pid) ----
killlog = []
logs["psycopg2"] = _Mod(killlog)
ok, note = b.cancel()
sent = [s for s in killlog if "pg_cancel_backend" in s]
ck(ok is True and not note, "PostgreSQL cancel reports success (%r, %r)" % (ok, note))
ck(sent == ["SELECT pg_cancel_backend(7777)"],
   "PostgreSQL cancel sends exactly pg_cancel_backend(7777) on a second connection (sent %r)" % (sent,))
ck(b._cancelled is True, "the backend is marked cancelled so the error that comes back is read as a cancel")

# ---- 3. MySQL sends KILL QUERY with the thread id ---------------------------
mlog = []
logs["pymysql"] = _Mod(mlog)
m = DBBackend({"type": "MySQL", "host": "h", "port": 3306, "user": "root"})
m._db = _Conn(mlog)
m._capture_pid()
ck(m._server_pid == 9911, "the MySQL thread id is read from the driver (got %r)" % (m._server_pid,))
ok2, note2 = m.cancel()
msent = [s for s in mlog if s.startswith("KILL")]
ck(ok2 is True and msent == ["KILL QUERY 9911"],
   "MySQL cancel sends exactly KILL QUERY 9911 (sent %r)" % (msent,))

# ---- 4. an unknown session id is reported, not faked ------------------------
n = DBBackend({"type": "PostgreSQL", "host": "h", "port": 5432, "user": "u"})
n._db = _Conn([])
ok3, note3 = n.cancel()
ck(ok3 is False and bool(note3), "with no session id cancel() says so instead of claiming success (%r, %r)" % (ok3, note3))

# ---- 5. SQLite interrupts in-process, no second connection ------------------
class _SL:
    def __init__(self):
        self.hit = 0

    def interrupt(self):
        self.hit += 1


s = DBBackend({"type": "SQLite", "path": ":memory:"})
s._db = _SL()
ok4, note4 = s.cancel()
ck(ok4 is True and s._db.hit == 1, "SQLite cancel calls interrupt() once (hit %r)" % (s._db.hit,))

dbclient.drivers.use = real_use

print("checks: %d | green: %d | red: %d" % (len(checks), len(checks) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
