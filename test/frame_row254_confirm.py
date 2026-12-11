"""Row 254 frame: the drop-column confirmation drawn by the app's own dialog."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_c254_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode import i18n, dbmigrate
from zcode.dbclient import DBBackend
from zcode import dbtabledesign

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
dbmigrate.preview_migration = lambda backend, st, parent=None, **k: dbmigrate.run_migration(backend, st)

b = DBBackend({"name": "undo_probe", "type": "PostgreSQL", "host": "127.0.0.1",
               "port": 5511, "user": "sandbox", "database": "zprobe"}).connect()
b.execute("DROP TABLE IF EXISTS undo_c254")
b.execute("CREATE TABLE undo_c254 (id integer primary key, code text, note text)")
b.execute("INSERT INTO undo_c254 (id, code, note) SELECT g, 'C' || g, 'n' || g FROM generate_series(1, 3) g")

d = dbtabledesign.EditTableDialog(b, "undo_c254")
i18n.apply_language(d, "ar", QApplication.instance())
d._reload()
for r in range(d.cols.rowCount()):
    if d.cols.item(r, 0).text() == "note":
        d.cols.setCurrentCell(r, 0)
d.show()
for _ in range(20):
    app.processEvents(); time.sleep(0.02)

def grab():
    subprocess.run(["scrot", "-o", "/downloads/reports/r147-confirm-dialog-ar.png"])
    print("frame /downloads/reports/r147-confirm-dialog-ar.png")
    os._exit(0)

QTimer.singleShot(1500, grab)
d._drop_col()          # blocks in the app's own dialog; the timer grabs it
