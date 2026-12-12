"""Row 75: a plugin tab carries a real motif, not a two-letter badge.

The register's last open complaint for row 75: a tab that comes from a plugin with a
title nobody knows fell back to a neutral letter badge, because the plugin API had no
icon field at all. A plugin now names a motif ("docker", "server") and the tab carries
the same drawing the built-in tool of that name carries; an unknown name still falls
back to the label, because a wrong picture is worse than a neutral one.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-75p-")

from PyQt5.QtWidgets import QApplication, QTabWidget, QLabel  # noqa: E402

app = QApplication([])
from zcode import toolicons  # noqa: E402
from zcode.plugins import PluginAPI  # noqa: E402
from zcode import hub  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


def opaque(icon):
    img = icon.pixmap(32, 32).toImage()
    return sum(1 for y in range(img.height()) for x in range(img.width())
               if img.pixelColor(x, y).alpha() > 40)


# ---- 1. the plugin API records the motif and leaves the tab list alone ----
api = PluginAPI("demo.py")
w = QLabel("x")
api.add_tab("Cats | قطط", w, icon="docker")
check(api.tabs == [("Cats | قطط", w)], "add_tab keeps the (title, widget) shape older plugins unpack")
check(api.tab_icons == {"Cats | قطط": "docker"}, "the motif is recorded for that title")
api.add_tab("No icon | بلا أيقونة", QLabel("y"))
check("No icon | بلا أيقونة" not in api.tab_icons, "a tab with no icon records nothing")

# ---- 2. named motifs resolve, unknown names refuse ----
check(toolicons.glyph_named("docker") == "docker", "glyph_named('docker') resolves")
check(toolicons.glyph_named("  DOCKER ") == "docker", "case and spaces do not matter")
check(toolicons.glyph_named("definitely-not-a-motif") == "", "an unknown name returns nothing, not a guess")
check(toolicons.glyph_named("") == "", "an empty name returns nothing")

# ---- 3. the hub draws the named motif, and the badge only without one ----
accent = "#2F6FEB"
title = "Cats | قطط"
named = hub._tool_icon(title, accent, "docker")
plain = hub._tool_icon(title, accent)
check(opaque(named) > 20, "the named motif is a real drawing (%d opaque pixels)" % opaque(named))
check(opaque(plain) > 20, "the fallback badge is still drawn (%d opaque pixels)" % opaque(plain))
check(named.pixmap(32, 32).toImage() != plain.pixmap(32, 32).toImage(),
      "a plugin that names a motif does not get the letter badge")

# ---- 4. the strip keeps the plugin's icon through the theme refresh ----
strip = QTabWidget()
i = strip.addTab(QLabel("z"), title)
strip.setTabIcon(i, hub._tool_icon(strip.tabText(i), accent, "docker"))
before = strip.tabIcon(i).pixmap(32, 32).toImage()
hub._tool_icon(strip.tabText(i), accent)          # what an unknown title would get
after = strip.tabIcon(i).pixmap(32, 32).toImage()
check(before == after, "the icon set from the motif survives a later plain lookup")

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
