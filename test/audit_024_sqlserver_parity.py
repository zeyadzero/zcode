"""Row 24: what SQL Server parity actually covers, measured on a real server (19 Dec).

The row was blocked for "no SQL Server on this machine" and its parity list was prose. One
runs locally now, so each part is measured instead of described:

  sessions      list_sessions / kill_session against sys.dm_exec_sessions
  users/roles   list_users against sys.server_principals
  plan viewer   backend.explain() - SQL Server answers a refusal today
  backup        no BACKUP DATABASE anywhere in the tree (grep, counted here)
  agent jobs    no job reader anywhere in the tree (grep, counted here)

    python3 test/audit_024_sqlserver_parity.py
"""
import os
import subprocess
import time
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(TREE, "src"))

import pytds                                                          # noqa: E402
from zcode.dbclient import DBBackend                                  # noqa: E402
from zcode import dbstudio                                            # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PW = os.environ.get("MSSQL_SA_PASSWORD", "Zc0deLocal2026x")
CFG = dict(name="zc024", type="SQL Server", kind="SQL Server", host="127.0.0.1",
           port="1433", user="sa", password=PW, db="zc018")

b = DBBackend(CFG, PW).connect()
ck(b is not None and b.kind == "SQL Server", "the app's backend connected to the real server")

# ---------------------------------------------------------------- sessions
cols, rows = dbstudio.list_sessions(b)
ck(len(rows) >= 1, "the sessions dialog reads the server's sessions", "%d row(s)" % len(rows))
spid = b.execute("SELECT @@SPID")[1][0][0]
ids = [str(r[0]) for r in rows]
ck(str(spid) in ids, "and its own session is in the list", "spid %s in %s" % (spid, ids[:5]))

# a second session the test opens itself, then kills through the app
other = pytds.connect(server="127.0.0.1", port=1433, database="zc018", user="sa",
                      password=PW, autocommit=True, login_timeout=20)
oc = other.cursor()
oc.execute("SELECT @@SPID")
other_spid = oc.fetchone()[0]
cols, rows = dbstudio.list_sessions(b)
ck(str(other_spid) in [str(r[0]) for r in rows], "the second session shows up too",
   str(other_spid))
try:
    dbstudio.kill_session(b, str(other_spid))
    kill_err = ""
except Exception as e:
    kill_err = str(e)
ck(not kill_err, "the kill button runs on SQL Server at all", kill_err[:80])
try:
    oc.execute("SELECT 1")
    alive = True
except Exception:
    alive = False
ck(not alive, "kill_session ends it, read back from the session itself")

# ---------------------------------------------------------------- users / roles
ucols, urows = dbstudio.list_users(b)
names = [r[0] for r in urows]
ck("sa" in names, "the users dialog lists the server's principals", str(names[:5]))
ck(len(ucols) == 3, "with name, type and disabled", str(ucols))

# ---------------------------------------------------------------- plan viewer
pcols, prows, note = b.explain("SELECT * FROM dbo.zz_idx WHERE name = 'one'")
ck(bool(prows), "the plan viewer answers a real plan for SQL Server", "%d row(s)" % len(prows))
ops = sorted({r[4] for r in prows if len(r) > 4 and r[4]})
ck(any("Seek" in o or "Scan" in o for o in ops),
   "the plan names the access it will use", str(ops[:4]))
ck(not (note or "").strip(), "and no refusal is left in it", (note or "")[:40])
ck(b.execute("SELECT COUNT(*) FROM dbo.zz_idx")[1][0][0] == 2,
   "the session still runs statements after SHOWPLAN was turned off")

# ---------------------------------------------------------------- backup
ncols, nrows = dbstudio.backup_database_native(b, "/var/opt/mssql/backup/zc018.bak")
ck(len(nrows) == 1, "BACKUP DATABASE writes a file the server reads back", str(len(nrows)))
ck("zc018" in str(nrows[0]), "and the header says which database it holds", str(nrows[0])[:60])
nobj, nrow = dbstudio.backup_database(b, "/tmp/zc018-logical.sql")
ck(os.path.getsize("/tmp/zc018-logical.sql") > 100, "the portable logical backup writes its file",
   "%d objects, %d rows" % (nobj, nrow))

# ---------------------------------------------------------------- agent jobs
try:
    b.execute("EXEC msdb.dbo.sp_add_job @job_name = N'zc024_probe', @enabled = 1")
    b.execute("EXEC msdb.dbo.sp_add_jobstep @job_name = N'zc024_probe', @step_name = N's1', "
              "@subsystem = N'TSQL', @command = N'SELECT 1'")
    b.execute("EXEC msdb.dbo.sp_add_jobserver @job_name = N'zc024_probe'")
except Exception:
    pass
jcols, jrows = dbstudio.list_jobs(b)
ck("zc024_probe" in [r[0] for r in jrows], "the jobs list reads msdb and names the job",
   str([r[0] for r in jrows][:3]))
try:
    dbstudio.start_job(b, "zc024_probe")
    start_err = ""
except Exception as e:
    start_err = str(e)
ck(not start_err, "sp_start_job starts the job", start_err[:70])

# the agent writes the outcome to msdb, so the proof is the history row, not the call
status = None
for _ in range(15):
    time.sleep(2)
    hist = b.execute(
        "SELECT TOP 1 h.run_status FROM msdb.dbo.sysjobhistory h "
        "JOIN msdb.dbo.sysjobs j ON j.job_id = h.job_id "
        "WHERE j.name = 'zc024_probe' AND h.step_id = 0 ORDER BY h.instance_id DESC")[1]
    if hist and hist[0][0] is not None:
        status = hist[0][0]
        break
ck(status == 1, "and sysjobhistory says it succeeded (run_status 1)", str(status))

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
