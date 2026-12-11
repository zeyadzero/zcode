#!/usr/bin/env python3
"""smoke_3754: object-type dialogs in the REAL UI (3.89.0): ViewsDialog lists
and edits a live view through its widgets, SqlObjectEditDialog applies a
trigger edit on the server, EventsDialog toggles a real MariaDB event,
SequencesTypesDialog creates/restarts/nextvals/drops a real PostgreSQL
sequence and an enum type. bash /tmp/srv/start.sh first."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QMessageBox, QInputDialog
app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
QMessageBox.information = staticmethod(lambda *a, **k: None)
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
from zcode.dbclient import DBBackend
from zcode import dbstudio as S
from zcode import dbadminui as U

try:
    m = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
except Exception as e:
    print("SKIP: this test drives a MariaDB server and there is none on 127.0.0.1:3307 (%s)" % e)
    raise SystemExit(0)
m.execute("DROP DATABASE IF EXISTS zc_ui89"); m.execute("CREATE DATABASE zc_ui89 CHARACTER SET utf8mb4")
m.close()
m = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_ui89"}, "").connect()
m.execute("CREATE TABLE t1 (id INT PRIMARY KEY, name VARCHAR(50))")
m.execute("INSERT INTO t1 VALUES (1, 'a'), (2, 'b')")

def pg_backend():
    import pgserver, re
    srv = pgserver.get_server(tempfile.mkdtemp())
    host = re.search(r"host=([^&]+)", srv.get_uri()).group(1)
    try:
        import psycopg2; db = psycopg2.connect(host=host, user="postgres", dbname="postgres")
    except ImportError:
        import pg8000.dbapi as pg8; db = pg8.connect(user="postgres", unix_sock=host + "/.s.PGSQL.5432", database="postgres")
    b = DBBackend({"type": "PostgreSQL"}); b._db = db; return b
p = pg_backend()

# --- views dialog (MariaDB) ---
S.view_apply(m, "v_ui", "CREATE VIEW v_ui AS SELECT id FROM t1 WHERE id >= 2")
vd = U.ViewsDialog(m)
check("ViewsDialog lists the view", any(vd.table.item(r, 0).text() == "v_ui" for r in range(vd.table.rowCount())))
defi = S.view_definition(m, "v_ui")
ed = U.SqlObjectEditDialog(m, "view v_ui", "v_ui", defi,
                           lambda sql, old_sql=None: S.view_apply(m, "v_ui", sql, old_sql=old_sql),
                           lambda: S.view_drop(m, "v_ui"))
ed.sql.setPlainText("CREATE VIEW v_ui AS SELECT id, name FROM t1 WHERE id >= 1")
ed._apply()
cols, rows, _ = m.execute("SELECT * FROM v_ui")
check("view editor apply changed the live view", len(rows) == 2 and len(cols) == 2)
ed2 = U.SqlObjectEditDialog(m, "view v_ui", "v_ui", S.view_definition(m, "v_ui"),
                            lambda sql, old_sql=None: S.view_apply(m, "v_ui", sql, old_sql=old_sql),
                            lambda: S.view_drop(m, "v_ui"))
ed2._drop()
cols, rows = S.list_views(m)
check("view editor drop removed it", not any(r[0] == "v_ui" for r in rows))

# --- trigger edit via the generic editor (SQLite) ---
b = DBBackend({"type": "SQLite", "path": os.path.join(home, "x.db")}).connect()
b.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
S.trigger_apply(b, "trg_ui", 'CREATE TRIGGER trg_ui AFTER INSERT ON t BEGIN UPDATE t SET v = v || "!" WHERE id = NEW.id; END')
defi = S.trigger_full_definition(b, "trg_ui")
ed = U.SqlObjectEditDialog(b, "trigger trg_ui", "trg_ui", defi,
                           lambda sql, old_sql=None: S.trigger_apply(b, "trg_ui", sql, old_sql=old_sql),
                           lambda: b.execute('DROP TRIGGER IF EXISTS trg_ui'))
ed.sql.setPlainText(defi.replace('"!"', "'!!'"))
ed._apply()
b.execute("INSERT INTO t VALUES (1, 'z')")
cols, rows, _ = b.execute("SELECT v FROM t WHERE id = 1")
check("trigger editor apply changed the live trigger", rows[0][0] == "z!!")

# --- events dialog (MariaDB) ---
m.execute("SET GLOBAL event_scheduler = ON")
S.event_apply(m, "ev_ui", "CREATE EVENT ev_ui ON SCHEDULE EVERY 1 HOUR DO UPDATE t1 SET id = id WHERE id = -1")
evd = U.EventsDialog(m)
check("EventsDialog lists the event", any(evd.table.item(r, 0).text() == "ev_ui" for r in range(evd.table.rowCount())))
for r in range(evd.table.rowCount()):
    if evd.table.item(r, 0).text() == "ev_ui":
        evd.table.selectRow(r)
        break
evd._toggle()
cols, rows = S.list_events(m)
check("EventsDialog toggle disabled the live event", any(r[0] == "ev_ui" and r[1] == "DISABLED" for r in rows))
evd._toggle()
for r in range(evd.table.rowCount()):
    if evd.table.item(r, 0).text() == "ev_ui":
        evd.table.selectRow(r)
        break
evd._drop()
cols, rows = S.list_events(m)
check("EventsDialog drop removed the event", not any(r[0] == "ev_ui" for r in rows))

# --- sequences & types dialog (PostgreSQL), driving the backend through dialog attrs ---
QInputDialog.getText = staticmethod(lambda *a, **k: ("seq_ui", True))
QInputDialog.getInt = staticmethod(lambda *a, **k: (10, True))
std = U.SequencesTypesDialog(p)
std._new_seq()
check("SequencesTypesDialog created the sequence", any(std.seqs.item(r, 0).text() == "seq_ui" for r in range(std.seqs.rowCount())))
for r in range(std.seqs.rowCount()):
    if std.seqs.item(r, 0).text() == "seq_ui":
        std.seqs.selectRow(r)
        break
std._nextval()   # consumes 10 (start=10, increment=10 per the mocked getInt)
check("nextval ran on the live sequence", S.sequence_value(p, "seq_ui") == 20)
QInputDialog.getInt = staticmethod(lambda *a, **k: (99, True))
std._restart()
check("restart took effect", S.sequence_value(p, "seq_ui") == 99)
QInputDialog.getText = staticmethod(lambda *a, **k: ("mood_ui", True) if "اسم" in str(a[2] if len(a) > 2 else "") else ("طازة, رايق", True))
std._new_enum()
check("enum type created through the dialog", any(std.types.item(r, 0).text() == "mood_ui" for r in range(std.types.rowCount())))
p.execute("CREATE TABLE mood_ui_t (id integer PRIMARY KEY, m mood_ui)")
p.execute("INSERT INTO mood_ui_t VALUES (1, 'طازة')")
cols, rows, _ = p.execute("SELECT m FROM mood_ui_t")
check("enum value round-trips (utf8)", rows[0][0] == "طازة")
p.execute("DROP TABLE mood_ui_t")
for r in range(std.types.rowCount()):
    if std.types.item(r, 0).text() == "mood_ui":
        std.types.selectRow(r)
        break
std._drop_type()
check("type dropped", not any(std.types.item(r, 0).text() == "mood_ui" for r in range(std.types.rowCount())))
for r in range(std.seqs.rowCount()):
    if std.seqs.item(r, 0).text() == "seq_ui":
        std.seqs.selectRow(r)
        break
std._drop_seq()
check("sequence dropped", not any(std.seqs.item(r, 0).text() == "seq_ui" for r in range(std.seqs.rowCount())))

# --- menu wiring ---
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

for meth in ("open_views", "open_events", "open_seqtypes", "edit_trigger"):
    check("DBPanel has " + meth, hasattr(DBPanel, meth))

print()
if FAIL:
    print("FAILED:", FAIL); sys.exit(1)
print("ALL OK - smoke_3754")
