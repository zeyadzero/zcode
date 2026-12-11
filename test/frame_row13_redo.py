"""Row 13 frame: the confirmation before an undone change is made again (redo)."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_redof_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode import i18n, dbmigrate
from zcode.dbclient import DBBackend
from zcode import dbtabledesign

_real_question = QMessageBox.question
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
dbmigrate.preview_migration = lambda backend, st, parent=None, **k: dbmigrate.run_migration(backend, st)
from zcode import confirm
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

confirm.ask = lambda *a, **k: True   # the in-app confirm dialog replaced QMessageBox.question

b = DBBackend({"name": "undo_probe", "type": "PostgreSQL", "host": "127.0.0.1",
               "port": 5511, "user": "sandbox", "database": "zprobe"}).connect()
b.execute("DROP TABLE IF EXISTS undo_redoframe")
b.execute("CREATE TABLE undo_redoframe (id integer primary key, note text)")
b.execute("INSERT INTO undo_redoframe (id, note) VALUES (1, 'n1')")
d = dbtabledesign.EditTableDialog(b, "undo_redoframe")
i18n.apply_language(d, "ar", QApplication.instance())
d._reload()
for r in range(d.cols.rowCount()):
    if d.cols.item(r, 0).text() == "note":
        d.cols.setCurrentCell(r, 0)
d._drop_col()
d._undo_last()          # the column comes back, so redo is now offered
for _ in range(20):
    app.processEvents(); time.sleep(0.02)
d.show()
for _ in range(20):
    app.processEvents(); time.sleep(0.02)

def grab():
    subprocess.run(["scrot", "-o", "/downloads/reports/r146-ddlundo-redo-ar.png"])
    print("frame /downloads/reports/r146-ddlundo-redo-ar.png")
    os._exit(0)

def _shoot_ask(parent, title, body, primary=None, secondary=None):
    """The redo question is the one to photograph: it is the app's own dialog now."""
    from zcode.confirm import AskDialog, PRIMARY, SECONDARY
    dlg = AskDialog(parent, title, body, primary or PRIMARY, secondary or SECONDARY)
    dlg.show()
    for _ in range(30):
        app.processEvents(); time.sleep(0.02)
    subprocess.run(["scrot", "-o", "/downloads/reports/r146-ddlundo-redo-ar.png"])
    print("frame /downloads/reports/r146-ddlundo-redo-ar.png")
    print("question text: " + dlg.body.text())
    os._exit(0)

confirm.ask = _shoot_ask
d._redo_last()          # reaches the confirmation, which the hook photographs
