"""Row 89: the MySQL half of the parity, on a real MariaDB (19 Dec).

The row said SQL Server needed a container runtime and MySQL was not installed. SQL Server
is measured in test/audit_024_sqlserver_parity.py; this is the MySQL half, driven against a
MariaDB 10.11.6 the test starts from the tarball when nothing is listening:

  sessions   list_sessions sees the app's own session
  kill       kill_session ends a second session, read back from that session
  users      list_users reads mysql.user
  plan       explain() answers a real plan for MySQL (unlike SQL Server)

    python3 test/audit_089_mysql_parity.py
"""
import os
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode.dbclient import DBBackend                                   # noqa: E402
from zcode import dbstudio                                             # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


BASE = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
DATA = "/tmp/mdbdata089"
PORT = 3307


def up():
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=0.5).close()
        return True
    except OSError:
        return False


if not up():
    if not os.path.isdir(BASE):
        print("SKIP: no MariaDB tarball at %s" % BASE)
        sys.exit(0)
    subprocess.Popen([os.path.join(BASE, "bin", "mariadbd"), "--no-defaults",
                      "--basedir=" + BASE, "--datadir=" + DATA, "--port=%d" % PORT,
                      "--socket=/tmp/mdb089.sock", "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb089.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(60):
        if up():
            break
        time.sleep(0.5)
ck(up(), "MariaDB is listening", "port %d" % PORT)

CFG = dict(name="zc089", type="MySQL", kind="MySQL", host="127.0.0.1", port=str(PORT),
           user="root", password="", db="mysql")
b = DBBackend(CFG, "").connect()
ck(b is not None and b.kind == "MySQL", "the app's backend connected to MariaDB")

# ---------------------------------------------------------------- sessions
cols, rows = dbstudio.list_sessions(b)
ck(len(rows) >= 1, "the sessions dialog reads MariaDB's process list", "%d row(s)" % len(rows))
me = b.execute("SELECT CONNECTION_ID()")[1][0][0]
ck(str(me) in [str(r[0]) for r in rows], "and its own session is there", "id %s" % me)

# ---------------------------------------------------------------- kill
pymysql = __import__("pymysql")
other = pymysql.connect(host="127.0.0.1", port=PORT, user="root", password="", connect_timeout=6)
oc = other.cursor()
oc.execute("SELECT CONNECTION_ID()")
other_id = oc.fetchone()[0]
cols, rows = dbstudio.list_sessions(b)
ck(str(other_id) in [str(r[0]) for r in rows], "a second session shows up", str(other_id))
try:
    dbstudio.kill_session(b, str(other_id))
    kill_err = ""
except Exception as e:
    kill_err = str(e)
ck(not kill_err, "the kill button runs on MariaDB", kill_err[:80])
try:
    oc.execute("SELECT 1")
    alive = True
except Exception:
    alive = False
ck(not alive, "and the session is really gone")

# ---------------------------------------------------------------- users
ucols, urows = dbstudio.list_users(b)
ck(len(urows) >= 1, "the users dialog reads mysql.user", "%d row(s)" % len(urows))
ck(any(str(r[0]) == "root" for r in urows), "root is in it", str([r[0] for r in urows][:4]))

# ---------------------------------------------------------------- plan
pcols, prows, note = b.explain("SELECT 1")
ck(bool(prows), "the plan viewer answers a real plan for MySQL (SQL Server is the gap)",
   "%d row(s) %s" % (len(prows), (note or "")[:40]))

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
