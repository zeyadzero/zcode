# -*- coding: utf-8 -*-
"""Row 217: prompanel's «error: %s | خطأ: %s» on screen, from a real failing query.

A local HTTP server answers /api/v1/query with {"status":"error","error":"..."} the way a
Prometheus server does when the PromQL is rejected, and the panel's own _query runs the
real request through its worker. Nothing is hand-set on the status label.
"""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


class Bad(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"status": "error",
                           "error": "parse error at char 1: unexpected end of input"}).encode()
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), Bad)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.prompanel import PromQueryPage
from zcode.i18n import apply_language


def clean(t):
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c"):
        t = t.replace(m, "")
    return t


AR = "خطأ: "
EN = "error: "

for lang in ("ar", "en"):
    page = PromQueryPage()
    apply_language(page, lang, app)
    page.resize(900, 500)
    page.show()
    app.processEvents()
    page.base.setText("http://127.0.0.1:%d" % port)
    page.expr.setEditText("sum(rate(")      # a real broken PromQL
    page._query()
    deadline = time.time() + 20
    txt = ""
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.05)
        txt = clean(page.status.text())
        if "prometheus error" in txt or "HTTP Error" in txt:
            break
    print("   %s status -> %r" % (lang, txt[:100]))
    page.close()
    if lang == "ar":
        check("ar: the failing query reads Arabic", txt.startswith(AR), txt)
        check("ar: it names the server's own error", "parse error" in txt, txt)
        # the server's own reason is English content and stays; what must not be there is
        # the other language's half of the pair
        check("ar: the line does not start with the English half", not txt.startswith(EN), txt)
    else:
        check("en: the failing query reads English", txt.startswith(EN), txt)
        check("en: it names the server's own error", "parse error" in txt, txt)
        check("en: the line does not start with the Arabic half", not txt.startswith(AR), txt)

srv.shutdown()
print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
