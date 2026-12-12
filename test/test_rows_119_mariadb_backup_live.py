"""Row 119 -- the Database Studio backup, driven against a real MariaDB server.

The row was reopened because "no MariaDB binary on the box" is not "impossible": the official
glibc tarball runs as uid 1000, so a real server is up on 127.0.0.1:3307 and the backup path the
Backup dialog calls can be driven against it.

Run: xvfb-run -a python3 test/test_rows_119_mariadb_backup_live.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)




def _ensure_mariadb():
    """Start the tarball server on 3307 when it is not already listening.

    The server is a plain tarball unpacked in /tmp and run as this user, so the test can bring it
    up itself: a test that only passes while a hand-started daemon happens to be alive is not an
    artifact anyone can re-run.
    """
    import socket
    import subprocess
    import time
    def up():
        try:
            socket.create_connection(("127.0.0.1", 3307), timeout=0.5).close()
            return True
        except OSError:
            return False
    if up():
        return True
    base = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
    if not os.path.isdir(base):
        return False
    subprocess.Popen([os.path.join(base, "bin", "mariadbd"), "--no-defaults",
                      "--basedir=" + base, "--datadir=/tmp/mdbdata", "--port=3307",
                      "--socket=/tmp/mdb.sock", "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(60):
        if up():
            return True
        time.sleep(0.5)
    return False


if not _ensure_mariadb():
    print("119 the MariaDB tarball server is not available in /tmp")
    sys.exit(2)

from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbstudio  # noqa: E402

cfg = {"name": "live-mdb", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
       "db": "shop", "user": "root"}
b = DBBackend(cfg)
b.connect()
cols, rows, msg = b.execute("SELECT VERSION()")
ver = rows[0][0] if rows else msg
print("   server: %s" % ver)
check("119 a real MariaDB answers", "MariaDB" in str(ver), True)

b.execute("USE `shop`")
b.execute("CREATE TABLE IF NOT EXISTS zz_probe (id int primary key, name varchar(20))")
b.execute("INSERT IGNORE INTO zz_probe VALUES (1,'zeyad')")

out = os.path.join(tempfile.mkdtemp(prefix="r119-"), "shop-backup.sql")
n = dbstudio.backup_database(b, out)
print("   backup_database -> %r, file %d bytes" % (n, os.path.getsize(out) if os.path.exists(out) else -1))
check("119 the backup file was written", os.path.exists(out), True)
text = open(out, encoding="utf-8", errors="replace").read() if os.path.exists(out) else ""
check("119 it holds real SQL", "CREATE TABLE" in text.upper(), True)
check("119 and our table is in it", "zz_probe" in text, True)
check("119 and the row's data too", "zeyad" in text, True)

# the restore path: drop the table on the server, run the script back, the row returns
b.execute("DROP TABLE zz_probe")
check("119 the table is really gone", "zz_probe" not in str(b.execute("SHOW TABLES")[1]), True)
dbstudio.restore_database(b, out)
back = str(b.execute("SELECT name FROM zz_probe WHERE id=1")[1])
print("   after restore: %s" % back[:60])
check("119 the restore put the table back", "zz_probe" in str(b.execute("SHOW TABLES")[1]), True)
check("119 and the row came back with its data", "zeyad" in back, True)

b.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
