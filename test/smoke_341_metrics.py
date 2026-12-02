"""smoke_341: Metrics tab - prometheus.yml builder/validator, PromQL runner,
Grafana dashboard JSON."""
import os, sys, json, tempfile, shutil, threading
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

FAILS = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)

from zcode.prompanel import (prom_query, validate_prom_yml, build_prom_yml,
                             build_grafana_dashboard)

yml = build_prom_yml("15s", [("node", ["localhost:9100"]),
                             ("app", ["10.0.0.5:8080", "10.0.0.6:8080"])])
check("yml: jobs present", 'job_name: "node"' in yml and 'job_name: "app"' in yml)
check("yml: targets quoted", '"10.0.0.5:8080"' in yml)
check("validate: good yml", validate_prom_yml(yml) == [])
probs = validate_prom_yml("scrape_configs:\n  - static_configs: []\n")
check("validate: missing job_name", any("job_name" in p for p in probs))
check("validate: bad yaml", validate_prom_yml("{{{{") != [])

dash = build_grafana_dashboard("t", [("CPU", "node_load1"),
                                     ("Mem", "node_memory_MemAvailable_bytes")])
check("grafana: schema", dash["schemaVersion"] == 39 and dash["title"] == "t")
check("grafana: 2 panels", len(dash["panels"]) == 2)
check("grafana: exprs", dash["panels"][0]["targets"][0]["expr"] == "node_load1")
check("grafana: grid stacks", dash["panels"][1]["gridPos"]["x"] == 12)
json.dumps(dash)  # must serialize

# real HTTP round-trip against a local fake prometheus
from http.server import BaseHTTPRequestHandler, HTTPServer
class FakeProm(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"status": "success", "data": {"result": [
            {"metric": {"__name__": "up", "job": "node", "instance": "x:9100"},
             "value": [1733000000, "1"]}]}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass
srv = HTTPServer(("127.0.0.1", 0), FakeProm)
threading.Thread(target=srv.serve_forever, daemon=True).start()
cols, rows = prom_query("http://127.0.0.1:%d" % srv.server_port, "up")
check("query: real http", cols == ["metric", "labels", "value"] and len(rows) == 1)
check("query: row content", rows[0][0] == "up" and "job=node" in rows[0][1]
      and rows[0][2] == "1")
srv.shutdown()
try:
    prom_query("http://127.0.0.1:1", "up", timeout=2)
    check("query: unreachable raises", False)
except Exception:
    check("query: unreachable raises", True)

# GUI
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["HOME"] = tmp
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, ".config")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.prompanel import MetricsPanel

mp = MetricsPanel(run_in_terminal=lambda c: None)
check("metrics: 3 sub-tabs", mp.tabs.count() == 3)
# config page flow
mp.config.job.setText("web")
mp.config.targets.setText("10.1.1.1:8080, 10.1.1.2:8080")
mp.config._add_job()
mp.config._gen()
out = mp.config.out.toPlainText()
check("config: generated", 'job_name: "web"' in out)
mp.config._validate()
check("config: validates clean", mp.config.status.text() == "valid")
# grafana page flow
mp.grafana.ptitle.setText("Load")
mp.grafana.pexpr.setText("node_load5")
mp.grafana._add_panel()
mp.grafana._gen()
d = json.loads(mp.grafana.out.toPlainText())
check("grafana: page generates", d["panels"][0]["targets"][0]["expr"] == "node_load5")
# query page error path (unreachable)
mp.query.base.setText("http://127.0.0.1:1")
mp.query.expr.setCurrentText("up")
mp.query._done(ConnectionRefusedError("nope"))
check("query: error shown", "error" in mp.query.status.text())
mp.query._done((["metric", "labels", "value"], [("up", "job=node", "1")]))
check("query: table filled", mp.query.table.rowCount() == 1)

shutil.rmtree(tmp, ignore_errors=True)
print("TOTAL FAILS: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
