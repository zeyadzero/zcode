"""Row 16: a dropped view comes back, on a real MariaDB.

The object dialogs drop views, events, sequences and routines. Each of those is gone with no
way back, so the drop now records the object's own CREATE statement first. This drives it end
to end: create a view, drop it through the app's own function, see it gone, undo, see it back
and working.
"""
import os
import socket
import subprocess
import sys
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


def _ensure():
    if _up():
        return True
    base = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
    data = "/tmp/mdbdata"
    if not os.path.isdir(os.path.join(data, "mysql")):
        return False
    subprocess.Popen([base + "/bin/mariadbd", "--no-defaults", "--basedir=" + base,
                      "--datadir=" + data, "--port=3307", "--socket=/tmp/mdb.sock",
                      "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(40):
        if _up():
            return True
        time.sleep(0.5)
    return False


if not _ensure():
    print("16 the MariaDB server is not available")
    sys.exit(2)

from zcode.dbclient import DBBackend
from zcode import dbstudio

b = DBBackend({"name": "v16", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
               "user": "root", "db": "test"})
b.connect()
b.execute("DROP VIEW IF EXISTS v16_view")
b.execute("DROP TABLE IF EXISTS v16_t")
b.execute("CREATE TABLE v16_t (id INT PRIMARY KEY, v VARCHAR(20))")
b.execute("INSERT INTO v16_t VALUES (1,'a'),(2,'b')")
b.execute("CREATE VIEW v16_view AS SELECT id, v FROM v16_t WHERE id > 1")

_c, rows, _m = b.execute("SELECT COUNT(*) FROM v16_view")
check("the view works before the drop", str(rows[0][0]) == "1", str(rows[0][0]))

dbstudio.UNDO_LOG.clear()
dbstudio.view_drop(b, "v16_view")
try:
    b.execute("SELECT COUNT(*) FROM v16_view")
    gone = False
except Exception:
    gone = True
check("the view really is gone", gone)
check("the drop recorded its CREATE statement",
      len(dbstudio.UNDO_LOG) == 1 and dbstudio.UNDO_LOG[0]["inverse"][0].upper().startswith("CREATE"),
      str(dbstudio.UNDO_LOG)[:80])

n = dbstudio.undo_last_drop(b)
_c, rows, _m = b.execute("SELECT COUNT(*) FROM v16_view")
check("undo ran a statement", n == 1, str(n))
check("the view is back and answers", str(rows[0][0]) == "1", str(rows[0][0]))
check("and the journal is empty again", len(dbstudio.UNDO_LOG) == 0, str(len(dbstudio.UNDO_LOG)))

# a routine, same way
b.execute("DROP PROCEDURE IF EXISTS v16_proc")
b.execute("CREATE PROCEDURE v16_proc() SELECT 7")
_c, rows, _m = b.execute(
    "SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA='test' AND ROUTINE_NAME='v16_proc'")
check("the procedure exists before the drop", str(rows[0][0]) == "1", str(rows[0][0]))
dbstudio.UNDO_LOG.clear()
dbstudio.routine_drop(b, "v16_proc", "PROCEDURE")
_c, rows, _m = b.execute(
    "SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA='test' AND ROUTINE_NAME='v16_proc'")
check("the procedure is gone", str(rows[0][0]) == "0", str(rows[0][0]))
dbstudio.undo_last_drop(b)
_c, rows, _m = b.execute(
    "SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA='test' AND ROUTINE_NAME='v16_proc'")
check("undo brings the procedure back", str(rows[0][0]) == "1", str(rows[0][0]))

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
