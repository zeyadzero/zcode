import sys, time, os, tempfile
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import netlab

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"/downloads/{name}.png")
    print("shot:", name)

tmp = tempfile.mkdtemp()
netlab.MAP_FILE = os.path.join(tmp, "map.json")
import zcode.iconpack as ip
ip.USER_PACKS_DIR = os.path.join(tmp, "userpacks")

w = MainWindow()
w.resize(1400, 900)
w.show()
pump(1)
nl = w.netlab_panel
nl.load_demo()
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(1100, 780)
w.tools_tabs.setCurrentWidget(nl)
pump(0.6)
from PyQt5.QtCore import Qt as _Qt
nl.canvas.resetTransform()
nl.canvas.fitInView(nl.canvas._scene.itemsBoundingRect().adjusted(-60, -60, 60, 60), _Qt.KeepAspectRatio)
pump(0.8)
shot("391-icons-default")

# stand-in demo pack (authored here, NOT Cisco assets) imported like a user pack
demopack = os.path.join(tmp, "pt-style-pack")
os.makedirs(demopack)
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
       '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
       '<stop offset="0" stop-color="#B266FF"/><stop offset="1" stop-color="#5C1F99"/></linearGradient></defs>'
       '<polygon points="32,4 60,20 60,44 32,60 4,44 4,20" fill="url(#g)" stroke="#2D0A55" stroke-width="2"/>'
       '<circle cx="32" cy="32" r="10" fill="#FFFFFF"/></svg>')
open(os.path.join(demopack, "hex-router.svg"), "w").write(svg)
open(os.path.join(demopack, "hex-switch.svg"), "w").write(svg.replace("#B266FF", "#33CC99").replace("#5C1F99", "#0F6647"))
n, msg = netlab._iconlib().import_pack(demopack)
from zcode.iconpack import IconLib
netlab._ICONLIB = IconLib()
print("imported:", n, msg)
for name, iid in (("R1", "pt-style-pack/hex-router.svg"), ("SW1", "pt-style-pack/hex-switch.svg")):
    it = nl.node(name)
    it.icon_id = iid
    nl.custom_icons[name] = iid
    it.update()
pump(0.8)
shot("391-icons-imported")
print("done")
