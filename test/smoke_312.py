"""3.12.0 formats smoke: Postman v2.1 + .http for the HTTP client, .sql/.db for the DB client."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import httpfmt, dbclient

fails = []
def check(name, cond):
    if cond:
        print("ok -", name)
    else:
        fails.append(name)
        print("FAIL -", name)

tmp = tempfile.mkdtemp()

REQS = [
    {"name": "List users", "method": "GET", "url": "https://api.test.com/users?limit=10",
     "headers": [("Accept", "application/json"), ("Authorization", "Bearer X")], "body": ""},
    {"name": "Create user", "method": "POST", "url": "https://api.test.com/users",
     "headers": [("Content-Type", "application/json")], "body": '{"name": "زياد", "age": 24}'},
]

# --- postman export -> import round trip ---
pj = httpfmt.requests_to_postman(REQS, "demo")
doc = json.loads(pj)
check("postman schema", doc["info"]["schema"].endswith("/collection.json"))
back = httpfmt.postman_to_requests(pj)
check("postman round trip", back == REQS)

# nested folders flatten
nested = {"info": {"name": "x", "schema": httpfmt.SCHEMA}, "item": [
    {"name": "auth", "item": [{"name": "login", "request": {"method": "POST",
        "url": {"raw": "https://x/login"}, "header": [], "body": {"mode": "raw", "raw": "{}"}}}]}]}
flat = httpfmt.postman_to_requests(json.dumps(nested))
check("postman folders flattened", len(flat) == 1 and flat[0]["name"] == "auth/login"
      and flat[0]["body"] == "{}")

# --- .http file ---
hf = httpfmt.requests_to_httpfile(REQS)
back2 = httpfmt.httpfile_to_requests(hf)
check("http round trip", back2 == REQS)
check("http separators", hf.count("###") >= 4)
raw_http = """### Get users
GET https://api.test.com/users
Accept: application/json

### Create
POST https://api.test.com/users
Content-Type: application/json

{"name": "mona"}

@token = abc
### Third
GET https://api.test.com/ping
"""
p = httpfmt.httpfile_to_requests(raw_http)
check("http parse count", len(p) == 3)
check("http names", [r["name"] for r in p] == ["Get users", "Create", "Third"])
check("http body", p[1]["body"] == '{"name": "mona"}')
check("http headers", p[0]["headers"] == [("Accept", "application/json")])
check("http vars skipped", all("@token" not in str(r) for r in p))

# --- panel wiring ---
from zcode.httpclient import HttpClient
import zcode.httpclient as hc_mod
hc_mod.HIST_FILE = os.path.join(tmp, "hist.json")
h = HttpClient()
h.url.setText("https://api.test.com/users")
h.method.setCurrentText("POST")
h.body.setPlainText('{"a": 1}')
h.save_current()
check("save to collection", h.collection.count() == 1)
h.url.setText("")
h._reuse_saved(h.collection.item(0))
check("reuse saved", h.url.text() == "https://api.test.com/users" and h.method.currentText() == "POST")
out = os.path.join(tmp, "c.json")
open(out, "w").write(httpfmt.requests_to_postman(h._collection_requests()))
check("collection export file", "z-code" in open(out).read() or "item" in open(out).read())

# --- DB: .sql open/save + .db open ---
dbclient.CONNS_FILE = os.path.join(tmp, "conns.json")
dbclient.HIST_FILE = os.path.join(tmp, "hist2.json")
dbclient.SAVED_FILE = os.path.join(tmp, "saved.json")
panel = dbclient.DBPanel()
dbp = os.path.join(tmp, "direct.db")
import sqlite3
con = sqlite3.connect(dbp)
con.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
con.execute("INSERT INTO t (v) VALUES ('hello')")
con.commit()
con.close()
dbclient.save_conns([])
panel._reload()
# direct .db open (bypass dialog with the internals of _open_db)
name = os.path.basename(dbp)
rows = dbclient.load_conns()
rows.append({"name": name, "type": "SQLite", "path": dbp})
dbclient.save_conns(rows)
panel._reload()
check("db file listed", panel.tree.topLevelItemCount() == 1)
panel._connect_item(panel.tree.topLevelItem(0))
check("db connected", name in panel._backends)
qt = panel.open_query(name)
sqlp = os.path.join(tmp, "q.sql")
open(sqlp, "w").write("SELECT v FROM t;\n")
# open_sql_file logic without dialog
with open(sqlp, encoding="utf-8") as f:
    qt.sql.setText(f.read())
check("sql loaded into editor", "SELECT v FROM t" in qt.sql.text())
panel.run_query(qt)
# run_query starts a background worker, so _last is None until the event loop runs it
import time as _t
for _ in range(100):
    app.processEvents()
    if qt._last is not None and getattr(qt, "_bg", None) is None:
        break
    _t.sleep(0.05)
check("sql ran from file", qt._last is not None and qt._last[1][0][0] == "hello")
outsql = os.path.join(tmp, "out.sql")
with open(outsql, "w") as f:
    f.write(qt.sql.text())
check("sql saved", open(outsql).read() == "SELECT v FROM t;\n")

print("FAILS:", fails) if fails else print("all smoke_312 checks passed")
sys.exit(1 if fails else 0)
