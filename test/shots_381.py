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
w.resize(1400, 860)
w.show()
pump(1)
dp = w.draw_panel
# icon nodes on canvas
from zcode.zdraw import ShapeItem
for i, (icon, lbl, x, y) in enumerate([
    ("devops/docker.svg", "Docker", -110, -70),
    ("k8s/pod.svg", "Pod", 0, -70),
    ("devops/postgresql.svg", "Postgres", 110, -70),
    ("k8s/ing.svg", "Ingress", -55, 50),
    ("devops/jenkins.svg", "CI", 55, 50),
]):
    s = ShapeItem("icon", lbl, x, y)
    s.w = s.h = 72
    s.icon_id = icon
    dp.canvas._scene.addItem(s)
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(900, 700)
w.tools_tabs.setCurrentWidget(dp)
dp.side_tabs.setCurrentIndex(1)
dp.canvas.resetTransform()
dp.canvas.centerOn(20, -10)
pump(0.8)
shot("381-icons")
print("done")
