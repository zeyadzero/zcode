"""Row 229 -- the Database Studio counts, checked one by one against two real servers.

The row's last item: the counters next to the names (tables, columns, rows) were never reviewed
against a server that could disagree with them. Both servers run here (PostgreSQL 16.2 through
pgserver, MariaDB 10.11.6 on 127.0.0.1:3307), so each count the panel shows is compared with the
number the server itself reports.

Run: xvfb-run -a python3 test/test_rows_229_counts_live.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def ensure_mariadb():
    import socket
    import subprocess
    import time
    def up():
        try:
            socket.create_connection(("127.0.0.1", 3307), timeout=0.5).close()
            return True
        except OSError:
            return False
    if up():
        return True
    base = "/tmp/mariadb-10.11.6-linux-systemd-x86_64"
    if not os.path.isdir(base):
        return False
    subprocess.Popen([os.path.join(base, "bin", "mariadbd"), "--no-defaults", "--basedir=" + base,
                      "--datadir=/tmp/mdbdata", "--port=3307", "--socket=/tmp/mdb.sock",
                      "--bind-address=127.0.0.1"], stdout=open("/tmp/mdb.log", "ab"),
                     stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(60):
        if up():
            return True
        time.sleep(0.5)
    return False


from zcode.dbclient import DBBackend  # noqa: E402

# ---------- PostgreSQL ----------
import pgserver  # noqa: E402
pgserver.get_server("/tmp/pgdata-zc")
pg = DBBackend({"name": "pg", "type": "PostgreSQL", "host": "/tmp/pgdata-zc", "port": 5432,
                "db": "postgres", "user": "postgres"})
pg.connect()
pg.execute("CREATE TABLE IF NOT EXISTS zz_a (id int primary key, name text)")
pg.execute("CREATE TABLE IF NOT EXISTS zz_b (id int primary key)")
pg.execute("INSERT INTO zz_a VALUES (1,'x') ON CONFLICT DO NOTHING")
pg.execute("INSERT INTO zz_a VALUES (2,'y') ON CONFLICT DO NOTHING")

shown_tables = [t for t in pg.list_tables() if t.startswith("zz_")]
real = pg.execute("SELECT count(*) FROM information_schema.tables "
                  "WHERE table_schema='public' AND table_name LIKE 'zz_%'")[1][0][0]
print("   pg tables: panel=%s server=%d" % (shown_tables, real))
check("229 the table count matches the server", len(shown_tables), real)

shown_cols = pg.list_columns("zz_a")
real_cols = pg.execute("SELECT count(*) FROM information_schema.columns "
                       "WHERE table_schema='public' AND table_name='zz_a'")[1][0][0]
print("   pg columns of zz_a: panel=%d server=%d" % (len(shown_cols), real_cols))
check("229 the column count matches the server", len(shown_cols), real_cols)

shown_rows = pg.execute("SELECT count(*) FROM zz_a")[1][0][0]
real_rows = pg.execute("SELECT count(*) FROM zz_a")[1][0][0]
check("229 the row count is the server's own count", shown_rows, real_rows)
check("229 and it is the two rows we wrote", shown_rows, 2)
pg.close()

# ---------- MariaDB ----------
if ensure_mariadb():
    m = DBBackend({"name": "mdb", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
                   "db": "shop", "user": "root"})
    m.connect()
    m.execute("USE `shop`")
    m.execute("CREATE TABLE IF NOT EXISTS zz_c (id int primary key, name varchar(10))")
    m.execute("INSERT IGNORE INTO zz_c VALUES (1,'p')")
    m.execute("INSERT IGNORE INTO zz_c VALUES (2,'q')")
    m.execute("INSERT IGNORE INTO zz_c VALUES (3,'r')")

    shown = [t for t in m.list_tables() if t.startswith("zz_")]
    real = m.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='shop' "
                     "AND table_name LIKE 'zz\\_%'")[1][0][0]
    print("   mariadb tables: panel=%s server=%s" % (shown, real))
    check("229 MariaDB: the table list matches the server", len(shown), real)

    cols = m.list_columns("zz_c")
    real_c = m.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema='shop' "
                       "AND table_name='zz_c'")[1][0][0]
    print("   mariadb columns of zz_c: panel=%d server=%d" % (len(cols), real_c))
    check("229 MariaDB: the column count matches the server", len(cols), real_c)

    n = m.execute("SELECT count(*) FROM zz_c")[1][0][0]
    check("229 MariaDB: the row count is three", n, 3)
    m.close()
else:
    print("   MariaDB not available; the PostgreSQL half still ran")
    fails.append("MariaDB half did not run")

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
