"""Row 363: the data grid sorts a column by what it holds, not by how it reads.

Measured on 3.92.39 by the guide: sorting the total column descending gave
95.00, 890.00, 75.25, 640.00, 48.00, 320.00, 240.00, 210.75, 1500.00, 1180.50 - a descending
sort of the cell TEXT, so 1500.00 landed below 95.00. For a database tool that is a wrong
answer that looks authoritative.

    python3 test/audit_sort_numeric.py
    SORT_MUTATION=old python3 test/audit_sort_numeric.py   # must go red
"""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_sortn_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                        # noqa: E402
from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication([])
from zcode.dbclient import DBPanel, DBBackend, load_conns, save_conns   # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


db = os.path.join(os.environ["HOME"], "t.db")
con = sqlite3.connect(db)
con.execute("create table orders(id integer primary key, customer text, total real)")
rows = [(1001, "nour", 95.00), (1002, "adel", 890.00), (1003, "mona", 75.25),
        (1004, "hoda", 640.00), (1005, "samir", 48.00), (1006, "amal", 320.00),
        (1007, "tarek", 240.00), (1008, "yara", 210.75), (1009, "zaki", 1500.00),
        (1010, "heba", 1180.50)]
con.executemany("insert into orders values (?,?,?)", rows)
con.commit()
con.close()
save_conns([{"name": "orders.db", "dbtype": "sqlite", "path": db}])

panel = DBPanel()
panel.resize(1200, 700)
panel.show()
app.processEvents()
cfg = [c for c in load_conns() if c.get("name") == "orders.db"][0]
panel._backends["orders.db"] = DBBackend(cfg, "").connect()
tab = panel.open_table("orders.db", "orders")
for _ in range(6):
    app.processEvents()
    time.sleep(0.05)
grid = tab.grid


def column(j):
    out = []
    for i in range(grid.rowCount()):
        it = grid.item(i, j)
        out.append(it.text() if it else "")
    return out


ck(grid.rowCount() == 10, "the grid loaded all ten rows", "%d rows" % grid.rowCount())

grid.sortByColumn(2, Qt.DescendingOrder)
app.processEvents()
desc = [float(x) for x in column(2)]
want_desc = sorted([r[2] for r in rows], reverse=True)
ck(desc == want_desc, "total sorted descending is numeric, not lexicographic",
   "got %s" % desc[:4] + " want %s" % want_desc[:4])

grid.sortByColumn(2, Qt.AscendingOrder)
app.processEvents()
asc = [float(x) for x in column(2)]
ck(asc == sorted([r[2] for r in rows]), "total sorted ascending is numeric", "got %s" % asc[:4])

grid.sortByColumn(1, Qt.AscendingOrder)
app.processEvents()
names = column(1)
ck(names == sorted([r[1] for r in rows]), "a text column still sorts alphabetically",
   "got %s" % names[:3])

# an empty cell has one defined place: first ascending (it is the smallest value)
from PyQt5.QtWidgets import QTableWidgetItem      # noqa: E402
grid.setSortingEnabled(False)
grid.setItem(9, 2, QTableWidgetItem(""))
grid.setSortingEnabled(True)
grid.sortByColumn(2, Qt.AscendingOrder)
app.processEvents()
ck(column(2)[0] == "", "an empty cell sorts first ascending, in a defined place",
   "first cell is %r" % column(2)[0])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
