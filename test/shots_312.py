import sys, time, os, tempfile
sys.path.insert(0, "src")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-shots312-"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import dbclient, httpclient

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

def shot(name):
    app.processEvents()
    w.grab().save(f"/downloads/{name}.png")
    print("shot:", name, w.size().width(), "x", w.size().height())

tmp = tempfile.mkdtemp()
dbclient.CONNS_FILE = os.path.join(tmp, "conns.json")
dbclient.HIST_FILE = os.path.join(tmp, "hist.json")
dbclient.SAVED_FILE = os.path.join(tmp, "saved.json")
httpclient.HIST_FILE = os.path.join(tmp, "hhist.json")

w = MainWindow()
w.resize(1270, 860)
w.show()
pump(1)

# --- 1: HTTP client with a populated collection ---
for i in range(w.tools_tabs.count()):
    if "HTTP" in w.tools_tabs.tabText(i):
        w.tools_tabs.setCurrentIndex(i); break
w.tools_dock.setVisible(True); w.tools_dock.raise_()
h = w.http_client
for method, url, body in [
    ("GET", "https://api.zcode.dev/users", ""),
    ("POST", "https://api.zcode.dev/users", '{"name": "zeyad", "role": "admin"}'),
    ("GET", "https://api.zcode.dev/health", ""),
    ("DELETE", "https://api.zcode.dev/sessions/42", ""),
]:
    h.method.setCurrentText(method); h.url.setText(url); h.body.setPlainText(body)
    h.save_current()
h._reuse_saved(h.collection.item(1))
# show the Collection tab itself
for tb in h.findChildren(__import__("PyQt5.QtWidgets", fromlist=["QTabWidget"]).QTabWidget):
    for i in range(tb.count()):
        if "Collection" in tb.tabText(i) or "المجموعة" in tb.tabText(i):
            tb.setCurrentIndex(i)
pump(0.5)
shot("60-http-collection")

# --- 2: DB client: direct .db open + .sql query tab ---
import sqlite3
dbp = os.path.join(tmp, "shop.db")
con = sqlite3.connect(dbp)
con.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL)")
con.execute("INSERT INTO products (name, price) VALUES ('keyboard', 42.5), ('mouse', 19.0)")
con.commit(); con.close()
from zcode.dbclient import load_conns, save_conns
rows = load_conns()
rows.append({"name": "shop.db", "type": "SQLite", "path": dbp})
save_conns(rows)
panel = w.db_panel
panel._reload()
from PyQt5.QtCore import Qt
for i in range(panel.tree.topLevelItemCount()):
    it = panel.tree.topLevelItem(i)
    cfg = it.data(0, Qt.UserRole)
    if isinstance(cfg, dict) and cfg.get("name") == "shop.db":
        panel._connect_item(it)
pump(0.5)
panel.open_query("shop.db", "-- shop.db\nSELECT name, price\nFROM products\nWHERE price > 20\nORDER BY price DESC;")
for i in range(w.tools_tabs.count()):
    if "DB" in w.tools_tabs.tabText(i):
        w.tools_tabs.setCurrentIndex(i); break
pump(0.5)
shot("61-db-sql-file")

# --- 3: Arabic mode (fully Arabic UI, Z Draw toolbar proof) ---
for i in range(w.tools_tabs.count()):
    if "Draw" in w.tools_tabs.tabText(i) or "رسم" in w.tools_tabs.tabText(i):
        w.tools_tabs.setCurrentIndex(i); break
if w.lang != "ar":
    w.toggle_language()
w.resize(1270, 860)
pump(1.2)
shot("62-arabic-ui")

# --- 4: English mode (fresh-install default) ---
w.toggle_language()
w.resize(1270, 860)
pump(1.2)
shot("63-english-ui")

print("done")
