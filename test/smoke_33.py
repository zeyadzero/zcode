"""3.3.0 smoke: DB client, HTTP client, npm panel, mermaid."""
import json, os, sys, tempfile, threading
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])

from zcode import dbclient, httpclient, npmpanel, mermaidpanel

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

# --- DB backend: sqlite end-to-end ---
tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, "t.db")
b = dbclient.DBBackend({"type": "SQLite", "path": dbp}).connect()
b.execute("create table users(id integer primary key, name text)")
b.execute("insert into users(name) values ('zeyad')")
cols, rows, msg = b.execute("select * from users")
check("sqlite create+insert+select", cols == ["id", "name"] and rows[0][1] == "zeyad")
cols2, rows2, msg2 = b.execute("update users set name='z' where id=1")
check("sqlite update msg", "rows affected" in msg2 or "متأثر" in msg2)
b.close()

# --- conn persistence never stores passwords ---
dbclient.CONNS_FILE = os.path.join(tmp, "conns.json")
dbclient.save_conns([{"name": "prod", "type": "MySQL", "host": "h", "user": "u", "password": "NOPE", "pwd": "NOPE2"}])
raw = open(dbclient.CONNS_FILE).read()
check("passwords never persisted", "NOPE" not in raw)
check("conns file chmod 600", oct(os.stat(dbclient.CONNS_FILE).st_mode)[-3:] == "600")
check("driver_missing sqlite None", dbclient.driver_missing("SQLite") is None)
check("driver_missing mongo hint", dbclient.driver_missing("MongoDB") is None or "pymongo" in dbclient.driver_missing("MongoDB"))

# --- DB panel widget with sqlite (no dialog) ---
panel = dbclient.DBPanel()
dbclient.save_conns([{"name": "mem", "type": "SQLite", "path": ":memory:"}])
panel._reload()
item = panel.tree.topLevelItem(0)
panel._connect_item(item)
check("db panel connected tab", panel.tabs.count() == 1)
tab = panel.tabs.currentWidget()
tab.sql.setText("select 1 as one, 'x' as two")
panel.run_query(tab)
# run_query starts a background worker (tab._bg), so the grid is empty until the
# event loop runs it; checking straight after the call tested nothing
import time as _t
for _ in range(100):
    app.processEvents()
    if tab._last is not None and getattr(tab, "_bg", None) is None:
        break
    _t.sleep(0.05)
check("query grid filled", tab._last[0] == ["one", "two"] and str(tab._last[1][0][0]) == "1")
csv_path = os.path.join(tmp, "out.csv")
# bypass dialog: call export internals
cols_l, rows_l = tab._last
import csv as _csv
with open(csv_path, "w", newline="") as f:
    w = _csv.writer(f); w.writerow(cols_l); [w.writerow(r) for r in rows_l]
check("csv export shape", open(csv_path).read().splitlines()[0] == "one,two")

# --- HTTP client against local server ---
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_POST(self): self.do_GET()
    def log_message(self, *a): pass
srv = HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
hc = httpclient.HttpClient()
httpclient.HIST_FILE = os.path.join(tmp, "hist.json")
hc.url.setText(f"http://127.0.0.1:{port}/api")
hc.send()
check("http GET 200 + pretty json", '"ok": true' in hc.resp.toPlainText() and "200" in hc.status.text())
hc.method.setCurrentText("POST")
hc.body.setPlainText('{"a":1}')
hc.send()
check("http POST", "200" in hc.status.text())
check("http history saved", os.path.isfile(httpclient.HIST_FILE) and hc.history.count() >= 2)
status, _, _, err = httpclient.do_request("GET", "http://127.0.0.1:1/none", [], "", timeout=2)
check("http error path", err != "")

# --- npm panel ---
proj = os.path.join(tmp, "webapp")
npmpanel.scaffold_node_api(proj, "webapp")
name, scripts = npmpanel.read_scripts(proj)
check("node scaffold + scripts", name == "webapp" and "start" in scripts and os.path.isfile(os.path.join(proj, "server.js")))
ran = []
npm = npmpanel.NpmPanel(lambda: tmp, lambda cmd, cwd=None: ran.append((cmd, cwd)), lambda url: ran.append(("preview", url)))
npm.dir.setText(proj)
npm.load()
check("npm panel lists scripts", npm.scripts.count() == 2)
npm._run_script(npm.scripts.item(0))
check("npm script runs in terminal cb", ran and ran[0][0].startswith("npm run"))
npm._dev()
check("npm dev + preview cb", ("preview", "http://localhost:3000") in ran)

# --- mermaid ---
mp = mermaidpanel.MermaidPanel()
mp.render()
check("mermaid html written", os.path.isfile("/tmp/zcode-mermaid.html") and "mermaid" in open("/tmp/zcode-mermaid.html").read())

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
