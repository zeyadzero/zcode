"""Rows 129 and 132, re-measured as a test instead of a session (16 Dec).

Both were closed by driving a hand-built PostgreSQL by hand, and the frames they cite
are not on disk, so neither had an artifact that repeats.

  129  the sessions dialog lists a real live session, cancel does not kill it, and the
       kill button ends that backend - read back from pg_stat_activity and from the
       psql process itself, not from the dialog that just clicked.
  132  the users dialog creates a role, grants SELECT on one table, revokes it, and
       drops the role - each step read back with has_table_privilege / pg_roles.

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_129_132_pg_sessions_grants.py

The dialogs inside the app (new user, grant) are driven the way a person drives them:
the test fills their fields and presses their own accept button.
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_129_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

import PyQt5.QtWidgets as QW                                  # noqa: E402
from PyQt5.QtWidgets import QApplication, QLineEdit           # noqa: E402

app = QApplication([])
from zcode import dbadminui                                   # noqa: E402
from zcode.dbclient import DBPanel, save_conns                # noqa: E402
from backendguard import require                              # noqa: E402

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


def psql(db, sql, quiet=True):
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql], capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        raise SystemExit("psql failed on %s: %s" % (db, p.stderr.strip()[:400]))
    return p.stdout.strip()


# ---------------------------------------------------------------- a real database to look at
psql("postgres", "drop database if exists %s with (force)" % DB)
psql("postgres", "create database %s" % DB)
psql(DB, "create table zz_pg_probe(id int primary key, note text)")
psql(DB, "insert into zz_pg_probe values (1,'planted')")
psql("postgres", "drop role if exists zz_grant_user")
ck(psql(DB, "select count(*) from zz_pg_probe") == "1", "planted: one row in zz_pg_probe")

save_conns([dict(name=DB, type="PostgreSQL", db=DB, **PG)])
panel = DBPanel()
panel._passwords[DB] = ""
be = require(panel._fresh_backend(DB), "PostgreSQL")
ck(be is not None, "the app's own connector opens the database")
if be is None:
    raise SystemExit(2)

# ---------------------------------------------------------------- row 129: sessions + kill
APPNAME = "zc129_probe"


def probe_count():
    return psql(DB, "select count(*) from pg_stat_activity where application_name='%s'" % APPNAME)


base = int(probe_count())
_env = dict(os.environ, PGAPPNAME=APPNAME)
sleeper = subprocess.Popen(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                            "-d", DB, "-c", "select pg_sleep(180)"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=_env)
for _ in range(150):
    if int(probe_count()) == base + 1:
        break
    time.sleep(0.2)
ck(int(probe_count()) == base + 1,
   "a real session is running pg_sleep, seen by the server itself",
   "probe sessions: %s (was %d)" % (probe_count(), base))

dlg = dbadminui.SessionsDialog(be)
rows = [[dlg.table.item(r, c).text() if dlg.table.item(r, c) else ""
         for c in range(dlg.table.columnCount())] for r in range(dlg.table.rowCount())]
hit = [i for i, row in enumerate(rows) if any("pg_sleep(180)" in cell for cell in row)]
ck(bool(hit), "the sessions dialog lists the sleeping session", "rows=%d" % len(rows))
ck(len(rows) >= 1, "the dialog shows live rows, not an empty list", "rows=%d" % len(rows))
if hit:
    dlg.table.selectRow(hit[0])
    pid = dlg.table.item(hit[0], 0).text()
    ck(pid.isdigit() and psql(DB, "select count(*) from pg_stat_activity where pid=%s" % pid) == "1",
       "the row's first column is the real backend pid", pid)

# cancel must not kill
_asks = []


def refuse(parent, title, text, note=""):
    _asks.append((title, text))
    return False


dbadminui.confirm.ask = refuse
dlg._kill()
ck(len(_asks) == 1, "the kill button asked first", "asked=%d" % len(_asks))
ck(sleeper.poll() is None, "cancel killed nothing: the psql session is still running")

# continue is what kills
dbadminui.confirm.ask = lambda parent, title, text, note="": True
dlg._kill()
try:
    rc = sleeper.wait(timeout=30)
except subprocess.TimeoutExpired:
    rc = None
ck(rc is not None and rc != 0, "continue ended the session: psql exited non-zero",
   "rc=%r" % (rc,))
ck(int(probe_count()) == base,
   "pg_stat_activity no longer has the killed session", "probe sessions: %s" % probe_count())
rows2 = [[dlg.table.item(r, c).text() if dlg.table.item(r, c) else ""
          for c in range(dlg.table.columnCount())] for r in range(dlg.table.rowCount())]
# what the dialog shows right after the kill is row 405's subject, not this row's: the list
# is read inside an open transaction, so its pg_stat_activity snapshot does not move until
# the transaction ends. Measured here, asserted in audit_405_sessions_refresh_stale.py.
_stale = len([r for r in rows2 if any("pg_sleep(180)" in c for c in r)])
print("note: right after the kill the table still listed the killed session: %d row(s) "
      "(row 405)" % _stale)

# ---------------------------------------------------------------- row 132: create/grant/revoke/drop
_real_exec = QW.QDialog.exec_


def fill_exec(self):
    """Fill the dialog the app opened and press its own accept button."""
    title = self.windowTitle()
    edits = self.findChildren(QLineEdit)
    if "new user" in title or "مستخدم جديد" in title:
        vals = ["zz_grant_user", "probe-pw"]
    elif "grant" in title or "امنح" in title or "revoke" in title or "سحب" in title:
        vals = ["SELECT", DB, "zz_pg_probe"]
    else:
        return 0
    for e, v in zip(edits, vals):
        e.setText(v)
    self.accept()
    return 1


QW.QDialog.exec_ = fill_exec
ud = dbadminui.UsersDialog(be)
ck(psql("postgres", "select count(*) from pg_roles where rolname='zz_grant_user'") == "0",
   "planted: the role does not exist yet")
ud._create()
ck(psql("postgres", "select count(*) from pg_roles where rolname='zz_grant_user'") == "1",
   "the new-user dialog created the role (read from pg_roles)")

names = [[ud.table.item(r, c).text() if ud.table.item(r, c) else ""
          for c in range(ud.table.columnCount())] for r in range(ud.table.rowCount())]
idx = [i for i, row in enumerate(names) if "zz_grant_user" in row]
ck(bool(idx), "the users list shows the new role", "rows=%d" % len(names))
if idx:
    ud.table.selectRow(idx[0])
    ck(psql(DB, "select has_table_privilege('zz_grant_user','zz_pg_probe','SELECT')") == "f",
       "before the grant the role cannot read the table")
    ud._grant()
    ck(psql(DB, "select has_table_privilege('zz_grant_user','zz_pg_probe','SELECT')") == "t",
       "the grant dialog granted SELECT on exactly that table (read with has_table_privilege)")
    ud._revoke()
    ck(psql(DB, "select has_table_privilege('zz_grant_user','zz_pg_probe','SELECT')") == "f",
       "the revoke dialog took it back")
    dbadminui.confirm.ask = lambda parent, title, text, note="": True
    ud._drop()
    ck(psql("postgres", "select count(*) from pg_roles where rolname='zz_grant_user'") == "0",
       "the drop removed the role (pg_roles back to 0)")
QW.QDialog.exec_ = _real_exec

ck(n >= 16, "the run really made its checks (a test that checks nothing passes on a broken tree)",
   "n=%d" % n)
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
