"""Row 59: every tool tab shows its own name, in one language, after the strip is used.

Measured 12 Dec 09:03 on the running window: at start-up all 55 labels were clean, but after
one tab switch the strip showed "Packages | الحزم" over the WebServers page, "Security | الأمان"
over ApiTabsPanel and "Data | البيانات" over MermaidPanel - the label of one tool on another
tool's page, in both languages at once.

Two causes, both in FitLabelsTabBar:
  * `_full` (the untruncated label per tab) is keyed by INDEX, and Qt's moveTab reorders tabs
    without a remove+insert, so the map kept the old positions and refit() painted the old
    label onto the page that arrived.
  * refit() wrote that stored label back verbatim, and what was stored was the raw "EN | AR"
    pair the tool strip is built with, so a translated tab went back to two languages.

This walks every tab the strip has and checks each label against the one that tab had at
start-up. Red on the old code: the first switch already breaks it.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-59-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


w = MainWindow(None)
w.resize(1400, 900)
w.show()
for _ in range(30):
    app.processEvents()

t = w.tools_tabs
start = {}
for i in range(t.count()):
    start[id(t.widget(i))] = t.tabText(i)
print("   tabs at start-up: %d" % t.count())
check("59 the strip has the whole tool set", t.count() >= 50, True)
check("59 no label carries both languages at start-up",
      [x for x in start.values() if " | " in x], [])

# walk every tab, the way a person does
for i in range(t.count()):
    t.setCurrentIndex(i)
    app.processEvents()
    t.setCurrentIndex(i)
    app.processEvents()

labels = [t.tabText(i) for i in range(t.count())]
bar = t.tabBar()
mode = getattr(bar, "mode", lambda: None)()
print("   tabs after walking: %d, bar mode: %r" % (t.count(), mode))
check("59 no label carries both languages after walking",
      [(i, x) for i, x in enumerate(labels) if " | " in x], [])

# a narrow strip drops the names and keeps them in the tooltip (the bar's own "icon" state);
# that is allowed, but then the tooltip has to carry the name
if mode == "icon":
    nameless = [i for i, x in enumerate(labels) if not x.strip()
                and not bar.tabToolTip(i).strip()]
else:
    nameless = [i for i, x in enumerate(labels) if not x.strip()]
check("59 no tab is left without a name (or a tooltip when the bar drops names)", nameless, [])

moved = []
for i in range(t.count()):
    wdg = t.widget(i)
    was = start.get(id(wdg))
    if was is None:
        continue                      # a tab that appeared later (plugins, installer)
    _now = bar.full_text(i) if hasattr(bar, "full_text") else bar.tabText(i)
    if _now != was:
        moved.append((i, was, _now))
check("59 every tab still carries the name of its own page", moved, [])

dupes = sorted(x for x in set(labels) if labels.count(x) > 1 and x.strip())
check("59 two tabs never share one name", dupes, [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
