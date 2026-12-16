"""Row 378: a dock tab label is never cut to a stub, and every tab stays reachable.

With nineteen tools open in a 700 px dock the strip showed "E…", "P…", "Ex…" - a one-letter label
identifies nothing, and the tooltip was the only way to find a tab. A tab now keeps at least five
characters, and the tabs that do not fit are reached with the paging arrows. Row 329's rule is kept:
no empty label and no icon-only tab.
"""
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_floor_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QTabWidget, QWidget
app = QApplication([])
from zcode.fitbar import FitTabBar

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

NAMES = ["Explain", "Net Lab", "Digest", "JSON graph", "ERD from text", "Canvas",
         "Repo architecture", "Plugins", "Tool Installer", "Health", "Web", "Web Servers",
         "ShTrace", "Notes", "Crypto", "Charts", "Metrics", "Monitor", "Logs"]

class Dock(QWidget):
    """A dock of the width that produced the defect."""
    def __init__(self, w):
        super().__init__(); self._w = w; self.setFixedSize(w, 60)

def build(width):
    # the app's own strip, not a copy of its settings: ScrollTabs builds the bar, so a change to
    # the floor or the paging in the product is what this test measures
    host = Dock(width)
    from zcode.scrolltabs import ScrollTabs
    tw = ScrollTabs(host)
    bar = tw.tabBar()
    host._tw = tw
    for nm in NAMES:
        tw.addTab(QWidget(), nm)
    tw.setGeometry(0, 0, width, 30)
    host.show()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)
    bar.refit()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)
    return host, tw, bar

host, tw, bar = build(700)
visible = [i for i in range(tw.count()) if bar.isTabVisible(i)]
texts = [bar.tabText(i) for i in visible]
ck(bool(visible), "some tabs are on screen at 700 px", visible[:4])
ck(all(len(t.strip("…")) >= 5 for t in texts), "no visible label is shorter than five characters", texts)
widths = [bar.tabRect(i).width() for i in visible]
ck(all(w >= 40 for w in widths), "and each tab is at least a five-character width", widths)
ck(len(visible) < tw.count(), "with nineteen tabs in 700 px, some are paged away", (len(visible), tw.count()))

# every tab is reachable: page with the arrow until nothing new appears
seen = set(visible)
stuck = 0
for _ in range(tw.count() * 4 + 8):
    before = set(i for i in range(tw.count()) if bar.isTabVisible(i))
    bar.page(+1)
    for _ in range(5):
        app.processEvents(); time.sleep(0.01)
    after = set(i for i in range(tw.count()) if bar.isTabVisible(i))
    seen |= after
    stuck = stuck + 1 if after == before else 0
    if stuck >= 4:          # four clicks that moved nothing: the strip is at its end
        break
ck(seen == set(range(tw.count())), "every tab can be reached with the arrows",
   "reached %d of %d" % (len(seen), tw.count()))

# a wider dock shows more of them, whole, and a dock wide enough shows them all
host2, tw2, bar2 = build(1400)
vis2 = [i for i in range(tw2.count()) if bar2.isTabVisible(i)]
ck(len(vis2) > len(visible), "a wider dock shows more tabs than the narrow one", (len(vis2), len(visible)))
ck(all("…" not in bar2.tabText(i) for i in vis2), "and none of them is elided", "")
host3, tw3, bar3 = build(2200)
vis3 = [i for i in range(tw3.count()) if bar3.isTabVisible(i)]
ck(len(vis3) == tw3.count(), "a dock wide enough shows every tab", (len(vis3), tw3.count()))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
