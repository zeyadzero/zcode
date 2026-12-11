"""Row 13: a dropped column has a recorded way back, and the app says what that is worth.

Driven on a real PostgreSQL: the column is dropped through the designer's own
`_apply` path with the confirmation answered, and the undo statements are then run
from the record that was written to disk. The check reads the table before, after the
drop, and after the undo.

    pg_ctl -D /tmp/pg250 -o "-p 5511 -k /tmp" start
    python3 test/audit_n_ddl_undo.py
    DDLUNDO_MUTATION=no-record python3 test/audit_n_ddl_undo.py   # must go red
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = tempfile.mkdtemp(prefix="zc_ddlundo_")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox      # noqa: E402

app = QApplication([])
from zcode import ddlundo, dbmigrate                        # noqa: E402
from zcode.dbclient import DBBackend                       # noqa: E402
from zcode import dbtabledesign                             # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


cfg = {"name": "undo_probe", "dbtype": "PostgreSQL", "host": "127.0.0.1", "port": 5511,
       "user": "sandbox", "database": "zprobe"}
b = DBBackend(cfg).connect()
if b is None:
    print("no PostgreSQL on 5511; start it first")
    sys.exit(2)

b.execute("DROP TABLE IF EXISTS undo_probe")
b.execute("CREATE TABLE undo_probe (id integer primary key, code text, note text)")
for i in (1, 2, 3):
    b.execute("INSERT INTO undo_probe (id, code, note) VALUES (%d, 'C%d', 'n%d')" % (i, i, i))

before = b.execute("SELECT id, code, note FROM undo_probe ORDER BY id")[1]
print("before:", before)
ck(len(before) == 3 and before[0][2] == "n1", "the column holds values before the drop")

undo, restores, note = ddlundo.capture_drop_column(b, "undo_probe", "note")
print("restores=%s note=%s" % (restores, note))
ck(restores == "structure+data", "with a primary key and few rows the record carries the values")
ck(len(undo) == 4, "one ADD COLUMN plus one statement per row", "statements=%d" % len(undo))
ck(any("ADD COLUMN" in s.upper() for s in undo), "the record can put the column back")
ck(all("UPDATE" in s.upper() for s in undo[1:]), "the record can put the values back")

# the record is written before the statements run, through the app's own path


def _answer_yes(*a, **k):
    return QMessageBox.Yes


QMessageBox.question = staticmethod(_answer_yes)
# a warning box is modal; in a headless run it would wait forever
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
# the preview is a modal dialog; in a headless run it would wait forever, and the
# question of whether the operator applies is answered above
def _preview_runs(backend, statements, parent=None, **k):
    """The real preview asks, then runs. Here the question is answered, so it runs."""
    dbmigrate.run_migration(backend, statements)
    return True
dbmigrate.preview_migration = _preview_runs
if os.environ.get("DDLUNDO_MUTATION") == "no-record":
    ddlundo.record = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no record"))

d = dbtabledesign.EditTableDialog(b, "undo_probe")
d._reload()
st = dbmigrate.sql_drop_column(b.kind, "undo_probe", "note")
ok = d._apply(st, "مسح عمود | drop column", undo=undo, restores=restores, note=note)
print("apply returned:", ok)
cols = [r[0] for r in b.list_columns("undo_probe")]
print("columns after drop:", cols)
ck(ok, "the drop ran through the designer's own _apply")
ck("note" not in cols, "the column is gone after the drop")

recs = [r for r in ddlundo.load() if r.get("table") == "undo_probe"]
print("records on disk:", len(recs))
ck(len(recs) == 1, "one record was written for the drop")
if recs:
    rec = recs[0]
    ck(rec["restores"] == "structure+data", "the record says it carries the values")
    ck(rec["conn"] == "undo_probe", "the record is keyed by the connection", repr(rec["conn"]))
    ck(rec["statements"] == list(st), "the record holds the statements that ran")

# the app's own button runs it, not a loop in the test
ck(d.undo_btn.isEnabled(), "the designer offers the undo button once a record exists")
d._undo_last()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
cols = [r[0] for r in b.list_columns("undo_probe")]
after = b.execute("SELECT id, code, note FROM undo_probe ORDER BY id")[1]
print("columns after undo:", cols)
print("after:", after)
ck("note" in cols, "the column is back")
ck(after == before, "and it came back with its values, not empty", str(after))
b.execute("DROP TABLE IF EXISTS undo_probe")
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
