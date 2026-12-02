"""3.4.0 smoke: Z Draw canvas, model roundtrip, SVG export, auto-build."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])

from zcode import zdraw

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

p = zdraw.DrawPanel(lambda: "/tmp")
# add shapes directly
from zcode.zdraw import ShapeItem, Edge
a = ShapeItem("service", "api", 0, 0)
b = ShapeItem("database", "pg", 200, 100)
p.canvas._scene.addItem(a)
p.canvas._scene.addItem(b)
p.canvas._scene.addItem(Edge(a, b, "SQL"))
m = p.to_model()
check("model has items+edges", len(m["items"]) == 2 and len(m["edges"]) == 1 and m["edges"][0]["label"] == "SQL")

# roundtrip
p2 = zdraw.DrawPanel(lambda: "/tmp")
p2.load_model(m)
m2 = p2.to_model()
check("roundtrip", len(m2["items"]) == 2 and len(m2["edges"]) == 1)

# svg export content
svg = p.to_svg(animated=True)
check("svg animated edges", "stroke-dashoffset" in svg and "<svg" in svg)
check("svg has labels+colors", "api" in svg and "pg" in svg and "SQL" in svg)

# every palette kind renders in svg
p3 = zdraw.DrawPanel(lambda: "/tmp")
model = {"items": [], "edges": []}
for i, (kind, label, color, _cat, _badge) in enumerate(zdraw.PALETTE):
    model["items"].append({"kind": kind, "label": kind, "x": i * 60, "y": 0,
                           "w": 100, "h": 60, "color": color})
p3.load_model(model)
svg3 = p3.to_svg()
check("all shape kinds render", all(k in svg3 for k, _l, _c, _cat, _b in zdraw.PALETTE))

# autobuild
d = tempfile.mkdtemp()
open(os.path.join(d, "docker-compose.yml"), "w").write(
    'version: "3"\nservices:\n  web:\n    image: node:20\n  db:\n    image: postgres:16\n  cache:\n    image: redis:7\n')
open(os.path.join(d, "deploy.yaml"), "w").write("apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web\n")
open(os.path.join(d, "Dockerfile"), "w").write("FROM node:20\n")
model = zdraw.autobuild(d)
kinds = [i["kind"] for i in model["items"]]
check("autobuild kinds", "container" in kinds and "database" in kinds and "cache" in kinds and "k8s_deploy" in kinds)
check("autobuild edges", len(model["edges"]) >= 2)
p4 = zdraw.DrawPanel(lambda: d)
p4.auto_build()
check("auto_build loads canvas", len(p4.items()) >= 4)
check("compose parser", zdraw._compose_services(os.path.join(d, "docker-compose.yml")) == [("web", "node:20"), ("db", "postgres:16"), ("cache", "redis:7")])
check("k8s parser", ("Deployment", "web") in zdraw._k8s_kinds(os.path.join(d, "deploy.yaml")))
check("empty project honest", zdraw.autobuild(tempfile.mkdtemp())["items"] == [])

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
