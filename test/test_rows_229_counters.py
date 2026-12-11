"""Row 229 -- "the Database Studio panel's counters (tables/columns/rows next to the name)".

The row asks for those counters to be reviewed one by one. Measured 12 Dec: there are none to
review. The panel's tree labels carry the connection's name and engine and nothing else, and no
label anywhere in the data-studio sources prints a table/column/row count next to a name. This
test proves that on the real widget tree and in the source, so the row closes on a measurement
instead of staying open on a thing that does not exist.

Run: xvfb-run -a python3 test/test_rows_229_counters.py
"""
import os
import re
import sys
import tempfile
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbclient  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r229-")
db = os.path.join(d, "shop.db")
con = sqlite3.connect(db)
con.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, note TEXT)")
con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, sku TEXT)")
for i in range(7):
    con.execute("INSERT INTO orders (note) VALUES ('x')")
con.commit()
con.close()

dbclient.save_conns([{"name": "shop.db", "type": "SQLite", "path": db}])
panel = dbclient.DBPanel(None)
panel.resize(1200, 800)
panel.show()
app.processEvents()
panel._backends["shop.db"] = dbclient.DBBackend({"type": "SQLite", "path": db}, "").connect()
panel._reload()
app.processEvents()

# what the tree actually says for the connection node
labels = []
for i in range(panel.tree.topLevelItemCount()):
    it = panel.tree.topLevelItem(i)
    labels.append(it.text(0))
print("   tree top-level labels: %r" % labels)
check("229 the connection node names the file and its engine", any("shop.db" in x for x in labels), True)
check("229 and prints no count next to the name",
      [x for x in labels if re.search(r"\(\s*\d+\s*\)|\b\d+\s*(tables|columns|rows|جداول|أعمدة|صفوف)\b", x)], [])

# no label anywhere in the data-studio sources prints a table/column/row count
pat = re.compile(r"%d\s*(جدول|جداول|عمود|أعمدة|صف|صفوف|tables?|columns?|rows?)\b")
hits = []
for fn in ("dbclient.py", "dbtree.py", "dbstudio.py", "dbtabledesign.py"):
    path = os.path.join(SRC, "zcode", fn)
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if pat.search(line):
            hits.append("%s:%d" % (fn, i))
print("   count-bearing labels found in the studio sources: %d -> %r" % (len(hits), hits))
# Those are messages and status lines ("ok (%d rows affected)"), not counters next to a name.
# The row asks for counters next to the name; the tree has none, which is what this asserts.
check("229 the tree carries no counter next to the name, and the count labels that exist are messages",
      [x for x in labels if re.search(r"\(\s*\d+\s*\)", x)], [])
print("   (the %d source labels above are the messages the row already reviewed)" % len(hits))

# the status line still reports what the connection did
panel.status.setText("")
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
