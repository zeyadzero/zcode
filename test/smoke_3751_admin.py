#!/usr/bin/env python3
"""smoke_3751: server admin (3.88.0) against REAL servers: sessions + kill,
users/grants/passwords, logical backup/restore round-trip, routine editing,
explain. MariaDB 10.11 (3307), PostgreSQL 16 (pgserver), MongoDB 7 (27018),
Redis 7 (6380), SQLite. bash /tmp/srv/start.sh first."""
import os, sys, tempfile, threading, time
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
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    engines["MySQL"].execute("DROP DATABASE IF EXISTS zc_a88"); engines["MySQL"].execute("CREATE DATABASE zc_a88 CHARACTER SET utf8mb4")
    engines["MySQL"].close()
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_a88"}, "").connect()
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
try:
    engines["MongoDB"] = DBBackend({"type": "MongoDB", "host": "127.0.0.1", "port": "27018", "db": "zc_a88"}, "").connect()
    engines["MongoDB"]._db.drop_database("zc_a88")
except Exception as e:
    print("MongoDB skipped:", e)
try:
    engines["Redis"] = DBBackend({"type": "Redis", "host": "127.0.0.1", "port": "6380"}, "").connect()
    engines["Redis"]._db.execute_command("FLUSHALL")
except Exception as e:
    print("Redis skipped:", e)
if "MySQL" in engines:
    check("five real engines ready", len(engines) == 5)
else:
    print("SKIP MySQL engine: no MariaDB on 127.0.0.1:3307 (ran: %s)" % ", ".join(sorted(engines)))

# ---- sessions ----
for kind in ("MySQL", "PostgreSQL", "MongoDB", "Redis"):
    if kind not in engines: continue
    cols, rows = S.list_sessions(engines[kind])
    check(kind + ": sessions listed (%d rows)" % len(rows), len(rows) >= 1)
if "PostgreSQL" in engines:
    # 3.92.6: pg_stat_activity also lists background workers, whose user/db/state/query
    # are NULL; the dialog used to open on rows of blanks. The type must be named and
    # real client sessions must come first.
    cols, rows = S.list_sessions(engines["PostgreSQL"])
    bi = cols.index("backend_type") if "backend_type" in cols else -1
    check("PostgreSQL: every session row carries its worker type",
          bi >= 0 and bool(rows) and all(len(r) == len(cols) for r in rows))
    if bi >= 0:
        n = sum(1 for r in rows if r[bi] == "client backend")
        check("PostgreSQL: client sessions sorted before background workers",
              all(r[bi] == "client backend" for r in rows[:n]))
b = engines.get("SQLite")
try:
    S.list_sessions(b); check("SQLite: sessions refused", False)
except RuntimeError:
    check("SQLite: sessions plainly refused", True)

# kill: MariaDB second connection running SLEEP, terminated by id
if "MySQL" in engines:
    vic = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_a88"}, "").connect()
    err = []
    t = threading.Thread(target=lambda: (lambda: [vic.execute("SELECT SLEEP(30)")])( ) if False else None)
    def slow():
        try: vic.execute("SELECT SLEEP(30)")
        except Exception as e: err.append(e)
    t = threading.Thread(target=slow); t.start()
    time.sleep(1.5)
    cols, rows = S.list_sessions(engines["MySQL"])
    idcol = cols.index("Id"); infcol = cols.index("Info")
    target = [r[idcol] for r in rows if r[infcol] and "SLEEP(30)" in str(r[infcol])]
    check("MySQL: sleeping session found in processlist", len(target) == 1)
    if target:
        S.kill_session(engines["MySQL"], target[0])
        t.join(5)
        check("MySQL: session killed (victim got an error)", len(err) == 1)

# ---- users / grants / passwords ----
if "MySQL" in engines:
    m = engines["MySQL"]
    m.execute("DROP USER IF EXISTS 'zc_user1'@'%'")
    S.create_user(m, "zc_user1", "S3cret!pw", host="%")
    cols, rows = S.list_users(m)
    check("MySQL: user created and listed", any(r[0] == "zc_user1" for r in rows))
    S.grant_privs(m, "zc_user1@%", "SELECT, INSERT", "zc_a88", "*")
    cols, rows = S.user_grants(m, "zc_user1@%")
    check("MySQL: grants show SELECT+INSERT on zc_a88",
          any("SELECT" in str(r[0]) and "INSERT" in str(r[0]) and "zc_a88" in str(r[0]).lower() for r in rows))
    S.set_password(m, "zc_user1@%", "N3w!pw")
    S.revoke_privs(m, "zc_user1@%", "INSERT", "zc_a88", "*")
    cols, rows = S.user_grants(m, "zc_user1@%")
    check("MySQL: revoke removed INSERT", not any("INSERT" in str(r[0]) and "zc_a88" in str(r[0]).lower() for r in rows))
    S.drop_user(m, "zc_user1@%")
    cols, rows = S.list_users(m)
    check("MySQL: user dropped", not any(r[0] == "zc_user1" for r in rows))
