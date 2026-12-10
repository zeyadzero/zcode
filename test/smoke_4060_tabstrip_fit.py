"""Row 64b (Zeyad's screen): the tools dock strips never hide a tab behind an arrow
and never draw a name cut in the middle.

Runs on a real X display (Xvfb + a window manager): the offscreen plugin forces its
own sizes, so a strip measured there says nothing about a real window.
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

def report(tag):
    out = []
    for name, bar in (("group", g.bar), ("tool", w.tools_tabs.tabBar())):
        fm = bar.fontMetrics()
        vis = [i for i in range(bar.count()) if bar.isTabVisible(i)]
        cut = [bar.tabText(i) for i in vis
               if bar.tabText(i) and fm.horizontalAdvance(bar.tabText(i)) > bar.tabRect(i).width() - 4]
        empty = [i for i in vis if not bar.tabText(i)]
        out.append("%%s n=%%d vis=%%d mode=%%s cut=%%s empty=%%d" %% (name, bar.count(), len(vis), bar.mode(), cut, len(empty)))
    out.append("arrows=%%s/%%s" %% (g.gprev.isVisible(), g.gnext.isVisible()))
    out.append("width=%%d" %% w.tools_dock.width())
    print(tag, " | ".join(out), flush=True)

w.resize(1400, 860)
for _ in range(60): app.processEvents(); time.sleep(0.01)
report("WIDE")
w.resize(900, 740)
for _ in range(60): app.processEvents(); time.sleep(0.01)
report("NARROW")
''' % SRC

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

p = os.path.join("/tmp", "tabfit.py")
open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
print((r.stdout or "").strip()[:400])
for tag in ("WIDE", "NARROW"):
    line = next((l for l in (r.stdout or "").splitlines() if l.startswith(tag)), "")
    grp = line.split("group n=", 1)[1].split(" | ")[0] if "group n=" in line else ""
    tool = line.split("tool n=", 1)[1].split(" | ")[0] if "tool n=" in line else ""
    ck("cut=[]" in grp and "empty=0" in grp, "%s: every group name is whole on the strip" % tag, grp)
    import re
    m = re.search(r"group n=(\d+) vis=(\d+)", line)
    ck(bool(m) and m.group(1) == m.group(2), "%s: every group is on the row (none hidden)" % tag, grp)
    ck("cut=[]" in tool and "empty=0" in tool, "%s: every tool name is whole on the strip" % tag, tool)
    ck("arrows=False/False" in line, "%s: no ‹ › arrows on the group strip" % tag, line[-40:])
print("%d checks, %d failed" % (8, bad))
sys.exit(1 if bad else 0)
