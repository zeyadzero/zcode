"""Monitor tab | مونيتور: live CPU/RAM/disk sparklines from /proc. No dependencies."""
import os
import subprocess
import time
from PyQt5.QtCore import Qt, QTimer
from .theme import ui
from .i18n import T
from PyQt5.QtGui import QPainter, QColor, QPen, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
                             QSizePolicy)

HIST = 60  # seconds of history


def _cpu_percent(prev, cur):
    def parts(line):
        f = line.split()
        idle = int(f[4]) + int(f[5])
        total = sum(int(x) for x in f[1:8])
        return idle, total
    i1, t1 = parts(prev)
    i2, t2 = parts(cur)
    dt, di = t2 - t1, i2 - i1
    return max(0.0, min(100.0, (1 - di / dt) * 100)) if dt else 0.0


def _mem_percent():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0])
    total = info.get("MemTotal", 1)
    avail = info.get("MemAvailable", 0)
    return (1 - avail / total) * 100, total // 1024, (total - avail) // 1024


def _disk_percent(path="/"):
    try:
        out = subprocess.run(["df", "-P", path], capture_output=True, text=True,
                             timeout=2).stdout.splitlines()[-1].split()
        return int(out[4].rstrip("%")), out[5]
    except Exception:
        return 0, path


class Spark(QWidget):
    """One metric card: the number, the label, the value in words, the line over
    the last minute, and the time it last refreshed."""

    def __init__(self, title, color, unit="%"):
        super().__init__()
        self.title, self.color, self.unit = title, QColor(color), unit
        self.values = []
        self.detail = ""
        self.last = ""
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def push(self, v, detail=""):
        self.values.append(v)
        self.values = self.values[-HIST:]
        self.detail = detail
        self.last = time.strftime("%H:%M:%S")
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.setPen(QPen(QColor(ui()["border"]), 1))
        p.setBrush(QColor(ui()["editor_bg"]))
        p.drawRoundedRect(1, 1, W - 2, H - 2, 8, 8)
        cur = self.values[-1] if self.values else 0
        f = QFont(); f.setPointSize(24); f.setBold(True)
        p.setFont(f)
        p.setPen(QPen(self.color))
        p.drawText(16, 46, "%d%s" % (int(round(cur)), self.unit))
        f2 = QFont(); f2.setPointSize(10); f2.setBold(True)
        p.setFont(f2)
        p.setPen(QPen(QColor(ui()["text"])))
        p.drawText(16, 68, self.title)
        f3 = QFont(); f3.setPointSize(9)
        if self.detail:
            p.setFont(f3)
            p.setPen(QPen(QColor(ui()["dim"])))
            p.drawText(16, 86, self.detail)
        if self.last:
            p.setFont(f3)
            p.setPen(QPen(QColor(ui()["dim"])))
            p.drawText(0, 0, W - 16, H - 10, Qt.AlignRight | Qt.AlignBottom, self.last)
        top = 104
        bot = max(top + 24, H - 26)
        # faint grid so a tall card does not read as an empty box
        gc = QColor(ui()["dim"])
        gc.setAlpha(60)
        grid_pen = QPen(gc)
        grid_pen.setStyle(Qt.DotLine)
        p.setPen(grid_pen)
        for frac in (0.25, 0.5, 0.75):
            y = bot - frac * (bot - top)
            p.drawLine(16, int(y), W - 16, int(y))
        if len(self.values) > 1:
            n = len(self.values)
            # fill the card with what we have; once a full minute of samples is
            # in, the window is time-proportional and slides right
            denom = float(HIST - 1) if n >= HIST else float(max(n - 1, 1))
            step = (W - 32) / denom
            p.setPen(QPen(self.color, 2))
            prev = None
            for i, v in enumerate(self.values):
                x = 16 + i * step
                y = bot - (v / 100.0) * (bot - top)
                if prev:
                    p.drawLine(int(prev[0]), int(prev[1]), int(x), int(y))
                prev = (x, y)
            p.setPen(QPen(QColor(ui()["border"])))
            p.drawLine(16, bot, W - 16, bot)
        p.end()


class MonitorPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        grid = QGridLayout(self)
        grid.setSpacing(10)
        self.cpu = Spark("CPU", "#E8B33C")
        self.mem = Spark("RAM", "#61AFEF")
        self.dsk = Spark("Disk /", "#C678DD")
        grid.addWidget(self.cpu, 0, 0)
        grid.addWidget(self.mem, 0, 1)
        grid.addWidget(self.dsk, 1, 0, 1, 2)
        for c in (0, 1):
            grid.setColumnStretch(c, 1)
        for r in (0, 1):
            grid.setRowStretch(r, 1)
        note = QLabel("يتجدد كل ثانية أثناء ظهوره فقط | refreshes only while visible")
        note.setStyleSheet("color:%s;" % ui()["dim"])
        grid.addWidget(note, 2, 0, 1, 2)
        self._prev_cpu = None
        self._timer = QTimer(self, interval=1000)
        self._timer.timeout.connect(self.tick)

    def showEvent(self, ev):
        self._timer.start()
        super().showEvent(ev)

    def hideEvent(self, ev):
        self._timer.stop()
        super().hideEvent(ev)

    def tick(self):
        try:
            with open("/proc/stat") as f:
                cur = f.readline()
            if self._prev_cpu:
                self.cpu.push(_cpu_percent(self._prev_cpu, cur))
            self._prev_cpu = cur
            mp, total, used = _mem_percent()
            self.mem.push(mp, f"{used}/{total} MB")
            dp, mnt = _disk_percent("/")
            self.dsk.push(dp, "")
        except Exception:
            pass


import json
import shutil
from PyQt5.QtWidgets import (QApplication, QTabWidget, QTableWidget, QTableWidgetItem,
                             QLineEdit, QPushButton, QHeaderView)
from PyQt5.QtCore import QProcess

REMOTE_CMD = ("echo LOAD; uptime; echo MEM; free -m; echo DISK; df -h /; "
              "echo CPU; nproc; echo HOST; hostname")


def parse_remote(text):
    """Parse the REMOTE_CMD output into a dict. Returns None on garbage."""
    if "LOAD" not in text or "MEM" not in text:
        return None
    out = {}
    try:
        up = text.split("LOAD", 1)[1].split("MEM", 1)[0]
        if "load average:" in up:
            out["load"] = up.split("load average:", 1)[1].strip().split("\n")[0]
        elif "load averages:" in up:
            out["load"] = up.split("load averages:", 1)[1].strip().split("\n")[0]
        mem = text.split("MEM", 1)[1].split("DISK", 1)[0]
        for line in mem.splitlines():
            parts = line.split()
            if parts and parts[0].rstrip(":") == "Mem":
                out["mem"] = "%s/%s MB" % (parts[2], parts[1])
                break
        disk = text.split("DISK", 1)[1].split("CPU", 1)[0]
        for line in disk.splitlines():
            parts = line.split()
            if len(parts) >= 6 and parts[-1] == "/":
                out["disk"] = "%s used (%s/%s)" % (parts[4], parts[2], parts[1])
                break
        out["cpu"] = text.split("CPU", 1)[1].split("HOST", 1)[0].strip().splitlines()[0]
        out["host"] = text.split("HOST", 1)[1].strip().splitlines()[0]
        return out
    except Exception:
        return None


HOSTS_FILE = __import__("zcode.userfile", fromlist=["userfile"]).userfile("ssh_hosts.json")


