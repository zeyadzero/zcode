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

drawio_xml = '''<mxfile host="app.diagrams.net" version="24.0.0"><diagram name="Page-1"><mxGraphModel><root>
<mxCell id="0"/><mxCell id="1" parent="0"/>
<mxCell id="u" value="Users" style="ellipse;whiteSpace=wrap;html=1;fillColor=#dae8fc;" vertex="1" parent="1"><mxGeometry x="40" y="60" width="110" height="70" as="geometry"/></mxCell>
<mxCell id="lb" value="Load Balancer" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#ffe6cc;" vertex="1" parent="1"><mxGeometry x="240" y="60" width="150" height="60" as="geometry"/></mxCell>
<mxCell id="api" value="API &lt;br&gt;Servers" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;" vertex="1" parent="1"><mxGeometry x="460" y="40" width="150" height="70" as="geometry"/></mxCell>
<mxCell id="db" value="PostgreSQL" style="shape=cylinder3;whiteSpace=wrap;html=1;fillColor=#f8cecc;" vertex="1" parent="1"><mxGeometry x="480" y="180" width="110" height="80" as="geometry"/></mxCell>
<mxCell id="e1" value="https" style="edgeStyle=orthogonalEdgeStyle;html=1;" edge="1" parent="1" source="u" target="lb"><mxGeometry relative="1" as="geometry"/></mxCell>
<mxCell id="e2" value="" style="html=1;" edge="1" parent="1" source="lb" target="api"><mxGeometry relative="1" as="geometry"/></mxCell>
<mxCell id="e3" value="sql" style="edgeStyle=orthogonalEdgeStyle;html=1;" edge="1" parent="1" source="api" target="db"><mxGeometry relative="1" as="geometry"/></mxCell>
</root></mxGraphModel></diagram></mxfile>'''
dp = os.path.join(tmp, "infra.drawio")
open(dp, "w").write(drawio_xml)

w = MainWindow()
w.resize(1400, 900)
w.show()
pump(1)
zd = w.draw_panel
zd.open_path(dp)
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(1100, 780)
w.tools_tabs.setCurrentWidget(zd)
pump(0.5)
zd.zoom_fit()
pump(0.8)
zd.zoom_fit()
pump(0.4)
shot("311-drawio")

# Net Lab: save demo to YAML, wipe, re-import
nl = w.netlab_panel
nl.load_demo()
yp = os.path.join(tmp, "topo.yml")
nl.write_yaml(yp)
from zcode.netsim import Topology
nl.topo = Topology()
nl._redraw_all()
nl.read_yaml(yp)
w.tools_tabs.setCurrentWidget(nl)
nl.canvas.resetTransform()
from PyQt5.QtCore import Qt as _Qt
nl.canvas.fitInView(nl.canvas._scene.itemsBoundingRect().adjusted(-60, -60, 60, 60), _Qt.KeepAspectRatio)
pump(0.8)
shot("311-yaml")
print("done")
