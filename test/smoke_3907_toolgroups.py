#!/usr/bin/env python3
"""smoke_3907: tools dock groups (9 groups + Command + Git standalone); nothing unreachable."""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-tg-")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings, Qt
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode import toolgroups
F = []
def check(n, c, extra=""):
    print(("ok  " if c else "FAIL") + " " + n + (" " + extra if extra else ""))
    if not c: F.append(n)
def pump(s=0.3):
    t0 = time.time()
    while time.time() - t0 < s: app.processEvents(); time.sleep(0.02)
w = MainWindow(None); w.resize(1280, 800); w.show(); pump(1)
tg, tabs = w.tool_groups, w.tools_tabs
check("9 groups + Command + Git on the group bar", [k for k in tg.keys if k != "more"] == [g[0] for g in toolgroups.GROUPS], str(tg.keys))
n = tabs.count()
assigned = sum(len(v) for v in tg.members.values())
check("every real tab is in exactly one group (%d tabs)" % n, assigned == n)
check("nothing in 'More' unless a plugin/extra tab", "more" not in tg.keys or all(tabs.tabText(tabs.indexOf(p)) for p in tg.members["more"]), str([tabs.tabText(tabs.indexOf(p)) for p in tg.members.get("more", [])]))
# every tool: open_tool by title selects its group and shows the page
# Row 328: open_tool has to bring the page forward, select its group and put its tab on the
# strip. The page is taken from open_tool's own return value: a lazily built tool replaces its
# placeholder the first time it is shown (mainwindow._materialize_tool_tab), so comparing
# against the widget hub_collect() handed out would call a working open a failure.
bad = []
titles = [t for t, tw, _w, _d in w.hub_collect() if tw is w.tools_tabs]
for title in titles:
    page = w.open_tool(title); pump(0.05)
    key = tg.group_of(page) if page is not None else None
    i = tabs.indexOf(page) if page is not None else -1
    vis = tabs.tabBar().isTabVisible(i) if (i >= 0 and tabs.tabBar().isVisible()) else (key in ("command", "git"))
    if page is None or tabs.currentWidget() is not page or tg.current_key() != key or not vis:
        bad.append((title, key, tg.current_key()))
check("Hub opens every tool and its group/tab is shown", not bad, str(bad[:5]))
# the dock is widened first: a paged bar cannot show a 7-tool group in 700 px, and the checks
# below ask for every member to be on the strip.
w.resize(1920, 1040); pump(0.5)
w.resizeDocks([w.tools_dock], [1500], Qt.Horizontal); pump(0.8)
# group content visible counts
# The fit bar pages on purpose: it hides the tabs that do not fit instead of cutting them, so
# "every member is visible at once" only holds while the bar is wide enough to hold them. This
# section runs after the dock is widened, so here it must hold exactly; at the shipped ~700 px
# dock it does not, and that is the bar paging, not a tool going missing. The check that must
# hold at any width is the second one: every member is still a page in the tab widget.
for key in tg.keys:
    tg.bar.setCurrentIndex(tg.keys.index(key)); pump(0.6)
    vis = [tabs.tabText(i) for i in range(tabs.count()) if tabs.tabBar().isTabVisible(i)]
    alone = key in ("command", "git")
    check("group %s shows %s tools" % (key, 0 if alone else len(tg.members[key])),
          (not vis) if alone else len(vis) == len(tg.members[key]))
    check("group %s: every member is still a page (%d)" % (key, len(tg.members[key])),
          all(tabs.indexOf(x) >= 0 for x in tg.members[key]))
# last tool per group persists
tg.bar.setCurrentIndex(tg.keys.index("ops")); pump(0.1)
tabs.setCurrentWidget(w.cron_panel); pump(0.1)
tg.bar.setCurrentIndex(tg.keys.index("web")); pump(0.1)
tg.bar.setCurrentIndex(tg.keys.index("ops")); pump(0.1)
check("last-opened tool per group is restored", tabs.currentWidget() is w.cron_panel)
st = QSettings("Zeyad", "Z Code")
check("last group + tool persisted", st.value("toolgroups/group") == "ops" and st.value("toolgroups/last/ops") == "cron_panel")
# detach + re-dock keeps the tool in its group
w.detach_tool("Cron"); pump(0.3)
check("detached tool left the dock", tabs.indexOf(w.cron_panel) < 0)
w.redock("Cron"); pump(0.3)
check("re-docked tool is back in its group", tg.group_of(w.cron_panel) == "ops" and tabs.indexOf(w.cron_panel) >= 0)
# ---- 3.90.7b: arrows, drag and drop, persistence
import json
from PyQt5.QtCore import QMimeData, QByteArray, QPoint, Qt as _Qt
from PyQt5.QtGui import QDropEvent
# A drop is aimed at a group tab's centre. The tools dock is about 700 px wide whatever the
# window is, so nine of the twelve group tabs are paged off the strip, their tabRect is empty,
# and a drop aimed at one lands on tab 0 instead - which failed these checks for a reason that
# had nothing to do with dropping. Widen the dock for the drag section so every tab is on it.
def fire_drop(bar, payload, pos):
    m = QMimeData(); m.setData(toolgroups.MIME, QByteArray(json.dumps(payload).encode()))
    from PyQt5.QtCore import QPointF
    ev = QDropEvent(QPointF(pos), _Qt.MoveAction, m, _Qt.LeftButton, _Qt.NoModifier)
    # a real QDrag cannot be driven on the offscreen platform: the drop event goes straight to the bar's drop filter
    flt = tg._gdrag if bar is tg.bar else (tg._tdrag if bar is tabs.tabBar() else tg._body)
    assert flt.eventFilter(bar, ev) is True
    pump(0.1)
