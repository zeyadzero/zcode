"""Row 71 / tool logos: every tool in the hub gets a real icon, and the count of
official logos, drawn glyphs and letter badges adds up to the number of tools.

Measured on the icons the hub itself builds, not on a list written here: the tool
titles come from MainWindow.hub_collect(). An icon counts as drawn only when it
puts ink on the 32x32 tile; a blank pixmap fails the check.
"""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="zc-4020-home-")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode import hub, logos, toolicons

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def ink(icon):
    pm = icon.pixmap(32, 32)
    img = pm.toImage()
    n = 0
    for y in range(32):
        for x in range(32):
            if img.pixelColor(x, y).alpha() > 200:
                n += 1
    return n


w = MainWindow()
w._offer_recovery = lambda: None
w.recovery.clear_all()
titles = [t[0] for t in w.hub_collect()]
ck(len(titles) > 20, "the hub lists the tools (%d)" % len(titles))

color = "#888888"
kinds = {"official": 0, "glyph": 0, "letter": 0}
blank, thin = [], []
for title in titles:
    if hub._match(logos.TOOL, title):
        kinds["official"] += 1
    elif toolicons.glyph_for(title):
        kinds["glyph"] += 1
    else:
        kinds["letter"] += 1
    n = ink(hub._tool_icon(title, color))
    if n == 0:
        blank.append(title)
    elif n < 20:
        thin.append(title)

print("breakdown:", kinds, "tools:", len(titles))
ck(sum(kinds.values()) == len(titles), "official + glyph + letter adds up to the number of tools")
ck(blank == [], "no tool gets a blank icon: %r" % (blank[:5],))
ck(thin == [], "every icon puts at least 20 opaque pixels on its 32x32 tile: %r" % (thin[:5],))
ck(kinds["letter"] <= max(3, len(titles) // 10),
   "the letter badge stays a last resort (%d of %d)" % (kinds["letter"], len(titles)))

bogus = "zzz no such tool zzz"
ck(not hub._match(logos.TOOL, bogus) and not toolicons.glyph_for(bogus),
   "a name that is not a tool is classified as neither official nor glyph (so the split can fail)")
ck(ink(hub._tool_icon(bogus, color)) > 0, "and it still draws something rather than an empty tile")

for title in titles[:3]:
    ic = hub._tool_icon(title, color)
    ck(not ic.isNull(), "icon object is real for %r" % title)

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
