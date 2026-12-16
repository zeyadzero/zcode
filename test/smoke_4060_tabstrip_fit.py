"""Row 64b / 233 (Zeyad's screen): the tools dock strips never hide a tab behind an arrow
and never draw a name cut in the middle.

Runs on a real X display (Xvfb + a window manager): the offscreen plugin forces its
own sizes, so a strip measured there says nothing about a real window.

The two widths are imposed ON THE STRIPS, not on the window: resizing the window left the
dock at 453 px in both cases, so "WIDE" and "NARROW" were the same measurement twice
(found 16 Dec 16:22). Each strip is measured at its own width and the child reports the width
it actually got, so a harness that cannot impose a width says so instead of passing.

Row 400 lesson applied to this file: the child's death must not read as eight failed checks.
If the child prints nothing, the parent prints its stderr and exits 2 (HARNESS ERROR).
"""
import os, sys, subprocess
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, PYTHONPATH=SITE)
env.pop("QT_QPA_PLATFORM", None)

CHILD = r'''
import sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None
try: w.recovery.clear_all()
except Exception: pass
if getattr(w, "lang", "en") != "ar":
    w.toggle_language()
w.tools_dock.setVisible(True); w.tools_dock.raise_()
w.show()
for _ in range(80): app.processEvents(); time.sleep(0.01)
g = w.tool_groups
if "ops" in list(g.shown):
    g.bar.setCurrentIndex(list(g.shown).index("ops"))
for _ in range(60): app.processEvents(); time.sleep(0.01)

def report(tag, want):
    # impose the width on the strip itself; the window resize alone did not reach the dock
    w.tools_tabs.setFixedWidth(want)
    g.bar.setFixedWidth(want)
    for _ in range(60): app.processEvents(); time.sleep(0.01)
    out = []
    for name, bar in (("group", g.bar), ("tool", w.tools_tabs.tabBar())):
        fm = bar.fontMetrics()
        vis = [i for i in range(bar.count()) if bar.isTabVisible(i)]
        cut = [bar.tabText(i) for i in vis
               if bar.tabText(i) and fm.horizontalAdvance(bar.tabText(i)) > bar.tabRect(i).width() - 4]
        empty = [i for i in vis if not bar.tabText(i)]
        out.append("%%s n=%%d vis=%%d w=%%d elide=%%s cut=%%s empty=%%d"
                   %% (name, bar.count(), len(vis), bar.width(), bar.elideMode(), cut, len(empty)))
    out.append("arrows=%%s/%%s" %% (g.gprev.isVisible(), g.gnext.isVisible()))
    out.append("want=%%d" %% want)
    print(tag, " | ".join(out), flush=True)

report("WIDE", 719)
report("NARROW", 453)
''' % SRC

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

p = os.path.join("/tmp", "tabfit.py")
open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
print((r.stdout or "").strip()[:600])
# the shared rule (test/harness_guard.py): no measurement line means the harness failed,
# never that the eight checks failed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_guard import require_lines
require_lines(r.stdout, r, ("WIDE", "NARROW"),
              "the child printed no measurement line - it died before reporting")

for tag in ("WIDE", "NARROW"):
    line = next((l for l in (r.stdout or "").splitlines() if l.startswith(tag)), "")
    grp = line.split("group n=", 1)[1].split(" | ")[0] if "group n=" in line else ""
    tool = line.split("tool n=", 1)[1].split(" | ")[0] if "tool n=" in line else ""
    # the harness must have imposed a real width, and both strips must have taken it
    import re
    gw = re.search(r"group n=\d+ vis=\d+ w=(\d+)", line)
    tw = re.search(r"tool n=\d+ vis=\d+ w=(\d+)", line)
    want = re.search(r"want=(\d+)", line)
    got = min(int(gw.group(1)) if gw else 0, int(tw.group(1)) if tw else 0)
    ck(bool(want) and got >= int(want.group(1)) - 4,
       "%s: the strip took the width the harness imposed" % tag,
       "got %d, wanted %s" % (got, want.group(1) if want else "?"))
    ck("cut=[]" in grp and "empty=0" in grp, "%s: every group name is whole on the strip" % tag, grp)
    m = re.search(r"group n=(\d+) vis=(\d+)", line)
    ck(bool(m) and m.group(1) == m.group(2), "%s: every group is on the row (none hidden)" % tag, grp)
    ck("cut=[]" in tool and "empty=0" in tool, "%s: every tool name is whole on the strip" % tag, tool)
    ck("arrows=False/False" in line, "%s: no ‹ › arrows on the group strip" % tag, line[-40:])
print("%d checks, %d failed" % (10, bad))
sys.stdout.flush()
sys.exit(0 if not bad else 1)
