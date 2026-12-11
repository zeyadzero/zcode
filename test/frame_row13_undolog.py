"""Row 13 frame: the destructive-command log as a screen, with a record chosen."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_ddllog_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from zcode import i18n
from zcode.dbclient import DBBackend
from zcode import dbtabledesign, dbmigrate

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
# the preview is a modal dialog and would block a headless run
dbmigrate.preview_migration = lambda backend, st, parent=None, **k: dbmigrate.run_migration(backend, st)
b = DBBackend({"name": "undo_probe", "type": "PostgreSQL", "host": "127.0.0.1",
               "port": 5511, "user": "sandbox", "database": "zprobe"}).connect()
for t, col in (("undo_logframe1", "note"), ("undo_logframe2", "code")):
    b.execute("DROP TABLE IF EXISTS %s" % t)
    b.execute("CREATE TABLE %s (id integer primary key, note text, code text)" % t)
    b.execute("INSERT INTO %s (id, note, code) VALUES (1, 'n1', 'c1')" % t)
    d = dbtabledesign.EditTableDialog(b, t)
    d._reload()
    for r in range(d.cols.rowCount()):
        if d.cols.item(r, 0).text() == col:
            d.cols.setCurrentCell(r, 0)
    d._drop_col()

dlg = dbtabledesign.UndoLogDialog(b, "undo_probe")
i18n.apply_language(dlg, "ar", QApplication.instance())   # the app does this; without it the frame is the wrong program
dlg.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)
dlg.tbl.resizeColumnsToContents()      # a cut label reads as a half-done screen
dlg.resize(900, 360)
dlg.tbl.setCurrentCell(1, 0)     # the older record, not the newest
app.processEvents()
subprocess.run(["scrot", "-o", "/downloads/reports/r145-ddlundo-log-ar.png"])
print("frame /downloads/reports/r145-ddlundo-log-ar.png")
