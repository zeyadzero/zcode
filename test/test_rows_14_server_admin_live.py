"""Row 14: server admin on a real MariaDB - sessions, kill, users/grants/password, backup/restore.

Every part is driven against a live server on port 3307, not a stub: a session that is killed
must really be gone, a password change must be the password that opens a new connection, a
backup must be a file that a restore can put back. The server is started here because the
sandbox kills a detached process as soon as the bash call returns.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def _up():
    try:
        socket.create_connection(("127.0.0.1", 3307), timeout=0.5).close()
        return True
    except OSError:
        return False


def _ensure_mariadb():
    if _up():
        return True
    base = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
    if not os.path.isdir(base):
        return False
    data = "/tmp/mdbdata"
    if not os.path.isdir(os.path.join(data, "mysql")):
        subprocess.run([os.path.join(base, "scripts", "mariadb-install-db"), "--no-defaults",
                        "--basedir=" + base, "--datadir=" + data,
                        "--auth-root-authentication-method=normal"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen([os.path.join(base, "bin", "mariadbd"), "--no-defaults",
                      "--basedir=" + base, "--datadir=" + data, "--port=3307",
                      "--socket=/tmp/mdb.sock", "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(60):
        if _up():
            return True
        time.sleep(0.5)
    return False


if not _ensure_mariadb():
    print("14 the MariaDB tarball server is not available in /tmp")
    sys.exit(2)

from zcode.dbclient import DBBackend
from zcode import dbstudio

CFG = {"name": "r14", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
       "user": "root", "password": "", "db": "test"}
root = DBBackend(CFG)
root.connect()          # connect to a database that exists, then create the one under test
root.execute("DROP DATABASE IF EXISTS ztest14")
root.execute("CREATE DATABASE ztest14")
root.execute("USE ztest14")
root.execute("CREATE TABLE t (id INT PRIMARY KEY, v VARCHAR(20))")
root.execute("INSERT INTO t VALUES (1,'a'),(2,'b')")

# --- 1. sessions and kill -----------------------------------------------------------------
cols, rows = dbstudio.list_sessions(root)
check("the session list has rows", len(rows) >= 1, "%d rows, %d columns" % (len(rows), len(cols)))

other = DBBackend(dict(CFG, name="r14b"))
other.connect()
_c, r, _m = other.execute("SELECT CONNECTION_ID()")
sid = int(r[0][0])                     # the id of THIS connection, asked from itself
cols, rows = dbstudio.list_sessions(root)
check("the session list shows the second connection",
      any(str(row[0]) == str(sid) for row in rows), "sid=%s of %d rows" % (sid, len(rows)))

ok = dbstudio.kill_session(root, sid)
time.sleep(0.5)
cols2, rows2 = dbstudio.list_sessions(root)
still = [row for row in rows2 if str(row[0]) == str(sid)]
check("kill_session removed the session", not still,
      "returned %r, %d left" % (ok, len(still)))
dead = False
try:
    other.execute("SELECT 1")
except Exception:
    dead = True
check("the killed connection really is dead", dead)

# --- 2. users, grants, password -----------------------------------------------------------
# MariaDB ships anonymous accounts (''@'localhost') that shadow a named user connecting from
# localhost: the login then reports user '' and gets no privileges. Drop them first, or the
# password check below fails for a reason that has nothing to do with set_password().
for anon in ("''@'localhost'", "''@'127.0.0.1'", "''@'%'"):
    try:
        root.execute("DROP USER IF EXISTS %s" % anon)
    except Exception:
        pass
try:
    root.execute("DROP USER IF EXISTS 'zc14'@'%'")
except Exception:
    pass
dbstudio.create_user(root, "zc14", "first-pass", host="%")
users = [str(r[0]) for r in dbstudio.list_users(root)[1]]
check("the user exists after create_user", any("zc14" in u for u in users), str(users[:4]))

dbstudio.grant_privs(root, "zc14", "SELECT", db="ztest14", host="%")
grants = str(dbstudio.user_grants(root, "zc14"))
check("the grant shows up", "SELECT" in grants.upper(), grants[:60])

dbstudio.revoke_privs(root, "zc14", "SELECT", db="ztest14", host="%")
grants_after = str(dbstudio.user_grants(root, "zc14"))
check("the revoke takes it away", "SELECT" not in grants_after.upper() or "ztest14" not in grants_after,
      grants_after[:60])

# the login below opens the database under test, so the user needs a privilege on it:
# the revoke above took SELECT away on purpose, this puts it back for the password check
dbstudio.grant_privs(root, "zc14", "SELECT", db="ztest14", host="%")
dbstudio.set_password(root, "zc14", "second-pass", host="%")
# the password is the second argument of DBBackend, not a key in the config dict
u = DBBackend({"name": "zc14", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
               "user": "zc14", "db": "ztest14"}, password="second-pass")
try:
    u.connect()
    u.execute("SELECT 1")
    logged_in = True
except Exception as e:
    logged_in = False
    print("     login with the new password failed: %s" % e)
check("the new password is the one that opens a connection", logged_in)

# --- 3. backup and restore ----------------------------------------------------------------
out = os.path.join(tempfile.mkdtemp(prefix="zc14-"), "ztest14.sql")
dbstudio.backup_database(root, out)
size = os.path.getsize(out) if os.path.exists(out) else 0
check("the backup is a real file", size > 100, "%d bytes" % size)
head = open(out, encoding="utf-8", errors="ignore").read(400) if size else ""
check("the backup carries the schema", "CREATE TABLE" in head.upper(), head[:60].replace("\n", " "))

root.execute("DROP DATABASE IF EXISTS ztest14r")
root.execute("CREATE DATABASE ztest14r")
rest = DBBackend(dict(CFG, name="r14r", db="ztest14r"))
rest.connect()
dbstudio.restore_database(rest, out)
rest.execute("USE ztest14r")
_c, r2, _m = rest.execute("SELECT COUNT(*) FROM t")
check("the restore puts the rows back", str(r2[0][0]) == "2", str(r2[0][0]))

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
