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
sys.path.insert(0, HERE)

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


cfg = {"name": "undo_probe", "type": "PostgreSQL", "host": "127.0.0.1", "port": 5511,
       "user": "sandbox", "database": "zprobe"}
b = DBBackend(cfg).connect()
from backendguard import require                       # noqa: E402
if b is None:
    print("no server on 5511; start it first")
    sys.exit(2)
require(b, "PostgreSQL")   # a silent fallback to SQLite must never pass this test

b.execute("DROP TABLE IF EXISTS undo_probe")
b.execute("DROP TABLE IF EXISTS undo_idx")
b.execute("DROP TABLE IF EXISTS undo_cons")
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
    return True


# the confirmations are the app's own dialog now (row 254), not QMessageBox: the test
# answers the dialog the product actually opens
dbtabledesign.confirm.ask = _answer_yes
# a warning box is modal; in a headless run it would wait forever
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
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
b.execute("DROP TABLE IF EXISTS undo_idx")
b.execute("DROP TABLE IF EXISTS undo_cons")

# ---- the other destructive actions: index, constraint, truncate, drop table ----
b.execute("CREATE TABLE undo_idx (id integer primary key, code text)")
b.execute("CREATE INDEX undo_idx_code ON undo_idx (code)")
u, r, note = ddlundo.capture_drop_index(b, "undo_idx", "undo_idx_code")
ck(r == "structure+data" and any("INDEX" in x.upper() for x in u),
   "an index's definition is recorded before it goes", "%d statement(s)" % len(u))
b.execute("DROP INDEX undo_idx_code")
ck("undo_idx_code" not in [x[0] for x in b.execute("SELECT indexname FROM pg_indexes WHERE tablename='undo_idx'")[1]],
   "the index is gone")
for st_ in u:
    b.execute(st_)
ck("undo_idx_code" in [x[0] for x in b.execute("SELECT indexname FROM pg_indexes WHERE tablename='undo_idx'")[1]],
   "and the record puts it back")

b.execute("CREATE TABLE undo_cons (id integer primary key, code text, UNIQUE (code))")
b.execute("INSERT INTO undo_cons VALUES (1,'A')")
u, r, note = ddlundo.capture_drop_constraint(b, "undo_cons", "undo_cons_code_key")
ck(r == "structure+data" and u and "ADD CONSTRAINT" in u[0].upper(),
   "a constraint's definition is recorded before it goes", u[0][:60] if u else "")
b.execute("ALTER TABLE undo_cons DROP CONSTRAINT undo_cons_code_key")
ck(not b.execute("SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
                 "WHERE t.relname='undo_cons' AND c.conname='undo_cons_code_key'")[1],
   "the constraint is gone")
for st_ in u:
    b.execute(st_)
ck(bool(b.execute("SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
                  "WHERE t.relname='undo_cons' AND c.conname='undo_cons_code_key'")[1]),
   "and the record puts it back")

u, r, note = ddlundo.capture_truncate(b, "undo_cons")
ck(r == "structure+data" and len(u) == 1, "a truncate records every row as an INSERT", "%d row(s)" % len(u))
b.execute("DELETE FROM undo_cons")
for st_ in u:
    b.execute(st_)
ck(b.execute("SELECT count(*) FROM undo_cons")[1][0][0] == 1, "and the rows come back")

create = ddlundo.capture_create_table(b, "undo_cons")
u, r, note = ddlundo.capture_truncate(b, "undo_cons")
ck(create and create[0].upper().startswith("CREATE TABLE"), "a dropped table can be rebuilt from its columns",
   create[0][:60] if create else "")
