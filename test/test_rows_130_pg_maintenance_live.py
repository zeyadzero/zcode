"""Row 130 -- VACUUM and ANALYZE run on a REAL PostgreSQL server, not a stub.

The row was reopened because "no server binary on the box" is not the same as "impossible": a
PostgreSQL server runs here as uid 1000 (the pgserver package ships the binaries), so the
maintenance path can be driven for real -- the same code the tree's ANALYZE/VACUUM buttons call.

Run: xvfb-run -a python3 test/test_rows_130_pg_maintenance_live.py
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


import pgserver  # noqa: E402

DATA = "/tmp/pgdata-zc"
srv = pgserver.get_server(DATA)
uri = srv.get_uri()
print("   server: %s" % uri)

from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbstudio  # noqa: E402

cfg = {"name": "live-pg", "type": "PostgreSQL", "host": DATA, "port": 5432,
       "db": "postgres", "user": "postgres"}
b = DBBackend(cfg)
b.connect()
cols, rows, msg = b.execute("SELECT version()")
print("   %s" % (rows[0][0][:40] if rows else msg))
check("130 a real PostgreSQL server answers", "PostgreSQL" in (rows[0][0] if rows else ""), True)

b.execute("CREATE TABLE IF NOT EXISTS zz_probe (id int primary key, name text)")
b.execute("INSERT INTO zz_probe VALUES (1,'zeyad') ON CONFLICT DO NOTHING")
check("130 the probe table exists", b.execute("SELECT count(*) FROM zz_probe")[1][0][0] >= 1, True)

# ANALYZE through the app's own maintenance path
sql, cols, rows, msg = dbstudio.run_maintenance(b, "zz_probe", "analyze")
print("   analyze -> %r  (%s)" % (msg or rows, sql))
check("130 ANALYZE runs on the live server", "error" not in str(msg).lower(), True)
st = b.execute("SELECT last_analyze IS NOT NULL FROM pg_stat_user_tables WHERE relname='zz_probe'")[1]
check("130 and the server recorded it", bool(st and st[0][0]), True)

# VACUUM is the one that failed with "cannot run inside a transaction block"
sql, cols, rows, msg = dbstudio.run_maintenance(b, "zz_probe", "optimize")
print("   vacuum  -> %r  (%s)" % (msg or rows, sql))
check("130 VACUUM runs on the live server", "error" not in str(msg).lower(), True)
check("130 it is not refused for being in a transaction",
      "transaction" not in str(msg).lower(), True)
st = b.execute("SELECT last_vacuum IS NOT NULL FROM pg_stat_user_tables WHERE relname='zz_probe'")[1]
check("130 and the server recorded the vacuum", bool(st and st[0][0]), True)

# the connection is still usable afterwards (autocommit was put back)
cols, rows, msg = b.execute("SELECT 41 + 1")
check("130 the connection still works after both", rows[0][0], 42)

# grants and revokes, the other half of the row, against the same live server
b.execute("DROP ROLE IF EXISTS zz_grantee")
b.execute("CREATE ROLE zz_grantee")
dbstudio.grant_privs(b, "zz_grantee", "SELECT", table="zz_probe")
has = b.execute("SELECT has_table_privilege('zz_grantee','zz_probe','SELECT')")[1]
print("   after grant: has SELECT = %s" % (has[0][0] if has else "?"))
check("130 GRANT SELECT reaches the live server", bool(has and has[0][0]), True)

dbstudio.revoke_privs(b, "zz_grantee", "SELECT", table="zz_probe")
has = b.execute("SELECT has_table_privilege('zz_grantee','zz_probe','SELECT')")[1]
print("   after revoke: has SELECT = %s" % (has[0][0] if has else "?"))
check("130 REVOKE takes it away again", bool(has and not has[0][0]), True)

b.execute("DROP ROLE IF EXISTS zz_grantee")
b.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
