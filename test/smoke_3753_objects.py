#!/usr/bin/env python3
"""smoke_3753: object types (3.89.0) against REAL servers: views (list /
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
    m0.execute("DROP DATABASE IF EXISTS zc_o89"); m0.execute("CREATE DATABASE zc_o89 CHARACTER SET utf8mb4")
    m0.close()
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_o89"}, "").connect()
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
if "MySQL" in engines:
    check("three real engines ready", len(engines) == 3)
else:
    print("SKIP MySQL engine: no MariaDB on 127.0.0.1:3307 (ran: %s)" % ", ".join(sorted(engines)))

T = {"SQLite": "INTEGER", "MySQL": "INT", "PostgreSQL": "integer"}
TX = {"SQLite": "TEXT", "MySQL": "VARCHAR(100)", "PostgreSQL": "text"}
for kind, b in engines.items():
    S.create_table_design(b, "t1", [("id", T[kind], True, None), ("name", TX[kind], False, None)], pk=["id"])
    b.execute("INSERT INTO %s VALUES (1, 'a'), (2, 'b'), (3, 'c')" % ({"SQLite": '"t1"', "MySQL": "`t1`", "PostgreSQL": '"t1"'}[kind]))

# ---- views ----
for kind, b in engines.items():
    S.view_apply(b, "v1", "CREATE VIEW %s AS SELECT id, name FROM t1 WHERE id >= 2" %
                 {"SQLite": '"v1"', "MySQL": "`v1`", "PostgreSQL": '"v1"'}[kind])
    cols, rows = S.list_views(b)
    check(kind + ": view created and listed", any(r[0] == "v1" for r in rows))
    defi = S.view_definition(b, "v1")
    check(kind + ": definition read back", ">= 2" in defi)
    old = defi
    try:
        S.view_apply(b, "v1", "CREATE VIEW v1 AS SELECT FROM broken", old_sql=old)
        check(kind + ": broken edit refused", False)
    except Exception:
        cols, rows, _ = b.execute("SELECT * FROM %s" % {"SQLite": '"v1"', "MySQL": "`v1`", "PostgreSQL": '"v1"'}[kind])
        check(kind + ": failed apply kept the old view working", len(rows) == 2)
    S.view_apply(b, "v1", "CREATE VIEW %s AS SELECT id FROM t1 WHERE id >= 3" %
                 {"SQLite": '"v1"', "MySQL": "`v1`", "PostgreSQL": '"v1"'}[kind], old_sql=old)
    cols, rows, _ = b.execute("SELECT * FROM %s" % {"SQLite": '"v1"', "MySQL": "`v1`", "PostgreSQL": '"v1"'}[kind])
    check(kind + ": edited view returns the new rowset", len(rows) == 1 and rows[0][0] == 3)
    S.view_drop(b, "v1")
    cols, rows = S.list_views(b)
    check(kind + ": view dropped", not any(r[0] == "v1" for r in rows))

# ---- triggers ----
TRG = {
 "SQLite": 'CREATE TRIGGER trg1 AFTER INSERT ON t1 BEGIN UPDATE t1 SET name = name || "!" WHERE id = NEW.id; END',
 "MySQL": 'CREATE TRIGGER trg1 BEFORE INSERT ON t1 FOR EACH ROW SET NEW.name = CONCAT(NEW.name, "!")',
 "PostgreSQL": None,
}
for kind in ("SQLite", "MySQL"):
    if kind not in engines:
        print("SKIP %s triggers: no server for it here" % kind)
        continue
    b = engines[kind]
    S.trigger_apply(b, "trg1", TRG[kind])
    defi = S.trigger_full_definition(b, "trg1")
    check(kind + ": trigger definition read back", "trg1" in defi)
    b.execute("INSERT INTO %s VALUES (10, 'x')" % ("\"t1\"" if kind == "SQLite" else "`t1`"))
    cols, rows, _ = b.execute("SELECT name FROM %s WHERE id = 10" % ("\"t1\"" if kind == "SQLite" else "`t1`"))
    check(kind + ": trigger fired", rows[0][0] == "x!")
    S.trigger_apply(b, "trg1", TRG[kind].replace('"!"', "'!!'").replace("'!'", "'!!'"), old_sql=defi)
    b.execute("INSERT INTO %s VALUES (11, 'y')" % ("\"t1\"" if kind == "SQLite" else "`t1`"))
    cols, rows, _ = b.execute("SELECT name FROM %s WHERE id = 11" % ("\"t1\"" if kind == "SQLite" else "`t1`"))
    check(kind + ": edited trigger fired with new body", rows[0][0] == "y!!")
p = engines["PostgreSQL"]
p.execute("CREATE OR REPLACE FUNCTION trg_fn() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN NEW.name := NEW.name || '!'; RETURN NEW; END; $$")
S.trigger_apply(p, "trg1", "CREATE TRIGGER trg1 BEFORE INSERT ON t1 FOR EACH ROW EXECUTE FUNCTION trg_fn()")
defi = S.trigger_full_definition(p, "trg1")
check("PostgreSQL: trigger definition read back (pg_get_triggerdef)", "trg1" in defi and "EXECUTE FUNCTION" in defi)
p.execute("INSERT INTO t1 VALUES (10, 'x')")
cols, rows, _ = p.execute("SELECT name FROM t1 WHERE id = 10")
check("PostgreSQL: trigger fired", rows[0][0] == "x!")

# ---- MariaDB events ----
m = engines.get("MySQL")
if m is None:
    print("SKIP MariaDB events: no server on 127.0.0.1:3307")
else:
    # ---- MariaDB events ----
    m.execute("SET GLOBAL event_scheduler = ON")
    S.event_apply(m, "ev1", "CREATE EVENT ev1 ON SCHEDULE EVERY 1 HOUR DO UPDATE t1 SET name = name WHERE id = -1")
    cols, rows = S.list_events(m)
    check("MySQL: event listed", any(r[0] == "ev1" and r[1] == "ENABLED" for r in rows))
    defi = S.event_definition(m, "ev1")
    check("MySQL: event definition read back", "ev1" in defi and "EVERY 1 HOUR" in defi)
    S.event_set_status(m, "ev1", enable=False)
    cols, rows = S.list_events(m)
    check("MySQL: event disabled", any(r[0] == "ev1" and r[1] == "DISABLED" for r in rows))
    S.event_set_status(m, "ev1", enable=True)
    S.event_apply(m, "ev1", "CREATE EVENT ev1 ON SCHEDULE EVERY 2 HOUR DO UPDATE t1 SET name = name WHERE id = -1", old_sql=defi)
    defi = S.event_definition(m, "ev1")
    check("MySQL: event edited (2 HOUR)", "2 HOUR" in defi)
    S.event_drop(m, "ev1")
    cols, rows = S.list_events(m)
    check("MySQL: event dropped", not any(r[0] == "ev1" for r in rows))



# ---- PostgreSQL sequences + types ----
S.create_sequence(p, "seq1", start=100, increment=5)
cols, rows = S.list_sequences(p)
check("PostgreSQL: sequence listed with start/increment", any(r[0] == "seq1" and int(r[2]) == 100 and int(r[5]) == 5 for r in rows))
v = S.sequence_value(p, "seq1")
check("PostgreSQL: nextval starts at 100", v == 100)
S.sequence_restart(p, "seq1", 500)
v = S.sequence_value(p, "seq1")
check("PostgreSQL: restart took effect", v == 500)
S.drop_sequence(p, "seq1")
cols, rows = S.list_sequences(p)
check("PostgreSQL: sequence dropped", not any(r[0] == "seq1" for r in rows))
S.create_enum_type(p, "mood", ["سعيد", "حزين", "ok"])
cols, rows = S.list_types(p)
check("PostgreSQL: enum type listed with labels", any(r[0] == "mood" and "سعيد" in (r[2] or "") for r in rows))
p.execute("CREATE TABLE mood_t (id integer PRIMARY KEY, m mood)")
p.execute("INSERT INTO mood_t VALUES (1, 'سعيد')")
cols, rows, _ = p.execute("SELECT m FROM mood_t")
check("PostgreSQL: enum value stored and read (utf8)", rows[0][0] == "سعيد")
try:
    S.drop_type(p, "mood")
    check("PostgreSQL: dropping a type in use is refused", False)
except Exception:
    check("PostgreSQL: dropping a type in use is honestly refused", True)
p.execute("DROP TABLE mood_t")
S.drop_type(p, "mood")
cols, rows = S.list_types(p)
check("PostgreSQL: type dropped after the table", not any(r[0] == "mood" for r in rows))

# ---- plain refusals where the engine can't ----
for fn, arg in ((S.list_events, None), (S.list_sequences, None), (S.list_types, None)):
    try:
        fn(engines["SQLite"]); check("SQLite plainly refuses " + fn.__name__, False)
    except RuntimeError:
        check("SQLite plainly refuses " + fn.__name__, True)

print()
if FAIL:
    print("FAILED:", FAIL); sys.exit(1)
print("ALL OK - smoke_3753")
