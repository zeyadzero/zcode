"""3.10.0 DB client pro smoke."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

app = QApplication.instance() or QApplication([])
from zcode import dbclient

fails = []
def check(name, cond):
    if cond:
        print("ok -", name)
    else:
        fails.append(name)
        print("FAIL -", name)

tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, "t.db")

# --- backend pro API (SQLite) ---
b = dbclient.DBBackend({"name": "x", "type": "SQLite", "path": dbp}).connect()
b.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER)")
b.execute("INSERT INTO users (name, age) VALUES ('zeyad', 24)")
b.execute("INSERT INTO users (name, age) VALUES ('mona', 30)")
b.execute("CREATE INDEX idx_name ON users(name)")
check("list_tables", "users" in b.list_tables())
cols = b.list_columns("users")
check("list_columns pk flag", any(c[0] == "id" and c[3] for c in cols))
check("list_columns notnull", any(c[0] == "name" and c[2] for c in cols))
check("list_indexes", any(i[0] == "idx_name" for i in b.list_indexes("users")))
pks = b.primary_keys("users")
check("primary_keys", pks == ["id"])
ec, er, _ = b.explain("SELECT * FROM users WHERE name = 'zeyad'")
check("explain returns plan", len(er) > 0)

# CRUD via helpers
n = b.update_row("users", ["id"], [1], "age", 25)
check("update_row", n == 1)
b.insert_row("users", ["name", "age"], ["ali", 40])
n = b.delete_row("users", ["name"], ["ali"])
check("insert+delete row", n == 1)
c, r, _ = b.execute("SELECT age FROM users WHERE name='zeyad'")
check("update applied", r[0][0] == 25)

sql_ins = dbclient.inserts_sql("users", ["id", "name"], [(1, "zeyad"), (2, None)])
check("inserts_sql", "INSERT INTO" in sql_ins and "NULL" in sql_ins and "zeyad" in sql_ins)
ct = dbclient.create_table_sql("pets", [("id", "INTEGER", True, False), ("kind", "TEXT", False, True)], sqlite_style=True)
check("create_table_sql", "PRIMARY KEY" in ct and "NOT NULL" in ct and '"pets"' in ct)

# --- panel: schema tree + data tab ---
dbclient.CONNS_FILE = os.path.join(tmp, "conns.json")
dbclient.HIST_FILE = os.path.join(tmp, "hist.json")
dbclient.SAVED_FILE = os.path.join(tmp, "saved.json")
panel = dbclient.DBPanel()
dbclient.save_conns([{"name": "pro", "type": "SQLite", "path": dbp}])
panel._reload()
item = panel.tree.topLevelItem(0)
panel._connect_item(item)
check("panel connected", "pro" in panel._backends)
# the schema tree fills from a worker, so its children are empty right after the
# connect call; pump events until it lands instead of reading it too early
import time as _t
for _ in range(100):
    app.processEvents()
    if item.childCount() >= 1:
        break
    _t.sleep(0.05)
check("schema tree populated", item.childCount() >= 1)
ti = None
for i in range(item.childCount()):
    if "users" in item.child(i).text(0):
        ti = item.child(i)
check("users table node", ti is not None)
if ti is not None and ti.childCount():
    panel._expand_item(ti.child(0))
else:
    check("users table has columns", False)
check("columns expanded", ti.childCount() > 1 and "[PK]" in ti.child(0).text(0))
panel.open_table("pro", "users")
dt = panel.tabs.currentWidget()
check("data tab opened", isinstance(dt, dbclient.DataTab) and dt.grid.rowCount() >= 2)
check("pk columns set", dt._pk == ["id"])

# query tab + history
qt = panel.open_query("pro")
qt.sql.setText("SELECT COUNT(*) AS n FROM users")
panel.run_query(qt)
check("query ran", qt._last[1][0][0] >= 1)
hist = json.load(open(dbclient.HIST_FILE))
check("history recorded", hist and "COUNT" in hist[0])
check("hist list widget", panel.hist_list.topLevelItemCount() >= 1)

saved = {"count users": "SELECT COUNT(*) FROM users"}
dbclient._save_json(dbclient.SAVED_FILE, saved)
panel._reload_saved()
check("saved queries listed", panel.saved_list.topLevelItemCount() == 1)

# multi statement result sets
qt2 = panel.open_query("pro")
qt2.sql.setText("SELECT 1 AS a; SELECT 2 AS b")
panel.run_query(qt2)
check("multi result sets", qt2.results.count() == 2)

# explain via panel
qt3 = panel.open_query("pro")
qt3.sql.setText("SELECT * FROM users")
panel.explain_query(qt3)
check("panel explain", qt3.results.count() >= 1)

b.close()
print("FAILS:", fails) if fails else print("all smoke_310 checks passed")
sys.exit(1 if fails else 0)
