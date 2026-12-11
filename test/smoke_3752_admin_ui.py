#!/usr/bin/env python3
"""smoke_3752: server admin dialogs in the REAL UI (3.88.0): SessionsDialog
lists a live MariaDB processlist, UsersDialog lists users + grants,
BackupDialog writes a real file through its widgets, RestoreDialog restores
through its widgets, RoutinesDialog lists and its editor applies an edit -
against real MariaDB + SQLite. bash /tmp/srv/start.sh first."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog
from PyQt5.QtCore import Qt
app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
from zcode.dbclient import DBBackend
from zcode import dbstudio as S
from zcode import dbadminui as U

m = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
m.execute("DROP DATABASE IF EXISTS zc_ui88"); m.execute("CREATE DATABASE zc_ui88 CHARACTER SET utf8mb4")
m.close()
m = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_ui88"}, "").connect()

# --- sessions dialog ---
sd = U.SessionsDialog(m)
check("SessionsDialog shows our live connection", sd.table.rowCount() >= 1)
sd.reload()
check("SessionsDialog refresh works", sd.table.rowCount() >= 1)

# --- users dialog: select root row, grants panel fills ---
ud = U.UsersDialog(m)
check("UsersDialog lists users", ud.table.rowCount() >= 1)
for r in range(ud.table.rowCount()):
    if ud.table.item(r, 0).text() == "root":
        ud.table.selectRow(r)
        break
ud._grants()
check("UsersDialog grants panel shows root's grants", ud.grants.rowCount() >= 1)

# --- routines dialog + editor apply through the widgets ---
S.routine_apply(m, "zc_uip", "PROCEDURE", "CREATE PROCEDURE zc_uip() BEGIN SELECT 7 AS n; END")
rd = U.RoutinesDialog(m)
check("RoutinesDialog lists the procedure", any(rd.table.item(r, 0).text() == "zc_uip" for r in range(rd.table.rowCount())))
defi = S.routine_definition(m, "zc_uip", "PROCEDURE")
ed = U.RoutineEditDialog(m, "zc_uip", "PROCEDURE", defi)
ed.sql.setPlainText(defi.replace("SELECT 7", "SELECT 8"))
ed._apply()
cols, rows, _ = m.execute("CALL zc_uip()")
check("RoutineEditDialog apply changed the live procedure", rows[0][0] == 8)
ed2 = U.RoutineEditDialog(m, "zc_uip", "PROCEDURE", S.routine_definition(m, "zc_uip", "PROCEDURE"))
ed2._drop()
cols, rows = S.list_routines_full(m)
check("RoutineEditDialog drop removed it", not any(r[0] == "zc_uip" for r in rows))

# --- backup / restore through the dialogs (SQLite) ---
b = DBBackend({"type": "SQLite", "path": os.path.join(home, "x.db")}).connect()
b.execute("CREATE TABLE t1 (id INTEGER PRIMARY KEY, v TEXT)")
b.execute("INSERT INTO t1 VALUES (1, 'أهلا'), (2, 'z')")
bd = U.BackupDialog(b)
out = os.path.join(home, "out.sql")
bd.path.setText(out)
bd._run()
check("BackupDialog wrote a real dump", os.path.exists(out) and "أهلا" in open(out, encoding="utf-8").read())
b.execute("DROP TABLE t1")
rdlg = U.RestoreDialog(b)
rdlg.path.setText(out)
rdlg._run()
cols, rows, _ = b.execute("SELECT * FROM t1 ORDER BY id")
check("RestoreDialog brought the rows back", len(rows) == 2 and rows[0][1] == "أهلا")

# --- menu wiring: panel exposes the five open_* handlers ---
from zcode.dbclient import DBPanel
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

for meth in ("open_sessions", "open_users", "open_backup", "open_restore", "open_routines"):
    check("DBPanel has " + meth, hasattr(DBPanel, meth))

print()
if FAIL:
    print("FAILED:", FAIL); sys.exit(1)
print("ALL OK - smoke_3752")
