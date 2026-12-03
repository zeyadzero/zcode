#!/usr/bin/env python3
"""Review registry: every panel, dock, menu action, toolbar action and Hub entry of the running app.
Usage: review_registry.py OUTDIR  (writes registry.json and registry.md)"""
import os, sys, json, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-reg-")
from PyQt5.QtWidgets import QApplication, QMenu, QToolBar, QDockWidget, QTabWidget
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(None); w.resize(1366, 768); w.show()
t = time.time()
while time.time() - t < 1.5: app.processEvents(); time.sleep(.02)
out = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review"
os.makedirs(out, exist_ok=True)
reg = {"tools": [], "bottom": [], "docks": [], "menus": [], "toolbars": [], "hub": []}
tg = w.tool_groups
for i in range(w.tools_tabs.count()):
    pg = w.tools_tabs.widget(i)
    reg["tools"].append({"title": w.tools_tabs.tabText(i), "class": type(pg).__name__, "group": tg.group_of(pg), "key": tg.key_of(pg)})
for d in w.findChildren(QDockWidget):
    reg["docks"].append({"title": d.windowTitle(), "object": d.objectName()})
    inner = d.widget()
    tabs = inner if isinstance(inner, QTabWidget) else (inner.findChild(QTabWidget) if inner else None)
    if tabs is not None and tabs is not w.tools_tabs:
        for i in range(tabs.count()):
            reg["bottom"].append({"dock": d.windowTitle(), "title": tabs.tabText(i), "class": type(tabs.widget(i)).__name__})
def walk(menu, path):
    for a in menu.actions():
        if a.isSeparator(): continue
        label = a.text().replace("&", "")
        if a.menu():
            walk(a.menu(), path + [label])
        else:
            reg["menus"].append({"path": " > ".join(path + [label]), "shortcut": a.shortcut().toString(), "enabled": a.isEnabled()})
for a in w.menuBar().actions():
    if a.menu(): walk(a.menu(), [a.text().replace("&", "")])
for tb in w.findChildren(QToolBar):
    for a in tb.actions():
        if a.isSeparator(): continue
        reg["toolbars"].append({"toolbar": tb.windowTitle() or tb.objectName(), "text": a.text().replace("&", "") or a.toolTip(), "tip": a.toolTip(), "shortcut": a.shortcut().toString()})
for title, tabs, widget, dock in w.hub_collect():
    reg["hub"].append({"title": title, "container": "tools" if tabs is w.tools_tabs else type(tabs).__name__})
hub_titles = {h["title"] for h in reg["hub"]}
tool_titles = {x["title"] for x in reg["tools"]}
bottom_titles = {x["title"] for x in reg["bottom"]}
reg["summary"] = {"tool_panels": len(reg["tools"]), "bottom_panels": len(reg["bottom"]), "menu_actions": len(reg["menus"]),
                  "toolbar_actions": len(reg["toolbars"]), "hub_entries": len(reg["hub"]),
                  "tools_missing_from_hub": sorted(tool_titles - hub_titles), "groups": len(tg.shown)}
json.dump(reg, open(os.path.join(out, "registry.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
L = ["# Z Code review registry", "", "%s" % json.dumps(reg["summary"], ensure_ascii=False), "", "## Tool panels (group | title | class)"]
for x in reg["tools"]: L.append("- %s | %s | %s" % (x["group"], x["title"], x["class"]))
L += ["", "## Bottom dock panels"] + ["- %s | %s | %s" % (x["dock"], x["title"], x["class"]) for x in reg["bottom"]]
L += ["", "## Menu actions (path | shortcut)"] + ["- %s | %s%s" % (x["path"], x["shortcut"], "" if x["enabled"] else " (disabled at start)") for x in reg["menus"]]
L += ["", "## Toolbar actions"] + ["- %s | %s | %s" % (x["toolbar"], x["text"], x["shortcut"]) for x in reg["toolbars"]]
L += ["", "## Hub entries"] + ["- %s (%s)" % (x["title"], x["container"]) for x in reg["hub"]]
open(os.path.join(out, "registry.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print(json.dumps(reg["summary"], ensure_ascii=False))
