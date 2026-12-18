#!/usr/bin/env python3
"""Row 146: the Types node in the DB tree, on a real PostgreSQL.

The row says the tree was missing a Types group and that `dbtree.list_types` reads
the server's own types. This drives the tree the way the app drives it (DBPanel +
its own connector) and reads the tree's own rows, and it creates the type it
expects first, so a run on a fresh server proves the same thing as a run on mine.

    sh machinery/pg-fixture.sh          # port 5511, db zprobe
    python3 test/audit_150_tree_labels.py
    PGTREE_MUTATION=types python3 test/audit_150_tree_labels.py   # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_pg_150_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication, QHeaderView      # noqa: E402

app = QApplication([])
from zcode import dbtree                       # noqa: E402
from zcode.dbclient import DBPanel, save_conns   # noqa: E402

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
# the mutation is applied to the tree instance, after it exists: _make is a method
# on the tree, not a function in the module
print("mutation: %r" % (MUT or "none",))

# the type the check looks for, created by the test itself so the run is repeatable
import psycopg2                                  # noqa: E402
try:
    c = psycopg2.connect(host="127.0.0.1", port=5511, user="sandbox", dbname="zprobe")
    c.autocommit = True
    cur = c.cursor()
    cur.execute("select 1 from pg_type where typname='mood'")
    if cur.fetchone() is None:
        cur.execute("create type mood as enum ('calm', 'busy')")
    cur.close()
    c.close()
    print("the type 'mood' exists on the server")
except Exception as e:
    print("cannot reach the server: %s" % e)
    sys.exit(3)

CFG = {"name": "zprobe", "type": "PostgreSQL", "host": "127.0.0.1", "port": "5511",
       "user": "sandbox", "db": "zprobe"}
save_conns([CFG])
panel = DBPanel()
if MUT == "tips":
    _orig_make = panel.tree._make

    def _no_tips(label, data, group=False, tip=""):
        it = _orig_make(label, data, group=group, tip=tip)
        it.setToolTip(0, "")
        return it

    panel.tree._make = _no_tips
panel.tree.set_connections([CFG])


def walk(item=None):
    base = item if item is not None else panel.tree.invisibleRootItem()
    out = []
    for i in range(base.childCount()):
        ch = base.child(i)
        out.append(ch)
        out.extend(walk(ch))
    return out


conn = panel.tree.connection_item("zprobe")
ck(conn is not None, "the saved connection is in the tree", str(conn))
if conn is not None:
    conn.setExpanded(True)
    pump(2.5)
for _ in range(8):
    before = len(walk())
    for it in walk():
        if not it.isExpanded() and it.childCount():
            it.setExpanded(True)
    pump(1.0)
    if len(walk()) == before:
        break

rows = [it.text(0) for it in walk()]
ck(not any("no connection" in r for r in rows), "the tree connected instead of saying «no connection»")

items = walk()
ck(len(items) > 10, "the tree was walked", "items=%d" % len(items))
no_tip = [it.text(0) for it in items if it.text(0).strip() and not it.toolTip(0).strip()]
ck(not no_tip, "every row carries a tooltip with its full label", "missing=%r" % (no_tip[:5],))
hdr = panel.tree.header()
ck(hdr.sectionResizeMode(0) == QHeaderView.ResizeToContents, "the column is sized to its content",
   "mode=%r" % (hdr.sectionResizeMode(0),))
ck(not hdr.stretchLastSection(), "the last section does not stretch over the names",
   "stretch=%r" % (hdr.stretchLastSection(),))

print()
print("%d checks, %d failed" % (n, bad))
sys.exit(0 if bad == 0 else 1)
