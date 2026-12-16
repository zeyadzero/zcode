"""Row 364: the grid's sort arrow must not claim an order the rows are not in.

Measured on 3.92.39 by the guide: the table grid showed its arrow on "placed" descending
before anything was clicked, while the rows sat in PK order 1001..1010. An arrow that says
"sorted by this, descending" over rows that are not is a statement the grid cannot back.

The rule: no arrow until the user picks a column; after a header is clicked the arrow comes
back, because from that moment it is true.

    python3 test/audit_sort_arrow_neutral.py
    SORT_MUTATION=old python3 test/audit_sort_arrow_neutral.py   # must go red
"""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_sorta_")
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
con.execute("create table orders(id integer primary key, placed text, total real)")
con.executemany("insert into orders values (?,?,?)",
                [(1001, "2026-01-05", 95.0), (1002, "2026-01-03", 890.0),
                 (1003, "2026-01-09", 75.25), (1004, "2026-01-01", 640.0),
                 (1005, "2026-01-07", 48.0), (1006, "2026-01-02", 320.0),
                 (1007, "2026-01-08", 240.0), (1008, "2026-01-04", 210.75),
                 (1009, "2026-01-06", 1500.0), (1010, "2026-01-10", 1180.5)])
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
hdr = grid.horizontalHeader()


def column(j):
    return [(grid.item(i, j).text() if grid.item(i, j) else "") for i in range(grid.rowCount())]


ck(grid.rowCount() == 10, "the grid loaded all ten rows", "%d rows" % grid.rowCount())
ck(not hdr.isSortIndicatorShown(), "no sort arrow before the user picks a column",
   "sortIndicatorShown=%s section=%d order=%s" % (hdr.isSortIndicatorShown(),
                                                  hdr.sortIndicatorSection(),
                                                  hdr.sortIndicatorOrder()))
ck(column(0) == [str(1001 + i) for i in range(10)],
   "the rows are in the order the database returned them (PK 1001..1010)",
   "first three: %s" % column(0)[:3])

grid.sortByColumn(2, Qt.DescendingOrder)
app.processEvents()
ck(hdr.isSortIndicatorShown(), "after a header is clicked the arrow is shown")
ck(column(2)[0] == "1500.0", "and it points at a column the rows really are sorted by",
   "first total: %s" % column(2)[0])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
