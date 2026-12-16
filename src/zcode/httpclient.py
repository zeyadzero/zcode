"""Postman-like HTTP client. Pure stdlib (urllib) - no dependencies.
History saved without bodies' secrets stripping is user's responsibility; headers are saved as-is."""
import json
import os
import ssl
import urllib.request
import urllib.error
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QComboBox, QLineEdit, QPlainTextEdit, QTabWidget,
                             QTableWidget, QTableWidgetItem, QListWidget, QSplitter,
                             QHeaderView, QFileDialog)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from .i18n import T, set_textT

HIST_FILE = __import__("zcode.userfile", fromlist=["userfile"]).userfile("http_history.json")


def do_request(method, url, headers, body, timeout=15):
    """Return (status, resp_headers list, resp_body str, error str)."""
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in headers:
        if k.strip():
            req.add_header(k.strip(), v.strip())
    try:
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            raw = r.read(2_000_000)
            return r.status, list(r.headers.items()), raw.decode("utf-8", "replace"), ""
    except urllib.error.HTTPError as e:
        raw = e.read(500_000)
        return e.code, list(e.headers.items() if e.headers else []), raw.decode("utf-8", "replace"), ""
    except Exception as e:
        return 0, [], "", str(e)


def pretty(body, content_type=""):
    if "json" in content_type or body.strip()[:1] in "[{":
        try:
            return json.dumps(json.loads(body), ensure_ascii=False, indent=2)
        except Exception:
            return body
    return body


