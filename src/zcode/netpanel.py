"""3.34.0 Network tab: Ports (existing) | LAN scanner | DNS + SSL checker |
HTTP uptime history | whois/RDAP + Wake-on-LAN.

Real tools only: python sockets/ssl/urllib and the host's ping/fping when
present. No stored credentials. All network I/O runs off the UI thread.
"""
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import time
import datetime

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QTableWidget, QTableWidgetItem,
                             QSpinBox, QPlainTextEdit, QCheckBox)

from .i18n import T, plural_pair
from .portspanel import PortsPanel


class _Worker(QThread):
    """Run one blocking function off the UI thread; result comes back as a signal."""
    done = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            self.done.emit(self._fn())
        except Exception as e:  # network is unreliable: show, never crash
            self.done.emit(e)

    @staticmethod
    def start_fn(owner, attr, fn, slot):
        old = getattr(owner, attr, None)
        if old is not None and old.isRunning():
            return  # one lookup at a time per page
        w = _Worker(fn, owner)
        w.done.connect(slot)
        setattr(owner, attr, w)
        w.start()


# ---------- pure helpers (unit-tested) ----------

def local_cidrs(ip_route_text):
    """Parse `ip -4 route` output -> ['192.168.1.0/24', ...] (src networks)."""
    out = []
    for line in ip_route_text.splitlines():
        m = re.match(r"(\d+\.\d+\.\d+\.\d+/\d+)\s+dev\s+\S+.*\ssrc\s+(\d+\.\d+\.\d+\.\d+)", line)
        if m and not m.group(2).startswith("127."):
            out.append(m.group(1))
    return out


def parse_arp_table(text):
    """/proc/net/arp -> [(ip, mac, dev)]."""
    out = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 6 and parts[2] == "0x2" and parts[3] != "00:00:00:00:00:00":
            out.append((parts[0], parts[3], parts[5]))
    return out


def magic_packet(mac):
    """Wake-on-LAN magic packet bytes for a MAC address."""
    hexed = re.sub(r"[^0-9A-Fa-f]", "", mac or "")
    if len(hexed) != 12:
        raise ValueError("bad mac")
    macb = bytes.fromhex(hexed)
    return b"\xff" * 6 + macb * 16


def cert_summary(cert, now=None):
    """ssl getpeercert() dict -> readable lines."""
    now = now or datetime.datetime.now()
    exp = datetime.datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z")
    days = (exp - now).days
    issuer = dict(x[0] for x in cert.get("issuer", ())).get("organizationName", "?")
    sans = [v for k, v in cert.get("subjectAltName", ()) if k == "DNS"]
    return {
        "issuer": issuer,
        "expires": exp.date().isoformat(),
        "days_left": days,
        "sans": ", ".join(sans[:8]),
    }


def rdap_summary(data):
    """RDAP json -> readable lines."""
    lines = []
    if data.get("ldhName"):
        lines.append(T("الاسم | name:") + " " + data["ldhName"])
    if data.get("name"):
        lines.append(T("الاسم | name:") + " " + str(data["name"]))
    for ev in data.get("events", []):
        lines.append("%s: %s" % (ev.get("eventAction", "?"), ev.get("eventDate", "?")[:10]))
    for st in data.get("status", [])[:5]:
        lines.append(T("الحالة | status:") + " " + st)
    for ent in data.get("entities", [])[:3]:
        roles = ",".join(ent.get("roles", []))
        fn = ""
        for v in (ent.get("vcardArray", [None, []])[1] if ent.get("vcardArray") else []):
            if v and v[0] == "fn":
                fn = v[3]
        if fn or roles:
            lines.append("entity: %s (%s)" % (fn or "?", roles))
    return lines or ["no summary fields"]


# ---------- network functions (run in _Worker) ----------

def dns_lookup(name):
    out = {"a": sorted({ai[4][0] for ai in socket.getaddrinfo(name, None)}),
           "ptr": None}
    try:
        if out["a"]:
            out["ptr"] = socket.gethostbyaddr(out["a"][0])[0]
    except (socket.herror, socket.gaierror, OSError):
        pass
    return out


def ssl_check(host, port):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=8) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ss:
            return cert_summary(ss.getpeercert())


def http_check(url, timeout=8):
    import urllib.request
    t0 = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "ZCode-Uptime/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code = r.getcode()
            r.read(256)
    except urllib.error.HTTPError as e:
        code = e.code
    ms = int((time.monotonic() - t0) * 1000)
    return {"code": code, "ms": ms,
            "ts": datetime.datetime.now().isoformat(timespec="seconds")}


