"""Row 224 -- changing a column type on SQLite, and dropping a named constraint.

The row's two open halves: a column type change on SQLite was refused outright (ENGINES_ALTER_COLUMN
had no SQLite) and dropping a constraint only worked for named table-level ones. This drives both
on a real SQLite database and checks the data survives the rebuild.

Run: xvfb-run -a python3 test/test_rows_224_sqlite_alter.py
"""
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbmigrate, dbstudio, dbclient  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r224-")
path = os.path.join(d, "shop.db")
con = sqlite3.connect(path)
con.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, qty TEXT NOT NULL DEFAULT '0', "
            "note TEXT, CONSTRAINT qty_positive CHECK (CAST(qty AS INTEGER) >= 0))")
con.executemany("INSERT INTO orders (qty, note) VALUES (?, ?)", [("5", "a"), ("7", "b"), ("9", "c")])
con.execute("CREATE INDEX idx_note ON orders(note)")
con.commit()
con.close()

B = dbclient.DBBackend({"type": "SQLite", "path": path}, "").connect()

# ---- change the type TEXT -> INTEGER, with the rows kept ----
try:
    stmts = dbmigrate.sql_alter_column(B, "orders", "qty", new_type="INTEGER")
except Exception as e:
    stmts = []
    print("   sql_alter_column raised: %s: %s" % (type(e).__name__, str(e)[:120]))
check("224 a column type change is supported on SQLite", bool(stmts), True)
print("   statements for the type change: %d" % len(stmts))
for s in stmts:
    print("     %s" % s[:110])
for s in stmts:
    B.execute(s)
con = sqlite3.connect(path)
ddl = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='orders'").fetchone()[0]
rows = con.execute("SELECT qty, note FROM orders ORDER BY id").fetchall()
idx = con.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_note'").fetchone()
con.close()
print("   ddl now: %s" % ddl.replace("\n", " ")[:120])
check("224 the column type really changed", "qty INTEGER" in ddl, True)
check("224 the NOT NULL survived the rebuild", "NOT NULL" in ddl, True)
check("224 the table-level CHECK survived", "qty_positive" in ddl, True)
check("224 every row survived", len(rows), 3, "(%r)" % (rows,))
check("224 the index was recreated", idx is not None, True)

# ---- drop the named constraint ----
sql = dbstudio.drop_constraint(B, "orders", "qty_positive", "CHECK")
print("   drop constraint -> %s" % str(sql)[:120])
con = sqlite3.connect(path)
ddl2 = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='orders'").fetchone()[0]
rows2 = con.execute("SELECT count(*) FROM orders").fetchone()[0]
con.close()
check("224 the named CHECK is gone", "qty_positive" in ddl2, False)
check("224 and the rows are still there", rows2, 3)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
