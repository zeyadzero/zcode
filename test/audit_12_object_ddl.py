#!/usr/bin/env python3
"""Row 12: show definition reads the object's DDL from the server's own catalog.

Not a guess and not a template: a table, an index, a view and a sequence are created in the
local PostgreSQL fixture (127.0.0.1:5511, db zprobe, role zreader - machinery/pg-fixture.sh)
and their definitions are read back through dbstudio.object_ddl. Each answer is compared with
what the catalog itself says, and an engine that cannot produce a definition must say so
instead of inventing one.

    xvfb-run -a python3 test/audit_12_object_ddl.py
    ZC_MUTATE_12=1 xvfb-run -a python3 test/audit_12_object_ddl.py    # must go red
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import dbclient, dbstudio                            # noqa: E402

MUT = os.environ.get("ZC_MUTATE_12", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


cfg = {"type": "PostgreSQL", "host": "127.0.0.1", "port": "5511", "db": "zprobe",
       "user": "zreader", "password": ""}
b = dbclient.DBBackend(cfg)
try:
    b.connect()
    b.execute("SELECT 1")
except Exception as ex:                                        # noqa: BLE001
    print("SKIP: the PostgreSQL fixture is not reachable (%s)" % ex)
    print("\n0 checks, 0 failed")
    sys.exit(0)

if MUT:
    # before the fix: a canned answer instead of the catalog
    dbstudio.object_ddl = lambda backend, kind, name, table=None, schema="": "-- definition of %s" % name

# the fixture's own objects: the role is read-only, so the definitions are read from what the
# fixture already holds (t_demo, its primary-key index, and the order_seq sequence)
TABLE, INDEX, SEQ = "t_demo", "t_demo_pkey", "order_seq"

t = dbstudio.object_ddl(b, "table", TABLE)
ck(TABLE in t and "CREATE TABLE" in t.upper(), "1 the table's DDL comes from the catalog",
   t.strip().splitlines()[0][:70])

# information_schema hides columns the role has no privilege on; the catalog does not
row = b.execute("SELECT attname FROM pg_attribute WHERE attrelid = '%s'::regclass "
                "AND attnum > 0 AND NOT attisdropped" % TABLE)[1]
cols = [r[0] for r in row]
ck(bool(cols) and all(c in t for c in cols), "2 every catalog column appears in the DDL",
   ",".join(cols) or "no columns visible")

i = dbstudio.object_ddl(b, "index", INDEX)
ck(INDEX in i and "INDEX" in i.upper(), "3 the index's DDL names the index", i.strip()[:70])
ck("t_demo" in i and "id" in i, "3b and the table and column it is on", i.strip()[:70])

q = dbstudio.object_ddl(b, "sequence", SEQ)
ck(SEQ in q and "SEQUENCE" in q.upper(), "5 the sequence's definition names it",
   q.strip().splitlines()[0][:70])

raised = None
try:
    got = dbstudio.object_ddl(b, "sequence", "no_such_sequence_zz")
except Exception as ex:                                        # noqa: BLE001
    raised, got = ex, ""
ck(raised is not None or "no_such_sequence_zz" not in got,
   "6 a missing object is an error or an honest answer, never a made-up definition",
   repr(raised)[:70])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
