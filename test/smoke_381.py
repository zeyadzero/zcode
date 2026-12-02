"""3.8.1 smoke: icon packs (bundled licenses, search, pixmap, import, icon nodes)."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.iconpack import IconLib, PACK_LICENSES
from zcode.zdraw import DrawPanel, ShapeItem

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

lib = IconLib()
check("bundled icons >= 40", len(lib.icons) >= 40)
check("categories", {"k8s", "devops", "brands"} <= set(lib.categories()))
check("licenses tracked", all(i["license"] in ("Apache-2.0", "MIT", "CC0-1.0", "Unlicense (public domain)") for i in lib.icons if i["cat"] in PACK_LICENSES))
check("search", any("docker" in i["id"] for i in lib.search("docker")))
check("search by cat", all(i["cat"] == "k8s" for i in lib.search("", "k8s")))
check("pixmap renders", not lib.pixmap("k8s/pod.svg", 48).isNull())
check("svg base64", len(lib.svg_base64("devops/git.svg")) > 100)
check("licenses text", "Apache-2.0" in lib.licenses_text() and "MIT" in lib.licenses_text())

# import pack from folder
import shutil
d = tempfile.mkdtemp()
packname = os.path.basename(d)
open(os.path.join(d, "custom-icon.svg"), "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><rect width="24" height="24" fill="red"/></svg>')
count, msg = lib.import_pack(d)
shutil.rmtree(os.path.join(os.path.expanduser("~/.local/share/z-code/iconpacks"), packname), ignore_errors=True)
check("import folder", count == 1 and any(i["name"] == "custom icon" for i in lib.icons))
check("imported is user-licensed", any(i["license"] == "user-imported" and i["name"] == "custom icon" for i in lib.icons))
check("import bad path honest", lib.import_pack("/nope/missing")[0] == 0)

# icon nodes in draw
p = DrawPanel(lambda: "/tmp")
check("icons tab populated", p.icon_list.count() >= 40)
s = ShapeItem("icon", "docker", 0, 0)
s.icon_id = "devops/docker.svg"
p.canvas._scene.addItem(s)
m = p.to_model()
check("icon in model", m["items"][0]["icon"] == "devops/docker.svg")
check("svg embeds icon", "base64" in p.to_svg())
p2 = DrawPanel(lambda: "/tmp")
p2.load_model(m)
check("icon roundtrip", p2.items()[0].icon_id == "devops/docker.svg")

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
