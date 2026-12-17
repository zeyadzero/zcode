"""Row 413: the index list for a MongoDB collection is the server's own index list.

Row 413 was filed because dbclient.DBBackend.list_indexes() had a branch for SQLite,
PostgreSQL, MySQL and SQL Server and none for MongoDB, so a Mongo collection fell through to
`return []`: the Indexes tab showed nothing on a server that had three indexes. This drives
the app's own client against a mongod on 127.0.0.1:27018 and compares the list with the
indexes the server actually holds:

  a  the list is not empty and holds exactly the three indexes the server has (_id_, the
     unique one and the compound one) - an empty sweep cannot pass for a pass
  b  every row has the same shape the other backends return: (name, detail, unique)
  c  the unique index is reported unique, and the compound one is not
  d  the compound index names both fields, in the order they were created
  e  an index created after the connection opened is in the next list

With no mongod the run SKIPS with the reason printed - absence is not a pass. Start one with:
    mongod --dbpath /tmp/mongo-104 --port 27018 --bind_ip 127.0.0.1 --noauth --fork \
           --logpath /tmp/mongod-104.log

    xvfb-run -a python3 test/audit_413_mongo_indexes.py
"""
import os
import socket
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_413_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

HOST, PORT = "127.0.0.1", 27018
DB = "idxdb"
COLL = "ledger"


def port_open(host, port):
    try:
        socket.create_connection((host, port), timeout=1.5).close()
        return True
    except OSError:
        return False


try:
    import pymongo            # noqa: F401
except ImportError:
    print("SKIP: pymongo is not installed, so the app's MongoDB path cannot be driven here "
          "(pip3 install --user pymongo)")
    sys.exit(0)

if not port_open(HOST, PORT):
    print("SKIP: no mongod on %s:%d - absence is not a pass, start one with the command in the "
          "docstring" % (HOST, PORT))
    sys.exit(0)

from PyQt5.QtWidgets import QApplication      # noqa: E402
app = QApplication([])
from zcode import dbclient                    # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


# the server the app will be pointed at, seeded with the three indexes row 413 is about
seed = pymongo.MongoClient("mongodb://%s:%d" % (HOST, PORT), serverSelectionTimeoutMS=4000)
sdb = seed[DB]
sdb[COLL].drop()
sdb[COLL].insert_many([{"acct": "a", "day": 1, "amount": 10},
                       {"acct": "b", "day": 2, "amount": 20}])
sdb[COLL].create_index([("acct", 1)], name="acct_unique", unique=True)
sdb[COLL].create_index([("acct", 1), ("day", -1)], name="acct_day")

cfg = {"type": "MongoDB", "name": "rig mongo", "host": HOST, "port": PORT, "db": DB}
b = dbclient.DBBackend(dict(cfg), password="")
b.connect()
ck(b._db is not None, "the client connected to the server", "%s:%d" % (HOST, PORT))

rows = b.list_indexes(COLL)
print("  list_indexes(%r) -> %r" % (COLL, rows))

# a) the server's own three indexes, by name - an empty list must not pass
names = sorted(str(r[0]) for r in rows if isinstance(r, (list, tuple)) and r)
ck(len(rows) == 3, "the list holds the server's three indexes", "got %d: %s" % (len(rows), names))
ck(names == ["_id_", "acct_day", "acct_unique"], "and they are the ones the server has", str(names))

# b) the shape every other backend returns
ck(all(isinstance(r, (list, tuple)) and len(r) == 3 for r in rows),
   "every row is (name, detail, unique) like the SQL backends return", str(rows)[:120])
ck(all(isinstance(r[0], str) and isinstance(r[1], str) and isinstance(r[2], bool) for r in rows),
   "with a string name, a string detail and a bool unique flag")

by = {str(r[0]): r for r in rows if isinstance(r, (list, tuple)) and len(r) == 3}

# c) the unique flag comes from the server, not from a guess
ck(by.get("acct_unique", (None, None, None))[2] is True, "the unique index is reported unique")
ck(by.get("acct_day", (None, None, None))[2] is False, "the compound index is not reported unique")
ck(by.get("_id_", (None, None, None))[2] is False, "and _id_ is not reported unique")

# d) both fields, in the order they were created
ck("acct" in by.get("acct_day", (None, "", None))[1]
   and "day" in by.get("acct_day", (None, "", None))[1],
   "the compound index names both fields", str(by.get("acct_day")))
ck(by.get("acct_day", (None, "", None))[1].find("acct")
   < by.get("acct_day", (None, "", None))[1].find("day"),
   "in the order they were created (acct before day)", str(by.get("acct_day")))

# e) the list is read when it is asked for, not cached at connect
sdb[COLL].create_index([("amount", 1)], name="amount_idx")
rows2 = b.list_indexes(COLL)
ck(len(rows2) == 4 and "amount_idx" in [str(r[0]) for r in rows2],
   "an index created after the connection opened is in the next list",
   "got %d: %s" % (len(rows2), [str(r[0]) for r in rows2]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
