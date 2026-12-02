import sys, os, time
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"/downloads/{name}.png")
    print("shot:", name)

os.makedirs("/tmp/zc37", exist_ok=True)
open("/tmp/zc37/app.py", "w").write("def main():\n    pass\n\nmain()\n")
open("/tmp/zc37/app_v2.py", "w").write("def main():\n    print('v2')\n    pass\n\nmain()\n")

w = MainWindow()
w.resize(1280, 800)
w.show()
pump(1)
w.open_path("/tmp/zc37/app.py")
pump(0.6)
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_tabs.setCurrentWidget(w.snippet_panel)
pump(0.8)
shot("37-snippets")
w.open_path("/tmp/zc37/app_v2.py")
pump(0.6)
w.diff_two_tabs()
pump(0.8)
shot("37-tabdiff")
print("done")
