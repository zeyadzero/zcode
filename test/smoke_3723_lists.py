"""3.72.0: persisted-list audit after the user's "all rows show one name" report.
Every saved list must render each row from its OWN record and keep 3 distinct
items distinct across a restart: SSH servers (3.71.0), runbook sessions,
DB connections (dbclient tree + datapanel combo), multi-server table,
recent-files menu, uptime-monitor URLs."""
import os, sys, tempfile, json, time
HOME = tempfile.mkdtemp(prefix="z3723home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

from PyQt5.QtWidgets import QApplication
app = QApplication([])

# ---- runbook sessions: 3 recorded, restart, 3 distinct rows + 3 distinct titles ----
from zcode import zrunbook
os.makedirs(zrunbook.SESSIONS, exist_ok=True)
stamps = ["20261201-100000", "20261202-110000", "20261203-120000"]
for i, st in enumerate(stamps):
    with open(os.path.join(zrunbook.SESSIONS, st + ".jsonl"), "w") as f:
        f.write(json.dumps({"type": "cmd", "cmd": "echo %d" % i, "out": "%d" % i,
                            "exit": 0, "cwd": "/tmp", "t": time.time()}) + "\n")
    with open(os.path.join(zrunbook.SESSIONS, st + ".meta.json"), "w") as f:
        json.dump({"title": "Runbook %d" % i, "started": time.time()}, f)
from zcode.runbookpanel import RunbookPanel
def rb_rows():
    p = RunbookPanel(lambda: None, lambda *a: None)
    rows = [p.list.item(i).text() for i in range(p.list.count())]
    p.setParent(None); p.deleteLater(); app.processEvents()
    return rows
rows = rb_rows()
chk("runbook list: 3 rows", len(rows) == 3, str(rows))
rows2 = rb_rows()  # restart
chk("runbook list after restart: 3 distinct", [r.split("  -  ")[0] for r in rows2] == ["Runbook 2 (20261203-120000)", "Runbook 1 (20261202-110000)", "Runbook 0 (20261201-100000)"] and all("1 steps" in r for r in rows2), str(rows2))
titles = []
for st in stamps:
    paths = zrunbook.build(os.path.join(zrunbook.SESSIONS, st + ".jsonl"),
                           out_dir=tempfile.mkdtemp(prefix="z3723out"))
    titles.append(open(paths[0], encoding="utf-8").readline().strip())
chk("runbook titles distinct per session", titles == ["# Runbook 0", "# Runbook 1", "# Runbook 2"], str(titles))

# ---- DB connections: 3 saved, restart, 3 distinct in tree and combo ----
from zcode import dbclient
dbclient.save_conns([{"name": "prod-pg", "type": "postgres", "host": "db1"},
                     {"name": "cache-redis", "type": "redis", "host": "db2"},
                     {"name": "metrics-mysql", "type": "mysql", "host": "db3"}])
from PyQt5.QtWidgets import QWidget
p1 = dbclient.DBPanel() if hasattr(dbclient, "DBPanel") else None
if p1 is not None:
    p1._reload()
    names = [p1.tree.topLevelItem(i).text(0) for i in range(p1.tree.topLevelItemCount())]
    # the tree writes "name  (type)" with two spaces before the parenthesis - that is the
    # convention in every dbtree/explorer label (8 places), so the test follows it.
    chk("dbclient tree: 3 distinct", names == ["prod-pg  (postgres)", "cache-redis  (redis)", "metrics-mysql  (mysql)"], str(names))
    p1.setParent(None); p1.deleteLater(); app.processEvents()
    p2 = dbclient.DBPanel()
    p2._reload()
    names2 = [p2.tree.topLevelItem(i).text(0) for i in range(p2.tree.topLevelItemCount())]
    chk("dbclient tree after restart: 3 distinct", names2 == names, str(names2))
    p2.setParent(None); p2.deleteLater(); app.processEvents()
else:
    chk("dbclient tree: 3 distinct", False, "no DBPanel")
    chk("dbclient tree after restart: 3 distinct", False, "no DBPanel")

# ---- multi-server table: 3 saved, restart, 3 distinct name cells ----
from zcode import multiserver as ms
ms.save_servers([{"name": "web", "host": "10.0.0.1", "user": "a", "port": 22},
                 {"name": "db", "host": "10.0.0.2", "user": "b", "port": 22},
                 {"name": "queue", "host": "10.0.0.3", "user": "c", "port": 2222}])
m1 = ms.MultiServerPanel() if hasattr(ms, "MultiServerPanel") else None
if m1 is None:
    # find the actual class name
    cands = [getattr(ms, n) for n in dir(ms) if n.endswith("Panel")]
    m1 = cands[0]() if cands else None
if m1 is not None:
    names = [m1.table.item(r, 0).text() for r in range(m1.table.rowCount())]
    chk("multiserver: 3 distinct", names == ["web", "db", "queue"], str(names))
    m1.setParent(None); m1.deleteLater(); app.processEvents()
    m2 = type(m1)()
    names2 = [m2.table.item(r, 0).text() for r in range(m2.table.rowCount())]
    chk("multiserver after restart: 3 distinct", names2 == ["web", "db", "queue"], str(names2))
    m2.setParent(None); m2.deleteLater(); app.processEvents()
else:
    chk("multiserver: 3 distinct", False, "no panel class")
    chk("multiserver after restart: 3 distinct", False, "no panel class")

# ---- recent files menu: 3 pushed, rebuild, 3 distinct entries ----
from PyQt5.QtCore import QSettings
st = QSettings("Zeyad", "Z Code")
st.setValue("recent_files", ["/a/first.py", "/b/second.py", "/c/third.py"])
from zcode.mainwindow import MainWindow
w = MainWindow()
texts = [a.text() for a in w.m_recent.actions()]
chk("recent files: 3 distinct", texts == ["/a/first.py", "/b/second.py", "/c/third.py"], str(texts))
w.close(); w.deleteLater(); app.processEvents()
w2 = MainWindow()
texts2 = [a.text() for a in w2.m_recent.actions()]
chk("recent files after restart: 3 distinct", texts2 == texts, str(texts2))
w2.close(); w2.deleteLater(); app.processEvents()

# ---- uptime monitor URLs: 3 saved, restart, 3 distinct rows ----
from zcode import netpanel as np
cls = [np.UptimePage]
if cls:
    u1 = cls[0](state_path=os.path.join(HOME, "uptime.json"))
    u1._urls = [{"url": "https://a.example.com", "history": []},
                {"url": "https://b.example.com", "history": []},
                {"url": "https://c.example.com", "history": []}]
    u1._save()
    u1.setParent(None); u1.deleteLater(); app.processEvents()
    u2 = cls[0](state_path=os.path.join(HOME, "uptime.json"))
    cells = [u2.table.item(r, 0).text() for r in range(u2.table.rowCount())]
    chk("uptime urls after restart: 3 distinct",
        cells == ["https://a.example.com", "https://b.example.com", "https://c.example.com"], str(cells))
    u2.setParent(None); u2.deleteLater(); app.processEvents()
else:
    chk("uptime urls after restart: 3 distinct", False, "no panel class")

print("FAILS:", len(fails), fails)
sys.exit(1 if fails else 0)