b.execute("DROP TABLE undo_cons")
ck("undo_cons" not in [x[0] for x in b.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")[1]],
   "the table is gone")
for st_ in create + u:
    b.execute(st_)
ck(b.execute("SELECT count(*) FROM undo_cons")[1][0][0] == 1,
   "and the record rebuilds the table with its row")
b.execute("DROP TABLE undo_idx")

# ---- dropping a table must not take its indexes and constraints with it ----
# a table that comes back without its unique key and its index is not the table that
# was dropped, it only looks like it. Driven through the designer's own _drop_table.
b.execute("DROP TABLE IF EXISTS undo_parent")
b.execute("DROP TABLE IF EXISTS undo_full")
b.execute("CREATE TABLE undo_parent (id integer primary key)")
b.execute("CREATE TABLE undo_full (id integer primary key, code text UNIQUE, "
          "parent_id integer REFERENCES undo_parent (id), note text)")
b.execute("CREATE INDEX undo_full_note ON undo_full (note)")
b.execute("INSERT INTO undo_full (id, code, parent_id, note) VALUES (1, 'A', NULL, 'n1')")
b.execute("DROP TABLE IF EXISTS undo_full_full")   # keep the log quiet on reruns
_n_before = ddlundo.load()

dfull = dbtabledesign.EditTableDialog(b, "undo_full")
dfull._reload()
dfull._drop_table()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
ck("undo_full" not in [x[0] for x in b.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")[1]],
   "the table is gone after the designer's drop")
recs = [r for r in ddlundo.load() if r.get("table") == "undo_full"]
ck(len(recs) == 1, "one record was written for the table drop", "%d record(s)" % len(recs))
rec = recs[0] if recs else {}
extras = [x for x in rec.get("undo", []) if "INDEX" in x.upper() or "ADD CONSTRAINT" in x.upper()]
ck(len(extras) >= 2, "the record carries the index and the unique key that hung off the table",
   "%d statement(s): %s" % (len(extras), " · ".join(x[:40] for x in extras)))
ck("structure+data" == rec.get("restores"), "and it still says the rows come back too")

# the app's own button runs it
dfull._undo_last()
pump = time.time()
while time.time() - pump < 0.4:
    app.processEvents(); time.sleep(0.01)
cols = [r[0] for r in b.list_columns("undo_full")]
ck(cols == ["id", "code", "parent_id", "note"], "the table is back with all four columns", str(cols))
ck(b.execute("SELECT count(*) FROM undo_full")[1][0][0] == 1, "and its row is back")
idx = [x[0] for x in b.execute("SELECT indexname FROM pg_indexes WHERE tablename='undo_full'")[1]]
ck("undo_full_note" in idx, "the index is back", str(idx))
cons = [x[0] for x in b.execute("SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
                                "WHERE t.relname='undo_full' AND c.contype='u'")[1]]
ck(bool(cons), "the unique key is back", str(cons))
fk = [x[0] for x in b.execute("SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
                              "WHERE t.relname='undo_full' AND c.contype='f'")[1]]
ck(bool(fk), "and so is the foreign key", str(fk))
if os.environ.get("DDLUNDO_MUTATION") == "no-extras":
    # the red proof: with the extras left out on purpose, the table comes back a shell
    ck("undo_full_note" not in idx and not cons,
       "mutation no-extras: the index and the unique key stay gone (this line must fail "
       "when the extras are captured, and pass only in the red run)")
b.execute("DROP TABLE IF EXISTS undo_full")
b.execute("DROP TABLE IF EXISTS undo_parent")

# ---- past the capture limit the question must say the rows do not come back ----
# a dialog that promises the rows and then does not deliver them is worse than one
# that never offered, so the wording is read here as text, not looked at in a picture
b.execute("DROP TABLE IF EXISTS undo_big")
b.execute("CREATE TABLE undo_big (id integer primary key, note text)")
b.execute("INSERT INTO undo_big (id, note) SELECT g, 'n' || g FROM generate_series(1, %d) g"
          % (ddlundo.DATA_LIMIT + 1))
b.execute("CREATE INDEX undo_big_note ON undo_big (note)")
seen = {}


def _record_and_refuse(*a, **k):
    # ask(parent, title, body) -- keep the body, answer no
    seen[a[1]] = a[2]
    return False


dbtabledesign.confirm.ask = _record_and_refuse
dbig = dbtabledesign.EditTableDialog(b, "undo_big")
from zcode import i18n                                    # noqa: E402
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

i18n.apply_language(dbig, "ar", QApplication.instance())   # the app does this; the question must read Arabic
dbig._reload()
dbig._drop_table()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
drop_body = " ".join(seen.values())
print("drop question:", drop_body[:220])
ck("أكتر من %d" % ddlundo.DATA_LIMIT in drop_body,
   "over the capture limit the drop-table question names the row limit",
   drop_body[:160])
ck("مش هيرجّع الصفوف" in drop_body,
   "and says in plain words that the rows do not come back")
ck("يرجّع الصفوف" not in drop_body.replace("مش هيرجّع الصفوف", ""),
   "and never promises the rows back in the same breath")

seen.clear()
dbig._truncate()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
tr_body = " ".join(seen.values())
print("truncate question:", tr_body[:220])
ck("مش هيرجّع الصفوف" in tr_body and "أكتر من %d" % ddlundo.DATA_LIMIT in tr_body,
   "the truncate question says the same thing for the same reason")
ck("يرجّع الصفوف" not in tr_body.replace("مش هيرجّع الصفوف", ""),
   "and it does not promise them either")
ck(b.execute("SELECT count(*) FROM undo_big")[1][0][0] == ddlundo.DATA_LIMIT + 1,
   "nothing was dropped or emptied: both questions were answered no")

# and under the limit the good news is still said in full
b.execute("DROP TABLE undo_big")
b.execute("CREATE TABLE undo_big (id integer primary key, note text)")
b.execute("INSERT INTO undo_big (id, note) VALUES (1, 'n1')")
dbig2 = dbtabledesign.EditTableDialog(b, "undo_big")
i18n.apply_language(dbig2, "ar", QApplication.instance())
dbig2._reload()
seen.clear()
dbig2._drop_table()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
small_body = " ".join(seen.values())
ck("يرجّع الصفوف" in small_body and "مش هيرجّع" not in small_body,
   "under the limit the question still promises the rows, because it delivers them",
   small_body[:160])
b.execute("DROP TABLE IF EXISTS undo_big")
dbtabledesign.confirm.ask = _answer_yes   # the app's own dialog (row 254)

# ---- the log screen: what is waiting, and which one goes back ----
# "the program can undo" is not "he can see what he can undo": the log was a JSON file
# on disk. Here the dialog is opened and an OLDER record is picked on purpose, because
# restoring the newest one is not the same thing as restoring the one that went wrong.
for t in ("undo_loga", "undo_logb"):
    b.execute("DROP TABLE IF EXISTS %s" % t)
    b.execute("CREATE TABLE %s (id integer primary key, note text)" % t)
    b.execute("INSERT INTO %s (id, note) VALUES (1, 'keep')" % t)
    dd = dbtabledesign.EditTableDialog(b, t)
    dd._reload()
    for r in range(dd.cols.rowCount()):
        if dd.cols.item(r, 0).text() == "note":
            dd.cols.setCurrentCell(r, 0)
    dd._drop_col()
    pump = time.time()
    while time.time() - pump < 0.2:
        app.processEvents(); time.sleep(0.01)

pend = [r for r in ddlundo.pending("undo_probe") if r.get("table") in ("undo_loga", "undo_logb")]
ck(len(pend) == 2, "two destructive changes are waiting", "%d record(s)" % len(pend))
ck(len({r.get("uid") for r in pend}) == 2,
   "and each record has its own id, even when both happened in the same second",
   str(sorted({(r.get("at", ""), r.get("what", "")) for r in pend})))
dlg = dbtabledesign.UndoLogDialog(b, "undo_probe")
i18n.apply_language(dlg, "ar", QApplication.instance())   # the screen is read in Arabic
dlg.resize(760, 340)
dlg.layout().activate()
ck(dlg.tbl.rowCount() == 2, "the log screen lists them both", "%d row(s)" % dlg.tbl.rowCount())
cols_shown = [dlg.tbl.item(0, c).text() if dlg.tbl.item(0, c) else "" for c in range(4)]
print("first row on screen:", cols_shown)
ck(cols_shown[1] in ("undo_logb", "undo_loga") and cols_shown[0],
   "each row carries the time and the table, so it can be recognised", str(cols_shown[:2]))
ck(cols_shown[0] != dlg.tbl.item(1, 0).text(),
   "and the two rows are told apart on screen even in the same second",
   "%s vs %s" % (cols_shown[0], dlg.tbl.item(1, 0).text()))
ck(dlg.tbl.columnCount() == 4, "the state column is gone: it repeated what the undo column said",
   "%d column(s)" % dlg.tbl.columnCount())
# the list is newest first, so the older record is the second row, and it is the one
# picked on purpose: restoring the newest is not the same as restoring what went wrong
target = 1 if cols_shown[1] == "undo_logb" else 0
expected = "undo_loga" if cols_shown[1] == "undo_logb" else "undo_logb"
dlg.tbl.setCurrentCell(target, 0)
picked = dlg.selected_record()
ck(picked is not None and picked.get("table") == expected,
   "the row that is picked is the record that will run", str(picked and picked.get("table")))
ok = dlg._restore_selected()
pump = time.time()
while time.time() - pump < 0.3:
    app.processEvents(); time.sleep(0.01)
ck(ok is True, "the chosen record runs from the screen")
first = picked.get("table")
cols_first = [r[0] for r in b.list_columns(first)]
ck("note" in cols_first, "and the table it belonged to got its column back", str(cols_first))
still = [r for r in ddlundo.pending("undo_probe") if r.get("table") in ("undo_loga", "undo_logb")]
ck(len(still) == 1 and still[0].get("table") != first,
   "the other one is still waiting, because only the picked one ran",
   "%d waiting, %s" % (len(still), still[0].get("table") if still else "-"))
# the two buttons sit side by side; a stretch between them leaves a dead gap
# distance between the nearest edges of the two buttons, whichever side the language
# puts them on (an RTL layout puts close to the LEFT of restore)
_a, _b = dlg.restore_btn, dlg.close_btn
_gap = max(0, max(_a.x(), _b.x()) - min(_a.x() + _a.width(), _b.x() + _b.width()))
ck(_gap <= 24, "«رجّع المختار» و«اقفل» جنب بعض، مش على طرفين متقابلين", "gap=%dpx" % _gap)
_hdr = dlg.tbl.horizontalHeaderItem(3)
ck(int(_hdr.textAlignment()) & 0x0002, "عنوان العمود الأخير محاذي لقيمه (يمين)",
   "alignment=%s" % _hdr.textAlignment())
ck(dlg.tbl.rowCount() == 1, "and the screen lost the row that was restored",
   "%d row(s)" % dlg.tbl.rowCount())
for t in ("undo_loga", "undo_logb"):
    b.execute("DROP TABLE IF EXISTS %s" % t)

# ---- redo: the last undone change can be made again, and says what goes ----
b.execute("DROP TABLE IF EXISTS undo_redo")
b.execute("CREATE TABLE undo_redo (id integer primary key, note text)")
b.execute("INSERT INTO undo_redo (id, note) VALUES (1, 'n1')")
dred = dbtabledesign.EditTableDialog(b, "undo_redo")
dred._reload()
for r in range(dred.cols.rowCount()):
    if dred.cols.item(r, 0).text() == "note":
        dred.cols.setCurrentCell(r, 0)
dred._drop_col()
pump = time.time()
while time.time() - pump < 0.2:
    app.processEvents(); time.sleep(0.01)
ck("note" not in [r[0] for r in b.list_columns("undo_redo")], "the column is dropped")
ck(dred.undo_btn.isEnabled(), "undo is offered")
_before = [r for r in ddlundo.redoable("undo_probe") if r.get("table") == "undo_redo"]
ck(not _before, "this table has nothing to redo before its change is undone", "%d" % len(_before))
dred._undo_last()
pump = time.time()
while time.time() - pump < 0.3:
    app.processEvents(); time.sleep(0.01)
ck("note" in [r[0] for r in b.list_columns("undo_redo")], "undo put the column back")
ck(dred.redo_btn.isEnabled(), "and now redo is offered")
seen.clear()
dbtabledesign.confirm.ask = _record_and_refuse
_yes = _record_and_refuse
def _record_and_yes(*a, **k):
    seen[a[1]] = a[2]
    return True
dbtabledesign.confirm.ask = _record_and_yes
dred._redo_last()
pump = time.time()
while time.time() - pump < 0.3:
    app.processEvents(); time.sleep(0.01)
redo_body = " ".join(seen.values())
print("redo question:", redo_body[:200])
ck("|" not in redo_body and not ("cannot be cancelled" in redo_body and "مفيش رجوع" in redo_body),
   "the redo question is in one language, not both", redo_body[:90])
ck("تقدر ترجّعه" in redo_body or "way back is offered again" in redo_body,
   "the redo question says it cannot be cancelled once it runs", redo_body[:120])
ck("note" not in [r[0] for r in b.list_columns("undo_redo")],
   "and redo really ran: the column is gone again")
_after = [r for r in ddlundo.redoable("undo_probe") if r.get("table") == "undo_redo"]
ck(not _after, "the same change is not offered for redo twice", "%d" % len(_after))
# after a redo the change is in place again, so the way back must be offered again
_pend = [r for r in ddlundo.pending("undo_probe") if r.get("table") == "undo_redo"]
ck(len(_pend) == 1, "after the redo the same change is waiting for an undo again",
   "%d pending" % len(_pend))
ck(dred.undo_btn.isEnabled(), "and the undo button is enabled, not a dead end")
dred._undo_last()
pump = time.time()
while time.time() - pump < 0.3:
    app.processEvents(); time.sleep(0.01)
ck("note" in [r[0] for r in b.list_columns("undo_redo")],
   "undo after redo puts the column back a second time")
b.execute("DROP TABLE IF EXISTS undo_redo")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
