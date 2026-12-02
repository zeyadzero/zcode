"""3.10.1 (Net Lab icons, a.k.a. requested 3.9.1) smoke."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import netlab
from zcode.iconpack import IconLib

fails = []
def check(name, cond):
    if cond:
        print("ok -", name)
    else:
        fails.append(name)
        print("FAIL -", name)

tmp = tempfile.mkdtemp()
netlab.MAP_FILE = os.path.join(tmp, "map.json")

# bundled net pack present
lib = IconLib()
net_icons = [i for i in lib.icons if i["pack"] == "net"]
check("net pack bundled (30+)", len(net_icons) >= 30)
check("net pack license", all(i["license"].startswith("Unlicense") for i in net_icons))
check("router pixmap renders", not lib.pixmap("net/router.svg", 48).isNull())

# resolve logic
check("default map resolves router", netlab.resolve_icon("router") == "net/router.svg")
check("custom wins", netlab.resolve_icon("router", "k8s/pod.svg") == "k8s/pod.svg")
m = netlab.load_icon_map()
m["router"] = ""
netlab.save_icon_map(m)
check("empty map entry = built-in", netlab.resolve_icon("router", None, netlab.load_icon_map()) == "")
check("map file chmod path written", os.path.isfile(netlab.MAP_FILE))
m2 = netlab.load_icon_map()
m2["switch"] = "net/switch multilayer.svg"
netlab.save_icon_map(m2)
check("map persists", netlab.load_icon_map()["switch"] == "net/switch multilayer.svg")
check("bad id falls back", netlab.resolve_icon("pc", None, {"pc": "nope/missing.svg"}) == "")

# panel: custom icons + persistence
import zcode.iconpack as ip
ip.USER_PACKS_DIR = os.path.join(tmp, "userpacks")
panel = netlab.NetLabPanel()
panel.load_demo()
panel.custom_icons["R1"] = "net/router2.svg"
it = panel.node("R1")
it.icon_id = "net/router2.svg"
check("node uses custom icon", it._current_icon() == "net/router2.svg")
panel.reset_device_icon("R1")
panel.icon_map = dict(netlab.DEFAULT_ICON_MAP)
check("reset restores map default", it._current_icon() == "net/router.svg" and "R1" not in panel.custom_icons)

# save/load round trip with icons (bypass dialogs via internals)
panel.custom_icons = {"R1": "net/router2.svg", "PC1": "net/laptop.svg"}
out = os.path.join(tmp, "topo.json")
with open(out, "w") as f:
    json.dump({"topology": panel.topo.to_dict(), "icons": panel.custom_icons}, f)
data = json.load(open(out))
panel2 = netlab.NetLabPanel()
panel2.topo = netlab.Topology.from_dict(data["topology"])
panel2.custom_icons = dict(data.get("icons", {}))
panel2._redraw_all()
check("icons survive save/load", panel2.node("R1").icon_id == "net/router2.svg"
      and panel2.node("PC1").icon_id == "net/laptop.svg")

# backward compat: plain old-format topology json
old = os.path.join(tmp, "old.json")
with open(old, "w") as f:
    json.dump(panel.topo.to_dict(), f)
data = json.load(open(old))
check("old format has no icons key", "topology" not in data)
panel3 = netlab.NetLabPanel()
panel3.topo = netlab.Topology.from_dict(data)
panel3.custom_icons = {}
panel3._redraw_all()
check("old topology loads", len(panel3.topo.devices) >= 4)

# stand-in demo pack import (like user importing Cisco's zip)
demopack = os.path.join(tmp, "pt-style")
os.makedirs(demopack)
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
       '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
       '<stop offset="0" stop-color="#B266FF"/><stop offset="1" stop-color="#5C1F99"/></linearGradient></defs>'
       '<polygon points="32,4 60,20 60,44 32,60 4,44 4,20" fill="url(#g)" stroke="#2D0A55" stroke-width="2"/>'
       '<circle cx="32" cy="32" r="10" fill="#FFFFFF"/></svg>')
open(os.path.join(demopack, "hex-router.svg"), "w").write(svg)
open(os.path.join(demopack, "hex-switch.svg"), "w").write(svg.replace("#B266FF", "#33CC99").replace("#5C1F99", "#0F6647"))
n, msg = IconLib().import_pack(demopack)
check("demo pack imported", n == 2)
lib2 = IconLib()
check("imported pack indexed", any(i["id"].endswith("hex-router.svg") for i in lib2.icons))

# paint smoke: device with every kind + icons doesn't crash
from PyQt5.QtGui import QPixmap, QPainter
panel4 = netlab.NetLabPanel()
panel4.load_demo()
for name in panel4.topo.devices:
    node = panel4.node(name)
    pm = QPixmap(120, 120)
    pm.fill()
    p = QPainter(pm)
    node.paint(p, None, None)
    p.end()
check("paint all kinds ok", True)

print("FAILS:", fails) if fails else print("all smoke_391 checks passed")
sys.exit(1 if fails else 0)
