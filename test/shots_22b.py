import sys, os, time
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"test/shots/{name}.png")
    print("shot:", name)

os.makedirs("/tmp/zcode-demo/sub", exist_ok=True)
open("/tmp/zcode-demo/deploy.sh", "w").write("#!/bin/bash\ndocker restart api\ndocker ps\n")
open("/tmp/zcode-demo/sub/notes.txt", "w").write("docker notes\n")
w = MainWindow(start_dir="/tmp/zcode-demo"); w.resize(1350, 850); w.show()
w.new_tab("/tmp/zcode-demo/deploy.sh")
app.processEvents(); time.sleep(0.4)
w.split_editor(); app.processEvents(); time.sleep(0.3)
shot("33-split-editor")
w.unsplit_editor()
w.search_panel.query.setText("docker")
w.show_search_panel()
w.search_panel.search()
time.sleep(1.5); app.processEvents()
shot("34-search-in-files")
app.exit(0)
