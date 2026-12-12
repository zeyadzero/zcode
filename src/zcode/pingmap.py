"""Ping Map: trace the route to a host hop by hop. A dot per hop on a line, a latency bar above
each dot (green fast, amber medium, red slow, grey no reply) and a table of address + time (ms).
Uses traceroute when installed, otherwise ping with increasing TTL (timing then includes process overhead)."""
import re
import shutil
import subprocess
import time
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QRectF
from PyQt5.QtGui import QPainter, QColor, QPen, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                             QTableWidget, QTableWidgetItem, QHeaderView)
from .i18n import T

HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.\-]*[A-Za-z0-9])?$|^[0-9a-fA-F:]+$")
GOOD, MID, BAD, NONE = "#28C840", "#E8B33C", "#E06C75", "#7A7F87"
IP_RE = r"(\d{1,3}(?:\.\d{1,3}){3}|[0-9a-fA-F:]{3,})"


def valid_host(h):
    return bool(h) and len(h) <= 253 and bool(HOST_RE.match(h)) and not h.startswith("-")


def parse_traceroute_line(line):
    """' 1  192.168.1.1  15.4 ms' -> (1, '192.168.1.1', 15.4); ' 2  * ' -> (2, '', None)."""
    m = re.match(r"^\s*(\d+)\s+(.*)$", line)
    if not m:
        return None
    hop, rest = int(m.group(1)), m.group(2)
    ip = re.search(IP_RE, rest)
    ms = re.search(r"(\d+(?:\.\d+)?)\s*ms", rest)
    if not ip and not ms:
        return (hop, "", None)
    return (hop, ip.group(1) if ip else "", float(ms.group(1)) if ms else None)


def parse_ping_ttl(output, elapsed_ms):
    """One `ping -c1 -t N` run -> (address, ms or None, reached)."""
    m = re.search(r"bytes from ([^\s:]+).*?time[=<]([\d.]+)\s*ms", output)
    if m:
        return m.group(1), float(m.group(2)), True
    m = re.search(r"[Ff]rom ([^\s:]+).*?(?:[Tt]ime to live exceeded|Hop limit)", output)
    if m:
        return m.group(1), round(elapsed_ms, 1), False
    return "", None, False


def level_color(ms):
    if ms is None:
        return NONE
    return GOOD if ms < 50 else MID if ms < 150 else BAD


def default_runner(cmd, timeout=30):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as ex:
        return ""


class TraceWorker(QThread):
    hop = pyqtSignal(int, str, object)    # n, address, ms|None
    done = pyqtSignal(str)

    def __init__(self, host, max_hops=15, runner=default_runner, which=shutil.which):
        super().__init__()
        self.host, self.max_hops, self.runner, self.which = host, max_hops, runner, which
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        if self.which("traceroute"):
            self._traceroute()
        elif self.which("ping"):
            self._ping()
        else:
            self.done.emit("no-tool")

    def _traceroute(self):
        out = self.runner(["traceroute", "-n", "-q", "1", "-w", "2", "-m", str(self.max_hops), self.host], 90)
        n = 0
        for line in out.splitlines():
            p = parse_traceroute_line(line)
            if p:
                n = p[0]
                self.hop.emit(*p)
        self.done.emit("ok" if n else "no-output")

    def _ping(self):
        reached = False
        for ttl in range(1, self.max_hops + 1):
            if self._stop:
                self.done.emit("stopped"); return
            t0 = time.time()
            out = self.runner(["ping", "-n", "-c", "1", "-W", "2", "-t", str(ttl), self.host], 6)
            addr, ms, reached = parse_ping_ttl(out, (time.time() - t0) * 1000)
            self.hop.emit(ttl, addr, ms)
            if reached:
                break
        self.done.emit("ok" if reached else "unreached")


