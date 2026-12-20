
import os, sys
sys.path.insert(0, '/home/sandbox/zcode/zcode-3.56.0-wip/src')
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
from zcode.mainwindow import MainWindow
w = MainWindow(os.environ["HOME"])
w.apply_theme("Nord")
w.set_language("ar")
w.set_editor_zoom(4)          # the same call the zoom control makes
QSettings("Zeyad", "Z Code").sync()
print("SET theme=%s lang=%s zoom=%s" % (QSettings("Zeyad", "Z Code").value("theme_name", "?"), w.lang,
                                            w.editor_zoom))
os._exit(0)          # hard kill: no closeEvent, no shutdown