def gbar_pos(gid):
    return tg.bar.tabRect(tg.shown.index(gid)).center()
all0 = sorted(tg.all_keys())
_paged = [tg.shown[i] for i in range(len(tg.shown))
          if tg.bar.tabAt(tg.bar.tabRect(i).center()) != i]
check("every group tab can be aimed at after widening the window (%d groups)" % len(tg.shown),
      not _paged, str(_paged))
# arrows
tg.bar.setCurrentIndex(tg.keys.index("ops")); pump(0.1)
tabs.setCurrentWidget(w.sysadmin_panel); pump(0.1)
tg.btn_next.click(); pump(0.05)
check("right arrow goes to next tool in group", tabs.currentWidget() is w.log_panel)
tg.btn_prev.click(); pump(0.05)
check("left arrow goes back", tabs.currentWidget() is w.sysadmin_panel)
tg.btn_prev.click(); pump(0.05)
check("left arrow stops at the first tool", tabs.currentWidget() is w.sysadmin_panel)
# drag a tool from ops onto the Web group (real drop event on the group bar)
fire_drop(tg.bar, {"kind": "tool", "key": "cron_panel", "from": "ops"}, gbar_pos("web"))
check("tool dragged into another group", tg.group_of(w.cron_panel) == "web" and w.cron_panel not in tg.members["ops"])
# drag it out to the empty area of the group bar -> own top-level tab
fire_drop(tg.bar, {"kind": "tool", "key": "cron_panel", "from": "web"}, QPoint(tg.bar.width() - 2, 5)) if tg.bar.tabAt(QPoint(tg.bar.width() - 2, 5)) < 0 else fire_drop(tabs, {"kind": "tool", "key": "cron_panel"}, QPoint(50, 200))
check("tool dragged out becomes its own top-level tab", tg.entry("s:cron_panel") is not None and tg.is_alone(tg.entry("s:cron_panel")))
# drag a top-level tab (Git) onto a group -> it becomes a sub-tab
fire_drop(tg.bar, tg.payload("group", tg.shown.index("git")), gbar_pos("code"))
check("top-level tab dragged into a group becomes a sub-tab", tg.group_of(w.git_panel) == "code" and tg.entry("git") is None)
# drag a sub-tab inside the inner tab bar to reorder
tg.bar.setCurrentIndex(tg.keys.index("code")); pump(0.1)
r = tabs.tabBar().tabRect(tabs.indexOf(w.diff_panel)); 
fire_drop(tabs.tabBar(), {"kind": "tool", "key": "git_panel"}, r.center())
ks = tg.entry("code")["tools"]
check("sub-tab dropped on another sub-tab lands before it", ks.index("git_panel") + 1 == ks.index("diff_panel"))
# the guard: a move that would lose a tool is undone
before = sorted(tg.all_keys())
ok = tg._guarded(lambda: tg.entry("code")["tools"].pop())
check("a change that would lose a tool is rejected and undone", (not ok) and sorted(tg.all_keys()) == before, tg.last_error)
bad = tg.move_tool("no_such_tool", "code")
check("unknown tool / invalid drop is rejected", bad is False and sorted(tg.all_keys()) == before)
check("no tool lost or duplicated after all drags", sorted(tg.all_keys()) == all0 and len(tg.all_keys()) == len(set(tg.all_keys())))
check("every page still reachable", all(tg.group_of(tabs.widget(i)) for i in range(tabs.count())) and sum(len(v) for v in tg.members.values()) == tabs.count())
# Hub still opens everything after the rearrangement
badh = []
for title, t, widget, dock in w.hub_collect():
    if t is not w.tools_tabs: continue
    w.open_tool(title); pump(0.03)
    if tabs.currentWidget() is not widget or tg.current_key() != tg.group_of(widget): badh.append(title)
check("Hub opens every tool after rearranging", not badh, str(badh[:4]))
saved = json.loads(QSettings("Zeyad", "Z Code").value("toolgroups/layout"))
check("arrangement saved", saved == tg.entries)
print("LAYOUT", [(e["id"], len(e["tools"])) for e in tg.entries])
print("FAILURES:" if F else "ALL CHECKS PASSED", F or "")
sys.exit(1 if F else 0)
