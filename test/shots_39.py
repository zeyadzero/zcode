import sys, time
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

w = MainWindow()
w.resize(1400, 900)
w.show()
pump(1)
nl = w.netlab_panel
nl.load_demo()
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(1000, 760)
w.tools_tabs.setCurrentWidget(nl)
pump(0.6)
from PyQt5.QtCore import Qt as _Qt
nl.canvas.resetTransform()
nl.canvas.fitInView(nl.canvas._scene.itemsBoundingRect().adjusted(-60, -60, 60, 60), _Qt.KeepAspectRatio)
pump(0.8)
nl.canvas.grab().save("/downloads/39-topology.png")
print("shot: 39-topology (canvas)")
# open a router CLI and run commands
nl.open_cli("R1")
dock = nl._cli_docks["R1"]
for cmd in ["show ip route", "show ip interface brief", "ping 172.16.0.10"]:
    dock.inp.setText(cmd)
    dock._run()
pump(0.9)
shot("39-cli")
print("done")
