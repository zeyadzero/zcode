"""Rows 20 and 21: Sequences and Users & Roles in the DB tree, on a real PostgreSQL.

The tree is driven the way the app drives it (DBPanel + its own connector, which reads
the saved connection list), and the check reads the tree's own rows, not a helper's
return value.

    pg_ctl -D /tmp/pg250 -o "-p 5511 -k /tmp" start        # a real PostgreSQL 14
    python3 test/audit_k_dbtree_pg.py
    PGTREE_MUTATION=seq python3 test/audit_k_dbtree_pg.py  # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_pg_k_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import dbtree                       # noqa: E402
from zcode.dbclient import DBPanel, save_conns, load_conns   # noqa: E402
from backendguard import require                              # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


MUT = os.environ.get("PGTREE_MUTATION", "")
if MUT == "seq":
    dbtree.list_sequences = lambda b, schema: []
elif MUT == "roles":
    dbtree.list_roles = lambda b: []
print("mutation: %r" % (MUT or "none",))

CFG = {"name": "zprobe", "type": "PostgreSQL", "host": "127.0.0.1", "port": "5511",
       "user": "sandbox", "db": "zprobe"}
save_conns([CFG])
panel = DBPanel()
panel._passwords["zprobe"] = ""
panel.tree.set_connections(load_conns())
# the claim in this file's name is asserted before any check runs
_b = panel._fresh_backend("zprobe")
require(_b, "PostgreSQL")
conn = panel.tree.connection_item("zprobe")
ck(conn is not None, "the saved connection is in the tree", str(conn))
conn.setExpanded(True)
pump(2.5)


def walk(item=None):
    base = item if item is not None else panel.tree.invisibleRootItem()
    out = []
    for i in range(base.childCount()):
        ch = base.child(i)
        out.append(ch)
        out.extend(walk(ch))
    return out


for _ in range(8):
    before = len(walk())
    for it in walk():
        if not it.isExpanded() and it.childCount():
            it.setExpanded(True)
    pump(1.0)
    if len(walk()) == before:
        break

rows = [it.text(0) for it in walk()]
text = "\n".join(rows)
for r in rows:
    print("   |" + r)
ck(not any("no connection" in r for r in rows),
   "the tree connected instead of saying «no connection»")
ck(not any("⚠" in r for r in rows), "no error node in the tree")

seq_group = [it for it in walk() if it.text(0).startswith("Sequences")]
ck(len(seq_group) >= 1, "a Sequences group is in the tree", "groups=%d" % len(seq_group))
seq_kids = [seq_group[0].child(i).text(0) for i in range(seq_group[0].childCount())] if seq_group else []
ck(any("order_seq" in t for t in seq_kids),
   "the sequence that exists on the server is listed", "children=%r" % (seq_kids,))

role_group = [it for it in walk() if it.text(0).startswith("Users")]
ck(len(role_group) >= 1, "a Users & Roles group is in the tree", "groups=%d" % len(role_group))
role_kids = [role_group[0].child(i).text(0) for i in range(role_group[0].childCount())] if role_group else []
ck(any("sandbox" in t and "superuser" in t for t in role_kids),
   "the superuser role is listed with its attribute", "children=%r" % (role_kids,))
ck(any("zreader" in t for t in role_kids), "the plain login role is listed too",
   "children=%r" % (role_kids,))
ck(text.index("Sequences") < text.index("Types") if ("Sequences" in text and "Types" in text) else False,
   "Sequences sits where the tree says it does, before Types")
panel.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
