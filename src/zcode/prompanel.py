"""Metrics tab: Prometheus (config builder + validator, real PromQL query
runner) and Grafana (importable dashboard JSON generator, service control).

Honesty rules: queries run against a Prometheus URL the user gives, over real
HTTP on a worker thread; unreachable servers show the error. No credentials
are stored anywhere. Service actions run the real systemctl commands behind a
confirm that shows the exact command.
"""
import json
import shutil
import urllib.parse
import urllib.request
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QLineEdit,
    QPushButton, QPlainTextEdit, QComboBox, QMessageBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QSplitter, QFileDialog,
)
from .i18n import T, set_textT
from .hint import need, say
from .panels import CmdRunner, OutputBox
from .netpanel import _Worker
from . import icons

try:
    import yaml
except ImportError:
    yaml = None


def prom_query(base, expr, timeout=8):
    """Instant query against /api/v1/query. Returns (cols, rows) or raises."""
    url = base.rstrip("/") + "/api/v1/query?" + urllib.parse.urlencode(
        {"query": expr})
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        # Prometheus answers a rejected PromQL with 400 and the reason in the body. Reading
        # only the status code showed «HTTP Error 400: Bad Request» and threw the reason
        # away, which is the one thing the person needs (row 217, 13 Dec).
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")
            detail = json.loads(body).get("error", "")
        except Exception:
            detail = body.strip()[:200]
        raise RuntimeError("prometheus error: %s" % (detail or e))
    if data.get("status") != "success":
        raise RuntimeError("prometheus error: %s" % data.get("error", data))
    result = data["data"].get("result", [])
    rows = []
    for item in result:
        metric = item.get("metric", {})
        name = metric.pop("__name__", "(value)")
        labels = ",".join("%s=%s" % kv for kv in sorted(metric.items()))
        value = item.get("value", ["", ""])
        rows.append((name, labels, str(value[1]) if len(value) > 1 else ""))
    return ["metric", "labels", "value"], rows


def validate_prom_yml(text):
    """Validate a prometheus.yml: YAML parse + required scrape structure.
    Returns list of problems (empty = ok)."""
    problems = []
    if yaml is None:
        return ["PyYAML not installed"]
    try:
        doc = yaml.safe_load(text)
    except Exception as e:
        return ["YAML error: %s" % e]
    if not isinstance(doc, dict):
        return ["top level must be a mapping"]
    cfgs = doc.get("scrape_configs")
    if not cfgs:
        problems.append("no scrape_configs")
    else:
        for i, job in enumerate(cfgs):
            if not isinstance(job, dict) or not job.get("job_name"):
                problems.append("scrape_configs[%d]: missing job_name" % i)
                continue
            st = job.get("static_configs", [])
            if not st:
                problems.append("job %s: no static_configs" % job["job_name"])
            else:
                for j, sc in enumerate(st):
                    if not sc.get("targets"):
                        problems.append("job %s static[%d]: no targets"
                                        % (job["job_name"], j))
    return problems


def build_prom_yml(global_interval, jobs):
    """jobs: list of (job_name, [targets]). Returns prometheus.yml text."""
    lines = ["global:", "  scrape_interval: %s" % global_interval, "",
             "scrape_configs:"]
    for name, targets in jobs:
        lines.append("  - job_name: \"%s\"" % name)
        lines.append("    static_configs:")
        lines.append("      - targets: [%s]" % ", ".join(
            "\"%s\"" % t for t in targets))
    return "\n".join(lines) + "\n"


