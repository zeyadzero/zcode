"""Row 13 frame: the confirmation the operator reads before a column is dropped."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_ddlf_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode import i18n, dbmigrate
from zcode.dbclient import DBBackend
from zcode import dbtabledesign

b = DBBackend({"name": "undo_probe", "dbtype": "PostgreSQL", "host": "127.0.0.1",
               "port": 5511, "user": "sandbox", "database": "zprobe"}).connect()
b.execute("DROP TABLE IF EXISTS undo_frame")
b.execute("CREATE TABLE undo_frame (id integer primary key, code text, note text)")
for i in (1, 2, 3):
    b.execute("INSERT INTO undo_frame (id, code, note) VALUES (%d,'C%d','n%d')" % (i, i, i))

d = dbtabledesign.EditTableDialog(b, "undo_frame")
i18n.apply_language(d, "ar", QApplication.instance())   # the app does this, and it is what translates the buttons
d.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)
# put the cursor on the note column so the question names it
for r in range(d.cols.rowCount()):
    if d.cols.item(r, 0).text() == "note":
        d.cols.setCurrentCell(r, 0)
app.processEvents()

def grab():
    subprocess.run(["scrot", "-o", "/downloads/reports/r142-ddlundo-confirm-ar.png"])
    print("frame /downloads/reports/r142-ddlundo-confirm-ar.png")
    os._exit(0)

QTimer.singleShot(1500, grab)
d._drop_col()          # blocks in the modal question; the timer grabs it
