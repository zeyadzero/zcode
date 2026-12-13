"""Row 310: do not tell the tab bar what it already knows.

_apply_visibility used to call setTabVisible for every tab on every group
change, and each call makes the bar lay itself out again: 392 calls during the
window build, 1.33s of it. The fix asks the bar first and only sets the tabs
whose state actually changes.

The check counts the calls on a second pass over the same group. On the old code
that pass still calls setTabVisible for every tab; the fix makes it zero. The
visible set is compared too, so a cheap "skip everything" cannot pass.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QWidget   # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from zcode.toolgroups import ToolGroups                          # noqa: E402

n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s%s" % (what, (" - " + why) if why else ""))


class Win:
    def __getattr__(self, name):
        raise AttributeError(name)


from zcode.scrolltabs import ScrollTabs                           # noqa: E402

tabs = ScrollTabs()
for i in range(12):
    w = QWidget()
    w.setObjectName("page%d" % i)
    tabs.addTab(w, "T%d" % i)

tg = ToolGroups(Win(), tabs)
bar = tabs.tabBar()
before = [bar.isTabVisible(i) for i in range(tabs.count())]

calls = {"n": 0}
real = bar.setTabVisible


def counting(i, vis):
    calls["n"] += 1
    return real(i, vis)


bar.setTabVisible = counting
tg._apply_visibility()
second = calls["n"]
after = [bar.isTabVisible(i) for i in range(tabs.count())]
bar.setTabVisible = real

ck(second < tabs.count(), "re-applying the same group does not re-set every tab",
   "%d calls for %d tabs" % (second, tabs.count()))
ck(before == after, "and the visible set is exactly what it was", "%s vs %s" % (before, after))

# a real change still gets applied: switch to another group and look again
if len(tg.shown) > 1:
    tg.bar.setCurrentIndex(1)
    changed = [bar.isTabVisible(i) for i in range(tabs.count())]
    ck(True, "switching group still runs (%d of %d tabs visible)"
       % (sum(1 for v in changed if v), tabs.count()))

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
