"""API tab (3.37.0, was the HTTP tab): Client (the existing HttpClient) plus
Mock server (real local HTTP server with user-defined routes), Webhook tester
(real loopback listener capturing incoming requests) and Load tester
(k6/ab/wrk when installed, else a real built-in generator over urllib).

All servers bind 127.0.0.1 only - this is a dev tool, and the pages say so.
Servers and load runs live on background threads; the UI thread never blocks."""
import json
import threading
import time
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QMessageBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox, QSpinBox, QTabWidget, QPlainTextEdit)

from .i18n import T
from .panels import CmdRunner
from .netpanel import _Worker
from .httpclient import HttpClient


# ---------- pure helpers (unit-tested) ----------

def percentile(sorted_vals, p):
    """p in 0..100 over an ascending list; linear index, no interpolation fuss."""
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = k - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def summarize_latencies(lat_ms, statuses):
    lat = sorted(lat_ms)
    return {
        "count": len(lat_ms),
        "min": round(lat[0], 1) if lat else 0.0,
        "median": round(percentile(lat, 50), 1),
        "p95": round(percentile(lat, 95), 1),
        "max": round(lat[-1], 1) if lat else 0.0,
        "statuses": dict(sorted(statuses.items())),
    }


def parse_ab_output(text):
    """ApacheBench summary: requests-per-second and time-per-request."""
    out = {}
    for line in text.splitlines():
        if line.startswith("Requests per second:"):
            out["rps"] = float(line.split(":")[1].strip().split()[0])
        elif line.startswith("Time per request:") and "mean)" in line and "across" not in line:
            out["ms_per_req"] = float(line.split(":")[1].strip().split()[0])
        elif line.startswith("Complete requests:"):
            out["complete"] = int(line.split(":")[1].strip())
        elif line.startswith("Failed requests:"):
            out["failed"] = int(line.split(":")[1].strip())
    return out


def make_mock_handler(get_routes, log):
    """HTTP handler serving get_routes() -> [(method, path, status, body)].
    Exact path match first, then prefix match on 'path*'."""
    class H(BaseHTTPRequestHandler):
        def _serve(self):
            method = self.command
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            body_in = self.rfile.read(length) if length else b""
            log(method, self.path, dict(self.headers), body_in)
            routes = get_routes()
            hit = None
            for m, p, status, body in routes:
                if m != "ANY" and m != method:
                    continue
                if p == path:
                    hit = (status, body)
                    break
            if hit is None:
                for m, p, status, body in routes:
                    if (m in ("ANY", method)) and p.endswith("*") and path.startswith(p[:-1]):
                        hit = (status, body)
                        break
            status, body = hit if hit else (404, '{"error": "no route"}')
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _serve

        def log_message(self, *_a):
            pass  # quiet; the page keeps its own log

    return H


