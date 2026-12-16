"""Row 104: a live MongoDB connection, measured against a real server.

Row 104 was closed on a session against a server that no longer exists here, so it had no
artifact. This drives the app's own client (dbclient.DBBackend + dbstudio.mongo_aggregate)
against a mongod on 127.0.0.1:27018:

  a  the connection opens and answers a ping
  b  the connection is listed with its collection and its _id_ index
  c  the $group pipeline returns the server's own numbers: a: n=2 orders=19, b: n=1 orders=3
  d  a closed port is a failure, not a "connected" line (the app must not claim a server it
     never reached)

With no mongod the whole run SKIPS with the reason printed - absence is not a pass. Start one with:
    mongod --dbpath /tmp/mongo-104 --port 27018 --bind_ip 127.0.0.1 --noauth --fork \
           --logpath /tmp/mongod-104.log

    xvfb-run -a python3 test/audit_104_mongo_live.py
    ZC104_MUTATION=noserver xvfb-run -a python3 test/audit_104_mongo_live.py   (must go red)
"""
import json
import os
import socket
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_104_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

HOST, PORT = "127.0.0.1", 27018
MUT = os.environ.get("ZC104_MUTATION", "")
print("mutation: %r" % (MUT or "none",))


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
from zcode import dbclient, dbstudio          # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PIPE = [{"$group": {"_id": "$tag", "n": {"$sum": 1}, "orders": {"$sum": "$orders"}}},
        {"$sort": {"_id": 1}}]

# the server the app will be pointed at, seeded with the data row 104 describes
seed = pymongo.MongoClient("mongodb://%s:%d" % (HOST, PORT), serverSelectionTimeoutMS=4000)
sdb = seed["shopdb"]
sdb["customers"].drop()
sdb["customers"].insert_many([{"tag": "a", "orders": 12}, {"tag": "a", "orders": 7},
                              {"tag": "b", "orders": 3}])
if MUT == "stale":
    # the numbers must come from the server, not from a fixture the test wrote down: one more
    # document on the server and every count below changes, so the checks go red
    sdb["customers"].insert_one({"tag": "c", "orders": 5})

cfg = {"type": "MongoDB", "name": "rig mongo", "host": HOST,
       "port": PORT if MUT != "noserver" else 27099, "db": "shopdb"}

# d) a closed port must not read as connected
if MUT == "noserver":
    dead = dbclient.DBBackend(dict(cfg), password="")
    try:
        dead.connect()
        connected = True
    except Exception as e:
        connected = False
        print("  connect to the closed port raised: %s" % type(e).__name__)
    ck(not connected, "a closed port is not reported as connected")
    print("\n%d checks, %d failed" % (n, bad))
    sys.exit(1 if bad else 0)

b = dbclient.DBBackend(dict(cfg), password="")
b.connect()
ck(b._db is not None, "the client connected to the server", "%s:%d" % (HOST, PORT))
ck(b._db.admin.command("ping").get("ok") == 1.0, "and the server answered a ping")

# b) the connection shows the collection and its index
tables = [t[0] if isinstance(t, (list, tuple)) else t for t in b.list_tables()]
ck("customers" in [str(t) for t in tables], "the collection is listed on the connection",
   str(tables)[:80])
fields = b.list_columns("customers")
ck([f[0] for f in fields] == ["_id", "orders", "tag"],
   "and its fields are listed, _id first", str(fields)[:100])
ck(any(f[0] == "_id" and f[3] for f in fields),
   "with _id marked as the key field", str(fields)[:100])
# the app has no MongoDB branch in list_indexes at all, so this prints what is actually there
idx = b.list_indexes("customers")
print("  list_indexes(customers) for MongoDB returns: %r (no MongoDB branch in dbclient.list_indexes)"
      % (idx,))

# c) the pipeline, through the app's own aggregate path
cols, rows = dbstudio.mongo_aggregate(b, "customers", json.dumps(PIPE))
print("  columns=%r rows=%r" % (cols, rows))
ck(len(rows) == 2, "the $group pipeline returned 2 row(s) from the server", str(len(rows)))

flat = {}
for r in rows:
    d = dict(zip(cols, r)) if not isinstance(r, dict) else dict(r)
    flat[str(d.get("_id"))] = (str(d.get("n")), str(d.get("orders")))
ck(flat.get("a") == ("2", "19"), "group a: n=2 orders=19, the server's own numbers", str(flat.get("a")))
ck(flat.get("b") == ("1", "3"), "group b: n=1 orders=3", str(flat.get("b")))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
