"""Row 159: the splitter can give the object tree more room.

The row's cause was the query toolbar row (combo, Exp, export, explain, count) with a
minimum width near 674 px inside the right pane, so the pane could never be narrower
than that and the splitter ignored every attempt to widen the left side. This builds
the panel, asks the splitter to give the tree most of the width, and reads the two
widths back - the behaviour, not the layout code.

    sh machinery/pg-fixture.sh          # port 5511, db zprobe
    python3 test/audit_159_tree_drag.py
    PGDRAG_MUTATION=min python3 test/audit_159_tree_drag.py   # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_pg_159_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication      # noqa: E402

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


MUT = os.environ.get("PGDRAG_MUTATION", "")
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
panel.resize(1400, 900)
panel.show()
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

sp = getattr(panel, "split", None) or getattr(panel, "splitter", None)
ck(sp is not None, "the panel has a splitter between the tree and the page", str(type(sp)))
if sp is not None:
    if MUT == "min":
        sp.widget(1).setMinimumWidth(674)
    pump(0.3)
    total = sp.width()
    sp.setSizes([int(total * 0.7), int(total * 0.3)])
    pump(0.5)
    left = sp.sizes()[0]
    right = sp.widget(1).width()
    ck(left > total * 0.5, "the splitter gives the tree most of the width", "left=%d of %d" % (left, total))
    ck(right < 674, "the right pane can be narrower than the old toolbar minimum", "right=%d" % right)

print()
print("%d checks, %d failed" % (n, bad))
sys.exit(0 if bad == 0 else 1)
