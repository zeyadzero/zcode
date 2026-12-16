"""Rows 405 and 406: live server state must move, and a script must be one transaction.

Measured 16 Dec 18:10, decided 18:12.

405  Every read in DBBackend.execute left its transaction open, and inside an open
     transaction PostgreSQL keeps the pg_stat_activity snapshot it started with, so the
     sessions dialog, the dashboard counters and the running-queries list could not see a
     session that was opened or killed outside the app. A plain table read was NOT
     affected - that part must stay exactly as it is.
406  run_statements committed after every statement, so a script was never one
     transaction and a user's own BEGIN / ROLLBACK was silently defeated: the row was
     still there after ROLLBACK.

Five sections, each read back from the server with psql, not from the app:
  a  a live read sees a session opened outside the app
  b  the sessions dialog, refreshed, drops the session it just killed
  c  an ordinary table read still sees an outside change (the fix must not touch this)
  d  BEGIN + insert + ROLLBACK leaves no row
  e  a 3-statement script whose third statement fails saves nothing

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_405_406_live_read_script_txn.py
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
from zcode import dbadminui                    # noqa: E402
from zcode.dbclient import DBPanel, save_conns, run_statements   # noqa: E402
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
DB = "zc405"


def psql(sql, db=DB):
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql], capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        raise SystemExit("psql failed on %s: %s" % (db, p.stderr.strip()[:300]))
    return p.stdout.strip()


def sleeper(tag, secs=120):
    env = dict(os.environ, PGAPPNAME=tag)
    return subprocess.Popen(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                             "-d", DB, "-c", "select pg_sleep(%d)" % secs],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)


def probe(tag):
    return psql("select count(*) from pg_stat_activity where application_name='%s'" % tag)


psql("drop database if exists %s with (force)" % DB, "postgres")
psql("create database %s" % DB, "postgres")
psql("create table t(id int)")
psql("insert into t values (1)")
psql("create table s1(id int)")
save_conns([dict(name=DB, type="PostgreSQL", db=DB, **PG)])
panel = DBPanel()
panel._passwords[DB] = ""
be = require(panel._fresh_backend(DB), "PostgreSQL")


def dialog_rows(dlg):
    return [[dlg.table.item(r, c).text() if dlg.table.item(r, c) else ""
             for c in range(dlg.table.columnCount())] for r in range(dlg.table.rowCount())]


# ---------------------------------------------------------------- a: a live read moves
dlg = dbadminui.SessionsDialog(be)
before = len(dialog_rows(dlg))
s1 = sleeper("zc405_a")
for _ in range(100):
    if probe("zc405_a") == "1":
        break
    time.sleep(0.2)
dlg.reload()
after = len(dialog_rows(dlg))
ck(after == before + 1, "the sessions list sees a session opened outside the app",
   "rows %d -> %d" % (before, after))
ck(any("pg_sleep(120)" in c for row in dialog_rows(dlg) for c in row),
   "the new session's own query is in the list")

# ---------------------------------------------------------------- b: refresh drops the killed one
hits = [i for i, row in enumerate(dialog_rows(dlg)) if any("pg_sleep(120)" in c for c in row)]
ck(bool(hits), "the dialog lists the session it is about to kill")
if hits:
    dlg.table.selectRow(hits[0])
    dbadminui.confirm.ask = lambda parent, title, text, note="": True
    dlg._kill()
try:
    s1.wait(timeout=15)
except subprocess.TimeoutExpired:
    s1.kill()
ck(probe("zc405_a") == "0", "the kill worked on the server")
dlg.reload()
still = [row for row in dialog_rows(dlg) if any("pg_sleep(120)" in c for c in row)]
ck(not still, "after the refresh the killed session is gone from the list",
   "still listed: %d" % len(still))

# ---------------------------------------------------------------- c: ordinary reads untouched
c1 = be.execute("select count(*) from t")[1][0][0]
psql("insert into t values (2)")
c2 = be.execute("select count(*) from t")[1][0][0]
ck(c2 == c1 + 1, "an ordinary table read still sees an outside change",
   "%s -> %s" % (c1, c2))

# ---------------------------------------------------------------- d: the user's own BEGIN/ROLLBACK
psql("truncate s1")
sets, failed = run_statements(be, ["begin", "insert into s1 values (77)", "rollback"])
ck(failed is None, "the begin/insert/rollback script ran without an error", str(failed))
ck(psql("select count(*) from s1") == "0",
   "ROLLBACK the user wrote was honoured: no row in the table (read with psql)",
   "rows=%s" % psql("select count(*) from s1"))

# ---------------------------------------------------------------- e: a failing script saves nothing
psql("truncate s1")
sets, failed = run_statements(be, ["insert into s1 values (10)",
                                   "insert into s1 values (11)",
                                   "insert into zz_no_such_table values (1)"])
ck(failed is not None, "the third statement's failure is reported")
ck(psql("select count(*) from s1") == "0",
   "one failing statement rolled the whole script back: zero rows (read with psql)",
   "rows=%s" % psql("select count(*) from s1"))

# ---------------------------------------------------------------- f: the mode is on screen
tab = panel.open_query(DB, "select 1")
app.processEvents()
ck(hasattr(tab, "one_txn"), "the query tab carries the transaction switch")
if hasattr(tab, "one_txn"):
    ck(tab.one_txn.isChecked(), "it starts in one transaction (the default)")
    tab.one_txn.setChecked(False)
    app.processEvents()
    ck("جملة بجملة" in tab.one_txn.text() or "statement by statement" in tab.one_txn.text(),
       "turning it off says so on screen", tab.one_txn.text())
    tab.one_txn.setChecked(True)
    app.processEvents()

# the opt-in statement-by-statement mode keeps the old behaviour, on purpose
psql("truncate s1")
sets, failed = run_statements(be, ["insert into s1 values (20)", "insert into s1 values (21)",
                                   "insert into zz_no_such_table values (1)"], one_transaction=False)
ck(failed is not None and psql("select count(*) from s1") == "2",
   "with the switch off, a failing script keeps what already committed (the old behaviour)",
   "rows=%s" % psql("select count(*) from s1"))

ck(n >= 14, "the run really made its checks (a test that checks nothing passes on a broken tree)",
   "n=%d" % n)
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