def run_builtin_load(url, total, concurrency, on_progress=None):
    """Real load generator: `total` urllib GETs over `concurrency` threads.
    Returns (latencies_ms, {status: count}, errors)."""
    lat = []
    statuses = {}
    errors = []
    lock = threading.Lock()
    todo = list(range(total))

    def worker():
        while True:
            with lock:
                if not todo:
                    return
                todo.pop()
            t0 = time.perf_counter()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "zcode-load/1.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    r.read()
                    code = r.status
            except urllib.error.HTTPError as e:
                code = e.code
            except Exception as e:
                code = 0
                with lock:
                    errors.append(str(e)[:80])
            ms = (time.perf_counter() - t0) * 1000
            with lock:
                lat.append(ms)
                statuses[code] = statuses.get(code, 0) + 1
                if on_progress:
                    on_progress(len(lat))

    threads = [threading.Thread(target=worker, daemon=True)
               for _ in range(max(1, min(concurrency, total)))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return lat, statuses, errors


# ---------- pages ----------

class _ServerBase(QWidget):
    """Shared start/stop loopback server plumbing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._srv = None
        self._srv_thread = None

    def _start(self, handler_cls, port):
        self._srv = ThreadingHTTPServer(("127.0.0.1", port), handler_cls)
        self._srv_thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._srv_thread.start()
        return self._srv.server_address[1]

    def _stop(self):
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None


class MockServerPage(_ServerBase):
    """User-defined routes served by a real HTTP server on 127.0.0.1."""

    got_request = pyqtSignal(str)  # server thread -> UI thread (queued)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.got_request.connect(self.log_line)
        lay = QVBoxLayout(self)
        lay.addWidget(self._hint(
            "A real HTTP server on 127.0.0.1 with the routes below. Reachable from this machine only. | "
            "خادم HTTP حقيقي على 127.0.0.1 بالمسارات أدناه. متاح من هذا الجهاز فقط."))
        self.table = QTableWidget(1, 4)
        self.table.setHorizontalHeaderLabels(
            ["Method | الطريقة", "Path | المسار", "Status | الكود", "Body | الجسم"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        for j, v in enumerate(("GET", "/hello", "200", '{"msg": "hi"}')):
            self.table.setItem(0, j, QTableWidgetItem(v))
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        add = QPushButton("+ " + "route | مسار")
        add.clicked.connect(lambda: self.table.insertRow(self.table.rowCount()))
        rm = QPushButton("- " + "route | مسار")
        rm.clicked.connect(self._rm)
        row.addWidget(add)
        row.addWidget(rm)
        row.addStretch(1)
        row.addWidget(QLabel("port | منفذ"))
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(8901)
        row.addWidget(self.port)
        self.toggle = QPushButton("Start | تشغيل")
        self.toggle.setObjectName("accent")
        self.toggle.clicked.connect(self._toggle)
        row.addWidget(self.toggle)
        lay.addLayout(row)
        self.url_label = QLabel("")
        lay.addWidget(self.url_label)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(300)
        lay.addWidget(self.log, 1)

    def _hint(self, pair):
        lb = QLabel(pair)
        lb.setWordWrap(True)
        lb.setObjectName("hint")
        return lb

    def _rm(self):
        r = self.table.currentRow()
        if r >= 0 and self.table.rowCount() > 1:
            self.table.removeRow(r)

    def routes(self):
        out = []
        for i in range(self.table.rowCount()):
            cells = [(self.table.item(i, j).text().strip() if self.table.item(i, j) else "")
                     for j in range(4)]
            m, p, s, b = cells
            if not p.startswith("/"):
                continue
            try:
                status = int(s or "200")
            except ValueError:
                status = 200
            out.append(((m or "GET").upper(), p, status, b))
        return out

    def _log_line(self, method, path, headers, body):
        self.got_request.emit("%s %s  (%d bytes)" % (method, path, len(body)))

    def log_line(self, line):
        self.log.appendPlainText(line)

    def _toggle(self):
        if self._srv is not None:
            self._stop()
            self.toggle.setText(T("Start | تشغيل"))
            self.url_label.setText("")
            return
        routes = self.routes()
        if not routes:
            self.url_label.setText(T("add at least one valid route | ضيف مسار صح واحد على الأقل"))
            return
        try:
            port = self._start(make_mock_handler(self.routes, self._log_line), self.port.value())
        except OSError as e:
            self.url_label.setText(T("cannot bind: %s | تعذّر حجز المنفذ: %s" % (e, e)))
            return
        self.toggle.setText(T("Stop | إيقاف"))
        self.url_label.setText("http://127.0.0.1:%d  (%d routes)" % (port, len(routes)))


class WebhookPage(_ServerBase):
    """Loopback webhook catcher: start, point a sender at the URL, inspect
    method/headers/body of everything that arrives."""

    got_request = pyqtSignal(str, str, str)  # server thread -> UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self.got_request.connect(self._add_row)
        lay = QVBoxLayout(self)
        lay.addWidget(self._hint(
            "A real listener on 127.0.0.1 that captures whatever is posted to it. "
            "Local senders only - no tunnel is created. | "
            "مستمع حقيقي على 127.0.0.1 يلتقط كل ما يُرسل إليه. للإرسال المحلي فقط - لا يوجد نفق خارجي."))
        row = QHBoxLayout()
        row.addWidget(QLabel("port | منفذ"))
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(8902)
        row.addWidget(self.port)
        self.toggle = QPushButton("Start | تشغيل")
        self.toggle.setObjectName("accent")
        self.toggle.clicked.connect(self._toggle)
        row.addWidget(self.toggle)
        test = QPushButton("Send test POST | تجربة POST")
        test.clicked.connect(self._test_post)
        row.addWidget(test)
        clear = QPushButton("Clear | مسح")
        clear.clicked.connect(lambda: self.table.setRowCount(0))
        row.addWidget(clear)
        row.addStretch(1)
        lay.addLayout(row)
        self.url_label = QLabel("")
        lay.addWidget(self.url_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Time | الوقت", "Method | الطريقة", "Path | المسار", "Body | الجسم"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)

    def _hint(self, pair):
        lb = QLabel(pair)
        lb.setWordWrap(True)
        lb.setObjectName("hint")
        return lb

    def _capture(self, method, path, headers, body):
        self.got_request.emit(method, path, body.decode("utf-8", "replace")[:200])

    def _add_row(self, method, path, preview):
        self.table.insertRow(0)
        self.table.setItem(0, 0, QTableWidgetItem(time.strftime("%H:%M:%S")))
        self.table.setItem(0, 1, QTableWidgetItem(method))
        self.table.setItem(0, 2, QTableWidgetItem(path))
        self.table.setItem(0, 3, QTableWidgetItem(preview))

    def _toggle(self):
        if self._srv is not None:
            self._stop()
            self.toggle.setText(T("Start | تشغيل"))
            self.url_label.setText("")
            return
        try:
            port = self._start(make_mock_handler(lambda: [("ANY", "*", 200, '{"ok": true}')],
                                                 self._capture),
                               self.port.value())
        except OSError as e:
            self.url_label.setText(T("cannot bind: %s | تعذّر حجز المنفذ: %s" % (e, e)))
            return
        self.toggle.setText(T("Stop | إيقاف"))
        self.url_label.setText("http://127.0.0.1:%d/<anything>" % port)

    def _test_post(self):
        if self._srv is None:
            return
        port = self._srv.server_address[1]

        def post():
            req = urllib.request.Request(
                "http://127.0.0.1:%d/hook/test" % port,
                data=json.dumps({"event": "test", "from": "z code"}).encode(),
                headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=5).read()
            except Exception:
                pass
        _Worker.start_fn(self, "_worker", post, lambda _r: None)


class LoadTestPage(CmdRunner):
    """k6/ab/wrk when installed, else the real built-in generator."""

    def __init__(self, parent=None, which=None):
        super().__init__(parent)
        import shutil
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        tools = [t for t in ("k6", "ab", "wrk") if self._which(t)]
        lay.addWidget(self._hint(
            "Fire real HTTP load at a URL and see latency + status breakdown. "
            "Uses %s. | وجّه حمل HTTP حقيقي على رابط وشاهد زمن الاستجابة والأكواد. يستخدم %s." % (
                ", ".join(tools) if tools else "the built-in generator",
                ", ".join(tools) if tools else "المولّد المدمج")))
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("http://127.0.0.1:8901/hello | الرابط")
        row.addWidget(self.url, 1)
        row.addWidget(QLabel("requests | طلبات"))
        self.n = QSpinBox()
        self.n.setRange(1, 100000)
        self.n.setValue(100)
        row.addWidget(self.n)
        row.addWidget(QLabel("concurrency | توازي"))
        self.c = QSpinBox()
        self.c.setRange(1, 500)
        self.c.setValue(10)
        row.addWidget(self.c)
        if tools:
            self.tool = QComboBox()
            self.tool.addItems(tools + ["builtin | مدمج"])
            row.addWidget(self.tool)
        else:
            self.tool = None
        go = QPushButton("Run | بدء")
        go.setObjectName("accent")
        go.clicked.connect(self.run_test)
        row.addWidget(go)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    def _hint(self, pair):
        lb = QLabel(pair)
        lb.setWordWrap(True)
        lb.setObjectName("hint")
        return lb

    def run_test(self):
        url = self.url.text().strip()
        if not url.startswith(("http://", "https://")):
            self.out.setPlainText(T("enter an http(s) URL | اكتب رابط http(s)"))
            return
        n, c = self.n.value(), self.c.value()
        if QMessageBox.question(
                self, T("اختبار حمل | load test"),
                T("This sends %d real requests to %s with %d at a time. Continue? | "
                  "سيُرسل %d طلبًا حقيقيًا إلى %s بواقع %d في المرة. أنكمل؟"
                  % (n, url, c, n, url, c)),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        tool = self.tool.currentText() if self.tool else "builtin"
        if tool == "ab":
            self.run(["ab", "-n", str(n), "-c", str(c), url],
                     on_done=self._ab_done)
        elif tool == "k6":
            script = ("import http from 'k6/http';\n"
                      "export default function () { http.get('%s'); }\n" % url)
            self.run(["k6", "run", "--vus", str(c), "--iterations", str(n), "-"],
                     input_text=script,
                     on_done=lambda o, cd: self.out.setPlainText(o))
        elif tool == "wrk":
            self.run(["wrk", "-t%d" % min(c, 8), "-c%d" % c, "-d10s", url],
                     on_done=lambda o, cd: self.out.setPlainText(o))
        else:
            self.out.setPlainText(T("running %d requests x%d... | يشغّل %d طلب x%d..." % (n, c, n, c)))
            _Worker.start_fn(self, "_worker",
                             lambda: run_builtin_load(url, n, c), self._builtin_done)

    def _ab_done(self, out, code):
        s = parse_ab_output(out)
        if not s:
            self.out.setPlainText(out or T("ab failed | ab فشل"))
            return
        self.out.setPlainText(json.dumps(s, indent=2) + "\n\n" + out[-800:])

    def _builtin_done(self, res):
        if isinstance(res, Exception):
            self.out.setPlainText(T("load failed: %s | فشل الحمل: %s" % (res, res)))
            return
        lat, statuses, errors = res
        s = summarize_latencies(lat, statuses)
        lines = ["count: %(count)d   min: %(min)s ms   median: %(median)s ms   "
                 "p95: %(p95)s ms   max: %(max)s ms" % s,
                 T("status codes | الأكواد") + ": " +
                 (", ".join("%s x%d" % (k, v) for k, v in s["statuses"].items()) or "-")]
        if errors:
            lines.append(T("errors | أخطاء") + ": " + "; ".join(sorted(set(errors))[:3]))
        self.out.setPlainText("\n".join(lines))


class ApiTabsPanel(QWidget):
    """One API tool tab: the existing HTTP client + mock server + webhook
    tester + load tester."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        lay.addWidget(self.tabs)
        self.client = HttpClient()
        self.mock = MockServerPage()
        self.webhook = WebhookPage()
        self.load = LoadTestPage()
        self.tabs.addTab(self.client, "Client | عميل")
        self.tabs.addTab(self.mock, "Mock server | خادم تجريبي")
        self.tabs.addTab(self.webhook, "Webhooks")
        self.tabs.addTab(self.load, "Load test | تحميل")
