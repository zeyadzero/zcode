"""Row 162 (the cell half) -- the data grid's cell menu can be driven, not just exec_'d.

The row's built half split the connection tree menu into `_build_tree_menu` + `_tree_menu` so a
rig could press the real QActions; the cell menu was still built inline and ended in exec_, so
anything driving it hung. `_build_cell_menu(row, col)` now returns the menu and `_cell_menu`
only shows it, which is what these checks drive: a real QTableWidget, a real row, the real
actions, pressed through QAction.trigger().

Red on the old code: there is no `_build_cell_menu`, so the first check raises and nothing
after it can run.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QTableWidget, QTableWidgetItem, QMenu, QWidget

app = QApplication([])
from zcode.dbclient import DataTab as _DT

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeSelf(QWidget):
    """The bits of the data tab that the cell menu touches (a QWidget, because the real menu
    is parented to the tab and QMenu refuses anything else)."""
    def __init__(self, cols, fks, table="orders"):
        super().__init__()
        self.grid = QTableWidget(2, len(cols), self)
        for r in range(2):
            for c in range(len(cols)):
                self.grid.setItem(r, c, QTableWidgetItem("%d-%d" % (r, c)))
        self._cols = cols
        self._fks = fks
        self.table = table
        self.calls = []

    def view_value(self, row, col):
        self.calls.append(("view", row, col))

    def goto_ref(self, t, c, row, col):
        self.calls.append(("goto", t, c, row, col))


me = FakeSelf(["id", "customer_id", "total"], [])
me._build_cell_menu = _DT._build_cell_menu.__get__(me, FakeSelf)
me._cell_menu = _DT._cell_menu.__get__(me, FakeSelf)

menu = me._build_cell_menu(1, 2)
check("162 the cell menu is a QMenu", isinstance(menu, QMenu), True)
labels = [a.text() for a in menu.actions()]
check("162 it offers the full value", any("full value" in x for x in labels), True)
check("162 and nothing about foreign keys when the table has none", len(labels), 1)

menu.actions()[0].trigger()
check("162 pressing it opens the value of THAT cell", me.calls, [("view", 1, 2)])

# a forward key: orders.customer_id -> customers.id
me2 = FakeSelf(["id", "customer_id", "total"], [("orders", "customer_id", "customers", "id")])
me2._build_cell_menu = _DT._build_cell_menu.__get__(me2, FakeSelf)
me2._cell_menu = _DT._cell_menu.__get__(me2, FakeSelf)
labels2 = [a.text() for a in me2._build_cell_menu(0, 1).actions()]
check("162 a forward key adds a go-to action", any("go to customers" in x for x in labels2), True)
m2 = me2._build_cell_menu(0, 1)
go = [a for a in m2.actions() if "go to customers" in a.text()][0]
go.trigger()
check("162 and pressing it navigates from the right cell", me2.calls, [("goto", "customers", "id", 0, 1)])

# a reverse key: order_items.order_id -> orders.id, seen from the orders side
me3 = FakeSelf(["id", "customer_id", "total"], [("order_items", "order_id", "orders", "id")])
me3._build_cell_menu = _DT._build_cell_menu.__get__(me3, FakeSelf)
me3._cell_menu = _DT._cell_menu.__get__(me3, FakeSelf)
m3 = me3._build_cell_menu(1, 0)
rel = [a for a in m3.actions() if "related rows" in a.text()]
check("162 a reverse key adds a related-rows action", len(rel), 1)
rel[0].trigger()
check("162 and it opens the child table from the right cell", me3.calls, [("goto", "order_items", "order_id", 1, 0)])

# a cell with no item is a no-op, not a crash (the menu is only built for a real cell)
empty = QTableWidget(1, 1)
me4 = FakeSelf(["id"], [])
me4.grid = empty
me4._build_cell_menu = _DT._build_cell_menu.__get__(me4, FakeSelf)
me4._cell_menu = _DT._cell_menu.__get__(me4, FakeSelf)
me4._cell_menu(me4.grid.viewport().rect().center())
check("162 a click on empty space builds nothing", me4.calls, [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
