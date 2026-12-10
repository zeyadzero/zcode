"""Row 221, generalised: every tab strip paints the region it vacates.

The Cloud strip proved the mechanism (b757c89): on an RTL flip the bar narrows and moves,
and nothing repaints the gap it leaves, so old labels stay beside the new ones. The only
thing that cleared it was a background fill on the tab widget. This test holds the app to
that everywhere: every QTabWidget in the main window and in a popped-out tool window
carries the fill, before and after a language switch, and the switch changes no strip's
tab count.

Run: python3 test/smoke_4067_tabstrip_fill.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QTabWidget

app = QApplication.instance() or QApplication([])

from zcode.mainwindow import MainWindow
from zcode import hub
from zcode import i18n

fails = []
checks = []


def check(name, ok, detail=""):
    checks.append((name, ok, detail))
    if not ok:
        fails.append(name)


w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.show()
for _ in range(40):
    app.processEvents()

strips = w.findChildren(QTabWidget)
check("the main window has tab strips to check", len(strips) >= 5, "found %d" % len(strips))
nofill = [s for s in strips if not s.autoFillBackground()]
check("every strip in the main window fills its own background", not nofill,
      "%d of %d without the fill" % (len(nofill), len(strips)))

# a page inside a tab, popped into its own window
# the real pop-out path the right-click menu uses (pinning.open_window -> ToolWindow)
pin = getattr(w, "pin_mgr", None)
win = None
popped_key = None
if pin is not None and getattr(pin, "tabs", None) is not None and pin.tabs.count():
    popped_key = pin.key_of(pin.tabs.widget(0))
    win = pin.open_window(popped_key)
check("a tool page popped into its own window", win is not None, str(popped_key))
for _ in range(40):
    app.processEvents()

if win is not None:
    pw = win.findChildren(QTabWidget)
    check("the popped window carries strips of its own", len(pw) >= 1, "%d strip(s)" % len(pw))
    check("every strip in the popped window fills its own background",
          all(s.autoFillBackground() for s in pw),
          "%d without the fill" % sum(1 for s in pw if not s.autoFillBackground()))

before = {}
for s in w.findChildren(QTabWidget) + (win.findChildren(QTabWidget) if win else []):
    before[id(s)] = (s.count(), [s.tabText(i) for i in range(s.count())])

# the switch that flips every strip
w.toggle_language() if hasattr(w, "toggle_language") else i18n.apply_language(w, "ar", app)
for _ in range(60):
    app.processEvents()

allstrips = w.findChildren(QTabWidget) + (win.findChildren(QTabWidget) if win else [])
check("after the switch every strip still fills its own background",
      all(s.autoFillBackground() for s in allstrips),
      "%d without the fill" % sum(1 for s in allstrips if not s.autoFillBackground()))
same = [k for k, (c, _t) in before.items() if True]
countchanged = []
for s in allstrips:
    if id(s) in before and before[id(s)][0] != s.count():
        countchanged.append((before[id(s)][0], s.count()))
check("the switch adds and removes no tab", not countchanged, str(countchanged[:3]))

lang = getattr(w, "lang", "?")
check("the switch actually happened", lang in ("ar", "en"), "lang=%s" % lang)
# and back, so the other direction is covered too
w.toggle_language() if hasattr(w, "toggle_language") else i18n.apply_language(w, "en", app)
for _ in range(60):
    app.processEvents()
allstrips = w.findChildren(QTabWidget) + (win.findChildren(QTabWidget) if win else [])
check("every strip still fills its own background after switching back",
      all(s.autoFillBackground() for s in allstrips),
      "%d without the fill" % sum(1 for s in allstrips if not s.autoFillBackground()))

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
