"""Row 6: the fake data generator writes rows a real table accepts, in one transaction.

generate_inserts_sql builds plain INSERTs; the run has to put them in a real table and either take
all of them or none. This executes the generated SQL against a real SQLite database inside one
transaction, checks the row count, checks a failure rolls the whole batch back, and checks the same
seed gives the same data.
"""
import os, sqlite3, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_006_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.datapanel import generate_inserts_sql, fake_value
import random

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

cols = [("id", "int"), ("name", "text"), ("price", "float"), ("when", "date"), ("live", "bool")]
sql = generate_inserts_sql("shop", cols, 25)
ck(sql.count("INSERT INTO") == 25, "25 rows are generated for 25", sql.count("INSERT INTO"))
ck('INSERT INTO "shop"' in sql and '"name"' in sql, "the table and the columns are quoted into it", sql.splitlines()[0][:70])

db = sqlite3.connect(":memory:")
db.execute('CREATE TABLE shop (id INTEGER, name TEXT, price REAL, "when" TEXT, live INTEGER)')
# one transaction: every statement or none
try:
    db.execute("BEGIN")
    db.executescript("")           # keep the transaction open
    for line in sql.strip().splitlines():
        db.execute(line)
    db.commit()
except Exception as e:
    db.rollback()
    ck(False, "the generated SQL runs against a real table", e)
count = db.execute("SELECT count(*) FROM shop").fetchone()[0]
ck(count == 25, "and puts exactly 25 rows in the table", count)

# a batch with one bad row takes nothing: the same transaction shape
sql_bad = sql + "\nINSERT INTO no_such_table (id) VALUES (1);\n"
db.execute("DELETE FROM shop")
db.commit()                      # an empty table before the bad batch, so the count is the batch's
try:
    db.execute("BEGIN")
    for line in sql_bad.strip().splitlines():
        db.execute(line)
    db.commit()
except Exception:
    db.rollback()
count = db.execute("SELECT count(*) FROM shop").fetchone()[0]
ck(count == 0, "one failing statement rolls the whole batch back", count)

# the same seed is the same data, a different seed is not
a = generate_inserts_sql("shop", cols, 5, seed=7)
b = generate_inserts_sql("shop", cols, 5, seed=7)
c = generate_inserts_sql("shop", cols, 5, seed=8)
ck(a == b, "the same seed gives the same rows", "")
ck(a != c, "and a different seed gives different rows", "")

# foreign keys cycle over the real parent keys, so every child points at a row that exists
fk = generate_inserts_sql("child", [("parent_id", "int")], 5, overrides={"parent_id": [1, 2]})
ids = [int(l.split("VALUES (")[1].rstrip(");")) for l in fk.strip().splitlines()]
ck(ids == [1, 2, 1, 2, 1], "a foreign key cycles over the parent keys that exist", ids)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
