"""3.18.1: brand assets ship and load; Hub uses official logos only where
redistributable (Git/Docker/K8s...), generic badge otherwise (AWS!);
no pictographic emoji left in UI strings (they render as tofu on systems
without emoji fonts); welcome panel and terminal prompt are font-safe."""
import os
import re
import sys
import tempfile

sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-3181-")
from PyQt5.QtWidgets import QApplication

app = QApplication([])
fails = []


def check(name, cond):
    print(("ok " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# ---- brand assets ----
from PyQt5.QtGui import QPixmap
from PyQt5.QtSvg import QSvgRenderer

for p in ("assets/z-code.svg", "assets/z-code.png", "assets/z-code-48.png",
          "src/zcode/z-code.png"):
    check("exists: " + p, os.path.isfile(p))
check("svg renders", QSvgRenderer("assets/z-code.svg").isValid())
check("png 256 loads", QPixmap("assets/z-code.png").width() == 256)
check("png 48 loads", QPixmap("assets/z-code-48.png").width() == 48)
check("trademark note ships", os.path.isfile("assets/icons/TRADEMARKS.txt"))
check("devicon license ships",
      os.path.isfile("assets/icons/devops/LICENSE-devicon.txt"))

# ---- hub official logos ----
from zcode.mainwindow import MainWindow
from zcode.hub import _tool_icon, _OFFICIAL
from zcode.fileicons import _render_svg

w = MainWindow()
w.show()


def sig(pm):
    img = pm.toImage()
    return bytes(img.bits().asstring(img.byteCount()))


git_icon = _tool_icon("Git", "#E8B33C").pixmap(32, 32)
check("Git tile == official git logo", sig(git_icon) == sig(_render_svg("git", "#FFFFFF", 32)))
k8s_icon = _tool_icon("K8s", "#E8B33C").pixmap(32, 32)
check("K8s tile == official k8s logo", sig(k8s_icon) == sig(_render_svg("kubernetes", "#FFFFFF", 32)))
aws_icon = _tool_icon("AWS", "#E8B33C").pixmap(32, 32)
from zcode import icons as _icons
check("AWS tile is our generic cloud glyph (no redistributable logo)",
      sig(aws_icon) == sig(_icons.icon("cloud", "#E8B33C").pixmap(32, 32)))
cron_icon = _tool_icon("Cron", "#E8B33C").pixmap(32, 32)
check("Cron tile is the clock glyph",
      sig(cron_icon) == sig(_icons.icon("clock", "#E8B33C").pixmap(32, 32)))
db_icon = _tool_icon("DB | قواعد", "#E8B33C").pixmap(32, 32)
check("DB tile is the cylinder glyph",
      sig(db_icon) == sig(_icons.icon("db", "#E8B33C").pixmap(32, 32)))

sysadm = _tool_icon("SysAdmin", "#E8B33C").pixmap(32, 32)
check("SysAdmin tile == linux logo in EN-only title mode",
      sig(sysadm) == sig(_render_svg("linux", "#FFFFFF", 32)))
check("no AWS/Azure/GCP mark in official map",
      not any(v in ("amazonaws", "microsoftazure", "googlecloud")
              for v in _OFFICIAL.values()))
titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
titles_all = titles + [w.bottom_tabs.tabText(i) for i in range(w.bottom_tabs.count())]
for t in titles_all:
    check("glyph/official for: " + t,
          not _tool_icon(t, "#E8B33C").pixmap(32, 32).toImage().isNull())
icons_ok = all(not w.tools_tabs.tabIcon(i).isNull()
               for i in range(w.tools_tabs.count()))
check("every tools tab header has an icon", icons_ok)
icons_b = all(not w.bottom_tabs.tabIcon(i).isNull()
              for i in range(w.bottom_tabs.count()))
check("every bottom tab header has an icon", icons_b)
gi = titles.index("Git")
pm16 = w.tools_tabs.tabIcon(gi).pixmap(32, 32)
check("Git tab header uses official git logo",
      sig(pm16) == sig(_render_svg("git", "#FFFFFF", 32)))
pm16 = w.tools_tabs.tabIcon(gi).pixmap(32, 32)
check("Git tab header uses official git logo",
      sig(pm16) == sig(_render_svg("git", "#FFFFFF", 32)))
for t in ("Git", "Docker", "K8s"):
    check("tool present: " + t, t in titles)

# ---- no pictographic emoji anywhere in UI source ----
bad = re.compile("[\U0001F000-\U0001FAFF⚡🐳💡📁📂❓📸🏠🔴🔑💾📄🏛𝑓⬆]")
hits = []
for f in os.listdir("src/zcode"):
    if f.endswith(".py"):
        src = open("src/zcode/" + f, encoding="utf-8").read()
        for m in bad.finditer(src):
            hits.append("%s: U+%04X" % (f, ord(m.group(0))))
check("zero pictographic emoji in source", not hits)
if hits:
    print("  offenders:", hits[:8])

# terminal prompt is font-safe now
term = open("src/zcode/terminal.py", encoding="utf-8").read()
check("bash PS1 uses z brand prompt", "]z " in term and "❯" not in term)

# welcome panel builds with no emoji labels
from zcode.dashboard import Dashboard
d = Dashboard(lambda p: None, lambda: [])
labels = [l.text() for l in d.findChildren(__import__("PyQt5.QtWidgets", fromlist=["QLabel"]).QLabel)]
check("welcome labels font-safe", not any(bad.search(t) for t in labels))

w.hide()
if fails:
    print("FAILS:", fails)
    sys.exit(1)
print("smoke_320_brand OK")
