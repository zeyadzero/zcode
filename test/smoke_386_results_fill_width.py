#!/usr/bin/env python3
"""Row 386: the data grid's columns have to take the width the window gives them.

Measured on a screen (3.92.39): after the Database Studio page was detached, the viewport grew
to 883 px and the four columns stayed at [57, 96, 72, 148] = 373 px, leaving a 440 px hole on
the right. The columns were sized to their content and nothing ever asked them to take the rest.

This drives the real DataTab on a real SQLite table at 1280x800 and measures:
  * the sum of the column widths against the grid's viewport,
  * that the hole is smaller than one column's worth of slack (8 px),
  * and that it holds after a resize, not only at the first layout.
"""
import os
import sqlite3
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication(sys.argv)
from zcode.dbclient import DBBackend, DataTab  # noqa: E402

checks, failures = 0, []


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        failures.append(name)


def pump(seconds=3.0):
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.02)


db = os.path.join(tempfile.mkdtemp(prefix="zc386-"), "shop.db")
con = sqlite3.connect(db)
con.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT, note TEXT)")
con.executemany("INSERT INTO customers (name, city, note) VALUES (?,?,?)",
                [("Zeyad", "Giza", "owner"), ("Mona", "Cairo", "accountant"),
                 ("Hassan", "Alexandria", "shipping")])
con.commit()
con.close()

backend = DBBackend({"type": "SQLite", "path": db, "name": "shop"}).connect()
panel = QWidget()
tab = DataTab(panel, backend, "customers")
tab.resize(1280, 800)
tab.show()
pump(0.4)
tab.reload()
t0 = time.time()
while tab.grid.rowCount() == 0 and time.time() - t0 < 10:
    pump(0.1)
pump(0.5)


def widths():
    g = tab.grid
    return [g.columnWidth(c) for c in range(g.columnCount())]


def hole():
    g = tab.grid
    return g.viewport().width() - sum(widths())


print("rows %d · viewport %d · columns %s · hole %d"
      % (tab.grid.rowCount(), tab.grid.viewport().width(), widths(), hole()))
check("the rows loaded", tab.grid.rowCount() == 3, "%d rows" % tab.grid.rowCount())
check("the columns fill the viewport", hole() <= 8, "hole %d px" % hole())

tab.resize(1000, 700)
pump(0.6)
print("after resize to 1000: viewport %d · columns %s · hole %d"
      % (tab.grid.viewport().width(), widths(), hole()))
check("the columns still fill it after a resize", hole() <= 8, "hole %d px" % hole())

tab.resize(1400, 800)
pump(0.6)
print("after resize to 1400: viewport %d · columns %s · hole %d"
      % (tab.grid.viewport().width(), widths(), hole()))
check("and after growing again", hole() <= 8, "hole %d px" % hole())

print("\n%d checks / %d failed" % (checks, len(failures)))
sys.exit(1 if failures else 0)
