"""Row 367: a filtered grid that gets sorted still shows the rows that match the filter.

The filter hides rows by their index. Sorting moves the rows, so the hidden indices no longer
point at the rows that matched: measured on the 70e883ef tree, filter "2026-12" (ids 1007-1010)
then one header click on total showed 640.00 (1004, November), 890.00 (1010, December),
1180.50 (1002, November), 1500.00 (1007, December) - two November rows presented as matches and
two December rows hidden. The test asserts on the IDENTITY of the visible rows, not their
count: a count test passes here, because four rows still show.

    python3 test/audit_filter_sort_identity.py
    FILTER_MUTATION=old python3 test/audit_filter_sort_identity.py   # must go red
"""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_fsort_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                        # noqa: E402
from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication([])
from zcode.dbclient import DBBackend, load_conns, save_conns   # noqa: E402
from zcode.datapanel import DataTabsPanel          # noqa: E402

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
rows = [(1001, "2026-11-03", 95.00), (1002, "2026-11-11", 1180.50), (1003, "2026-11-19", 75.25),
        (1004, "2026-11-25", 640.00), (1005, "2026-11-08", 48.00), (1006, "2026-11-15", 320.00),
        (1007, "2026-12-02", 1500.00), (1008, "2026-12-09", 240.00), (1009, "2026-12-17", 210.75),
        (1010, "2026-12-24", 890.00)]
con.executemany("insert into orders values (?,?,?)", rows)
con.commit()
con.close()
save_conns([{"name": "orders.db", "dbtype": "sqlite", "path": db}])

panel = DataTabsPanel()
panel.resize(1200, 700)
panel.show()
app.processEvents()
cfg = [c for c in load_conns() if c.get("name") == "orders.db"][0]
panel.client._backends["orders.db"] = DBBackend(cfg, "").connect()
dtab = panel.client.open_table("orders.db", "orders")
for _ in range(8):
    app.processEvents()
    time.sleep(0.04)
grid = dtab.grid
WANT = {1007, 1008, 1009, 1010}


def visible():
    """(id, placed) for every row the grid is actually showing."""
    out = []
    for r in range(grid.rowCount()):
        if grid.isRowHidden(r):
            continue
        i0 = grid.item(r, 0)
        i1 = grid.item(r, 1)
        out.append((int(i0.text()) if i0 else None, i1.text() if i1 else ""))
    return out


dtab.filter_e.setText("2026-12")
for _ in range(4):
    app.processEvents()
before = visible()
ck({i for i, _ in before} == WANT, "before sorting, the filter shows exactly the December rows",
   "visible ids: %s" % sorted(i for i, _ in before))

grid.sortByColumn(2, Qt.DescendingOrder)
for _ in range(4):
    app.processEvents()
after = visible()
ck({i for i, _ in after} == WANT,
   "after sorting by total, every matching row is still visible and no other row is",
   "visible ids: %s" % sorted(i for i, _ in after))
ck(all("2026-12" in placed for _, placed in after),
   "every visible row really matches the filter text",
   "non matching: %s" % [x for x in after if "2026-12" not in x[1]][:3])
totals = [grid.item(r, 2).text() for r in range(grid.rowCount()) if not grid.isRowHidden(r)]
ck(totals == sorted(totals, key=float, reverse=True),
   "and the visible rows are still in the sorted order", "visible totals: %s" % totals)

# ---- the same defect one step later: save an edit, the grid re-reads into PK order ----
grid.setSortingEnabled(False)
for r in range(grid.rowCount()):
    if not grid.isRowHidden(r) and grid.item(r, 0).text() == "1009":
        grid.item(r, 2).setText("260.75")
        break
for _ in range(3):
    app.processEvents()
dtab.save_edits()
for _ in range(40):
    app.processEvents()
    time.sleep(0.05)
    if dtab._bg is None:
        break
after_save = visible()
ck({i for i, _ in after_save} == WANT,
   "after saving an edited row (the grid re-reads into PK order) the filter still holds",
   "visible ids: %s" % sorted(i for i, _ in after_save))
ck(all("2026-12" in placed for _, placed in after_save),
   "and no November row is presented as a match after the save",
   "non matching: %s" % [x for x in after_save if "2026-12" not in x[1]][:3])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
