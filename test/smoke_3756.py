#!/usr/bin/env python3
"""smoke_3756: object types (3.89.0) against REAL servers: views (list /
definition / apply with rollback / drop) on SQLite + MariaDB + PostgreSQL,
trigger editing on SQLite + MariaDB + PostgreSQL, MariaDB events
(create/enable/disable/drop), PostgreSQL sequences and enum types.
bash /tmp/srv/start.sh first."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"]="offscreen"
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
    m0.execute("DROP DATABASE IF EXISTS zc_c91"); m0.execute("CREATE DATABASE zc_c91 CHARACTER SET utf8mb4")
    m0.close()
    engines["MySQL"] = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_c91"}, "").connect()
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
# a missing server is the sandbox, not the product: skip, never fail (main's rule, 07:22)
_missing = [k for k in ("SQLite", "MySQL", "PostgreSQL") if k not in engines]
if _missing:
    print("SKIP three real engines ready: no %s in this sandbox" % ", ".join(_missing))
else:
    check("three real engines ready", True)

from PyQt5.QtWidgets import QApplication, QMessageBox, QTabWidget
app = QApplication([])
from zcode.dbtabledesign import EditTableDialog
# The designer applies through dbmigrate.preview_migration, which shows a modal dialog with exec_().
# That dialog cannot be reached from the test (the timer never sees it, measured 07:20), so here the
# preview is replaced by an immediate apply and the checks below assert the change really landed.
# The real dialog has its own test: test/smoke_3756b_preview_dialog.py
from zcode import dbmigrate as _dm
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

APPLIED = []


def _apply_now(backend, statements, parent=None, title=None):
    _dm.run_migration(backend, list(statements))
    APPLIED.append(list(statements))
    return True


_dm.preview_migration = _apply_now
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
msgs = []
QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(a[2]))
T = {"SQLite": "INTEGER", "MySQL": "INT", "PostgreSQL": "integer"}
TX = {"SQLite": "TEXT", "MySQL": "VARCHAR(100)", "PostgreSQL": "text"}
for kind, b in engines.items():
    S.create_table_design(b, "pp", [("id", T[kind], True, None)], pk=["id"])
    S.create_table_design(b, "u1", [("id", T[kind], True, None), ("email", TX[kind], False, None),
                                     ("age", T[kind], False, None), ("pid", T[kind], False, None)], pk=["id"])
    b.execute("INSERT INTO %s VALUES (1)" % S.qtable(kind, "pp"))
    b.execute("INSERT INTO %s VALUES (1,'a@x',20,1)" % S.qtable(kind, "u1"))
    d = EditTableDialog(b, "u1")
    check(kind + ": constraints tab lists PK", any(d.cons.item(r, 1).text() == "PRIMARY KEY" for r in range(d.cons.rowCount())))
    d.con_type.setCurrentText("UNIQUE"); d.con_name.setText("uq_e"); d.con_cols.setText("email"); d._add_con()
    d.con_type.setCurrentText("CHECK"); d.con_name.setText("ck_a"); d.con_expr.setText("age >= 18"); d._add_con()
    d.con_type.setCurrentText("FOREIGN KEY"); d.con_name.setText("fk_p"); d.con_cols.setText("pid")
    d.con_ref.setText("pp"); d.con_refcols.setText("id"); d.con_del.setCurrentText("CASCADE"); d._add_con()
    types = sorted(d.cons.item(r, 1).text() for r in range(d.cons.rowCount()))
    if kind == "SQLite":
        # The product moved on from the old "refuse it" decision: row 224 now rebuilds the table,
        # and the rebuild is previewable (smoke_3951, 13 checks). So adding a constraint on SQLite
        # has to LAND, exactly like the other engines.
        _ok = {"UNIQUE", "CHECK", "FOREIGN KEY"} <= set(types)
        if not _ok:
            print("   constraints actually in the dialog:", types, "| warnings:", msgs[-1:] if msgs else [])
        check(kind + ": UNIQUE+CHECK+FK added through the table rebuild", _ok)
        _ran = any("CREATE TABLE" in " ".join(x).upper() for x in APPLIED[-3:])
        check(kind + ": and the rebuild really ran", _ran)
    else:
        _ok = {"UNIQUE", "CHECK", "FOREIGN KEY"} <= set(types)
        if not _ok:
            print("   constraints actually in the dialog:", types, "| warnings:", msgs[-1:] if msgs else [])
        check(kind + ": UNIQUE+CHECK+FK added through the dialog", _ok)
    n = len(msgs)
    d.con_type.setCurrentText("CHECK"); d.con_name.setText("ck_bad"); d.con_expr.setText("age > 100"); d._add_con()
    check(kind + ": violating CHECK shows the server error in a dialog", len(msgs) == n + 1)
    # indexes tab, partial where supported
    d.idx_name.setText("ix_a"); d.idx_cols.setText("age"); _n_applied = len(APPLIED); d._create_idx()
    check(kind + ": the index change really went through the apply step", len(APPLIED) == _n_applied + 1)
    check(kind + ": index via dialog", "ix_a" in [d.idxs.item(r, 0).text() for r in range(d.idxs.rowCount())])
    n_before = len(msgs)
    for want in ("uq_e", "ck_a", "fk_p"):
        for r in range(d.cons.rowCount()):
            if d.cons.item(r, 0).text() == want:
                d.cons.setCurrentCell(r, 0)
        d._drop_con()
    left = {d.cons.item(r, 1).text() for r in range(d.cons.rowCount())}
    if kind == "SQLite":
        # dropping a constraint on SQLite is still not implemented: it must say why in words
        # (the rebuild, and that it cannot be previewed) instead of doing it silently
        _warn = msgs[-1] if len(msgs) > n_before else ""
        check(kind + ": dropping a constraint says it needs a rebuild and cannot be previewed",
              ("rebuilds the table" in _warn and "previewed" in _warn)
              or ("إعادة بناء الجدول" in _warn and "لا يمكن معاينتها" in _warn))
        check(kind + ": and the constraints are still there, nothing dropped behind the user's back",
              {"UNIQUE", "CHECK", "FOREIGN KEY"} <= left)
    else:
        check(kind + ": all three dropped through the dialog", not ({"UNIQUE", "CHECK", "FOREIGN KEY"} & left))
    if kind == "PostgreSQL":
        d.con_type.setCurrentText("CHECK"); d.con_name.setText("ck_shot"); d.con_expr.setText("age > 0"); d._add_con()
        d.con_type.setCurrentText("UNIQUE"); d.con_name.setText("uq_shot"); d.con_cols.setText("email"); d._add_con()
        d.con_type.setCurrentText("FOREIGN KEY"); d.con_name.setText("fk_shot"); d.con_cols.setText("pid")
        d.con_ref.setText("pp"); d.con_refcols.setText("id"); d._add_con()
        d.findChild(QTabWidget).setCurrentIndex(2)
        d.resize(960, 520); d.show(); app.processEvents()
        d.grab().save("/tmp/zcode-3.90.0-constraints.png")
print("FAILS:", FAIL or "none")
sys.exit(1 if FAIL else 0)
