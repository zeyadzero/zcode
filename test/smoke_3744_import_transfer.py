#!/usr/bin/env python3
"""smoke_3744: data studio layer I (3.86.0) - import wizard logic and
cross-connection transfer against REAL servers: SQLite (stdlib), MariaDB
(127.0.0.1:3307, MySQL protocol via bundled pymysql) and PostgreSQL 16 (the
pgserver wheel, unix socket via psycopg2/pg8000 where available).

Start servers first: bash /tmp/srv/start.sh
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
SKIPPED = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbstudio as S  # noqa: E402

tmp = tempfile.mkdtemp()
csvp = os.path.join(tmp, "people.csv")
with open(csvp, "w", encoding="utf-8") as f:
    f.write("id,name,score,note\n1,Ada,9.5,hello\n2,Linus,8,\n3,\"Grace, H\",7.25,\"say \"\"hi\"\"\"\n")
jsonp = os.path.join(tmp, "items.json")
with open(jsonp, "w", encoding="utf-8") as f:
    json.dump([{"sku": "a1", "qty": 3, "meta": {"k": 1}}, {"sku": "b2", "qty": 5}], f)

cols, rows = S.read_source(csvp)
check("csv: header + 3 rows", cols == ["id", "name", "score", "note"] and len(rows) == 3)
check("csv: quoted comma and escaped quotes kept", rows[2][1] == "Grace, H" and rows[2][3] == 'say "hi"')
check("csv: empty cell becomes None", rows[1][3] is None)
t = S.infer_types(cols, rows)
check("types: id INTEGER, score REAL, name TEXT", t["id"] == "INTEGER" and t["score"] == "REAL" and t["name"] == "TEXT")
jc, jr = S.read_source(jsonp)
check("json: columns merged, nested object flattened to text", jc == ["sku", "qty", "meta"] and jr[0][2] == '{"k": 1}')

# ---- SQLite ----
lite = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "a.db")}).connect()
n = S.import_rows(lite, "people", cols, rows)
check("SQLite: imported 3 rows", n == 3)
got = lite.execute("SELECT id, name, score, note FROM people ORDER BY id")[1]
check("SQLite: values + native types round-trip", got[0][0] == 1 and got[0][2] == 9.5 and got[2][1] == "Grace, H" and got[1][3] is None)
try:
    S.import_rows(lite, "people", cols, rows)   # table exists -> CREATE fails
    check("SQLite: importing into an existing table with create=True fails cleanly", False)
except Exception:
    check("SQLite: importing into an existing table with create=True fails cleanly", True)
n2 = S.import_rows(lite, "people", cols, rows, create=False)
check("SQLite: append into existing table (create=False)", n2 == 3 and lite.execute("select count(*) from people")[1][0][0] == 6)
try:
    S.import_rows(lite, "people", ["id", "no_such_col"], [["7", "a"], ["8", "b"]], create=False)
    check("SQLite: failing batch rolls back", False)
except Exception:
    check("SQLite: failing batch rolls back", lite.execute("select count(*) from people")[1][0][0] == 6)
check("SQLite: names with quotes are safe", S.import_rows(lite, 'we"ird', ['a"b'], [["1"]]) == 1)

# ---- MariaDB (MySQL protocol) ----
my = None
try:
    my = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    my.execute("DROP DATABASE IF EXISTS zc_test")
    my.execute("CREATE DATABASE zc_test")
    my.close()
    my = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_test"}, "").connect()
except Exception as e:
    print("MariaDB not reachable:", e)
if my is None:
    # a server that is not running leaves this half unmeasured: say it plainly, do not count
    # it as a failure and do not let the file look fully green either
    SKIPPED.append("MariaDB 127.0.0.1:3307 not reachable - the MariaDB half did not run")
    print("SKIP MariaDB reachable: not running on 127.0.0.1:3307")
if my:
    check("MariaDB: imported 3 rows", S.import_rows(my, "people", cols, rows) == 3)
    got = my.execute("SELECT id, name, score, note FROM people ORDER BY id")[1]
    check("MariaDB: values round-trip", int(got[0][0]) == 1 and float(got[0][2]) == 9.5 and got[2][1] == "Grace, H" and got[1][3] is None)
    check("MariaDB: JSON import", S.import_rows(my, "items", jc, jr) == 2)
    # transfer SQLite -> MariaDB
    check("transfer SQLite->MariaDB 3 rows", S.transfer_table(lite, my, "people", dst_table="people_copy", limit=3) == 3)
    check("transfer result matches", my.execute("select count(*) from people_copy")[1][0][0] == 3)
    my.execute("DROP DATABASE zc_test") if False else None

# ---- PostgreSQL via pgserver (unix socket) ----
pg = None
try:
    import pgserver
    srv = pgserver.get_server(tempfile.mkdtemp())
    import re
    host = re.search(r"host=([^&]+)", srv.get_uri()).group(1)
    try:
        import psycopg2
        db = psycopg2.connect(host=host, user="postgres", dbname="postgres")
    except ImportError:
        import pg8000.dbapi as pg8
        db = pg8.connect(user="postgres", unix_sock=host + "/.s.PGSQL.5432", database="postgres")
    pg = DBBackend({"type": "PostgreSQL"})
    pg._db = db
except Exception as e:
    print("PostgreSQL not reachable:", e)
check("PostgreSQL reachable (pgserver)", pg is not None)
if pg:
    check("PostgreSQL: imported 3 rows", S.import_rows(pg, "people", cols, rows) == 3)
    got = pg.execute("SELECT id, name, score, note FROM people ORDER BY id")[1]
    check("PostgreSQL: values round-trip", got[0][0] == 1 and got[0][2] == 9.5 and got[2][1] == "Grace, H" and got[1][3] is None)
    # count the source instead of assuming 3: the earlier import steps leave more than the
    # first three rows in "people", and a hard-coded 3 measured the test, not the transfer
    _src = (my or lite)
    _n = _src.execute("select count(*) from people")[1][0][0]
    print("   source rows:", _n)
    check("transfer MariaDB->PostgreSQL" if my else "transfer SQLite->PostgreSQL",
          S.transfer_table(_src, pg, "people", dst_table="people_xfer") == _n)
    check("PostgreSQL: transferred rows present", pg.execute("select count(*) from people_xfer")[1][0][0] == _n)
    check("transfer PostgreSQL->SQLite", S.transfer_table(pg, lite, "people_xfer", dst_table="from_pg") == _n
          and lite.execute("select count(*) from from_pg")[1][0][0] == _n)

print()
if FAIL:
    print("FAILURES: %d" % len(FAIL))
    for f in FAIL:
        print(" - " + f)
    sys.exit(1)
print("ALL CHECKS PASSED" + (" | SKIPPED: " + "; ".join(SKIPPED) if SKIPPED else ""))
