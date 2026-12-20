
import os, sys
sys.path.insert(0, '/home/sandbox/zcode/zcode-3.56.0-wip/src')
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
from zcode.mainwindow import MainWindow
st = QSettings("Zeyad", "Z Code")
w = MainWindow(os.environ["HOME"])
w.show(); app.processEvents()
ed = w.current_editor()
print("READ theme=%s lang=%s zoom=%s scintilla=%s" % (
    st.value("theme_name", "?"), st.value("lang", "?"), st.value("editor_zoom", "?"),
    (ed.SendScintilla(ed.SCI_GETZOOM) if ed is not None else "no editor")))
