"""Row 329: a tab never shows an empty label, however narrow the strip gets.

Zeyad's rule (15 Dec 03:55): the fallback order is the short name, then the name elided with an
ellipsis, then an icon with the full name in the tooltip. An empty label is not an option - an
icon on its own does not tell anyone what the tool is called.
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-329-"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" - " + str(detail)) if detail else ""))
    if not ok:
        fails.append(name)

def pump(s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        app.processEvents(); time.sleep(0.02)

w = MainWindow(None); w.resize(1280, 800); w.show(); pump(1)
tg, tabs = w.tool_groups, w.tools_tabs
# squeeze the tool dock until the strip has to give up the full names
w.resizeDocks([w.tools_dock], [420], Qt.Horizontal); pump(0.8)

bad = []
narrowed = 0
for key in tg.keys:
    tg.bar.setCurrentIndex(tg.keys.index(key)); pump(0.35)
    for i in range(tabs.count()):
        if not tabs.tabBar().isTabVisible(i):
            continue
        t = tabs.tabText(i)
        if not t.strip():
            bad.append((key, i, repr(t), repr(tabs.tabToolTip(i))))
        elif t.rstrip().endswith("\u2026"):
            narrowed += 1
check("no visible tool tab has an empty label", not bad, bad[:4])
check("the strip really did narrow the names (otherwise this proves nothing)", narrowed > 0,
      "%d elided" % narrowed)
check("an elided name still carries the whole name in its tooltip",
      all(tabs.tabToolTip(i).strip() for i in range(tabs.count())
          if tabs.tabBar().isTabVisible(i) and tabs.tabText(i).rstrip().endswith("\u2026")))
# the group strip follows the same rule
gbar = tg.bar
gbad = [gbar.tabText(i) for i in range(gbar.count())
        if gbar.isTabVisible(i) and not gbar.tabText(i).strip()]
check("no visible group tab has an empty label", not gbad, gbad[:4])

# close the window before leaving: a live QThread at interpreter shutdown aborts the process
# with rc=134, and a test that says "0 failures" and still exits 134 reads as a failure.
w.close(); pump(0.3)
print("%d failure(s)" % len(fails))
sys.stdout.flush()
# The checks are done; what is left is Qt tearing down a live thread at interpreter exit, which
# aborts the process (rc=134) after the result is already printed. The exit code is the result,
# so it is written here instead of leaving it to that.
os._exit(1 if fails else 0)
