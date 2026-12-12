"""Rows 14 and 16: the reverse of a destructive statement is written down before it runs.

The register's plan for both rows: every destructive command records its own inverse (the rows
it is about to change) before executing, and the undo tab can put them back. This drives that
on a real MariaDB: a DELETE, an UPDATE and a DROP TABLE are each undone and the data compared
row by row, and a statement that cannot be reversed is refused instead of run.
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
    print("14/16 the MariaDB server is not available")
    sys.exit(2)

from zcode.dbclient import DBBackend
from zcode import dbundo

b = DBBackend({"name": "undo", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
               "user": "root", "db": "test"})
b.connect()
b.execute("DROP TABLE IF EXISTS undo_t")
b.execute("CREATE TABLE undo_t (id INT PRIMARY KEY, v VARCHAR(20))")
b.execute("INSERT INTO undo_t VALUES (1,'a'),(2,'b'),(3,'c')")

j = dbundo.Journal(b)

# --- DELETE --------------------------------------------------------------------------------
j.run_destructive("DELETE FROM undo_t WHERE id = 2")
_c, rows, _m = b.execute("SELECT COUNT(*) FROM undo_t")
check("the delete really happened", str(rows[0][0]) == "2", str(rows[0][0]))
check("the journal recorded the row it removed", len(j) == 1 and j.entries[0]["rows"] == 1,
      "%d entries" % len(j))
j.undo_last()
_c, rows, _m = b.execute("SELECT id, v FROM undo_t ORDER BY id")
check("undo puts the deleted row back", [tuple(r) for r in rows] == [(1, "a"), (2, "b"), (3, "c")],
      str(rows))

# --- UPDATE --------------------------------------------------------------------------------
j.run_destructive("UPDATE undo_t SET v = 'changed' WHERE id = 3")
_c, rows, _m = b.execute("SELECT v FROM undo_t WHERE id = 3")
check("the update really happened", str(rows[0][0]) == "changed", str(rows[0][0]))
j.undo_last()
_c, rows, _m = b.execute("SELECT v FROM undo_t WHERE id = 3")
check("undo puts the old value back", str(rows[0][0]) == "c", str(rows[0][0]))

# --- DROP TABLE ----------------------------------------------------------------------------
j.run_destructive("DROP TABLE undo_t")
try:
    b.execute("SELECT COUNT(*) FROM undo_t")
    gone = False
except Exception:
    gone = True
check("the drop really happened", gone)
j.undo_last()
_c, rows, _m = b.execute("SELECT COUNT(*) FROM undo_t")
check("undo recreates the table with its rows", str(rows[0][0]) == "3", str(rows[0][0]))

# --- a statement with no reverse is refused ------------------------------------------------
try:
    j.run_destructive("SELECT * FROM undo_t")
    refused = False
except ValueError:
    refused = True
check("a statement that cannot be reversed is refused, not run", refused)

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
