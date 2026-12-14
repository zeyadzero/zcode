"""3.38.0 Data tab: SQL builders, mermaid ER, fake-data generator (pure,
offline) + a REAL sqlite introspection end-to-end + page construction."""
import os
import sqlite3
import sys
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode.datapanel import (DataTabsPanel, QueryBuilderPage, FakeDataPage, MQPage,
                             quote_ident, build_select_sql, fk_sql,
                             schema_to_mermaid_er, fake_value, sql_literal,
                             generate_inserts_sql)

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# --- quote_ident / build_select_sql ---
check("quote ok", quote_ident("users") == '"users"')
try:
    quote_ident("x; DROP TABLE users")
    check("quote rejects injection", False)
except ValueError:
    check("quote rejects injection", True)

sql = build_select_sql("users", ["id", "email"], [("age", ">", "30"), ("name", "LIKE", "z%")],
                       ("id", "DESC"), 50)
check("select full", sql == 'SELECT "id", "email" FROM "users" WHERE "age" > 30 '
                            'AND "name" LIKE \'z%\' ORDER BY "id" DESC LIMIT 50;')
check("select star", build_select_sql("t", [], []) == 'SELECT * FROM "t";')
check("select is null", 'IS NULL' in build_select_sql("t", [], [("c", "IS NULL", "")]))
check("quote escapes", "''" in build_select_sql("t", [], [("c", "=", "o'brien")]))
try:
    build_select_sql("t", [], [("c", "DROP", "1")])
    check("bad op refused", False)
except ValueError:
    check("bad op refused", True)

# --- fk_sql ---
check("fk postgres", "FOREIGN KEY" in fk_sql("postgres"))
check("fk mysql", "REFERENCED_TABLE_NAME" in fk_sql("mysql"))
check("fk sqlite is pragma", fk_sql("sqlite") is None)

# --- mermaid ER ---
tables = {"users": [("id", "INTEGER", True), ("email", "TEXT", False)],
          "orders": [("id", "INTEGER", True), ("user_id", "INTEGER", False)]}
fks = [("orders", "user_id", "users", "id")]
er = schema_to_mermaid_er(tables, fks)
check("er header", er.startswith("erDiagram"))
check("er pk", "INTEGER id PK" in er)
check("er relation", 'users ||--o{ orders : "user_id"' in er)

# --- fake data ---
import random
rng = random.Random(1)
check("fake email", "@example.com" in fake_value("email", "text", rng))
check("fake phone", fake_value("phone", "text", rng).startswith("+2010"))
check("fake int", isinstance(fake_value("age", "integer", rng), int))
check("fake date", "-01-01" <= fake_value("created", "timestamp", random.Random(0))[:7])
check("literal str", sql_literal("o'b") == "'o''b'")
check("literal num", sql_literal(3.5) == "3.5")
check("literal bool", sql_literal(True) == "TRUE")
ins = generate_inserts_sql("users", [("id", "int"), ("email", "text")], 3, seed=7)
check("inserts count", ins.count("INSERT INTO") == 3)
check("inserts deterministic", ins == generate_inserts_sql("users", [("id", "int"), ("email", "text")], 3, seed=7))
check("inserts quoted", '"id"' in ins and "@example.com" in ins)

# --- REAL sqlite introspection through the mermaid generator ---
db = os.path.join(tempfile.mkdtemp(), "shop.db")
cx = sqlite3.connect(db)
cx.executescript("""
CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), total REAL);
INSERT INTO users VALUES (1, 'a@example.com');
INSERT INTO orders VALUES (1, 1, 42.5);
""")
cx.commit()
tables = {}
for (t,) in cx.execute("SELECT name FROM sqlite_master WHERE type='table'"):
    cols = [(r[1], r[2], bool(r[5])) for r in cx.execute("PRAGMA table_info(%s)" % quote_ident(t))]
    tables[t] = cols
fkrows = []
for t in tables:
    for r in cx.execute("PRAGMA foreign_key_list(%s)" % quote_ident(t)):
        fkrows.append((t, r[3], r[2], r[4]))
er2 = schema_to_mermaid_er(tables, fkrows)
check("real sqlite er", "users" in er2 and "orders" in er2 and 'users ||--o{ orders' in er2)
cx.close()

# --- pages construct ---
qb = QueryBuilderPage()
qb.table.setText("users")
qb.columns.setText("id, email")
qb.generate()
check("qb generates", 'SELECT "id", "email" FROM "users"' in qb.sql.toPlainText())
fp = FakeDataPage()
fp.table.setText("users")
fp.cols.setText("id:int, email:text")
fp.n.setValue(5)
fp.generate()
check("fake page generates", fp.out.toPlainText().count("INSERT INTO") == 5)
check("mq hint branch", MQPage().ready in (True, False))
dtp = DataTabsPanel()
_want = ["Client", "Query builder", "ER diagram", "Fake data", "Kafka/MQ", "Mongo", "Redis"]
_titles = [dtp.tabs.tabText(i) for i in range(dtp.tabs.count())]
check("7 sub-tabs, named: %s" % _titles, _titles == _want)

print("FAILS:", fails or "none")
print("TOTAL " + ("FAIL" if fails else "PASS"))
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
