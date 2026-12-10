"""Row 226, first half: the Generate menu fits a laptop screen.

34 generators in one flat menu needed 880 px on a 768 px laptop, so the last
ones came up clipped. They are grouped by what they make; every generator is
still in the menu exactly once, and every group fits 720 px."""
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="/tmp/genmenu-")
os.environ.pop("QT_QPA_PLATFORM", None)      # real font metrics
os.environ.setdefault("DISPLAY", ":99")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow, GEN_GROUPS, generator_group
from zcode.generators import GENERATORS

ROOM = 720
fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

w = MainWindow(); w.resize(1200, 800); w.show()
t0 = time.time()
while time.time() - t0 < 1.2:
    app.processEvents(); time.sleep(0.03)

gen = None
for act in w.menuBar().actions():
    if act.menu() is not None and act.text().split("|")[0].strip() == "Generate":
        gen = act.menu()
chk("the Generate menu is in the bar", gen is not None)

subs = [a.menu() for a in gen.actions() if a.menu() is not None]
chk("it is split into the groups it declares", len(subs) == len(GEN_GROUPS), len(subs))
heights = [s.sizeHint().height() for s in subs]
chk("every group fits a laptop screen", all(h <= ROOM for h in heights), heights)
chk("and the menu itself is short now", gen.sizeHint().height() <= ROOM, gen.sizeHint().height())

names = []
for s in subs:
    names += [a.text() for a in s.actions() if not a.isSeparator()]
want = [g["name"] for g in GENERATORS]
chk("every generator is still in the menu", sorted(names) == sorted(want), len(names))
chk("and none is listed twice", len(names) == len(set(names)), len(names) - len(set(names)))

bad = [g["name"] for g in GENERATORS if generator_group(g["name"]) not in dict(GEN_GROUPS)]
chk("no generator falls outside the groups", not bad, bad)
chk("a name that matches nothing still lands somewhere",
    generator_group("something brand new") == "repo", generator_group("something brand new"))
# the delivered frame is /tmp/shot226.py's annotated popup shot; a plain window grab
# here would silently overwrite it (it did once, and the frame showed no menu at all)
w.grab().save("/tmp/r226-gen-menu-raw.png")

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
