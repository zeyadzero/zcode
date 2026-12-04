"""hub_real: real MainWindow. Counts, search, keyboard-only open, Ctrl+D detach/re-dock, geometry persistence, every entry opens its panel, bilingual."""
import os, sys, tempfile, json, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QTabWidget
from PyQt5.QtCore import Qt, QTimer, QSettings
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import hub as H
w = MainWindow(); w.resize(1300, 800); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1.5)
out = "/downloads/review/s3/"; os.makedirs(out, exist_ok=True)
res = {}
# N in app: every tab of the two tool tab widgets + explorer + preview
app_titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())] + [w.bottom_tabs.tabText(i) for i in range(w.bottom_tabs.count())]
app_n = len(app_titles) + 2
d = H.HubDialog(w); d.resize(760, 560); d.show(); pump(.4)
hub_titles = [d.list.item(i).data(Qt.UserRole) for i in range(d.list.count())]
missing = [t for t in app_titles if t not in hub_titles]
res["panels_in_app"] = app_n; res["panels_in_hub"] = len(hub_titles); res["missing"] = missing
res["dupes"] = len(hub_titles) - len(set(hub_titles))
res["count_label"] = d.count.text()
d.grab().save(out + "hub_all.png")
# search
QTest.keyClicks(d.search, "git"); pump(.2)
vis = [d.list.item(i).data(Qt.UserRole) for i in range(d.list.count()) if not d.list.item(i).isHidden()]
res["search_git"] = vis; res["search_count_label"] = d.count.text()
d.grab().save(out + "hub_search.png")
d.search.setText("zzzzqq"); pump(.2); res["search_none_says"] = d.status.text()
d.grab().save(out + "hub_nomatch.png")
d.search.setText(""); pump(.2)
res["status_cleared_after_clear"] = d.status.text()
d.close()
# every entry opens its panel (real Enter key path)
fails = []
for t in hub_titles:
    d = H.HubDialog(w); d.show(); pump(.05)
    for i in range(d.list.count()):
        if d.list.item(i).data(Qt.UserRole) == t: d.list.setCurrentRow(i)
    QTest.keyClick(d, Qt.Key_Return); pump(.1)
    ok = False
    for tt, tabs, widget, dock in w.hub_collect():
        if tt == t:
            ok = widget.isVisibleTo(w) and (tabs is None or tabs.currentWidget() is widget) and dock.isVisible()
    if not ok: fails.append(t)
res["open_fail"] = fails
# keyboard-first: type, arrows, enter, no mouse
d = H.HubDialog(w); d.show(); pump(.1)
QTest.keyClicks(d.search, "docker"); QTest.keyClick(d.search, Qt.Key_Down); QTest.keyClick(d, Qt.Key_Return); pump(.2)
res["keyboard_open_current_tab"] = w.tools_tabs.tabText(w.tools_tabs.currentIndex()) + " | " + w.bottom_tabs.tabText(w.bottom_tabs.currentIndex())
# Ctrl+D detach then Ctrl+D re-dock
T0 = hub_titles[2]
d = H.HubDialog(w); d.show(); pump(.1)
for i in range(d.list.count()):
    if d.list.item(i).data(Qt.UserRole) == T0: d.list.setCurrentRow(i)
before_tabs = sum(1 for t in w.hub_collect() if t[0] == T0)
QTest.keyClick(d, Qt.Key_D, Qt.ControlModifier); pump(.5)
res["detached_after_ctrl_d"] = T0 in w._detached
win = w._detached.get(T0)
win.resize(777, 433); pump(.3); win.grab().save(out + "hub_detached.png")
d = H.HubDialog(w); d.show(); pump(.1)
res["detached_marker_in_hub"] = any("⧉" in d.list.item(i).text() for i in range(d.list.count()))
d.grab().save(out + "hub_marker.png")
for i in range(d.list.count()):
    if d.list.item(i).data(Qt.UserRole) == T0: d.list.setCurrentRow(i)
QTest.keyClick(d, Qt.Key_D, Qt.ControlModifier); pump(.5)
res["redocked_after_second_ctrl_d"] = T0 not in w._detached
res["back_in_tabs"] = any(t[0] == T0 and (t[1] is None or t[1].indexOf(t[2]) >= 0) for t in w.hub_collect())
geo = QSettings("Zeyad", "Z Code").value(H.SET_GEO + T0)
w.detach_tool(T0); pump(.4)
nw = w._detached[T0]
res["geometry_restored"] = [nw.width(), nw.height()]
res["geometry_saved"] = geo is not None
w.redock(T0); pump(.3)
# bilingual
for lang in ("ar", "en"):
    w.set_language(lang); pump(.4)
    d = H.HubDialog(w); d.show(); pump(.1)
    res["hub_%s_first3" % lang] = [d.list.item(i).text() for i in range(3)]
    res["hub_%s_count" % lang] = d.count.text()
    d.grab().save(out + "hub_%s.png" % lang); d.close()
json.dump(res, open(out + "hub.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, ensure_ascii=False), flush=True)
os._exit(0)
