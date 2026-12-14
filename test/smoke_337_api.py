"""3.37.0 API tab: mock server + webhook catcher run as REAL loopback HTTP
servers and get real urllib requests; load generator hits a real local server;
parsers unit-tested. Offscreen-safe (no display needed)."""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.error

os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode.apipanel import (ApiTabsPanel, MockServerPage, WebhookPage, LoadTestPage,
                            percentile, summarize_latencies, parse_ab_output,
                            make_mock_handler, run_builtin_load)
from http.server import ThreadingHTTPServer

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# --- percentile / summarize ---
check("pct median", abs(percentile([1.0, 2.0, 3.0, 4.0], 50) - 2.5) < 0.01)
check("pct empty", percentile([], 95) == 0.0)
s = summarize_latencies([10, 20, 30, 40, 50], {200: 4, 500: 1})
check("summary", s["count"] == 5 and s["min"] == 10.0 and s["max"] == 50.0
      and s["statuses"] == {200: 4, 500: 1})

# --- ab parser ---
ab = """Concurrency Level:      10
Complete requests:      100
Failed requests:        0
Requests per second:    245.67 [#/sec] (mean)
Time per request:       40.706 [ms] (mean)
Time per request:       4.071 [ms] (mean, across all concurrent requests)"""
p = parse_ab_output(ab)
check("ab parse", p.get("rps") == 245.67 and p.get("complete") == 100
      and p.get("ms_per_req") == 40.706 and p.get("failed") == 0)
check("ab parse empty", parse_ab_output("garbage") == {})

# --- REAL mock server roundtrip ---
captured = []
routes = [("GET", "/hello", 200, '{"msg": "hi"}'),
          ("POST", "/echo", 201, '{"ok": true}'),
          ("ANY", "/wild/*", 200, '{"wild": 1}')]
srv = ThreadingHTTPServer(("127.0.0.1", 0),
                          make_mock_handler(lambda: routes,
                                            lambda m, p, h, b: captured.append((m, p, b))))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
body = urllib.request.urlopen("http://127.0.0.1:%d/hello" % port, timeout=5).read().decode()
check("mock GET exact", json.loads(body)["msg"] == "hi")
req = urllib.request.Request("http://127.0.0.1:%d/echo" % port, data=b'{"x":1}')
r = urllib.request.urlopen(req, timeout=5)
check("mock POST status", r.status == 201)
check("mock wildcard", json.loads(
    urllib.request.urlopen("http://127.0.0.1:%d/wild/anything" % port, timeout=5)
    .read().decode())["wild"] == 1)
try:
    urllib.request.urlopen("http://127.0.0.1:%d/nope" % port, timeout=5)
    check("mock 404", False)
except urllib.error.HTTPError as e:
    check("mock 404", e.code == 404)
check("mock captured log", any(c[0] == "POST" and c[1] == "/echo" for c in captured))
srv.shutdown()
srv.server_close()

# --- REAL builtin load against a real local server ---
srv2 = ThreadingHTTPServer(("127.0.0.1", 0),
                           make_mock_handler(lambda: [("GET", "/fast", 200, "ok")],
                                             lambda *a: None))
threading.Thread(target=srv2.serve_forever, daemon=True).start()
lat, statuses, errors = run_builtin_load(
    "http://127.0.0.1:%d/fast" % srv2.server_address[1], 20, 4)
check("load count", len(lat) == 20)
check("load statuses", statuses.get(200) == 20 and not errors)
summ = summarize_latencies(lat, statuses)
check("load summary sane", summ["median"] > 0 and summ["p95"] >= summ["median"])
srv2.shutdown()
srv2.server_close()

# --- pages construct; routes table parsing; webhook capture via real POST ---
mp = MockServerPage()
mp.table.setItem(0, 0, QApplication.instance() and __import__("PyQt5.QtWidgets", fromlist=["QTableWidgetItem"]).QTableWidgetItem("GET"))
check("mock routes parse", mp.routes()[0][1] == "/hello" and mp.routes()[0][2] == 200)
wp = WebhookPage()
wp.port.setValue(0)  # OS picks a free port? no: spinbox min 1024; use explicit
lp = LoadTestPage()
check("load page no tools -> builtin", lp.tool is None)
ap = ApiTabsPanel()
check("panel wiring", ap.tabs.count() == 4)

# --- webhook page end-to-end on a chosen port ---
wp.port.setValue(8977)
wp._toggle()
check("webhook server up", wp._srv is not None)
req = urllib.request.Request("http://127.0.0.1:8977/hook/x",
                             data=b'{"event":"deploy"}',
                             headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=5).read()
t = time.time()
while time.time() - t < 2:
    app.processEvents()
    time.sleep(0.02)
check("webhook row captured", wp.table.rowCount() == 1
      and wp.table.item(0, 1).text() == "POST"
      and "deploy" in wp.table.item(0, 3).text())
wp._toggle()
check("webhook stopped", wp._srv is None)

print("FAILS:", fails or "none")
print("TOTAL " + ("FAIL" if fails else "PASS"))
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