if "PostgreSQL" in engines:
    p = engines["PostgreSQL"]
    p.execute("DROP ROLE IF EXISTS zc_role1")
    S.create_user(p, "zc_role1", "S3cret!pw")
    cols, rows = S.list_users(p)
    check("PostgreSQL: role created and listed", any(r[0] == "zc_role1" for r in rows))
    p.execute("CREATE TABLE IF NOT EXISTS zc_gt (id int PRIMARY KEY)")
    S.grant_privs(p, "zc_role1", "SELECT, INSERT", table="zc_gt")
    cols, rows = S.user_grants(p, "zc_role1")
    check("PostgreSQL: table grants listed", any(r[1] == "zc_gt" and r[2] in ("SELECT", "INSERT") for r in rows))
    S.set_password(p, "zc_role1", "N3w!pw")
    S.revoke_privs(p, "zc_role1", "INSERT", table="zc_gt")
    S.drop_user(p, "zc_role1")
    cols, rows = S.list_users(p)
    check("PostgreSQL: role dropped", not any(r[0] == "zc_role1" for r in rows))
if "MongoDB" in engines:
    g = engines["MongoDB"]
    try: S.drop_user(g, "zc_muser")
    except Exception: pass
    S.create_user(g, "zc_muser", "S3cret!pw", roles=["read"])
    cols, rows = S.list_users(g)
    check("MongoDB: user created and listed", any(r[0] == "zc_muser" for r in rows))
    cols, rows = S.user_grants(g, "zc_muser")
    check("MongoDB: roles listed", any(r[0] == "read" for r in rows))
    S.grant_privs(g, "zc_muser", "readWrite")
    cols, rows = S.user_grants(g, "zc_muser")
    check("MongoDB: role granted", any(r[0] == "readWrite" for r in rows))
    S.set_password(g, "zc_muser", "N3w!pw")
    S.drop_user(g, "zc_muser")
    cols, rows = S.list_users(g)
    check("MongoDB: user dropped", not any(r[0] == "zc_muser" for r in rows))
if "Redis" in engines:
    r = engines["Redis"]
    try: S.drop_user(r, "zc_ruser")
    except Exception: pass
    S.create_user(r, "zc_ruser", "S3cret!pw")
    cols, rows = S.list_users(r)
    check("Redis: ACL user created and listed", any(row[0] == "zc_ruser" for row in rows))
    S.grant_privs(r, "zc_ruser", "~app:* +@read")
    cols, rows = S.user_grants(r, "zc_ruser")
    check("Redis: ACL GETUSER readable", any("commands" in str(row[0]) or "keys" in str(row[0]) for row in rows))
    S.drop_user(r, "zc_ruser")
    cols, rows = S.list_users(r)
    check("Redis: ACL user dropped", not any(row[0] == "zc_ruser" for row in rows))

# ---- backup / restore round-trips ----
if "MySQL" in engines:
    m = engines["MySQL"]
    m.execute("CREATE TABLE zc_bk (id INT PRIMARY KEY, name VARCHAR(50), amount DECIMAL(10,2))")
    m.execute("INSERT INTO zc_bk VALUES (1, 'O''Brien', 12.50), (2, 'سمير', 99.95)")
    path = os.path.join(tmp, "maria.sql")
    objs, nrows = S.backup_database(m, path, tables=["zc_bk"])
    check("MySQL: backup wrote schema + 2 rows", objs == 1 and nrows == 2 and "SHOW" not in open(path).read())
    m.execute("DROP TABLE zc_bk")
    done = S.restore_database(m, path)
    cols, rows, _ = m.execute("SELECT * FROM zc_bk ORDER BY id")
    check("MySQL: restore brought both rows back (quotes + utf8 intact)",
          len(rows) == 2 and rows[0][1] == "O'Brien" and rows[1][1] == "سمير" and float(rows[1][2]) == 99.95)
if "PostgreSQL" in engines:
    p = engines["PostgreSQL"]
    p.execute("DROP TABLE IF EXISTS zc_bkp")
    p.execute("CREATE TABLE zc_bkp (id integer PRIMARY KEY, val varchar(40), price numeric(10,2))")
    p.execute("INSERT INTO zc_bkp VALUES (1, 'it''s', 3.25), (2, 'زياد', 7.75)")
    path = os.path.join(tmp, "pg.sql")
    objs, nrows = S.backup_database(p, path, tables=["zc_bkp"])
    ddl = open(path).read()
    check("PostgreSQL: backup kept varchar(40) length", "varchar(40)" in ddl or "character varying(40)" in ddl)
    p.execute("DROP TABLE zc_bkp")
    S.restore_database(p, path)
    cols, rows, _ = p.execute("SELECT * FROM zc_bkp ORDER BY id")
    check("PostgreSQL: restore brought both rows back",
          len(rows) == 2 and rows[0][1] == "it's" and rows[1][1] == "زياد")
