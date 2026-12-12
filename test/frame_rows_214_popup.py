"""Frame for row 214: a long completion description wrapped inside the popup, in a real window."""
import os, sys, time, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = "/downloads/zeyad"; os.makedirs(home, exist_ok=True)
shutil.rmtree(os.path.join(home, "cfg"), ignore_errors=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg"); os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
open(os.path.join(home, ".bashrc"), "w").write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")
from PyQt5.QtCore import QPoint, QSettings
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
s = QSettings("Zeyad", "Z Code"); s.setValue("lang", "ar"); s.setValue("theme_name", "Nord"); s.sync()
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow
from zcode.popup import CompletionPopup
from zcode.completion import Suggestion
proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj, exist_ok=True)
w = MainWindow(proj); w.recents = []; w._recent_roots = lambda: []
w.resize(1360, 840); w.move(20, 30); w.show()
def pump(n=40):
    for _ in range(n):
        app.processEvents(); time.sleep(0.02)
pump(60)
ed = w.current_editor()
pop = CompletionPopup(ed)
pop.set_suggestions([
    Suggestion("flag", "tar --exclude-ignore    read exclude patterns for each directory and its files before adding them", ""),
    Suggestion("flag", "tar --exclude-ignore-recursive    read exclude patterns for each directory and its files recursively", ""),
    Suggestion("flag", "tar --format    create an archive of the given format (gnu, ustar, posix, v7)", ""),
    Suggestion("word", "tar", ""),
])
pop.resize(520, 240)
pop.show()
pop.setCurrentRow(0)
pop.move(w.mapToGlobal(QPoint(420, 260)))
pump(40)
w.statusBar().clearMessage(); pump(20)
out = "/downloads/reports/r214-popup-wrap-ar.png"
print(("frame " if os.system("scrot -o -q 95 '%s'" % out) == 0 else "scrot FAILED ") + out)
print("row 0 height:", pop.visualItemRect(pop.item(0)).height(), "row 3:", pop.visualItemRect(pop.item(3)).height())
