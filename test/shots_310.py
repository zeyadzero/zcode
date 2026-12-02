import sys, time, os, tempfile, sqlite3
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import dbclient

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"/downloads/{name}.png")
    print("shot:", name)

tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, "shop.db")
con = sqlite3.connect(dbp)
con.executescript("""
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT, balance REAL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), total REAL, status TEXT, created TEXT);
CREATE INDEX idx_orders_cust ON orders(customer_id);
INSERT INTO customers (name, city, balance) VALUES
 ('Zeyad Hossam','Cairo',1520.50),('Mona Ali','Giza',340.00),('Omar Samy','Alexandria',2210.75),
 ('Sara Adel','Cairo',98.20),('Khaled Nabil','Mansoura',560.00);
INSERT INTO orders (customer_id, total, status, created) VALUES
 (1,250.00,'paid','2026-11-20'),(1,89.99,'pending','2026-11-27'),(2,430.50,'paid','2026-11-25'),
 (3,1200.00,'shipped','2026-11-28'),(5,64.00,'cancelled','2026-11-29');
""")
con.close()
dbclient.CONNS_FILE = os.path.join(tmp, "conns.json")
dbclient.HIST_FILE = os.path.join(tmp, "hist.json")
dbclient.SAVED_FILE = os.path.join(tmp, "saved.json")
dbclient.save_conns([{"name": "shop.db", "type": "SQLite", "path": dbp}])

w = MainWindow()
w.resize(1400, 900)
w.show()
pump(1)
p = w.db_panel
p._reload()
item = p.tree.topLevelItem(0)
p._connect_item(item)
pump(0.5)
# expand customers columns
for i in range(item.childCount()):
    if "customers" in item.child(i).text(0):
        cust = item.child(i)
p._expand_item(cust.child(0))
cust.setExpanded(True)
cust.child(0).setHidden(True) if False else None
pump(0.3)
w.tools_dock.setVisible(True)
w.tools_dock.raise_()
w.tools_dock.resize(1100, 780)
w.tools_tabs.setCurrentWidget(p)
# query tab with results
qt = p.open_query("shop.db")
qt.sql.setText("SELECT c.name, c.city, COUNT(o.id) AS orders, SUM(o.total) AS spent\nFROM customers c LEFT JOIN orders o ON o.customer_id = c.id\nGROUP BY c.id ORDER BY spent DESC;")
p.run_query(qt)
pump(0.8)
shot("310-query")
# data tab
p.open_table("shop.db", "customers")
pump(0.8)
shot("310-data")
# schema tree focused with columns visible
p.tabs.setCurrentIndex(0)
p.left_tabs.setCurrentIndex(0)
pump(0.5)
shot("310-schema")
print("done")
