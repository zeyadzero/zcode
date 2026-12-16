"""Row 357: a SQLite connection shows the nodes SQLite has, not the MySQL set.

The frame showed, under `shop.db > Tables`, five groups that do not exist in SQLite - Views,
Routines, Functions, Triggers, Users & Roles - every one of them (empty). An empty node is not
neutral: it says "this engine has this and yours is empty", which is false for routines and
users, and it sends the user looking for a feature the engine never had.

    python3 test/audit_357_sqlite_tree_nodes.py
"""
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_357_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.dbclient import DBBackend          # noqa: E402
from zcode import dbtree                      # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def plain(t):
    return "".join(ch for ch in t if ch not in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2069")


db = os.path.join(os.environ["HOME"], "shop.db")
con = sqlite3.connect(db)
con.execute("create table orders(id integer primary key, total real)")
con.execute("create view v_orders as select * from orders")
con.execute("create trigger trg after insert on orders begin select 1; end")
con.commit()
con.close()

b = DBBackend({"name": "shop.db", "dbtype": "sqlite", "path": db}, "").connect()
nodes = dbtree.load_children(b, {"conn": "shop.db", "kind": "database", "database": "shop.db"})
labels = [plain(x["label"]) for x in nodes]
keys = [(x.get("data") or {}).get("group") for x in nodes]

print("sqlite database nodes:", labels)
ck(any("Tables" in l or "الجداول" in l for l in labels), "SQLite still shows its tables")
ck(any("Views" in l or "العروض" in l for l in labels), "and its views - SQLite has them")
ck(any("Triggers" in l or "المشغّلات" in l for l in labels), "and its triggers - SQLite has them")
for wrong in ("routines", "functions", "users", "events"):
    ck(wrong not in keys, "SQLite does not show a %r node it cannot fill" % wrong,
       "groups: %s" % keys)

# a MySQL backend keeps its own set: the filter must not remove nodes the engine really has
class _FakeMySQL:
    kind = "MySQL"
    is_sql = True
    def list_tables(self, schema=None): return []
    def list_views(self, schema=None): return []
    def execute(self, q): return [], []
mm = dbtree.load_children(_FakeMySQL(), {"conn": "m", "kind": "database", "database": "zc"})
mkeys = [(x.get("data") or {}).get("group") for x in mm]
ck("routines" in mkeys and "functions" in mkeys and "users" in mkeys and "events" in mkeys,
   "MySQL keeps routines, functions, users and events", "groups: %s" % mkeys)

# every engine in the database branch gets exactly the groups it can fill: a node the engine
# cannot have reads as "you have none" when the truth is "this engine has no such thing"
class _FakeEngine:
    def __init__(self, kind):
        self.kind = kind
        self.is_sql = True
    def list_tables(self, schema=None): return []
    def list_views(self, schema=None): return []
    def execute(self, q): return [], []


WANT = {
    # kind: (must have, must not have)
    "SQLite":     ({"tables", "views", "triggers"}, {"routines", "functions", "users", "events"}),
    "MySQL":      ({"tables", "views", "routines", "functions", "triggers", "events", "users"}, set()),
    "MariaDB":    ({"tables", "views", "routines", "functions", "triggers", "events", "users"}, set()),
}
for kind, (must, mustnot) in WANT.items():
    got = set((x.get("data") or {}).get("group")
              for x in dbtree.load_children(_FakeEngine(kind),
                                            {"conn": "e", "kind": "database", "database": "d"}))
    ck(must <= got, "%s shows what it can fill" % kind, "missing: %s of %s" % (sorted(must - got), sorted(got)))
    ck(not (mustnot & got), "%s shows nothing it cannot fill" % kind, "unexpected: %s" % sorted(mustnot & got))

# PostgreSQL and SQL Server take the schema path, so they must never reach this flat list
for kind in ("PostgreSQL", "SQL Server"):
    got = [x.get("label") for x in dbtree.load_children(_FakeEngine(kind),
                                                        {"conn": "e", "kind": "database", "database": "d"})]
    ck(any("Schemas" in plain(l) or "المخططات" in plain(l) for l in got),
       "%s opens on schemas, not on a flat object list" % kind, "labels: %s" % got[:4])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
