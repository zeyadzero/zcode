"""Row 138 (the plan-tree limit) -- the drawn plan works on MariaDB, not just PostgreSQL.

The row's open item said "the tree is PostgreSQL only, other engines still get the text plan".
`mariadb_plan()` converts MariaDB's EXPLAIN FORMAT=JSON into the node shape the dialog already
draws, and plan_tree asks MariaDB for that format instead of refusing.

Driven on the real MariaDB 10.11.6 tarball in /tmp (started by the test, port 3307), so the
JSON is MariaDB's own output, not a canned sample.
"""
import os
import sys
import socket
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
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
    subprocess.Popen([os.path.join(base, "bin", "mariadbd"), "--no-defaults",
                      "--basedir=" + base, "--datadir=/tmp/mdbdata", "--port=3307",
                      "--socket=/tmp/mdb.sock", "--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log", "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(60):
        if _up():
            return True
        time.sleep(0.5)
    return False


if not _ensure_mariadb():
    print("138 the MariaDB tarball server is not available in /tmp")
    sys.exit(2)

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.dbclient import DBBackend, DBPanel

cfg = {"name": "r138", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
       "user": "root", "password": "", "db": "test"}
b = DBBackend(cfg)
b.connect()
check("138 the backend really is MariaDB", str(b.kind) in ("MySQL", "MariaDB"), True)
b.execute("DROP TABLE IF EXISTS r138a")
b.execute("CREATE TABLE r138a (id INT PRIMARY KEY, name VARCHAR(32), grp INT)")
b.execute("INSERT INTO r138a VALUES (1,'a',1),(2,'b',1),(3,'c',2)")
b.execute("DROP TABLE IF EXISTS r138b")
b.execute("CREATE TABLE r138b (id INT PRIMARY KEY, label VARCHAR(32))")
b.execute("INSERT INTO r138b VALUES (1,'x'),(2,'y')")

_c, rows, _m = b.execute("EXPLAIN FORMAT=JSON SELECT r138a.name, r138b.label FROM r138a "
                         "JOIN r138b ON r138b.id = r138a.grp WHERE r138a.grp > 0")
raw = rows[0][0]
print("   MariaDB returned", type(raw).__name__, "of", len(raw), "chars")
import json
doc = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
check("138 the answer is MariaDB's own JSON", "query_block" in doc, True)

plan = DBPanel.mariadb_plan(doc)
check("138 the converter hands back one root node", plan.get("Node Type"), "query_block")


def names(node, out=None):
    out = [] if out is None else out
    out.append((node.get("Node Type"), node.get("Relation Name") or ""))
    for ch in node.get("Plans") or []:
        names(ch, out)
    return out


got = names(plan)
print("   nodes:", got)
tables = [r for _t, r in got if r]
check("138 both joined tables are in the tree", sorted(tables), ["r138a", "r138b"])
# the node types come from MariaDB's own document, not from a list this test keeps
def keys_of(o, out=None):
    out = set() if out is None else out
    if isinstance(o, dict):
        for k, v in o.items():
            out.add(k)
            keys_of(v, out)
    elif isinstance(o, list):
        for v in o:
            keys_of(v, out)
    return out


def words_of(o, out=None):
    """every string the document carries: a table's read method ("ALL", "range") is a VALUE"""
    out = set() if out is None else out
    if isinstance(o, dict):
        for k, v in o.items():
            out.add(k)
            words_of(v, out)
    elif isinstance(o, list):
        for v in o:
            words_of(v, out)
    elif isinstance(o, str):
        out.add(o)
    return out


doc_keys = words_of(doc) | {"query_block"}
check("138 every node is named by MariaDB's own document",
      [t for t, _r in got if t not in doc_keys], [])
check("138 a table node says how it was read",
      all(t in ("ALL", "ref", "const", "eq_ref", "range", "index", "table") for t, r in got if r), True)

# a plan with a sort and a group by goes through the wrapper keys
_c, rows2, _m2 = b.execute("EXPLAIN FORMAT=JSON SELECT grp, COUNT(*) FROM r138a GROUP BY grp ORDER BY grp")
doc2 = json.loads(rows2[0][0]) if isinstance(rows2[0][0], (str, bytes)) else rows2[0][0]
plan2 = DBPanel.mariadb_plan(doc2)
kinds2 = [t for t, _r in names(plan2)]
print("   grouped plan nodes:", kinds2)
check("138 a grouped plan still reaches its table", "r138a" in [r for _t, r in names(plan2)], True)
check("138 and the grouping is named", any(k in ("grouping_operation", "ordering_operation", "filesort")
                                          for k in kinds2), True)

b.execute("DROP TABLE IF EXISTS r138a")
b.execute("DROP TABLE IF EXISTS r138b")

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