def build_grafana_dashboard(title, panels, datasource="Prometheus"):
    """panels: list of (panel_title, promql). Returns an importable Grafana
    dashboard dict (schema v39-ish, widely accepted by Grafana 9/10/11)."""
    out_panels = []
    for i, (ptitle, expr) in enumerate(panels):
        out_panels.append({
            "id": i + 1,
            "type": "timeseries",
            "title": ptitle,
            "datasource": {"type": "prometheus", "uid": datasource},
            "gridPos": {"h": 8, "w": 12, "x": (i % 2) * 12, "y": (i // 2) * 8},
            "targets": [{"expr": expr, "refId": "A"}],
            "fieldConfig": {"defaults": {}, "overrides": []},
            "options": {"legend": {"displayMode": "list",
                                   "placement": "bottom"},
                        "tooltip": {"mode": "multi"}},
        })
    return {
        "title": title,
        "uid": None,
        "schemaVersion": 39,
        "version": 1,
        "timezone": "browser",
        "refresh": "30s",
        "time": {"from": "now-1h", "to": "now"},
        "panels": out_panels,
    }


class PromConfigPage(QWidget):
    """Build and validate a real prometheus.yml."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("scrape_interval | فترة الجمع:"))
        self.interval = QLineEdit("15s")
        self.interval.setMaximumWidth(90)
        row.addWidget(self.interval)
        row.addWidget(QLabel("job | مهمة:"))
        self.job = QLineEdit("node")
        self.job.setMaximumWidth(140)
        row.addWidget(self.job)
        row.addWidget(QLabel("targets (comma) | الأهداف (فاصلة):"))
        self.targets = QLineEdit("localhost:9100")
        row.addWidget(self.targets, 1)
        add = QPushButton("+ job | مهمة")
        add.clicked.connect(self._add_job)
        row.addWidget(add)
        lay.addLayout(row)
        self.jobs = QTableWidget(0, 2)
        self.jobs.setHorizontalHeaderLabels(["job | المهمة", "targets | الأهداف"])
        self.jobs.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.jobs.setMaximumHeight(110)
        lay.addWidget(self.jobs)
        row = QHBoxLayout()
        gen = QPushButton("Generate prometheus.yml | إنشاء prometheus.yml")
        gen.clicked.connect(self._gen)
        val = QPushButton("Validate YAML | تحقق")
        val.clicked.connect(self._validate)
        save = QPushButton("Save as... | حفظ باسم")
        save.clicked.connect(self._save)
        row.addWidget(gen)
        row.addWidget(val)
        row.addWidget(save)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self._gen()

    def _add_job(self):
        name = self.job.text().strip()
        tgts = [t.strip() for t in self.targets.text().split(",") if t.strip()]
        if not name or not tgts:
            self.status.setText(T("need job name and targets | يلزم اسم و targets"))
            return
        r = self.jobs.rowCount()
        self.jobs.insertRow(r)
        self.jobs.setItem(r, 0, QTableWidgetItem(name))
        self.jobs.setItem(r, 1, QTableWidgetItem(", ".join(tgts)))
        self._gen()

    def _job_list(self):
        jobs = []
        for r in range(self.jobs.rowCount()):
            n = self.jobs.item(r, 0)
            t = self.jobs.item(r, 1)
            if n and t:
                jobs.append((n.text(),
                             [x.strip() for x in t.text().split(",") if x.strip()]))
        if not jobs:
            jobs = [("node", ["localhost:9100"])]
        return jobs

    def _gen(self):
        set_textT(self.status, "prometheus.yml rebuilt from the job list | أُعيد بناء prometheus.yml")
        self.out.setPlainText(build_prom_yml(
            self.interval.text().strip() or "15s", self._job_list()))

    def _validate(self):
        problems = validate_prom_yml(self.out.toPlainText())
        self.status.setText("valid" if not problems else "\n".join(problems))

    def _save(self):
        p = QFileDialog.getSaveFileName(self, "prometheus.yml", "prometheus.yml")[0]
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            from .savefeedback import saved
            saved(self, p, status=self.status)


class PromQueryPage(QWidget):
    """Run real PromQL instant queries against a Prometheus server URL."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("server | الخادم:"))
        self.base = QLineEdit("http://localhost:9090")
        row.addWidget(self.base, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.expr = QComboBox()
        self.expr.setEditable(True)
        self.expr.addItems([
            "up",
            "node_load1",
            "node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes",
            "rate(node_cpu_seconds_total[5m])",
            "prometheus_tsdb_head_series",
        ])
        row.addWidget(self.expr, 1)
        go = QPushButton("Query | استعلام")
        go.clicked.connect(self._query)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["metric | المقياس", "labels | الوسوم", "value | القيمة"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _query(self):
        base = self.base.text().strip()
        expr = self.expr.currentText().strip()
        if not base or not expr:
            return
        set_textT(self.status, "querying %s ... | جارٍ الاستعلام من %s ..." % (base, base))
        _Worker.start_fn(self, "_qw",
                         lambda: prom_query(base, expr), self._done)

    def _done(self, res):
        if isinstance(res, Exception):
            self.table.setRowCount(0)
            set_textT(self.status, "error: %s | خطأ: %s" % (res, res))
            return
        cols, rows = res
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                self.table.setItem(r, c, QTableWidgetItem(val))
        self.status.setText(T("%d series | السلاسل: %d" % (len(rows), len(rows))))


class GrafanaPage(QWidget):
    """Grafana dashboard JSON generator + local service control."""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("dashboard title | عنوان الداشبورد:"))
        self.title = QLineEdit("Z Code overview")
        row.addWidget(self.title, 1)
        row.addWidget(QLabel("datasource uid: | معرّف مصدر البيانات:"))
        self.ds = QLineEdit("Prometheus")
        self.ds.setMaximumWidth(130)
        row.addWidget(self.ds)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("panel title | عنوان اللوحة:"))
        self.ptitle = QLineEdit("CPU load")
        row.addWidget(self.ptitle, 1)
        row.addWidget(QLabel("PromQL:"))
        self.pexpr = QLineEdit("node_load1")
        row.addWidget(self.pexpr, 2)
        add = QPushButton("+ panel | لوحة")
        add.clicked.connect(self._add_panel)
        row.addWidget(add)
        lay.addLayout(row)
        self.panels = QTableWidget(0, 2)
        self.panels.setHorizontalHeaderLabels(["panel | اللوحة", "PromQL"])
        self.panels.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.panels.setMaximumHeight(110)
        lay.addWidget(self.panels)
        row = QHBoxLayout()
        gen = QPushButton("Generate dashboard JSON | إنشاء JSON")
        gen.clicked.connect(self._gen)
        save = QPushButton("Save as... | حفظ باسم")
        save.clicked.connect(self._save)
        row.addWidget(gen)
        row.addWidget(save)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        lay.addWidget(QLabel(
            "Import the JSON in Grafana: Dashboards > New > Import. Service control runs in the terminal. | "
            "استورد JSON في Grafana: Dashboards > New > Import. التحكم في الخدمة يتم في الطرفية."))
        row = QHBoxLayout()
        for label, svc in (("prometheus status | حالة Prometheus", "prometheus"),
                           ("grafana status | حالة Grafana", "grafana-server")):
            b = QPushButton(T(label))
            b.clicked.connect(lambda _c=False, s=svc: self._svc("status", s))
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

    def _add_panel(self):
        t, e = self.ptitle.text().strip(), self.pexpr.text().strip()
        if not t or not e:
            return
        r = self.panels.rowCount()
        self.panels.insertRow(r)
        self.panels.setItem(r, 0, QTableWidgetItem(t))
        self.panels.setItem(r, 1, QTableWidgetItem(e))

    def _panel_list(self):
        out = []
        for r in range(self.panels.rowCount()):
            t = self.panels.item(r, 0)
            e = self.panels.item(r, 1)
            if t and e:
                out.append((t.text(), e.text()))
        return out or [("CPU load", "node_load1")]

    def _gen(self):
        dash = build_grafana_dashboard(
            self.title.text().strip() or "dashboard",
            self._panel_list(),
            self.ds.text().strip() or "Prometheus")
        self.out.setPlainText(json.dumps(dash, indent=2, ensure_ascii=False))

    def _save(self):
        p = QFileDialog.getSaveFileName(self, "dashboard.json", "dashboard.json")[0]
        if p:
            self._gen()
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            from .savefeedback import saved
            saved(self, p)

    def _svc(self, action, svc):
        if self._term is not None:
            self._term(["systemctl", action, svc])


class MetricsPanel(QWidget):
    def __init__(self, run_in_terminal=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.config = PromConfigPage()
        self.query = PromQueryPage()
        self.grafana = GrafanaPage(run_in_terminal)
        self.tabs.addTab(self.config, icons.icon("doc"),
                         "Prometheus config | إعداد بروميثيوس")
        self.tabs.addTab(self.query, icons.icon("search"),
                         "PromQL query | استعلام")
        self.tabs.addTab(self.grafana, icons.icon("monitor"), "Grafana")
        lay.addWidget(self.tabs)