class HopMap(QWidget):
    def __init__(self):
        super().__init__()
        self.hops = []   # (n, addr, ms)
        self.setMinimumHeight(150)

    def set_hops(self, hops):
        self.hops = list(hops); self.update()

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        txt, line = pal.color(pal.WindowText), pal.color(pal.Mid)
        w, h = self.width(), self.height()
        base = h - 38
        if not self.hops:
            p.setPen(txt); p.drawText(self.rect(), Qt.AlignCenter, "")
            return
        n = len(self.hops)
        step = max(40, (w - 40) / max(n, 1))
        p.setPen(QPen(line, 3)); p.drawLine(20, base, int(20 + step * (n - 0.5)), base)
        mx = max([m for _, _, m in self.hops if m] + [50.0])
        f = QFont(self.font()); f.setPointSize(max(7, f.pointSize() - 1)); p.setFont(f)
        for i, (num, addr, ms) in enumerate(self.hops):
            x = 20 + step * (i + 0.5) - 0 if n else 20
            c = QColor(level_color(ms))
            if ms is not None:
                bh = max(4.0, (h - 80) * ms / mx)
                p.setPen(Qt.NoPen); p.setBrush(c); p.drawRect(QRectF(x - 5, base - 12 - bh, 10, bh))
                p.setPen(txt); p.drawText(QRectF(x - 30, base - 30 - bh, 60, 14), Qt.AlignCenter, "%g" % ms)
            p.setPen(QPen(txt, 1)); p.setBrush(c if ms is not None else pal.color(pal.Base))
            p.drawEllipse(QRectF(x - 7, base - 7, 14, 14))
            p.setPen(txt); p.drawText(QRectF(x - 20, base + 10, 40, 14), Qt.AlignCenter, str(num))
        p.end()


class PingMapPage(QWidget):
    def __init__(self, runner=default_runner, which=shutil.which):
        super().__init__()
        self._runner, self._which = runner, which
        self.worker = None
        lay = QVBoxLayout(self)
        hint = QLabel("Type a host or IP and press Trace: each dot is one router on the way, the bar above it is the delay (green fast, amber medium, red slow, grey no reply). | "
                      "اكتب اسم جهاز أو IP ثم انقر زر تتبع: كل نقطة هي راوتر في الطريق، والعمود فوقها هو التأخير (أخضر سريع، أصفر متوسط، أحمر بطيء، رمادي: لا يوجد رد).")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        row = QHBoxLayout()
        self.host = QLineEdit("8.8.8.8"); self.host.setPlaceholderText("host or IP | اسم الجهاز أو IP")
        self.hops_spin = QSpinBox(); self.hops_spin.setRange(3, 40); self.hops_spin.setValue(15)
        self.go = QPushButton("Trace | تتبّع"); self.go.setObjectName("accent")
        self.stop_btn = QPushButton("Stop | إيقاف"); self.stop_btn.setEnabled(False)
        row.addWidget(self.host, 1); row.addWidget(QLabel("Max hops | أقصى عدد")); row.addWidget(self.hops_spin)
        row.addWidget(self.go); row.addWidget(self.stop_btn)
        lay.addLayout(row)
        self.map = HopMap(); lay.addWidget(self.map)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["#", "Address | العنوان", "Time (ms) | الزمن بالمللي ثانية"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.status = QLabel(""); self.status.setWordWrap(True); lay.addWidget(self.status)
        self._hops = []
        self.go.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)

    def _say(self, en, ar):
        from .i18n import set_textT
        set_textT(self.status, "%s | %s" % (en, ar))

    def start(self):
        h = self.host.text().strip()
        if not valid_host(h):
            self._say("Enter a valid host name or IP.", "اكتب اسم جهاز أو IP صحيح.")
            return
        if self.worker and self.worker.isRunning():
            return
        self._hops = []; self.table.setRowCount(0); self.map.set_hops([])
        self.worker = TraceWorker(h, self.hops_spin.value(), self._runner, self._which)
        self.worker.hop.connect(self.add_hop)
        self.worker.done.connect(self.finished)
        self.go.setEnabled(False); self.stop_btn.setEnabled(True)
        self._say("Tracing %s ..." % h, "جارٍ التتبع %s ..." % h)
        self.worker.start()

    def stop(self):
        if self.worker:
            self.worker.stop()

    def add_hop(self, n, addr, ms):
        from .i18n import T
        self._hops.append((n, addr, ms))
        r = self.table.rowCount(); self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(str(n)))
        self.table.setItem(r, 1, QTableWidgetItem(addr or "*"))
        self.table.setItem(r, 2, QTableWidgetItem("%g" % ms if ms is not None else T("No reply | لا يوجد رد")))
        self.map.set_hops(self._hops)

    def finished(self, state):
        self.go.setEnabled(True); self.stop_btn.setEnabled(False)
        msg = {"ok": ("Done. %d hops." % len(self._hops), "خلص. %d نقطة." % len(self._hops)),
               "unreached": ("The host did not answer within the hop limit.", "الجهاز مردش في حدود عدد النقاط."),
               "no-tool": ("Neither traceroute nor ping is installed.", "لا traceroute ولا ping متثبتين."),
               "no-output": ("No answer. Check the name and your network.", "لا يوجد رد. تحقّق من الاسم والشبكة."),
               "stopped": ("Stopped.", "أُوقف.")}.get(state, (state, state))
        self._say(*msg)
