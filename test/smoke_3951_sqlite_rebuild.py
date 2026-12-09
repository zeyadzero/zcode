#!/usr/bin/env python3
"""smoke_3951: adding a constraint on SQLite (row 224). SQLite has no ALTER for
constraints, so the table is rebuilt: the exact statements are produced first
(so they can be previewed), then run as one unit with foreign keys off.
Checks the rows, the new constraint, the index and the trigger all survive, and
that a rebuild that fails leaves the old table exactly as it was."""
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["ZCODE_MIGRATE_PREVIEW"] = "off"   # no modal dialog: run the same statements
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond, detail=""):
    print(("ok  " if cond else "FAIL") + " " + name + ((" :: " + detail) if (detail and not cond) else ""))
    if not cond:
        FAIL.append(name)


from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbmigrate  # noqa: E402

tmp = tempfile.mkdtemp()
b = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()
db = b._db


def rows(sql):
    return b.execute(sql)[1]


db.executescript("""
CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT, n INT);
CREATE INDEX t_code_idx ON t (code);
CREATE TABLE audit (id INTEGER PRIMARY KEY, note TEXT);
CREATE TRIGGER t_after_ins AFTER INSERT ON t BEGIN INSERT INTO audit(note) VALUES ('ins ' || new.code); END;
INSERT INTO t (code, n) VALUES ('a', 1), ('b', 2), ('c', 3);
""")
before = rows("SELECT id, code, n FROM t ORDER BY id")

st = dbmigrate.sql_add_constraint(b, "t", "UNIQUE", name="t_code_uq", columns=["code"])
check("the statements are a table rebuild", dbmigrate.is_sqlite_rebuild(st), str(st)[:200])
check("the rebuild text can be previewed (CREATE + INSERT + DROP + RENAME)",
      any(s.startswith("CREATE TABLE") and "__zc_new" in s for s in st) and
      any(s.startswith("INSERT INTO") for s in st) and
      any(s.startswith("DROP TABLE") for s in st) and
      any(s.startswith("ALTER TABLE") and "RENAME TO" in s for s in st))
check("the new constraint is in the new table text",
      any("t_code_uq" in s and "UNIQUE" in s for s in st))
check("the warning says it cannot be undone",
      "لا تُرجَع" in dbmigrate.SQLITE_REBUILD_WARNING and "cannot be undone" in dbmigrate.SQLITE_REBUILD_WARNING)

ok = dbmigrate.preview_migration(b, st)
check("the rebuild ran through the preview path", ok is True)
after = rows("SELECT id, code, n FROM t ORDER BY id")
check("every row survived with the same values", before == after, "%s vs %s" % (before, after))
check("the index was recreated", any(r[0] == "t_code_idx" for r in rows(
    "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='t' AND sql IS NOT NULL")))
check("the trigger was recreated", any(r[0] == "t_after_ins" for r in rows(
    "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='t'")))
try:
    db.execute("INSERT INTO t (code, n) VALUES ('a', 9)")
    db.commit()
    check("the UNIQUE constraint is enforced", False)
except Exception:
    db.rollback()
    check("the UNIQUE constraint is enforced", True)
db.execute("INSERT INTO t (code, n) VALUES ('d', 4)")
db.commit()
check("the trigger still fires after the rebuild",
      any("ins d" == r[0] for r in rows("SELECT note FROM audit")))

# a rebuild that cannot succeed must leave the old table untouched
ddl_before = rows("SELECT sql FROM sqlite_master WHERE type='table' AND name='t'")[0][0]
n_before = rows("SELECT count(*) FROM t")[0][0]
bad = dbmigrate.sql_add_constraint(b, "t", "CHECK", name="t_n_pos", expr="n > 100")
try:
    dbmigrate.run_sqlite_rebuild(b, bad)
    check("a failing rebuild raises", False)
except Exception:
    check("a failing rebuild raises", True)
ddl_after = rows("SELECT sql FROM sqlite_master WHERE type='table' AND name='t'")[0][0]
check("the failed rebuild left the table as it was",
      ddl_before == ddl_after and rows("SELECT count(*) FROM t")[0][0] == n_before)
check("the failed rebuild left no temp table behind",
      not rows("SELECT name FROM sqlite_master WHERE name='t__zc_new'"))

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
