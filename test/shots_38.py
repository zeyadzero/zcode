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

w = MainWindow()
w.resize(1400, 860)
w.show()
pump(1)
dp = w.draw_panel
# VPC template shows swimlanes, cloud icons, ortho+curved edges
import copy
from zcode import zdraw
dp.load_model(copy.deepcopy(zdraw.TEMPLATES["VPC network"]))
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(900, 700)
w.tools_tabs.setCurrentWidget(dp)
pump(0.5)
dp.canvas.resetTransform()
dp.canvas.scale(0.85, 0.85)
dp.canvas.centerOn(-60, 0)
pump(0.8)
shot("38-draw-vpc")
# k8s template
dp.load_model(copy.deepcopy(zdraw.TEMPLATES["k8s microservices"]))
dp.canvas.resetTransform()
dp.canvas.scale(0.85, 0.85)
dp.canvas.centerOn(60, 0)
pump(0.8)
shot("38-draw-k8s")
print("done")