def load_hosts():
    try:
        with open(HOSTS_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def save_hosts(hosts):
    os.makedirs(os.path.dirname(HOSTS_FILE), exist_ok=True)
    with open(HOSTS_FILE, "w") as f:
        json.dump(hosts, f, indent=1)


class SSHRemotePage(QWidget):
    """Remote server dashboard over system ssh (BatchMode: key auth only,
    no passwords asked, typed or stored anywhere)."""

    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Uses your system ssh + keys (BatchMode, no passwords). Collects uptime, memory, disk via one ssh call. | "
            "يستخدم ssh الخاص بجهازك ومفاتيحك (دون كلمات المرور). يجمع التشغيل والذاكرة والمساحة بمكالمة واحدة."))
        row = QHBoxLayout()
        self.host = QLineEdit()
        self.host.setPlaceholderText("user@host or host | مستخدم@خادم")
        row.addWidget(self.host, 1)
        add = QPushButton("+ add | إضافة")
        add.clicked.connect(self._add)
        row.addWidget(add)
        refresh = QPushButton("Refresh all | تحديث الكل")
        refresh.clicked.connect(self.refresh_all)
        row.addWidget(refresh)
        lay.addLayout(row)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["host | المضيف", "Load average | الحمل", "mem | الذاكرة",
             "disk / | المساحة", "cpus | الأنوية", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self._procs = {}
        self._closing = False
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)
        for h in load_hosts():
            self._append_row(h)

    def shutdown(self):
        """Kill and disconnect in-flight ssh processes so their finished
        callbacks never touch a torn-down table."""
        self._closing = True
        for row, (p, host, buf) in list(self._procs.items()):
            try:
                p.disconnect()  # drop all signal handlers first
                if p.state() != QProcess.NotRunning:
                    p.kill()
                    p.waitForFinished(1500)
            except RuntimeError:
                pass  # underlying C++ object already gone
        self._procs.clear()

    def _add(self):
        h = self.host.text().strip()
        if not h:
            return
        hosts = load_hosts()
        if h not in hosts:
            hosts.append(h)
            save_hosts(hosts)
        self._append_row(h)
        self.host.clear()

    def _append_row(self, host):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(host))
        for c in range(1, 5):
            self.table.setItem(r, c, QTableWidgetItem("-"))
        b = QPushButton("x")
        b.setMaximumWidth(32)
        b.clicked.connect(lambda: self._remove(host))
        self.table.setCellWidget(r, 5, b)

    def _remove(self, host):
        save_hosts([h for h in load_hosts() if h != host])
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it and it.text() == host:
                self.table.removeRow(r)
                break

    def refresh_all(self):
        if shutil.which("ssh") is None:
            self.status.setText(T("ssh غير مثبّت | ssh not installed"))
            return
        for r in range(self.table.rowCount()):
            host = self.table.item(r, 0).text()
            self._collect(r, host)

    def _collect(self, row, host):
        if row in self._procs:
            return  # already running
        self.table.item(row, 1).setText("...")
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        self._procs[row] = (p, host, [])
        p.readyReadStandardOutput.connect(
            lambda r=row: self._procs[r][2].append(
                bytes(self._procs[r][0].readAllStandardOutput()).decode("utf-8", "replace")))
        p.finished.connect(lambda code, _s, r=row: self._done(r, code))
        p.start("ssh", ["-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                        host, REMOTE_CMD])

    def _done(self, row, code):
        if self._closing:
            return
        p, host, buf = self._procs.pop(row, (None, "?", []))
        if row >= self.table.rowCount():
            return
        text = "".join(buf)
        info = parse_remote(text) if code == 0 else None
        if info:
            self.table.item(row, 1).setText(info.get("load", "?"))
            self.table.item(row, 2).setText(info.get("mem", "?"))
            self.table.item(row, 3).setText(info.get("disk", "?"))
            self.table.item(row, 4).setText(info.get("cpu", "?"))
        else:
            msg = "unreachable/auth" if code else "parse error"
            for c in range(1, 5):
                self.table.item(row, c).setText(msg)
            self.status.setText(T("%s: %s (exit %d) | المشكلة" % (host, msg, code)))


class MonitorTabsPanel(QWidget):
    """Monitor tab: local sparks + remote servers over SSH."""

    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.local = MonitorPanel(parent)
        self.remote = SSHRemotePage()
        self.tabs.addTab(self.local, T("Local | محلي"))
        self.tabs.addTab(self.remote, T("Remote SSH | SSH عن بعد"))
        lay.addWidget(self.tabs)

    def __getattr__(self, name):
        # keep old attribute surface (cpu, mem, dsk, tick, _timer...)
        if name in ("local", "remote", "tabs"):
            raise AttributeError(name)
        return getattr(self.local, name)
