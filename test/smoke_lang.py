import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
root = tempfile.mkdtemp(prefix="zcode-lang-")
open(os.path.join(root, "t.sh"), "w").write("#!/bin/bash\n")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
w = MainWindow(root)
w.resize(1440, 900)
w.show()
out = os.path.join(os.path.dirname(__file__), "shots")

def shot(name):
    app.processEvents(); time.sleep(0.4); app.processEvents()
    app.primaryScreen().grabWindow(w.winId()).save(os.path.join(out, name + ".png"))
    print("shot:", name)

def s1():
    w.open_path(os.path.join(root, "t.sh"))
    shot("20-arabic-ui")

def s2():
    w.toggle_language()
    shot("21-english-ui")

def s3():
    w.toggle_language()
    app.exit(0)

for i, fn in enumerate([s1, s2, s3]):
    QTimer.singleShot(900 * (i + 1), fn)
app.exec_()
