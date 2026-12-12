"""Row 207: a row deleted from the grid comes back through the undo tab.

The row said "deleting a row is still irreversible". Since row 16 the delete reads the row's own
values first and journals an INSERT for it, so this drives the real path on a live MariaDB:
delete a row, undo, and the row is back with its values.
"""
import os
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

BASE = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
DATA = "/tmp/mdbdata"
fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def up():
    try:
        socket.create_connection(("127.0.0.1", 3307), timeout=0.5).close()
        return True
    except OSError:
        return False


if not up():
    if not os.path.isdir(os.path.join(DATA, "mysql")):
        print("207 no MariaDB data dir")
        sys.exit(2)
    subprocess.Popen([BASE + "/bin/mariadbd", "--no-defaults", "--basedir=" + BASE,
                      "--datadir=" + DATA, "--port=3307", "--socket=/tmp/mdb.sock",
                      "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(40):
        if up():
            break
        time.sleep(0.5)

from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbstudio  # noqa: E402

b = DBBackend({"name": "r207", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
               "user": "root", "db": "test"})
b.connect()
b.execute("DROP TABLE IF EXISTS t207")
b.execute("CREATE TABLE t207 (id INT PRIMARY KEY, name VARCHAR(20))")
b.execute("INSERT INTO t207 VALUES (1,'keep'),(2,'gone')")
dbstudio.UNDO_LOG.clear()

n = b.delete_row("t207", ["id"], [2])
_c, rows, _m = b.execute("SELECT COUNT(*) FROM t207")
check("the row is deleted", n == 1 and str(rows[0][0]) == "1", "n=%s left=%s" % (n, rows[0][0]))
check("the delete left a journal line", len(dbstudio.UNDO_LOG) == 1,
      str([e.get("what") for e in dbstudio.UNDO_LOG]))

dbstudio.undo_last_drop(b)
_c, rows, _m = b.execute("SELECT name FROM t207 WHERE id = 2")
check("undo put the row back with its values", rows and rows[0][0] == "gone",
      str(rows))

# an added row can be taken back too
dbstudio.UNDO_LOG.clear()
_c, before, _m = b.execute("SELECT COUNT(*) FROM t207")
n = b.insert_row("t207", ["id", "name"], [7, "new"])
_c, rows, _m = b.execute("SELECT COUNT(*) FROM t207")
check("the row is inserted", n == 1 and int(rows[0][0]) == int(before[0][0]) + 1,
      "n=%s before=%s after=%s" % (n, before[0][0], rows[0][0]))
check("the insert left a journal line", len(dbstudio.UNDO_LOG) == 1,
      str([e.get("what") for e in dbstudio.UNDO_LOG]))
dbstudio.undo_last_drop(b)
_c, rows, _m = b.execute("SELECT COUNT(*) FROM t207 WHERE id = 7")
check("undo takes the added row away", str(rows[0][0]) == "0", str(rows[0][0]))

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
