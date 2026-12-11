"""Row 13 frame: the confirmation for a table past the 200-row capture limit, where the
way back rebuilds the table and its constraints but not its rows."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_ddlf2_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode import i18n
from zcode.dbclient import DBBackend
from zcode import dbtabledesign

b = DBBackend({"name": "undo_probe", "type": "PostgreSQL", "host": "127.0.0.1",
               "port": 5511, "user": "sandbox", "database": "zprobe"}).connect()
b.execute("DROP TABLE IF EXISTS undo_frame3")
b.execute("CREATE TABLE undo_frame3 (id integer primary key, code text UNIQUE, note text)")
b.execute("CREATE INDEX undo_frame3_note ON undo_frame3 (note)")
# over the 200-row capture limit: the question must say the rows do not come back
b.execute("INSERT INTO undo_frame3 (id, code, note) SELECT g, 'C' || g, 'n' || g "
          "FROM generate_series(1, 201) g")

d = dbtabledesign.EditTableDialog(b, "undo_frame3")
i18n.apply_language(d, "ar", QApplication.instance())   # the app does this; without it the frame shows the wrong program
d.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)

def grab():
    subprocess.run(["scrot", "-o", "/downloads/reports/r144-droptable-overlimit-ar.png"])
    print("frame /downloads/reports/r144-droptable-overlimit-ar.png")
    os._exit(0)

QTimer.singleShot(1500, grab)
d._drop_table()        # blocks in the modal question; the timer grabs it
