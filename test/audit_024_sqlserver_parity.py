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
pcols, prows, note = b.explain("SELECT 1 AS one")
ck(not prows and "not supported" in (note or "").lower(),
   "the plan viewer answers a refusal for SQL Server (a gap, recorded not hidden)",
   (note or "")[:60])

# ---------------------------------------------------------------- backup and jobs: no code
def hits(pattern):
    p = subprocess.run(["grep", "-rl", pattern, os.path.join(TREE, "src", "zcode")],
                       capture_output=True, text=True)
    return [x for x in p.stdout.split("\n") if x.strip()]


ck(not hits("BACKUP DATABASE"), "no SQL Server backup code in the tree", str(hits("BACKUP DATABASE")))
ck(not hits("sysjobs"), "no agent-jobs reader in the tree", str(hits("sysjobs")))

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