class HttpClient(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        row = QHBoxLayout()
        self.method = QComboBox()
        self.method.addItems(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"])
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://api.example.com/endpoint")
        send = QPushButton("إرسال | Send")
        send.setObjectName("accent")
        send.clicked.connect(self.send)
        row.addWidget(self.method)
        row.addWidget(self.url, 1)
        row.addWidget(send)
        imp = QPushButton("فتح | open")
        imp.setToolTip(T("Postman collection v2.1 / .http / .rest | افتح مجموعة"))
        imp.clicked.connect(self.import_file)
        row.addWidget(imp)
        exp = QPushButton("تصدير | export")
        exp.clicked.connect(self.export_file)
        row.addWidget(exp)
        saveb = QPushButton("+ احفظها | save req")
        saveb.setToolTip(T("add current request to the collection | ضيف الطلب الحالي للمجموعة"))
        saveb.clicked.connect(self.save_current)
        row.addWidget(saveb)
        lay.addLayout(row)
        split = QSplitter(Qt.Vertical)
        lay.addWidget(split, 1)
        top = QTabWidget()
        self.headers = QTableWidget(3, 2)
        self.headers.setHorizontalHeaderLabels(["Header | الهيدر", "Value | القيمة"])
        self.headers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.headers.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.headers.setItem(0, 0, QTableWidgetItem("Content-Type"))
        self.headers.setItem(0, 1, QTableWidgetItem("application/json"))
        addh = QPushButton("+ هيدر | + header")
        addh.clicked.connect(lambda: self.headers.insertRow(self.headers.rowCount()))
        hw = QWidget()
        hl = QVBoxLayout(hw)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.headers)
        hl.addWidget(addh)
        top.addTab(hw, T("Headers | الهيدرز"))
        self.body = QPlainTextEdit()
        self.body.setFont(QFont("Monospace", 10))
        self.body.setPlaceholderText('{"key": "value"}')
        top.addTab(self.body, T("Body | النص"))
        split.addWidget(top)
        bot = QTabWidget()
        self.resp = QPlainTextEdit()
        self.resp.setReadOnly(True)
        self.resp.setFont(QFont("Monospace", 10))
        bot.addTab(self.resp, T("Response | الرد"))
        self.resp_headers = QPlainTextEdit()
        self.resp_headers.setReadOnly(True)
        self.resp_headers.setFont(QFont("Monospace", 10))
        bot.addTab(self.resp_headers, T("Resp headers | هيدرز الرد"))
        self.history = QListWidget()
        self.history.itemDoubleClicked.connect(self._reuse)
        bot.addTab(self.history, T("History | السجل"))
        self.collection = QListWidget()
        self.collection.itemDoubleClicked.connect(self._reuse_saved)
        bot.addTab(self.collection, T("Collection | المجموعة"))
        split.addWidget(bot)
        split.setSizes([260, 340])
        self.status = QLabel("")
        lay.addWidget(self.status)
        self._load_history()

    # ---------- files: postman v2.1 / .http ----------
    def _current_request(self):
        return {"name": self.url.text().strip() or "request",
                "method": self.method.currentText(),
                "url": self.url.text().strip(),
                "headers": self._headers_list(),
                "body": self.body.toPlainText()}

    def _load_request(self, r):
        self.method.setCurrentText(r.get("method", "GET"))
        self.url.setText(r.get("url", ""))
        self.headers.setRowCount(max(1, len(r.get("headers", []))))
        for i, (k, v) in enumerate(r.get("headers", [])):
            self.headers.setItem(i, 0, QTableWidgetItem(k))
            self.headers.setItem(i, 1, QTableWidgetItem(v))
        self.body.setPlainText(r.get("body", ""))

    def save_current(self):
        r = self._current_request()
        if not r["url"]:
            self.status.setText(T("اكتب URL أولًا | enter a URL first"))
            return
        self.collection.addItem("%s %s" % (r["method"], r["url"]))
        it = self.collection.item(self.collection.count() - 1)
        it.setData(Qt.UserRole, r)
        self.status.setText(T("تم الحفظ في المجموعة ✓ | saved to collection"))

    def _reuse_saved(self, item):
        r = item.data(Qt.UserRole)
        if r:
            self._load_request(r)

    def _collection_requests(self):
        out = []
        for i in range(self.collection.count()):
            r = self.collection.item(i).data(Qt.UserRole)
            if r:
                out.append(r)
        return out

    def import_file(self):
        from . import httpfmt
        path, _ = QFileDialog.getOpenFileName(
            self, "فتح | open", "",
            "HTTP collections (*.json *.http *.rest)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            if path.lower().endswith(".json"):
                reqs = httpfmt.postman_to_requests(text)
            else:
                reqs = httpfmt.httpfile_to_requests(text)
            if not reqs:
                self.status.setText(T("لا توجد طلبات | no requests found"))
                return
            self.collection.clear()
            for r in reqs:
                self.collection.addItem("%s %s" % (r["method"], r["url"] or r.get("name", "")))
                self.collection.item(self.collection.count() - 1).setData(Qt.UserRole, r)
            self._load_request(reqs[0])
            self.status.setText(T("تم استيراد %d طلب ✓ | imported %d requests" % (len(reqs), len(reqs))))
        except Exception as e:
            self.status.setText(T("فشل الفتح | open failed: %s" % e))

    def export_file(self):
        from . import httpfmt
        reqs = self._collection_requests()
        if not reqs:
            cur = self._current_request()
            if not cur["url"]:
                self.status.setText(T("لا توجد طلبات للتصدير | nothing to export"))
                return
            reqs = [cur]
        path, filt = QFileDialog.getSaveFileName(
            self, "تصدير | export", "collection.json",
            "Postman collection v2.1 (*.json);;.http file (*.http)")
        if not path:
            return
        if "." not in os.path.basename(path):
            path += ".http" if "http" in filt else ".json"
        with open(path, "w", encoding="utf-8") as f:
            if path.lower().endswith(".json"):
                f.write(httpfmt.requests_to_postman(reqs))
            else:
                f.write(httpfmt.requests_to_httpfile(reqs))
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def _headers_list(self):
        out = []
        for i in range(self.headers.rowCount()):
            k = self.headers.item(i, 0)
            v = self.headers.item(i, 1)
            if k and k.text().strip():
                out.append((k.text(), v.text() if v else ""))
        return out

    def send(self):
        url = self.url.text().strip()
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.status.setText("…")
        method = self.method.currentText()
        body = self.body.toPlainText() if method not in ("GET", "HEAD") else ""
        headers = self._headers_list()
        status, rheaders, rbody, err = do_request(method, url, headers, body)
        if err:
            self.status.setText(T("خطأ | error: ") + err[:200])
            self.resp.setPlainText(err)
            return
        ct = dict((k.lower(), v) for k, v in rheaders).get("content-type", "")
        self.resp.setPlainText(pretty(rbody, ct))
        self.resp_headers.setPlainText("\n".join("%s: %s" % (k, v) for k, v in rheaders))
        set_textT(self.status, "HTTP %d — %d bytes | HTTP %d — %d بايت" % (status, len(rbody), status, len(rbody)))
        self._add_history(method, url)

    def _load_history(self):
        try:
            self._hist = json.load(open(HIST_FILE))
        except Exception:
            self._hist = []
        self.history.clear()
        for h in self._hist[:50]:
            self.history.addItem("%s %s" % (h["m"], h["u"]))

    def _add_history(self, m, u):
        self._hist.insert(0, {"m": m, "u": u})
        self._hist = self._hist[:100]
        os.makedirs(os.path.dirname(HIST_FILE), exist_ok=True)
        json.dump(self._hist, open(HIST_FILE, "w"), indent=1)
        self._load_history()

    def _reuse(self, item):
        m, _, u = item.text().partition(" ")
        self.method.setCurrentText(m)
        self.url.setText(u)
