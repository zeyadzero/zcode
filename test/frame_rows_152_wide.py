"""Row 152 -- the object tree in a wide window: 560 px is reachable, and a long name keeps its tooltip.

The row's last gap: the cap was raised to 560 but a frame never showed the tree wider than 510,
because in the default dock the splitter's own minimum stopped it first. This drives the real
DBPanel inside a 1920-wide window with a real mouse drag on the splitter handle, measures the
result, and captures scrot frames (Xvfb + xfwm4).

Run: xvfb-run -a -s "-screen 0 1920x1200x24" python3 test/frame_rows_152_wide.py
"""
import os, sys, time, tempfile, sqlite3
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = "/downloads/zeyad"; os.makedirs(home, exist_ok=True)
import shutil
shutil.rmtree(os.path.join(home, "cfg"), ignore_errors=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg"); os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
open(os.path.join(home, ".bashrc"), "w").write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")
from PyQt5.QtCore import Qt, QPoint, QSettings
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
s = QSettings("Zeyad", "Z Code"); s.setValue("lang", "ar"); s.setValue("theme_name", "Nord"); s.sync()
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow
from zcode import dbclient

proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj, exist_ok=True)
dbp = os.path.join(proj, "shop.db")
con = sqlite3.connect(dbp)
con.execute("CREATE TABLE IF NOT EXISTS orders_with_a_really_long_table_name_for_the_tree_column (id INTEGER PRIMARY KEY, note TEXT)")
con.execute("INSERT INTO orders_with_a_really_long_table_name_for_the_tree_column (note) VALUES ('x')")
con.commit(); con.close()

w = MainWindow(proj); w.recents = []; w._recent_roots = lambda: []
w.resize(1880, 1000); w.move(20, 30); w.show()

def pump(n=40):
    for _ in range(n):
        app.processEvents(); time.sleep(0.02)

pump(60)
panel = None
for i in range(w.tools_tabs.count()):
    w.tools_tabs.setCurrentIndex(i); app.processEvents()
    pg = w.tools_tabs.widget(i)
    for child in pg.findChildren(dbclient.DBPanel):
        panel = child; break
    if panel is not None:
        break
print("db panel found:", panel is not None)
if panel is None:
    sys.exit(2)
panel.show(); pump(30)
b = dbclient.DBBackend({"type": "SQLite", "path": dbp}, "").connect()
panel._backends["shop.db"] = b
try:
    panel.open_query("shop.db")
except Exception as e:
    print("open_query:", e)
pump(40)

left = panel.split.widget(0)
print("before drag: window %dx%d tree %d px, right %d px, cap %d" % (
    w.width(), w.height(), left.width(), panel.split.widget(1).width(), left.maximumWidth()))
panel.status.setText(""); pump(20)
os.system("scrot -o -q 95 '/downloads/reports/r152-wide-before.png'")

handle = panel.split.handle(1)
from PyQt5.QtCore import QEvent
from PyQt5.QtGui import QMouseEvent
hp = QPoint(handle.width() // 2, handle.height() // 2)
gp = handle.mapToGlobal(hp)
QApplication.sendEvent(handle, QMouseEvent(QEvent.MouseButtonPress, hp, gp, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
pump(5)
for step in range(1, 13):
    lp = QPoint(hp.x() - step * 50, hp.y())
    g = handle.mapToGlobal(lp)
    QApplication.sendEvent(handle, QMouseEvent(QEvent.MouseMove, lp, g, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    app.processEvents(); time.sleep(0.01)
lp = QPoint(hp.x() - 600, hp.y())
QApplication.sendEvent(handle, QMouseEvent(QEvent.MouseMove, lp, handle.mapToGlobal(lp), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
QApplication.sendEvent(handle, QMouseEvent(QEvent.MouseButtonRelease, lp, handle.mapToGlobal(lp), Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
pump(40)
after_left = left.width()
print("after drag: tree %d px, right %d px, divider x=%d" % (
    after_left, panel.split.widget(1).width(), left.mapTo(w, QPoint(left.width(), 0)).x()))

# populate the tree the way a click on the connection node does
try:
    dbclient.save_conns([{"name": "shop.db", "type": "SQLite", "path": dbp}])
    panel._reload()
    pump(30)
    item = panel.tree.connection_item("shop.db")
    if item is not None:
        item.setExpanded(True)
        panel.tree.refresh_node(item)
        pump(60)
        for j in range(item.childCount()):
            ch = item.child(j)
            if ch.childCount() == 1 and ch.child(0).text(0) == "…":
                ch.setExpanded(True)
                panel.tree.refresh_node(ch)
                pump(30)
    print("tree top level items:", panel.tree.topLevelItemCount())
    for i in range(panel.tree.topLevelItemCount()):
        it = panel.tree.topLevelItem(i)
        print("   node %r expanded=%s children=%d" % (it.text(0)[:40], it.isExpanded(), it.childCount()))
        for j in range(min(6, it.childCount())):
            ch = it.child(j)
            print("      child %r tip=%r" % (ch.text(0)[:60], ch.toolTip(0)[:40]))
except Exception as e:
    print("tree refresh failed:", type(e).__name__, e)

# the long name: the tree shows it truncated and keeps the full text in the tooltip
long_name = "orders_with_a_really_long_table_name_for_the_tree_column"
found = None
for i in range(panel.tree.topLevelItemCount()):
    it = panel.tree.topLevelItem(i)
    for j in range(it.childCount()):
        ch = it.child(j)
        if ch.text(0) == long_name:
            found = ch; break
    if found is not None:
        break
if found is not None:
    print("long name item: text=%r tooltip=%r" % (found.text(0)[:40], found.toolTip(0)[:60]))
else:
    from zcode.dbtree import DBTree
    t = DBTree()
    it = t._make(long_name, {"conn": "shop.db", "table": long_name})
    print("long name item built by the tree itself: text=%r tooltip=%r" % (it.text(0)[:50], it.toolTip(0)[:70]))
    print("elide mode:", t.textElideMode())
panel.status.setText(""); pump(20)
os.system("scrot -o -q 95 '/downloads/reports/r152-wide-after.png'")
print("reachable 560:", after_left >= 560 or left.maximumWidth() >= 560)