def ping_sweep(cidr, progress=None, limit=254):
    """ping each host in the CIDR (bounded) -> list of alive ips."""
    net = ipaddress.ip_network(cidr, strict=False)
    hosts = [str(h) for i, h in enumerate(net.hosts()) if i < limit]
    alive = []
    from concurrent.futures import ThreadPoolExecutor

    def one(ip):
        # Row 305: -W bounds ping itself, and this bounds the call: a ping that
        # never returns must not hold a worker thread open.
        try:
            r = subprocess.run(["ping", "-c", "1", "-W", "1", ip],
                               capture_output=True, timeout=5)
        except subprocess.TimeoutExpired:
            return None
        return ip if r.returncode == 0 else None

    with ThreadPoolExecutor(max_workers=32) as ex:
        for i, res in enumerate(ex.map(one, hosts)):
            if res:
                alive.append(res)
            if progress and i % 32 == 0:
                progress(i, len(hosts))
    return alive


def send_wol(mac, broadcast="255.255.255.255", port=9):
    packet = magic_packet(mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(packet, (broadcast, port))
    return len(packet)


def rdap_fetch(target):
    import urllib.request
    kind = "ip" if re.match(r"^\d+\.\d+\.\d+\.\d+$", target) else "domain"
    url = "https://rdap.org/%s/%s" % (kind, target)
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


# ---------- pages ----------

class LanScanPage(QWidget):
    def __init__(self, parent=None, runner=None):
        super().__init__(parent)
        self._runner = runner or ping_sweep
        lay = QVBoxLayout(self)
        note = QLabel("Scan the local network for alive hosts (ping sweep, max 254). "
                      "The ARP table shows hosts your machine already talked to. | "
                      "فحص للشبكة المحلية (ping، بحد أقصى 254 جهازًا). جدول ARP يعرض الأجهزة التي تواصل معها جهازك.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        self.cidr = QLineEdit()
        self.cidr.setPlaceholderText("CIDR e.g. 192.168.1.0/24 | نطاق CIDR مثال 192.168.1.0/24")
        row.addWidget(self.cidr, 1)
        det = QPushButton("Detect | اكتشاف")
        det.clicked.connect(self._detect)
        row.addWidget(det)
        go = QPushButton("Scan | فحص")
        go.setObjectName("accent")
        go.clicked.connect(self._scan)
        row.addWidget(go)
        arp = QPushButton("ARP table | جدول ARP")
        arp.clicked.connect(self._arp)
        row.addWidget(arp)
        lay.addLayout(row)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["IP | العنوان", "MAC/source | العنوان الفيزيائي"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _detect(self):
        try:
            out = subprocess.run(["ip", "-4", "route"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        cidrs = local_cidrs(out)
        if cidrs:
            self.cidr.setText(cidrs[0])
        self.status.setText(T("detected %d network(s) | تم اكتشاف %d شبكة" % (len(cidrs), len(cidrs))))

    def _scan(self):
        cidr = self.cidr.text().strip()
        try:
            ipaddress.ip_network(cidr, strict=False)
        except ValueError:
            self.status.setText(T("type a valid CIDR first | اكتب نطاقًا صحيحًا أولًا"))
            return
        self.status.setText(T("scanning | جارٍ الفحص") + "...")
        _Worker.start_fn(self, "_w", lambda: self._runner(cidr), self._scanned)

    def _scanned(self, res):
        if isinstance(res, Exception):
            self.status.setText(T("scan failed | فشل الفحص") + ": " + str(res))
            return
        self.table.setRowCount(len(res))
        for i, ip in enumerate(res):
            self.table.setItem(i, 0, QTableWidgetItem(ip))
            self.table.setItem(i, 1, QTableWidgetItem(T("alive (ping) | حي (ping)")))
        self.status.setText(T("%d host(s) alive | الأجهزة الحية: %d" % (len(res), len(res))))

    def _arp(self):
        try:
            with open("/proc/net/arp") as f:
                rows = parse_arp_table(f.read())
        except OSError:
            rows = []
        self.table.setRowCount(len(rows))
        for i, (ip, mac, dev) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(ip))
            self.table.setItem(i, 1, QTableWidgetItem(mac + " (" + dev + ")"))
        self.status.setText(T("%d ARP entrie(s) | إدخالات ARP: %d" % (len(rows), len(rows))))


class DnsSslPage(QWidget):
    def __init__(self, parent=None, dns_fn=None, ssl_fn=None):
        super().__init__(parent)
        self._dns_fn = dns_fn or dns_lookup
        self._ssl_fn = ssl_fn or ssl_check
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("domain or host | نطاق أو مضيف")
        row.addWidget(self.name, 1)
        go = QPushButton("DNS | استعلام DNS")
        go.setObjectName("accent")
        go.clicked.connect(self._dns)
        row.addWidget(go)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(443)
        self.port.setMaximumWidth(90)
        row2.addWidget(self.port)
        sgo = QPushButton("SSL check | فحص الشهادة")
        sgo.clicked.connect(self._ssl)
        row2.addWidget(sgo)
        row2.addStretch(1)
        lay.addLayout(row2)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(20000)
        lay.addWidget(self.out, 1)

    def _dns(self):
        name = self.name.text().strip()
        if not name:
            return
        self.out.setPlainText(T("looking up | جارٍ البحث") + " " + name + " ...")
        _Worker.start_fn(self, "_w", lambda: self._dns_fn(name), self._got_dns)

    def _got_dns(self, res):
        if isinstance(res, Exception):
            self.out.setPlainText(T("DNS lookup failed | فشل الاستعلام") + ": " + str(res))
            return
        lines = [T("addresses | العناوين") + ":"] + ["  " + a for a in res["a"]]
        if res.get("ptr"):
            lines.append(T("reverse | العكسي") + ": " + res["ptr"])
        self.out.setPlainText("\n".join(lines))

    def _ssl(self):
        host = self.name.text().strip()
        if not host:
            return
        port = self.port.value()
        self.out.setPlainText(T("checking the certificate | جارٍ فحص الشهادة") + "...")
        _Worker.start_fn(self, "_w", lambda: self._ssl_fn(host, port), self._got_ssl)

    def _got_ssl(self, res):
        if isinstance(res, Exception):
            self.out.setPlainText(T("SSL check failed | فشل فحص الشهادة") + ": " + str(res))
            return
        self.out.setPlainText("\n".join([
            T("issuer | الجهة المصدرة") + ": " + res["issuer"],
            T("expires | تنتهي") + ": %s (%s)" % (res["expires"],
                 T("%d day(s) left | فاضل %d يوم" % (res["days_left"], res["days_left"]))),
            T("names | الأسماء") + ": " + res["sans"],
        ]))


class UptimePage(QWidget):
    STATE = os.path.expanduser("~/.config/z-code/uptime.json")

    def __init__(self, parent=None, check_fn=None, state_path=None):
        super().__init__(parent)
        self._check_fn = check_fn or http_check
        self._state = state_path or self.STATE
        self._urls = []  # [{url, history:[{code,ms,ts}]}]
        lay = QVBoxLayout(self)
        note = QLabel("Watch URLs: status code + latency, history kept on disk. "
                      "Auto-check runs only while Z Code is open. | "
                      "راقب روابط: كود الحالة وزمن الاستجابة، والسجل يُحفظ على الجهاز. الفحص التلقائي يعمل طالما البرنامج مفتوح.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/health")
        row.addWidget(self.url, 1)
        add = QPushButton("Add | إضافة")
        add.clicked.connect(self._add)
        row.addWidget(add)
        go = QPushButton("Check now | فحص الآن")
        go.setObjectName("accent")
        go.clicked.connect(self._check_all)
        row.addWidget(go)
        _en5, _ar5 = plural_pair(5, "minute")
        self.auto = QCheckBox("every %s | كل %s" % (_en5, _ar5))
        self.auto.toggled.connect(self._toggle_timer)
        row.addWidget(self.auto)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["URL | الرابط", "last status | آخر حالة", "latency | زمن الاستجابة", "history | السجل"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(5 * 60 * 1000)
        self._timer.timeout.connect(self._check_all)
        self._load()

    def _load(self):
        try:
            with open(self._state) as f:
                self._urls = json.load(f)
        except (OSError, ValueError):
            self._urls = []
        for u in self._urls:
            u["history"] = u.get("history", [])[-20:]
        self._render()

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self._state), exist_ok=True)
            with open(self._state, "w") as f:
                json.dump(self._urls, f)
        except OSError:
            pass

    def _add(self):
        url = self.url.text().strip()
        if not url or any(u["url"] == url for u in self._urls):
            return
        self._urls.append({"url": url, "history": []})
        self.url.clear()
        self._save()
        self._render()

    def _toggle_timer(self, on):
        if on:
            self._timer.start()
            self._check_all()
        else:
            self._timer.stop()

    def _check_all(self):
        urls = [u["url"] for u in self._urls]
        if not urls or getattr(self, "_w", None) is not None and self._w.isRunning():
            return

        def work():
            return {u: self._safe_check(u) for u in urls}

        _Worker.start_fn(self, "_w", work, self._checked)

    def _safe_check(self, url):
        try:
            return self._check_fn(url)
        except Exception as e:
            return {"code": 0, "ms": 0, "ts": datetime.datetime.now().isoformat(timespec="seconds"),
                    "error": str(e)}

    def _checked(self, res):
        for u in self._urls:
            if u["url"] in res:
                u["history"].append(res[u["url"]])
                u["history"] = u["history"][-20:]
        self._save()
        self._render()

    def _render(self):
        self.table.setRowCount(len(self._urls))
        for i, u in enumerate(self._urls):
            self.table.setItem(i, 0, QTableWidgetItem(u["url"]))
            h = u["history"]
            if h:
                last = h[-1]
                self.table.setItem(i, 1, QTableWidgetItem(str(last.get("code", "?"))))
                self.table.setItem(i, 2, QTableWidgetItem("%d ms" % last.get("ms", 0)))
                up = sum(1 for x in h if 200 <= x.get("code", 0) < 400)
                self.table.setItem(i, 3, QTableWidgetItem(
                    "%d/%d up" % (up, len(h)) + " - " + " ".join(
                        "✓" if 200 <= x.get("code", 0) < 400 else "✗" for x in h)))
            else:
                self.table.setItem(i, 1, QTableWidgetItem("—"))
                self.table.setItem(i, 2, QTableWidgetItem("—"))
                self.table.setItem(i, 3, QTableWidgetItem(T("not checked yet | لم يُفحص بعد")))


class NetToolsPage(QWidget):
    def __init__(self, parent=None, rdap_fn=None, wol_fn=None):
        super().__init__(parent)
        self._rdap_fn = rdap_fn or rdap_fetch
        self._wol_fn = wol_fn or send_wol
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.target = QLineEdit()
        self.target.setPlaceholderText("domain or IP | نطاق أو IP")
        row.addWidget(self.target, 1)
        go = QPushButton("RDAP | استعلام RDAP")
        go.setObjectName("accent")
        go.clicked.connect(self._rdap)
        row.addWidget(go)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.mac = QLineEdit()
        self.mac.setPlaceholderText("MAC e.g. AA:BB:CC:DD:EE:FF | عنوان MAC")
        row2.addWidget(self.mac, 1)
        self.bcast = QLineEdit("255.255.255.255")
        self.bcast.setMaximumWidth(140)
        row2.addWidget(self.bcast)
        wgo = QPushButton("Wake on LAN | إيقاظ الجهاز")
        wgo.clicked.connect(self._wol)
        row2.addWidget(wgo)
        lay.addLayout(row2)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(20000)
        lay.addWidget(self.out, 1)

    def _rdap(self):
        t = self.target.text().strip()
        if not t:
            return
        self.out.setPlainText(T("querying RDAP | استعلام RDAP") + " " + t + " ...")
        _Worker.start_fn(self, "_w", lambda: self._rdap_fn(t), self._got_rdap)

    def _got_rdap(self, res):
        if isinstance(res, Exception):
            self.out.setPlainText(T("RDAP query failed | فشل استعلام RDAP") + ": " + str(res))
            return
        self.out.setPlainText("\n".join(rdap_summary(res)))

    def _wol(self):
        mac = self.mac.text().strip()
        try:
            magic_packet(mac)  # validate first
        except ValueError:
            self.out.setPlainText(T("type a valid MAC address | اكتب عنوان MAC صحيحًا"))
            return
        try:
            n = self._wol_fn(mac, self.bcast.text().strip() or "255.255.255.255")
            self.out.setPlainText(T("magic packet sent (%d bytes) | أُرسلت (%d بايت)" % (n, n)))
        except OSError as e:
            self.out.setPlainText(T("send failed | فشل الإرسال") + ": " + str(e))


class NetworkTabsPanel(QWidget):
    """The Network tool: Ports + LAN + DNS/SSL + Uptime + Tools."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.ports = PortsPanel()
        self.lan = LanScanPage()
        self.dns_ssl = DnsSslPage()
        self.uptime = UptimePage()
        self.tools = NetToolsPage()
        from .proxypanel import ProxyTabs
        self.proxy = ProxyTabs()
        self.tabs.addTab(self.ports, T("Ports | المنافذ"))
        self.tabs.addTab(self.lan, T("LAN | الشبكة"))
        self.tabs.addTab(self.dns_ssl, T("DNS+SSL | DNS والشهادات"))
        self.tabs.addTab(self.uptime, T("Uptime | زمن التشغيل"))
        self.tabs.addTab(self.tools, T("whois+WoL | whois والإيقاظ"))
        self.tabs.addTab(self.proxy, T("Proxy | الوسيط"))
        from .pingmap import PingMapPage
        self.pingmap = PingMapPage()
        self.tabs.addTab(self.pingmap, T("Ping Map | خريطة الاتصال"))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self.__dict__.get("ports") or object.__getattribute__(self, "ports"), name)
