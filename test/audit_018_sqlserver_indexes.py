"""Row 18: the SQL Server index reader, on a real SQL Server (19 Dec).

The row was blocked because there was no SQL Server on the machine. One runs locally now
(SQL Server 2022 16.0.4315.2, inside ~/debian-root), so the reader is driven against it:
create a table and an index through the app's own backend, ask the app for the indexes,
and compare that list with what the server's own catalog says.

    sh /workspace/shoot-env/mssql-up.sh &     # or the runner used by the builder
    python3 test/audit_018_sqlserver_indexes.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode.dbclient import DBBackend                                # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


CFG = dict(name="zc018", type="SQL Server", kind="SQL Server", host="127.0.0.1",
           port="1433", user="sa", password=os.environ.get("MSSQL_SA_PASSWORD", "Zc0deLocal2026x"),
           db="zc018")

# the database the test works in, made through the same backend
m = DBBackend(dict(CFG, db="master"), CFG["password"]).connect()
if not m.execute("SELECT DB_ID('zc018')")[1][0][0]:
    m.execute("CREATE DATABASE zc018")   # pytds refuses this inside a transaction, so ask first
m.close()
b = DBBackend(CFG, CFG["password"]).connect()
ck(b is not None and b.kind == "SQL Server", "the app's own backend connected to SQL Server")

b.execute("IF OBJECT_ID('dbo.zz_idx','U') IS NOT NULL DROP TABLE dbo.zz_idx")
b.execute("CREATE TABLE dbo.zz_idx(id int NOT NULL, name nvarchar(50), tag nvarchar(20))")
b.execute("CREATE UNIQUE INDEX zz_idx_name ON dbo.zz_idx(name)")
b.execute("CREATE INDEX zz_idx_tag ON dbo.zz_idx(tag)")
b.execute("INSERT INTO dbo.zz_idx VALUES (1,'one','a'),(2,'two','b')")

got = b.list_indexes("dbo.zz_idx")
names = sorted(r[0] for r in got)
ck("zz_idx_name" in names, "the unique index the test created is read back", str(names))
ck("zz_idx_tag" in names, "and the plain one", str(names))

detail = {r[0]: (r[1], r[2]) for r in got}
ck(detail.get("zz_idx_name", ("", False))[0] == "name",
   "the index's column is the one it was built on", str(detail.get("zz_idx_name")))
ck(detail.get("zz_idx_name", ("", False))[1] is True,
   "and the reader says it is unique", str(detail.get("zz_idx_name")))
ck(detail.get("zz_idx_tag", ("", True))[1] is False,
   "while the plain index is not", str(detail.get("zz_idx_tag")))

# the server's own catalog, read straight, has to agree
want = b.execute(
    "SELECT i.name, STRING_AGG(c.name, ', ') FROM sys.indexes i "
    "JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id "
    "JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id "
    "WHERE i.object_id=OBJECT_ID('dbo.zz_idx') AND i.name IS NOT NULL GROUP BY i.name")[1]
ck(sorted(r[0] for r in want) == names,
   "the list matches the server's own sys.indexes", "%s vs %s" % (sorted(r[0] for r in want), names))

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
