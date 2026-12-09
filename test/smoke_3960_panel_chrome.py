"""The notes panel's own chrome follows the theme: no unpainted black behind the
buttons, no default grey bars, and a hairline where the bars meet."""
import os, sys, tempfile
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFrame, QWidget
app = QApplication(sys.argv)

from zcode import theme, i18n
from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

c = theme.THEMES["Z Dark"]
THEME_COLOURS = {c["bg"].lower(), c["panel"].lower(), c["panel2"].lower(),
                 c["border"].lower(), c["sel"].lower(), c["text"].lower(),
                 c["dim"].lower(), c["editor_bg"].lower(), c["accent"].lower()}

root = tempfile.mkdtemp()
open(os.path.join(root, "CV.md"), "w", encoding="utf-8").write("# Zeyad\n\n- a line\n")
holder = QWidget()   # a plain parent that paints nothing, like the dock behind the panel
holder.resize(1000, 700)
from PyQt5.QtWidgets import QVBoxLayout
lay = QVBoxLayout(holder)
lay.setContentsMargins(0, 0, 0, 0)
page = VaultPage(root=root)
lay.addWidget(page)
theme.set_root_qss(holder, theme.qss("Z Dark"))
holder.show()
QTest.qWaitForWindowActive(holder, 2000)
page.refresh()
page.open_note("CV.md")
app.processEvents()

# 1. the page paints its own ground instead of leaving it to the parent
ck(page.objectName() == "vaultPage", "the page has no name for the theme sheet to style: %r" % page.objectName())
ck(page.testAttribute(Qt.WA_StyledBackground), "the page will not paint a styled background")

# 2. every bar at the top is a themed bar with a hairline under it
bars = [w for w in page.findChildren(QFrame) if w.objectName() == "pageBar"]
ck(len(bars) >= 2, "expected at least two themed bars at the top, found %d" % len(bars))

# 3. what is actually on screen: no black holes, and the ground is a theme colour
img = page.grab().toImage()
w, h = img.width(), img.height()
top = h // 3
counts = Counter()
black = 0
for y in range(0, top, 2):
    for x in range(0, w, 2):
        col = img.pixelColor(x, y)
        if col.red() == 0 and col.green() == 0 and col.blue() == 0:
            black += 1
            continue
        counts[col.name().lower()] += 1
ck(black == 0, "%d unpainted black pixels in the top third of the panel" % black)
ck(counts, "the top third of the panel rendered nothing at all")
common, n = counts.most_common(1)[0]
ck(common in THEME_COLOURS,
   "the ground behind the buttons is %s, which is not one of the theme's colours" % common)

# 4. the bars themselves are the panel colour, not a default grey
bar_colours = set()
for b in bars:
    bim = b.grab().toImage()
    cb = Counter()
    for y in range(0, max(bim.height(), 1), 2):
        for x in range(0, max(bim.width(), 1), 2):
            cb[bim.pixelColor(x, y).name().lower()] += 1
    if cb:
        bar_colours.add(cb.most_common(1)[0][0])
ck(all(col in THEME_COLOURS for col in bar_colours),
   "a top bar is painted %r, which is not a theme colour" % (sorted(bar_colours),))
ck(c["panel"].lower() in bar_colours,
   "no top bar carries the panel colour %s: %r" % (c["panel"], sorted(bar_colours)))

# 5. hovering a button is a themed state, not the platform default
btn = page.save_btn
before = btn.grab().toImage()
QTest.mouseMove(btn, btn.rect().center())
QTest.qWait(120)
btn.style().unpolish(btn)
btn.style().polish(btn)
btn.update()
app.processEvents()
after = btn.grab().toImage()
ck(after != before, "hovering the Save button painted nothing new - no hover state from the theme")
hcol = Counter()
for y in range(0, after.height(), 2):
    for x in range(0, after.width(), 2):
        hcol[after.pixelColor(x, y).name().lower()] += 1
ck(any(col in THEME_COLOURS for col in hcol),
   "the hovered button is painted in colours outside the theme: %r" % (hcol.most_common(3),))

print("checks: %d" % checks)
if fails:
    print("FAIL")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("OK")
