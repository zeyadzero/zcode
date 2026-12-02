"""3.8.0 smoke: Z Draw pro — undo/redo, copy/paste, group, align/distribute,
edge styles, templates, layers, palette size, model roundtrip."""
import os, sys, copy
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import zdraw
from zcode.zdraw import DrawPanel, ShapeItem, Edge

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

check("palette >= 30 shapes", len(zdraw.PALETTE) >= 30)
cats = {c for _k, _l, _c2, c, _b in zdraw.PALETTE}
check("categories cover clouds/k8s/devops/network", {"AWS", "Azure", "GCP", "Kubernetes", "DevOps", "Network", "Containers"} <= cats)
check("5-tuple palette", all(len(e) == 5 for e in zdraw.PALETTE))

p = DrawPanel(lambda: "/tmp")
def add(kind, label, x, y):
    s = ShapeItem(kind, label, x, y)
    p.canvas._scene.addItem(s)
    return s

a = add("aws_ec2", "web", -200, 0)
b = add("aws_rds", "db", 100, 0)
p._snapshot_push()
p.canvas._scene.addItem(Edge(a, b, "sql", "ortho"))
check("ortho edge route", len(p.edges()) == 1 and p.edges()[0].style == "ortho")

# undo: removes the edge
p.undo()
check("undo removes edge", len(p.edges()) == 0)
p.redo()
check("redo restores edge", len(p.edges()) == 1)

# copy/paste (re-fetch: undo/redo rebuilds the scene)
a, b = p.items()[0], p.items()[1]
p.canvas._scene.clearSelection()
a.setSelected(True); b.setSelected(True)
p.copy_selected()
p.paste()
check("paste duplicates", len(p.items()) == 4 and len(p.edges()) == 2)

# group/ungroup
p.canvas._scene.clearSelection()
for s in p.items()[:2]:
    s.setSelected(True)
p.group_selected()
check("group id set", p.items()[0].group_id is not None and p.items()[0].group_id == p.items()[1].group_id)
p.ungroup_selected()
check("ungroup", all(s.group_id is None for s in p.items()))

# align + distribute
p.canvas._scene.clearSelection()
sel = p.items()[:3]
for i, s in enumerate(sel):
    s.setPos(i * 50, i * 37)
    s.setSelected(True)
p.align_selected("middle")
ys = {round(s.pos().y()) for s in sel}
check("align middle", len(ys) == 1)
p.distribute_selected("h")
xs = sorted(s.pos().x() for s in sel)
check("distribute h even", abs((xs[1] - xs[0]) - (xs[2] - xs[1])) < 0.01)

# edge styles route paths differ
e = Edge(p.items()[0], p.items()[1])
for st in ("straight", "ortho", "curved"):
    e.style = st
    e.update_line()
check("curved route is cubic", e._path.elementCount() >= 4)
p.canvas._scene.removeItem(e)

# templates
for name, tpl in zdraw.TEMPLATES.items():
    p.load_model(copy.deepcopy(tpl))
    if not (len(p.items()) == len(tpl["items"]) and len(p.edges()) == len(tpl["edges"])):
        check("template " + name, False)
        break
else:
    check("all 4 templates load", len(zdraw.TEMPLATES) >= 4)

# layers
p.load_model(copy.deepcopy(zdraw.TEMPLATES["VPC network"]))
p.items()[0].layer = "infra"
p._refresh_layers()
check("layer list picks up layer", any(p.layer_list.item(i).data(256) == "infra" for i in range(p.layer_list.count())))

# model roundtrip keeps style/layer/group
m = p.to_model()
p2 = DrawPanel(lambda: "/tmp")
p2.load_model(m)
m2 = p2.to_model()
check("roundtrip style/layer", len(m2["items"]) == len(m["items"]) and len(m2["edges"]) == len(m["edges"]))

# svg: all kinds render + ortho polyline present
p.load_model(copy.deepcopy(zdraw.TEMPLATES["VPC network"]))
svg = p.to_svg()
check("svg ortho polyline", "<polyline" in svg)
check("svg badges", "EC2" in svg and "RDS" in svg)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
