"""Row 217 -- the 31 EN/AR pairs from the five batches, read back off the real widget tree.

The row's remaining gap: the frame proved two of the 31 pairs on screen and the other 29 rested on
the lints. This walks every tool tab and every inner tab in Arabic and in English, collects what the
widgets actually hold, and then asks, pair by pair, whether the Arabic half is on screen in Arabic
mode and the English half in English mode. Nothing here trusts a lint.

Run: xvfb-run -a python3 test/test_rows_217_pairs_on_screen.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings, Qt  # noqa: E402
from PyQt5.QtWidgets import (QApplication, QTabWidget, QTreeWidget, QWidget, QListWidget,  # noqa: E402
                             QTableWidget, QAction)

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")
BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

# --- row 217 runs in parts: one call here is capped at ~120 s and the full walk needs more.
# R217_ONLY="5,6,7,8,9" runs only those stages; each run writes what it collected to
# /tmp/r217/part-<stages>.txt and test/r217_combine.py counts over all parts together.
_ONLY = set(int(x) for x in os.environ.get("R217_ONLY", "").replace(",", " ").split()
            if x.strip().isdigit())


class _Skip(Exception):
    pass


def _skip(n):
    return bool(_ONLY) and n not in _ONLY



from r217_pairs import PAIRS, prefix, clean  # noqa: E402
# The 30 distinct pair literals added by the five batches the row names.

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-64s %s  %s %s" % (name, "OK " if ok else "FAIL", got, extra))
    if not ok:
        fails.append(name)


def add_text(out, t):
    if isinstance(t, str) and t.strip():
        out.append(t)


def walk(page, out):
    for w in page.findChildren(QWidget):
        for name in ("text", "title", "placeholderText", "windowTitle", "toolTip"):
            fn = getattr(w, name, None)
            if callable(fn):
                try:
                    add_text(out, fn())
                except Exception:
                    pass
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                add_text(out, w.tabText(i))
        if isinstance(w, QTreeWidget):
            stack = [w.topLevelItem(i) for i in range(w.topLevelItemCount())]
            while stack:
                it = stack.pop()
                try:
                    add_text(out, it.text(0))
                    add_text(out, it.toolTip(0))
                except Exception:
                    pass
                stack.extend(it.child(i) for i in range(it.childCount()))
        if isinstance(w, QListWidget):
            for i in range(w.count()):
                try:
                    add_text(out, w.item(i).text())
                except Exception:
                    pass
        if isinstance(w, QTableWidget):
            for c in range(w.columnCount()):
                try:
                    add_text(out, w.horizontalHeaderItem(c).text())
                except Exception:
                    pass
    for a in page.findChildren(QAction):
        try:
            add_text(out, a.text())
        except Exception:
            pass


def snapshot(lang):
    w.set_language(lang)
    app.processEvents()
    texts = []
    for i in range(w.tools_tabs.count()):
        w.tools_tabs.setCurrentIndex(i)
        app.processEvents()
        page = w.tools_tabs.widget(i)
        walk(page, texts)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, texts)
    add_text(texts, w.windowTitle())
    return texts


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()

ar_texts = snapshot("ar")
en_texts = snapshot("en")
ar_hay = clean("\n".join(ar_texts))
en_hay = clean("\n".join(en_texts))
print("   widgets' texts collected: %d in Arabic, %d in English" % (len(ar_texts), len(en_texts)))




# ---- stage 2: the pairs whose page the tab walk does not build (they need a click, a live
# connection or data), driven by instantiating the owning page directly ----
OWNERS = [
    ("zcode.certpanel", "WireGuardPage", {}),
    ("zcode.toolbox", "ValidatePage", {}),
    ("zcode.prompanel", "PromQueryPage", {}),
    ("zcode.terminal", "TerminalTabs", {}),
    ("zcode.remotepanel", "WorkspacePanel", {}),
    ("zcode.vagrantpanel", "VagrantPanel", {}),
]
direct_texts = []
en_direct = []
for mod_name, cls_name, kwargs in OWNERS:
    try:
        mod = __import__(mod_name, fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        w.set_language("ar")
        app.processEvents()
        page = cls(**kwargs)
        page.resize(1000, 700)
        page.show()
        app.processEvents()
        walk(page, direct_texts)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, direct_texts)
        page.close()
        w.set_language("en")
        app.processEvents()
        page = cls(**kwargs)
        page.resize(1000, 700)
        page.show()
        app.processEvents()
        walk(page, en_direct)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, en_direct)
        page.close()
        print("   stage 2: built %s.%s in both languages" % (mod_name.split(".")[-1], cls_name))
    except Exception as e:
        print("   stage 2: could not build %s.%s (%s: %s)" % (mod_name, cls_name, type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(direct_texts))
en_hay += "\n" + clean("\n".join(en_direct))
print("   stage 2 added %d texts" % len(direct_texts))

# ---- stage 3: the pairs that only appear once the panel has real data ----
data_texts_ar, data_texts_en = [], []
try:
    if _skip(3):
        raise _Skip()
    import tempfile
    from zcode.diffpanel import FileDiffPage
    d = tempfile.mkdtemp(prefix="r217-")
    a = os.path.join(d, "a.txt"); b = os.path.join(d, "b.txt")
    open(a, "w").write("one\ntwo\nthree\n")
    open(b, "w").write("one\nTWO\nthree\n")
    for lang, bucket in (("ar", data_texts_ar), ("en", data_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = FileDiffPage(); pg.resize(900, 600); pg.show(); app.processEvents()
        pg.left.setText(a); pg.right.setText(b)
        pg.diff(); app.processEvents()
        walk(pg, bucket)
        pg.close()
    print("   stage 3: diffpanel compared two real files in both languages")
except Exception as e:
    print("   stage 3: diffpanel could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(data_texts_ar))
en_hay += "\n" + clean("\n".join(data_texts_en))
print("   stage 3 added %d Arabic and %d English texts" % (len(data_texts_ar), len(data_texts_en)))

# ---- stage 4: the certificate summary needs a real certificate ----
cert_texts_ar, cert_texts_en = [], []
try:
    if _skip(4):
        raise _Skip()
    import subprocess, tempfile as _tf, time as _time
    d4 = _tf.mkdtemp(prefix="r217cert-")
    key = os.path.join(d4, "k.pem"); crt = os.path.join(d4, "c.pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "400",
                    "-subj", "/CN=zcode.test/O=Z Code", "-keyout", key, "-out", crt],
                   capture_output=True, timeout=60)
    from PyQt5.QtWidgets import QFileDialog as _QFD
    from zcode.cryptopanel import CryptoPanel
    for lang, bucket in (("ar", cert_texts_ar), ("en", cert_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = CryptoPanel(); pg.resize(1000, 700); pg.show(); app.processEvents()
        pg.tabs.setCurrentWidget(pg.certs); app.processEvents()
        _QFD.getOpenFileName = staticmethod(lambda *a, **k: (crt, ""))
        pg.certs.open_file()
        deadline = _time.time() + 15
        while _time.time() < deadline:
            app.processEvents(); _time.sleep(0.05)
            if "Subject" in pg.certs.summary.text() or "الموضوع" in pg.certs.summary.text():
                break
        app.processEvents()
        print("   stage 4: certificate summary in %s -> %r" % (lang, pg.certs.summary.text()[:70]))
        walk(pg, bucket)
        pg.close()
except Exception as e:
    print("   stage 4: certificate page could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(cert_texts_ar))
en_hay += "\n" + clean("\n".join(cert_texts_en))
print("   stage 4 added %d Arabic and %d English texts" % (len(cert_texts_ar), len(cert_texts_en)))

# ---- stage 5: the HTTP client needs a real response ----
http_texts_ar, http_texts_en = [], []
try:
    if _skip(5):
        raise _Skip()
    import http.server, threading, socket, functools, time as _t2
    from zcode.httpclient import HttpClient
    body = b'{"ok": true, "note": "zcode"}'
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for lang, bucket in (("ar", http_texts_ar), ("en", http_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = HttpClient(); pg.resize(1000, 700); pg.show(); app.processEvents()
        pg.url.setText("http://127.0.0.1:%d/x" % port)
        pg.send()
        deadline = _t2.time() + 20
        while _t2.time() < deadline:
            app.processEvents(); _t2.sleep(0.05)
            if "HTTP " in pg.status.text() and ("bytes" in pg.status.text() or "بايت" in pg.status.text()):
                break
        app.processEvents()
        print("   stage 5: status in %s -> %r" % (lang, pg.status.text()[:70]))
        walk(pg, bucket)
        pg.close()
    srv.shutdown()
except Exception as e:
    print("   stage 5: http client could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(http_texts_ar))
en_hay += "\n" + clean("\n".join(http_texts_en))
print("   stage 5 added %d Arabic and %d English texts" % (len(http_texts_ar), len(http_texts_en)))

# ---- stage 6: netlab's packet-flow lines need a real ping over the demo topology ----
net_texts_ar, net_texts_en = [], []
try:
    if _skip(6):
        raise _Skip()
    from PyQt5.QtWidgets import QInputDialog as _QID
    from zcode.netlab import NetLabPanel
    for lang, bucket in (("ar", net_texts_ar), ("en", net_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = NetLabPanel(); pg.resize(1200, 800); pg.show(); app.processEvents()
        pg.load_demo(); app.processEvents()
        _QID.getText = staticmethod(lambda *a, **k: ("172.16.0.10", True))
        pg.ping_from("PC1"); app.processEvents()
        print("   stage 6: %s pdu rows -> %d" % (lang, pg.pdu.count()))
        walk(pg, bucket)
        for i in range(pg.pdu.count()):
            add_text(bucket, pg.pdu.item(i).text())
        pg.close()
except Exception as e:
    print("   stage 6: netlab could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(net_texts_ar))
en_hay += "\n" + clean("\n".join(net_texts_en))
print("   stage 6 added %d Arabic and %d English texts" % (len(net_texts_ar), len(net_texts_en)))

# ---- stage 7: the error branches (a dead port for the HTTP client, a backend that refuses USE) ----
err_texts_ar, err_texts_en = [], []
try:
    if _skip(7):
        raise _Skip()
    import socket as _sk, time as _t3
    from zcode.httpclient import HttpClient as _HC
    dead = _sk.socket(); dead.bind(("127.0.0.1", 0)); dead_port = dead.getsockname()[1]; dead.close()
    for lang, bucket in (("ar", err_texts_ar), ("en", err_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = _HC(); pg.resize(900, 600); pg.show(); app.processEvents()
        pg.url.setText("http://127.0.0.1:%d/none" % dead_port)
        pg.send()
        deadline = _t3.time() + 25
        while _t3.time() < deadline:
            app.processEvents(); _t3.sleep(0.05)
            if pg.status.text().strip():
                break
        app.processEvents()
        print("   stage 7: %s http error -> %r" % (lang, pg.status.text()[:70]))
        walk(pg, bucket)
        pg.close()
except Exception as e:
    print("   stage 7: error branches could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(err_texts_ar))
en_hay += "\n" + clean("\n".join(err_texts_en))
print("   stage 7 added %d Arabic and %d English texts" % (len(err_texts_ar), len(err_texts_en)))

# a database backend that refuses everything: the panel's own USE-failed line
try:
    from zcode import dbclient as _dc
    class Refusing(object):
        kind = "MySQL"
        _current_db = None
        _pick_db = False
        def execute(self, q, *a, **k):
            raise RuntimeError("access denied")
        def list_tables(self):
            raise RuntimeError("access denied")
    for lang, bucket in (("ar", err_texts_ar), ("en", err_texts_en)):
        w.set_language(lang); app.processEvents()
        panel = _dc.DBPanel(None); panel.resize(900, 600); panel.show(); app.processEvents()
        panel._backends["refusing"] = Refusing()
        panel._use_database(None, "refusing", "shop")
        app.processEvents()
        print("   stage 7: %s USE failed -> %r" % (lang, panel.status.text()[:70]))
        walk(panel, bucket)   # collect it now: the schema drive overwrites the status next
        # the schema error pair lives on the LIVE path: the tree's own error note, driven by
        # a database node whose «Tables» read the server refuses (row 217, 13 Dec)
        panel.tree.set_connector(lambda name: Refusing())
        node = panel.tree._make("shop", {"conn": "refusing", "kind": "database",
                                         "database": "shop", "node_group": True}, group=True)
        panel.tree.addTopLevelItem(node)
        panel.tree._request(node)
        _deadline = _t3.time() + 20
        grp = None
        while _t3.time() < _deadline and grp is None:
            app.processEvents(); _t3.sleep(0.05)
            for _i in range(node.childCount()):
                _d = node.child(_i).data(0, Qt.UserRole) or {}
                if _d.get("group") == "tables":
                    grp = node.child(_i)
                    break
        if grp is not None:
            panel.tree._request(grp)
            _deadline = _t3.time() + 20
            while _t3.time() < _deadline:
                app.processEvents(); _t3.sleep(0.05)
                if "access denied" in panel.status.text():
                    break
        app.processEvents()
        print("   stage 7: %s schema error -> %r" % (lang, panel.status.text()[:70]))
        walk(panel, bucket)
        panel.close()
except Exception as e:
    print("   stage 7: USE-failed line could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(err_texts_ar))
en_hay += "\n" + clean("\n".join(err_texts_en))

# ---- stage 8: the kubectx context menu needs a kubeconfig, not a cluster ----
kub_texts_ar, kub_texts_en = [], []
try:
    if _skip(8):
        raise _Skip()
    import tempfile as _tf2
    from PyQt5.QtWidgets import QMenu
    from zcode.kubectx import ContextBar
    d8 = _tf2.mkdtemp(prefix="r217kube-")
    cfg = os.path.join(d8, "config")
    open(cfg, "w").write(
        "apiVersion: v1\nkind: Config\ncurrent-context: prod\n"
        "contexts:\n"
        "- name: prod\n  context:\n    cluster: prod-eu\n    user: admin\n    namespace: shop\n"
        "- name: dev\n  context:\n    cluster: dev-local\n    user: admin\n    namespace: lab\n"
        "clusters: []\nusers: []\n")
    seen_actions = []
    _orig_exec = QMenu.exec_
    QMenu.exec_ = lambda self, *a, **k: [seen_actions.append(x.text()) for x in self.actions()]
    for lang, bucket in (("ar", kub_texts_ar), ("en", kub_texts_en)):
        w.set_language(lang); app.processEvents()
        bar = ContextBar(paths=[cfg]); bar.resize(600, 40); bar.show(); app.processEvents()
        bar.show_contexts(); app.processEvents()
        walk(bar, bucket)
        for t in seen_actions[-2:]:
            add_text(bucket, t)
        bar.close()
    QMenu.exec_ = _orig_exec
    print("   stage 8: %d context menu actions captured" % len(seen_actions))
except Exception as e:
    print("   stage 8: kubectx could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(kub_texts_ar))
en_hay += "\n" + clean("\n".join(kub_texts_en))
print("   stage 8 added %d Arabic and %d English texts" % (len(kub_texts_ar), len(kub_texts_en)))

# ---- stage 9: menu actions, tooltips and list rows that only exist once a panel has data ----
more_ar, more_en = [], []
# zdraw is driven separately: DrawPanel() hangs under this harness (no window shown yet)
try:
    if _skip(9):
        raise _Skip()
    from PyQt5.QtWidgets import QComboBox as _QCB
    from zcode.multiserver import MultiServerPanel
    for lang, bucket in (("ar", more_ar), ("en", more_en)):
        w.set_language(lang); app.processEvents()
        pg = MultiServerPanel(); pg.resize(1000, 700); pg.show(); app.processEvents()
        for attr in ("set_servers", "add_server", "load_servers"):
            fn = getattr(pg, attr, None)
            if callable(fn):
                try:
                    fn([{"name": "web-1", "host": "10.0.0.5", "up": True},
                        {"name": "db-1", "host": "10.0.0.6", "up": False}])
                except Exception:
                    try:
                        fn("web-1", "10.0.0.5", True)
                    except Exception as e:
                        print("   stage 9: multiserver %s failed (%s)" % (attr, type(e).__name__))
                break
        app.processEvents()
        walk(pg, bucket)
        pg.close()
except Exception as e:
    print("   stage 9: multiserver could not be driven (%s: %s)" % (type(e).__name__, e))

ar_hay += "\n" + clean("\n".join(more_ar))
en_hay += "\n" + clean("\n".join(more_en))
print("   stage 9 added %d Arabic and %d English texts" % (len(more_ar), len(more_en)))

# ---- stage 10: the multiserver up/down pair, from a real TCP probe ----
ms_ar, ms_en = [], []
try:
    import socket as _sk
    from zcode.multiserver import MultiServerPanel as _MSP
    _l = _sk.socket(); _l.setsockopt(_sk.SOL_SOCKET, _sk.SO_REUSEADDR, 1)
    _l.bind(("127.0.0.1", 0)); _l.listen(5)
    _up_port = _l.getsockname()[1]
    _s2 = _sk.socket(); _s2.bind(("127.0.0.1", 0)); _dead_port = _s2.getsockname()[1]; _s2.close()
    for lang, bucket in (("ar", ms_ar), ("en", ms_en)):
        w.set_language(lang); app.processEvents()
        _mp = _MSP(); _mp.resize(800, 300); _mp.show(); app.processEvents()
        _mp.table.setRowCount(0)
        _mp._append_row({"name": "live", "host": "127.0.0.1", "user": "u", "port": _up_port})
        _mp._append_row({"name": "dead", "host": "127.0.0.1", "user": "u", "port": _dead_port})
        _mp._ping_all()
        _dl = _t3.time() + 20
        _cs = ["", ""]
        while _t3.time() < _dl:
            app.processEvents(); _t3.sleep(0.05)
            _cs = [_mp.table.item(r, 4).text() for r in (0, 1)]
            if all(c.strip() not in ("", "?", "\u2026") for c in _cs):
                break
        for _c in _cs:
            add_text(bucket, _c)
        print("   stage 10: %s up/down -> %r" % (lang, _cs))
        _mp.close()
    _l.close()
except Exception as e:
    print("   stage 10: the multiserver probe could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(ms_ar))
en_hay += "\n" + clean("\n".join(ms_en))
print("   stage 10 added %d Arabic and %d English texts" % (len(ms_ar), len(ms_en)))

# ---- stage 11: netlab's drop and loop lines, from the real routing engine ----
nl_ar, nl_en = [], []
try:
    from zcode.netsim import Topology as _Topo
    _dt = _Topo(); _dt.add("R1", "router")
    _dt.devices["R1"].ports["Gi0/0"].ip = "10.0.0.1"
    _dt.devices["R1"].ports["Gi0/0"].mask = "255.255.255.0"
    _okd, _evd, _whyd = _dt.ping("R1", "10.99.99.99")
    _lt = _Topo(); _lt.add("R1", "router"); _lt.add("R2", "router")
    _lk = _lt.connect("R1", "R2")
    _lt.devices["R1"].ports[_lk[1]].ip = "10.1.0.1"; _lt.devices["R1"].ports[_lk[1]].mask = "255.255.255.252"
    _lt.devices["R2"].ports[_lk[3]].ip = "10.1.0.2"; _lt.devices["R2"].ports[_lk[3]].mask = "255.255.255.252"
    _lt.devices["R1"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.2", "S"))
    _lt.devices["R2"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.1", "S"))
    _okl, _evl, _whyl = _lt.ping("R1", "10.9.0.1")
    for lang, bucket in (("ar", nl_ar), ("en", nl_en)):
        w.set_language(lang); app.processEvents()
        _np = NetLabPanel(); _np.resize(1200, 800); _np.show(); app.processEvents()
        _np.show_pdu(_evd); app.processEvents()
        _rows_d = [_np.pdu.item(i).text() for i in range(_np.pdu.count())]
        _np.show_pdu(_evl); app.processEvents()
        _rows_l = [_np.pdu.item(i).text() for i in range(_np.pdu.count())]
        for _r in _rows_d + _rows_l:
            add_text(bucket, _r)
        print("   stage 11: %s drop=%r loop=%r" % (lang, _rows_d, _rows_l))
        _np.close()
except Exception as e:
    print("   stage 11: netlab drop/loop could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(nl_ar))
en_hay += "\n" + clean("\n".join(nl_en))
print("   stage 11 added %d Arabic and %d English texts" % (len(nl_ar), len(nl_en)))

# ---- stage 12: the canvas menu's zoom reset, from the real context menu ----
zr_ar, zr_en = [], []
try:
    from zcode.zdraw import DrawPanel as _DP
    for lang, bucket in (("ar", zr_ar), ("en", zr_en)):
        w.set_language(lang); app.processEvents()
        _dpp = _DP(); _dpp.resize(900, 600); _dpp.show(); app.processEvents()
        _menu = _dpp.canvas._build_context_menu(None)
        for _a in _menu.actions():
            add_text(bucket, _a.text())
        print("   stage 12: %s canvas menu -> %r" % (lang, [a.text() for a in _menu.actions()]))
        _dpp.close()
except Exception as e:
    print("   stage 12: the canvas menu could not be built (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(zr_ar))
en_hay += "\n" + clean("\n".join(zr_en))
print("   stage 12 added %d Arabic and %d English texts" % (len(zr_ar), len(zr_en)))

# ---- stage 13: prompanel's error line, from a real failing query ----
pq_ar, pq_en = [], []
try:
    import threading as _th
    from http.server import BaseHTTPRequestHandler as _BH, HTTPServer as _HS
    from zcode.prompanel import PromQueryPage as _PQP

    class _Bad(_BH):
        def do_GET(self):
            _b = b'{"status":"error","error":"parse error at char 1: unexpected end of input"}'
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(_b)))
            self.end_headers()
            self.wfile.write(_b)

        def log_message(self, *a):
            pass

    _srv = _HS(("127.0.0.1", 0), _Bad)
    _port = _srv.server_address[1]
    _th.Thread(target=_srv.serve_forever, daemon=True).start()
    for lang, bucket in (("ar", pq_ar), ("en", pq_en)):
        w.set_language(lang); app.processEvents()
        _pg = _PQP(); _pg.resize(900, 500); _pg.show(); app.processEvents()
        _pg.base.setText("http://127.0.0.1:%d" % _port)
        _pg.expr.setEditText("sum(rate(")
        _pg._query()
        _dl = _t3.time() + 20
        while _t3.time() < _dl:
            app.processEvents(); _t3.sleep(0.05)
            if "parse error" in _pg.status.text() or "HTTP Error" in _pg.status.text():
                break
        add_text(bucket, _pg.status.text())
        print("   stage 13: %s prom error -> %r" % (lang, _pg.status.text()[:80]))
        _pg.close()
    _srv.shutdown()
except Exception as e:
    print("   stage 13: prompanel could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(pq_ar))
en_hay += "\n" + clean("\n".join(pq_en))
print("   stage 13 added %d Arabic and %d English texts" % (len(pq_ar), len(pq_en)))

# ---- stage 14: the table designer's placeholders and headers ----
td_ar, td_en = [], []
try:
    from zcode.dbtabledesign import EditTableDialog as _ETD

    class _SB(object):
        kind = "PostgreSQL"

        def execute(self, *a, **k):
            return [], []

    for lang, bucket in (("ar", td_ar), ("en", td_en)):
        w.set_language(lang); app.processEvents()
        _d = _ETD(_SB(), "shop_orders"); _d.resize(760, 560); _d.show(); app.processEvents()
        for _le in (_d.idx_method, _d.idx_name, _d.idx_cols, _d.idx_where, _d.new_name):
            add_text(bucket, _le.placeholderText())
        add_text(bucket, _d.cols.horizontalHeaderItem(0).text())
        add_text(bucket, _d.idxs.horizontalHeaderItem(0).text())
        print("   stage 14: %s designer -> %r" % (lang, _d.idx_method.placeholderText()))
        _d.close()
except Exception as e:
    print("   stage 14: the table designer could not be built (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(td_ar))
en_hay += "\n" + clean("\n".join(td_en))
print("   stage 14 added %d Arabic and %d English texts" % (len(td_ar), len(td_en)))

# ---- stage 15: the IaC cost line, from the panel's own arithmetic ----
iac_ar, iac_en = [], []
try:
    from zcode.iacpanel import IaCPanel as _IAC
    for lang, bucket in (("ar", iac_ar), ("en", iac_en)):
        w.set_language(lang); app.processEvents()
        _ip = _IAC(); _ip.resize(1000, 700); _ip.show(); app.processEvents()
        _ip.cost_table.setRowCount(3)
        for _r, (_nm, _pr, _ct, _hr) in enumerate((("web", "0.0116", "2", "730"),
                                                  ("db", "0.068", "1", "730"),
                                                  ("bad", "n/a", "1", "730"))):
            from PyQt5.QtWidgets import QTableWidgetItem as _TWI
            for _c, _v in enumerate((_nm, _pr, _ct, _hr)):
                _ip.cost_table.setItem(_r, _c, _TWI(_v))
        _ip._calc_cost()
        app.processEvents()
        add_text(bucket, _ip.cost_out.text())
        print("   stage 15: %s cost -> %r" % (lang, _ip.cost_out.text()))
        _ip.close()
except Exception as e:
    print("   stage 15: the IaC cost line could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + clean("\n".join(iac_ar))
en_hay += "\n" + clean("\n".join(iac_en))
print("   stage 15 added %d Arabic and %d English texts" % (len(iac_ar), len(iac_en)))

if _ONLY:
    _d = "/tmp/r217"
    os.makedirs(_d, exist_ok=True)
    _key = "-".join(str(x) for x in sorted(_ONLY))
    open(os.path.join(_d, "part-%s.ar.txt" % _key), "w", encoding="utf-8").write(ar_hay)
    open(os.path.join(_d, "part-%s.en.txt" % _key), "w", encoding="utf-8").write(en_hay)
    print("   part %s written: %d AR chars, %d EN chars" % (_key, len(ar_hay), len(en_hay)))
    sys.exit(0)

missing = []
checked = []
for pair in PAIRS:
    en_side, ar_side = pair.split(" | ", 1)
    ar_parts, en_parts = prefix(ar_side), prefix(en_side)
    if not ar_parts or not en_parts:
        print("   skipped (nothing literal to look for): %r" % pair[:60])
        continue
    checked.append(pair)
    on_ar = any(clean(p) in ar_hay for p in ar_parts)
    on_en = any(clean(p) in en_hay for p in en_parts)
    if not (on_ar and on_en):
        missing.append((pair, on_ar, on_en))
    print("   %-58s AR:%s EN:%s" % (pair[:58], "yes" if on_ar else "NO ", "yes" if on_en else "NO "))

check("217 every pair's Arabic half is on screen in Arabic mode",
      [p for p, a, e in missing if not a], [])
check("217 every pair's English half is on screen in English mode",
      [p for p, a, e in missing if not e], [])
found = len(checked) - len(missing)
print("   ON SCREEN: %d of %d pairs that have something literal (of %d pairs in the five batches)"
      % (found, len(checked), len(PAIRS)))
print("   still on the lints: %s" % (", ".join(p.split(" | ")[0][:28] for p, a, e in missing) or "none"))
check("217 every pair that can be looked for was found on screen", len(checked) - len(missing), len(checked))

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
