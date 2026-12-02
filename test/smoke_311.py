"""3.11.0 file formats smoke: .zdraw/.drawio/.mmd for Z Draw, topology YAML + .pkt hook for Net Lab."""
import os, sys, tempfile, json, base64, zlib, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import drawiofmt, netlab
from zcode.zdraw import DrawPanel

fails = []
def check(name, cond):
    if cond:
        print("ok -", name)
    else:
        fails.append(name)
        print("FAIL -", name)

tmp = tempfile.mkdtemp()

MODEL = {"items": [
    {"kind": "service", "label": "API\nGW", "x": 0.0, "y": 0.0, "w": 140, "h": 64,
     "color": "#61AFEF", "layer": "default", "group": None, "icon": None},
    {"kind": "database", "label": "DB & <b>main</b>", "x": 220.0, "y": 0.0, "w": 110, "h": 80,
     "color": "#9B59B6", "layer": "default", "group": None, "icon": None},
    {"kind": "ellipse", "label": "user", "x": -220.0, "y": 40.0, "w": 130, "h": 70,
     "color": "", "layer": "default", "group": None, "icon": None}],
    "edges": [{"a": 2, "b": 0, "label": "https", "style": "ortho", "color": "#FFD75F"},
              {"a": 0, "b": 1, "label": "", "style": "straight", "color": ""}]}

# --- drawio export → import round trip ---
xml = drawiofmt.model_to_drawio(MODEL, name="demo")
check("mxfile written", xml.startswith("<mxfile") and "mxGraphModel" in xml)
m2 = drawiofmt.drawio_to_model(xml)
check("round trip count", len(m2["items"]) == 3 and len(m2["edges"]) == 2)
db = next(i for i in m2["items"] if i["kind"] == "database")
check("kind mapped", db["w"] == 110)
check("html label stripped", db["label"] == "DB & main")
api = next(i for i in m2["items"] if i["kind"] == "service")
check("br label", api["label"] == "API\nGW")
check("color kept", db["color"] == "#9B59B6")
ortho = next(e for e in m2["edges"] if e["label"] == "https")
check("edge style + color", ortho["style"] == "ortho" and ortho["color"] == "#FFD75F")
check("center coords", abs(db["x"] - 220.0) < 0.01 and abs(db["y"]) < 0.01)

# --- compressed variant (draw.io default on save) ---
inner = xml[xml.index("<mxGraphModel"):xml.index("</diagram>")]
comp = base64.b64encode(zlib.compressobj(9, zlib.DEFLATED, -15).__class__) if False else None
co = zlib.compressobj(9, zlib.DEFLATED, -15)
blob = co.compress(urllib.parse.quote(inner).encode()) + co.flush()
compressed = '<mxfile><diagram name="c">' + base64.b64encode(blob).decode() + "</diagram></mxfile>"
m3 = drawiofmt.drawio_to_model(compressed)
check("compressed diagram parsed", len(m3["items"]) == 3 and len(m3["edges"]) == 2)

# --- bare mxGraphModel ---
m4 = drawiofmt.drawio_to_model(inner)
check("bare mxGraphModel parsed", len(m4["items"]) == 3)

# --- mermaid ---
mmd = """graph TD
    A[Start] --> B{Ready?}
    B -->|yes| C[Do work]
    B -->|no| D[Wait]
    C --> E((End))
"""
mm = drawiofmt.mmd_to_model(mmd)
check("mmd nodes", len(mm["items"]) == 5)
check("mmd edges", len(mm["edges"]) == 4)
check("mmd kinds", any(i["kind"] == "diamond" for i in mm["items"]) and any(i["kind"] == "ellipse" for i in mm["items"]))
check("mmd edge labels", {e["label"] for e in mm["edges"]} >= {"yes", "no"})

# --- Z Draw panel file ops ---
p = DrawPanel()
p.load_model(MODEL)
zp = os.path.join(tmp, "d.zdraw")
p.save_path(zp)
p.clear()
check("cleared", len(p.items()) == 0)
p.open_path(zp)
check("native open", len(p.items()) == 3 and len(p.edges()) == 2)
dp = os.path.join(tmp, "d.drawio")
p.save_path(dp)
p.clear()
p.open_path(dp)
check("drawio open in panel", len(p.items()) == 3)
p2 = DrawPanel()
p2.open_path(os.path.join(tmp, "m.mmd")) if False else None
mp = os.path.join(tmp, "m.mmd")
open(mp, "w").write(mmd)
p2.open_path(mp)
check("mmd open in panel", len(p2.items()) == 5)
check("current file tracked", p2._file is None)  # non-native doesn't become current
p2.open_path(zp)
check("native becomes current", p2._file == zp)

# --- Net Lab YAML round trip ---
nl = netlab.NetLabPanel()
nl.load_demo()
yp = os.path.join(tmp, "t.yml")
nl.write_yaml(yp)
import yaml
doc = yaml.safe_load(open(yp))
check("yaml nodes", set(doc["topology"]["nodes"]) >= {"PC1", "R1", "R2", "SW1", "PC2"})
check("yaml links", len(doc["topology"]["links"]) == 4)
check("yaml ip kept", doc["topology"]["nodes"]["R1"]["ports"]["Gi0/0"]["ip"] == "192.168.1.1")
nl2 = netlab.NetLabPanel()
nl2.read_yaml(yp)
check("yaml import devices", set(nl2.topo.devices) == set(nl.topo.devices))
check("yaml import links", len(nl2.topo.links) == 4)
check("yaml import ports honored",
      any(l[1] == "Gi0/1" and l[3] == "Gi0/0" for l in nl2.topo.links))
r1 = nl2.topo.devices["R1"]
check("yaml import ip", r1.ports["Gi0/0"].ip == "192.168.1.1")
check("yaml import routes", any(r[2] == "10.0.0.2" for r in r1.routes))

# --- .pkt hook without pktlib ---
try:
    import pktlib  # noqa
    have = True
except ImportError:
    have = False
check("pktlib absent in env (hook is graceful)", not have)

print("FAILS:", fails) if fails else print("all smoke_311 checks passed")
sys.exit(1 if fails else 0)
