"""Row 405: the sessions dialog cannot refresh - a killed session stays listed.

Found 16 Dec 18:08 while re-measuring row 129. The kill itself works: pg_terminate_backend
returns t, the psql client exits rc 2, and a fresh connection sees no such session. But the
dialog keeps drawing the dead row, and pressing its own refresh button draws it again.

Cause, measured: every read in DBBackend.execute leaves its transaction open (only a write
commits), and inside an open transaction PostgreSQL keeps the pg_stat_activity snapshot it
took at the start, so the view does not move. After a rollback on the same connection the
row is gone. A normal table read is unaffected - planted rows appear inside the same
transaction - so this is the sessions view, not the connection.

It was RED on the 3.92.50 tree and is green from 3.92.51, where DBBackend.execute_live ends
the read transaction. Kept as the small, focused proof of row 405; the wider five-section
proof (live read, dashboard path, script transaction) is audit_405_406_live_read_script_txn.py.

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_405_sessions_refresh_stale.py
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_405_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import dbadminui, dbstudio          # noqa: E402
from zcode.dbclient import DBPanel, save_conns  # noqa: E402
from backendguard import require               # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
DB = "zc129"


def psql(sql, db=DB):
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql], capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        raise SystemExit("psql failed: %s" % p.stderr.strip()[:300])
    return p.stdout.strip()


psql("drop database if exists %s with (force)" % DB, "postgres")
psql("create database %s" % DB, "postgres")
save_conns([dict(name=DB, type="PostgreSQL", db=DB, **PG)])
panel = DBPanel()
panel._passwords[DB] = ""
be = require(panel._fresh_backend(DB), "PostgreSQL")

APP = "zc405_probe"
env = dict(os.environ, PGAPPNAME=APP)
sleeper = subprocess.Popen(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                            "-d", DB, "-c", "select pg_sleep(120)"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
for _ in range(150):
    if psql("select count(*) from pg_stat_activity where application_name='%s'" % APP) == "1":
        break
    time.sleep(0.2)
ck(psql("select count(*) from pg_stat_activity where application_name='%s'" % APP) == "1",
   "a real session is running")

dlg = dbadminui.SessionsDialog(be)


def rows():
    out = []
    for r in range(dlg.table.rowCount()):
        out.append([dlg.table.item(r, c).text() if dlg.table.item(r, c) else ""
                    for c in range(dlg.table.columnCount())])
    return out


hits = [i for i, r in enumerate(rows()) if any("pg_sleep(120)" in c for c in r)]
ck(bool(hits), "the dialog lists it before the kill")
if not hits:
    raise SystemExit(2)
dlg.table.selectRow(hits[0])

dbadminui.confirm.ask = lambda parent, title, text, note="": True
dlg._kill()
sleeper.wait(timeout=30)
ck(psql("select count(*) from pg_stat_activity where application_name='%s'" % APP) == "0",
   "the server no longer has the session (this part works)")

# the defect: refresh draws the dead row again
dlg.reload()
still = [r for r in rows() if any("pg_sleep(120)" in c for c in r)]
ck(not still, "refresh drops the killed session", "still listed: %d row(s)" % len(still))

# and the cause, measured on the same connection: a rollback moves the view
try:
    be._db.rollback()
except Exception:
    pass
cols, fresh = dbstudio.list_sessions(be)
dead = [r for r in fresh if any("pg_sleep(120)" in str(c) for c in r)]
ck(not dead, "after the connection ends its transaction the row is gone",
   "rows=%d" % len(fresh))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