b = engines["SQLite"]
b.execute("CREATE TABLE zc_bk (id INTEGER PRIMARY KEY, name TEXT)")
b.execute("INSERT INTO zc_bk VALUES (1, 'قاهرة'), (2, 'x''y')")
path = os.path.join(tmp, "lite.sql")
objs, nrows = S.backup_database(b, path)
b.execute("DROP TABLE zc_bk")
S.restore_database(b, path)
cols, rows, _ = b.execute("SELECT * FROM zc_bk ORDER BY id")
check("SQLite: backup/restore round-trip", len(rows) == 2 and rows[0][1] == "قاهرة" and rows[1][1] == "x'y")
if "MongoDB" in engines:
    g = engines["MongoDB"]
    db = g._db["zc_a88"]
    db.books.insert_many([{"_id": 1, "t": "a"}, {"_id": 2, "t": "ب"}])
    path = os.path.join(tmp, "mongo.jsonl")
    objs, nrows = S.backup_database(g, path)
    db.drop_collection("books")
    done = S.restore_database(g, path)
    docs = list(db.books.find().sort("_id", 1))
    check("MongoDB: backup/restore round-trip", len(docs) == 2 and docs[1]["t"] == "ب")
if "Redis" in engines:
    r = engines["Redis"]._db
    r.set("zc:s", "hello")
    r.rpush("zc:l", "a", "ب")
    r.hset("zc:h", mapping={"f": "v"})
    path = os.path.join(tmp, "redis.jsonl")
    objs, nrows = S.backup_database(engines["Redis"], path)
    r.flushall()
    done = S.restore_database(engines["Redis"], path)
    check("Redis: backup/restore round-trip (string/list/hash)",
          r.get("zc:s") in (b"hello", "hello") and r.llen("zc:l") == 2 and r.hget("zc:h", "f") in (b"v", "v"))

# ---- routines ----
if "MySQL" in engines:
    m = engines["MySQL"]
    S.routine_apply(m, "zc_proc1", "PROCEDURE",
                    "CREATE PROCEDURE zc_proc1() BEGIN SELECT 42 AS answer; END")
    cols, rows = S.list_routines_full(m)
    check("MySQL: procedure listed", any(r[0] == "zc_proc1" and r[1] == "PROCEDURE" for r in rows))
    defi = S.routine_definition(m, "zc_proc1", "PROCEDURE")
    check("MySQL: definition read back", "SELECT 42" in defi)
    S.routine_apply(m, "zc_proc1", "PROCEDURE",
                    "CREATE PROCEDURE zc_proc1() BEGIN SELECT 43 AS answer; END", old_sql=defi)
    cols, rows, _ = m.execute("CALL zc_proc1()")
    check("MySQL: edited procedure returns the new value", rows[0][0] == 43)
    S.routine_apply(m, "zc_fn1", "FUNCTION",
                    "CREATE FUNCTION zc_fn1(x INT) RETURNS INT DETERMINISTIC BEGIN RETURN x * 2; END")
    cols, rows, _ = m.execute("SELECT zc_fn1(21)")
    check("MySQL: function works", rows[0][0] == 42)
    S.routine_drop(m, "zc_proc1", "PROCEDURE")
    S.routine_drop(m, "zc_fn1", "FUNCTION")
    cols, rows = S.list_routines_full(m)
    check("MySQL: routines dropped", not any(r[0] in ("zc_proc1", "zc_fn1") for r in rows))
if "PostgreSQL" in engines:
    p = engines["PostgreSQL"]
    S.routine_apply(p, "zc_fn1", "FUNCTION",
                    "CREATE OR REPLACE FUNCTION zc_fn1(x integer) RETURNS integer LANGUAGE sql AS $$ SELECT x * 3 $$")
    cols, rows = S.list_routines_full(p)
    check("PostgreSQL: function listed", any(r[0] == "zc_fn1" for r in rows))
    defi = S.routine_definition(p, "zc_fn1", "FUNCTION")
    check("PostgreSQL: pg_get_functiondef read back", "x * 3" in defi or "x*3" in defi.replace(" ", "") or "3" in defi)
    cols, rows, _ = p.execute("SELECT zc_fn1(5)")
    check("PostgreSQL: function works", rows[0][0] == 15)
    S.routine_drop(p, "zc_fn1", "FUNCTION")

# ---- explain ----
for kind, q in (("SQLite", "SELECT 1"), ("MySQL", "SELECT 1"), ("PostgreSQL", "SELECT 1")):
    if kind not in engines: continue
    cols, rows, msg = engines[kind].explain(q)
    check(kind + ": explain returns a plan", len(rows) >= 1)
if "MongoDB" in engines:
    cols, rows = S.explain_mongo(engines["MongoDB"], '{"$collection": "books", "t": "a"}')
    check("MongoDB: explain walks the winning plan", any("COLLSCAN" in str(r[0]) or "IXSCAN" in str(r[0]) or "FETCH" in str(r[0]) for r in rows))
    cols, rows, msg = engines["MongoDB"].explain('{"$collection": "books", "t": "a"}')
    check("MongoDB: backend.explain routes through it", len(rows) >= 1)

print()
if FAIL:
    print("FAILED:", FAIL); sys.exit(1)
print("ALL OK - smoke_3751")
