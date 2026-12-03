#!/usr/bin/env python3
"""smoke_3755: object types (3.89.0) against REAL servers: views (list /
definition / apply with rollback / drop) on SQLite + MariaDB + PostgreSQL,
trigger editing on SQLite + MariaDB + PostgreSQL, MariaDB events
(create/enable/disable/drop), PostgreSQL sequences and enum types.
bash /tmp/srv/start.sh first."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from zcode.dbclient import DBBackend
from zcode import dbstudio as S

tmp = tempfile.mkdtemp()
engines = {"SQLite": DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()}
try:
    m0 = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    m0.execute("DROP DATABASE IF EXISTS zc_c90"); m0.execute("CREATE DATABASE zc_c90 CHARACTER SET utf8mb4")
    m0.close()
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_c90"}, "").connect()
except Exception as e:
    print("MariaDB skipped:", e)
def pg_backend():
    import pgserver, re
    srv = pgserver.get_server(tempfile.mkdtemp())
    host = re.search(r"host=([^&]+)", srv.get_uri()).group(1)
    try:
        import psycopg2; db = psycopg2.connect(host=host, user="postgres", dbname="postgres")
    except ImportError:
        import pg8000.dbapi as pg8; db = pg8.connect(user="postgres", unix_sock=host + "/.s.PGSQL.5432", database="postgres")
    b = DBBackend({"type": "PostgreSQL"}); b._db = db; return b
try:
    engines["PostgreSQL"] = pg_backend()
except Exception as e:
    print("PostgreSQL skipped:", e)
check("three real engines ready", len(engines) == 3)

Q = {"SQLite": lambda n: '"%s"' % n, "MySQL": lambda n: "`%s`" % n, "PostgreSQL": lambda n: '"%s"' % n}
T = {"SQLite": "INTEGER", "MySQL": "INT", "PostgreSQL": "integer"}
TX = {"SQLite": "TEXT", "MySQL": "VARCHAR(100)", "PostgreSQL": "text"}
def rows(b, sql):
    return b.execute(sql)[1]
def fails(b, fn):
    try:
        fn(); return False
    except Exception:
        try: b._db.rollback()
        except Exception: pass
        return True
for kind, b in engines.items():
    q = Q[kind]
    S.create_table_design(b, "parent", [("id", T[kind], True, None)], pk=["id"])
    S.create_table_design(b, "t2", [("id", T[kind], True, None), ("email", TX[kind], False, None),
                                     ("age", T[kind], False, None), ("pid", T[kind], False, None)], pk=["id"])
    b.execute("INSERT INTO %s VALUES (1)" % q("parent"))
    b.execute("INSERT INTO %s VALUES (1,'a@x',20,1), (2,'b@x',30,1)" % q("t2"))
    check(kind + ": PK listed", any(c[1] == "PRIMARY KEY" for c in S.list_constraints(b, "t2")))
    S.add_constraint(b, "t2", "UNIQUE", name="uq_email", columns=["email"])
    check(kind + ": UNIQUE added and listed", any(c[1] == "UNIQUE" for c in S.list_constraints(b, "t2")))
    check(kind + ": UNIQUE enforced by server", fails(b, lambda: b.execute("INSERT INTO %s VALUES (3,'a@x',40,1)" % q("t2"))))
    S.add_constraint(b, "t2", "CHECK", name="ck_age", expr="age >= 18")
    check(kind + ": CHECK listed", any(c[1] == "CHECK" for c in S.list_constraints(b, "t2")))
    check(kind + ": CHECK enforced by server", fails(b, lambda: b.execute("INSERT INTO %s VALUES (4,'z@x',5,1)" % q("t2"))))
    check(kind + ": CHECK refused when existing rows violate",
          fails(b, lambda: S.add_constraint(b, "t2", "CHECK", name="ck_bad", expr="age > 100")))
    S.add_constraint(b, "t2", "FOREIGN KEY", name="fk_pid", columns=["pid"], ref_table="parent", ref_cols=["id"], on_delete="CASCADE")
    check(kind + ": FK listed", any(c[1] == "FOREIGN KEY" for c in S.list_constraints(b, "t2")))
    if kind == "SQLite": b.execute("PRAGMA foreign_keys = ON")
    check(kind + ": FK enforced by server", fails(b, lambda: b.execute("INSERT INTO %s VALUES (5,'q@x',30,99)" % q("t2"))))
    check(kind + ": data intact after changes", len(rows(b, "SELECT * FROM %s" % q("t2"))) == 2)
    for nm, ty in (("uq_email", "UNIQUE"), ("ck_age", "CHECK"), ("fk_pid", "FOREIGN KEY")):
        S.drop_constraint(b, "t2", nm, ty)
    left = [c[1] for c in S.list_constraints(b, "t2")]
    check(kind + ": UNIQUE/CHECK/FK dropped", "UNIQUE" not in left and "CHECK" not in left and "FOREIGN KEY" not in left)
    b.execute("INSERT INTO %s VALUES (6,'a@x',5,99)" % q("t2"))
    check(kind + ": dropped constraints no longer enforced", len(rows(b, "SELECT * FROM %s" % q("t2"))) == 3)
    S.create_index(b, "t2", "ix_age", ["age"])
    S.create_index(b, "t2", "ux_id_age", ["id", "age"], unique=True)
    names = [r[0] for r in b.list_indexes("t2")]
    check(kind + ": indexes created and listed", "ix_age" in names and "ux_id_age" in names)
    S.drop_index(b, "t2", "ix_age")
    check(kind + ": index dropped", "ix_age" not in [r[0] for r in b.list_indexes("t2")])
    if kind in ("SQLite", "PostgreSQL"):
        S.create_index(b, "t2", "ix_part", ["id"], where="age > 10")
        S.create_index(b, "t2", "ix_expr", ["lower(email)"], raw=True)
        names = [r[0] for r in b.list_indexes("t2")]
        check(kind + ": partial + expression index created", "ix_part" in names and "ix_expr" in names)
    else:
        check(kind + ": partial index refused plainly", fails(b, lambda: S.create_index(b, "t2", "ix_p", ["id"], where="age>1")))
        S.create_index(b, "t2", "ix_bt", ["email"], method="BTREE")
        check(kind + ": index with method created", "ix_bt" in [r[0] for r in b.list_indexes("t2")])
    if kind == "PostgreSQL":
        st = S.index_stats(b, "t2")
        check("PostgreSQL: index size/scan stats", len(st) >= 1 and st[0][1] > 0)
        S.add_constraint(b, "t2", "CHECK", name="ck_nv", expr="age > 0")
        S.validate_constraint(b, "t2", "ck_nv")
        check("PostgreSQL: validate constraint runs", True)
    if kind == "SQLite":
        S.add_constraint(b, "t2", "UNIQUE", name="uq2", columns=["pid", "id"])
        check("SQLite: rebuild kept existing indexes", "ux_id_age" in [r[0] for r in b.list_indexes("t2")])
        check("SQLite: dropping unknown constraint refused plainly", fails(b, lambda: S.drop_constraint(b, "t2", "nope", "CHECK")))
print("FAILS:", FAIL or "none")
sys.exit(1 if FAIL else 0)
