"""Row 313: a tool page is built when its tab is opened, not in __init__.

The claim is not "startup got faster" - that needs the runner. The claim here is
the mechanism: before the tab is opened the panel does not exist, opening it
builds it in place (same index, same title), and the key ToolGroups saves in
QSettings is still the attribute name, so no saved layout moves.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-313-"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QScrollArea, QWidget
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" - " + str(detail)) if detail else ""))
    if not ok:
        fails.append(name)

w = MainWindow(tempfile.mkdtemp(prefix="zc-313-proj-"))
app.processEvents()

check("Network page not built at startup", "ports_panel" not in w.__dict__)
check("Data page not built at startup", "data_panel" not in w.__dict__)
check("Security page not built at startup", "security_panel" not in w.__dict__)
check("Web Servers page not built at startup", "web_servers" not in w.__dict__)

idx = next(i for i in range(w.tools_tabs.count())
           if "Network" in w.tools_tabs.tabText(i) or "الشبكة" in w.tools_tabs.tabText(i))
before_title = w.tools_tabs.tabText(idx)
before_count = w.tools_tabs.count()
page = w.tools_tabs.widget(idx)
check("the tab holds a placeholder before it is opened",
      getattr(page, "zc_lazy_name", "") == "ports_panel", type(page).__name__)

w.tools_tabs.setCurrentIndex(idx)
for _ in range(20):
    app.processEvents()

check("opening the tab builds the panel", "ports_panel" in w.__dict__)
real = w.tools_tabs.widget(idx)
check("the placeholder was replaced by the real page",
      not getattr(real, "zc_lazy_name", None) and hasattr(real, "tabs"),
      type(real).__name__)
check("the page kept its index and title",
      w.tools_tabs.indexOf(real) == idx and w.tools_tabs.tabText(idx) == before_title,
      w.tools_tabs.tabText(idx))
check("no tab was lost", w.tools_tabs.count() == before_count)
check("the built page holds the panel's widgets",
      len(real.findChildren(QWidget)) > 100, len(real.findChildren(QWidget)))

tg = getattr(w, "tool_groups", None)
check("ToolGroups still keys the page by its attribute name, so a saved layout cannot move",
      tg is None or tg.key_of(real) == "ports_panel",
      tg.key_of(real) if tg is not None else "no tool_groups")

# Every tab, one after another: each one must build a real page, keep its title,
# and leave no placeholder behind. This is the guard for the batches that follow.
# The name is compared through the app's own stable title, not the painted label: the tool strip
# blanks its labels when it has to fall back to icon-only in a narrow dock (row 329, opened
# 15 Dec 03:52), and a guard about a page keeping its identity must not fail on a display mode.
name = lambda i: w._tab_title(w.tools_tabs, i)
bad = []
for i in range(w.tools_tabs.count()):
    title = name(i)
    try:
        w.tools_tabs.setCurrentIndex(i)
        for _ in range(3):
            app.processEvents()
        pg = w.tools_tabs.widget(i)
        if getattr(pg, "zc_lazy_name", None):
            bad.append((title, "still a placeholder"))
        elif len(pg.findChildren(QWidget)) < 2:
            bad.append((title, "empty page (%d widgets)" % len(pg.findChildren(QWidget))))
        elif name(i) != title:
            bad.append((title, "title changed to %r" % name(i)))
    except Exception as e:
        bad.append((title, repr(e)))
check("every one of the %d tabs builds a real page and keeps its title" % w.tools_tabs.count(),
      not bad, bad[:4])

print("%d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
