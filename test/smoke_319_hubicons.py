"""3.18.0: per-type file icons (explorer + tabs, theme-aware, fallback for
unknown types) and the Hub launcher (38 tools, search, detach -> external
window -> re-dock, persisted across restarts)."""
import os
import sys
import tempfile

sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-318-")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QSettings

app = QApplication([])
from zcode.fileicons import file_icon  # noqa: E402
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []


def check(name, cond):
    if cond:
        print("ok", name)
    else:
        fails.append(name)
        print("FAIL", name)


def _sig(icon):
    pm = icon.pixmap(16, 16)
    img = pm.toImage()
    return bytes(img.bits().asstring(img.byteCount()))


# ---- icons ----
cases = ["a.py", "b.js", "c.ts", "d.json", "e.yaml", "f.md", "g.html",
         "h.css", "i.sh", "j.tf", "k.go", "l.sql", "m.png", "n.pdf",
         "o.zip", "p.txt", "q.ini", "Dockerfile", ".env", ".gitignore",
         "docker-compose.yml", "package.json", "strange.qrs"]
tmp = tempfile.mkdtemp()
sigs = {}
for f in cases:
    p = os.path.join(tmp, f)
    open(p, "w").write("x\n")
    ic = file_icon(p, is_dir=False)
    check("icon not null: " + f, not ic.isNull() and ic.pixmap(16, 16).width() > 0)
    sigs[f] = _sig(ic)
# different types, different art
check("py != js art", sigs["a.py"] != sigs["b.js"])
check("py != yaml art", sigs["a.py"] != sigs["e.yaml"])
check("pdf != txt art", sigs["n.pdf"] != sigs["p.txt"])
# dirs
for d, brand in (("node_modules", True), (".git", True), ("plaindir", False)):
    p = os.path.join(tmp, d)
    os.makedirs(p)
    ic = file_icon(p, is_dir=True)
    check("dir icon: " + d, not ic.isNull() and ic.pixmap(16, 16).width() > 0)
check("folder != node_modules art",
      _sig(file_icon(os.path.join(tmp, "plaindir"), True)) !=
      _sig(file_icon(os.path.join(tmp, "node_modules"), True)))
# mono icons follow the theme foreground (visible on dark AND light)
from zcode.fileicons import _render_svg  # noqa: E402
import re


def lum(pm):
    img = pm.toImage()
    vals = []
    for x in range(0, img.width(), 4):
        for y in range(0, img.height(), 4):
            c = img.pixelColor(x, y)
            if c.alpha() > 100:
                vals.append(0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue())
    return sum(vals) / len(vals) if vals else -1


dark_md = lum(_render_svg("markdown", "#E6EDF3", 32))
light_md = lum(_render_svg("markdown", "#1F2328", 32))
check("markdown mono bright on dark theme", dark_md > 120)
check("markdown mono dark on light theme", 0 <= light_md < 100)

# ---- main window wiring ----
w = MainWindow()
w.resize(1300, 800)
w.show()
p = os.path.join(tmp, "a.py")
w.open_path(p)
_i = [w.tabs.tabText(k) for k in range(w.tabs.count())].index("a.py")
check("tab icon set", not w.tabs.tabIcon(_i).isNull())
model = w.explorer.model
idx = model.index(os.path.join(tmp, "b.js"))
ic = model.data(idx, Qt.DecorationRole)
check("explorer model icon", ic is not None and not ic.isNull())

# ---- hub ----
items = w.hub_collect()
check("hub lists all tools (>= 35)", len(items) >= 35)
from zcode.hub import HubDialog  # noqa: E402
dlg = HubDialog(w)
dlg.search.setText("docker")
vis = [dlg.list.item(i).data(Qt.UserRole) for i in range(dlg.list.count())
       if not dlg.list.item(i).isHidden()]
check("hub filter narrows to docker", vis == ["Docker", "Docker build"])
dlg.search.setText("")
# detach / re-dock roundtrip
w.detach_tool("API")
check("detached window exists", "API" in w._detached)
check("tab removed while detached",
      all(w.tools_tabs.tabText(i) != "API" for i in range(w.tools_tabs.count())))
st = QSettings("Zeyad", "Z Code")
check("detached state persisted", "API" in (st.value("hub_detached", []) or []))
w.redock("API")
check("re-docked", "API" not in getattr(w, "_detached", {}))
check("tab restored",
      any(w.tools_tabs.tabText(i) == "API" for i in range(w.tools_tabs.count())))
check("persist cleared", "API" not in (st.value("hub_detached", []) or []))
# detached windows come back after a restart (same QSettings dir)
w.detach_tool("Cron")
w.hide()
w.deleteLater()
app.processEvents()
w2 = MainWindow()
app.processEvents()
check("Cron re-detached after restart", "Cron" in getattr(w2, "_detached", {}))
w2.redock("Cron")
w2.hide()

dlg.close()
if fails:
    print("FAILS:", fails)
    sys.exit(1)
print("smoke_319_hubicons OK")
