"""Ports & Processes: what listens where, kill with a click. Pure /proc + ss/ps."""
import os
import signal
import subprocess
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QTableWidget, QTableWidgetItem, QLineEdit, QLabel,
                             QMessageBox, QTabWidget, QHeaderView)

from .i18n import T


def _listening():
    """Return [(proto, port, pid, proc)] using ss, or /proc as fallback."""
    out = []
    try:
        p = subprocess.run(["ss", "-tulpnH"], capture_output=True, text=True, timeout=5)
        for line in p.stdout.splitlines():
            parts = line.split()
            if len(parts) < 5:
                continue
            proto = parts[0]
            local = parts[4]
            port = local.rsplit(":", 1)[-1]
            pid = proc = ""
            if "pid=" in line:
                seg = line.split("pid=")[1]
                pid = seg.split(",")[0].rstrip(")\"")
                if "(\"" in line:
                    proc = line.split("(\"")[1].split("\"")[0]
            out.append((proto, port, pid, proc))
    except Exception:
        pass
    if not out:
        # fallback: /proc/net/{tcp,udp,tcp6,udp6} without process names
        for fn, proto in (("/proc/net/tcp", "tcp"), ("/proc/net/udp", "udp")):
            try:
                with open(fn) as f:
                    next(f)
                    for line in f:
                        parts = line.split()
                        if proto == "tcp" and parts[3] != "0A":  # LISTEN
                            continue
                        port = int(parts[1].split(":")[1], 16)
                        out.append((proto, str(port), "", ""))
            except Exception:
                pass
    return out


def _processes():
    out = []
    try:
        p = subprocess.run(["ps", "-eo", "pid,pcpu,pmem,comm", "--sort=-pcpu"],
                           capture_output=True, text=True, timeout=5)
        for line in p.stdout.splitlines()[1:200]:
            parts = line.split(None, 3)
            if len(parts) == 4:
                out.append(parts)
    except Exception:
        pass
    return out


from .hint import need, say


class PortsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        # --- ports tab ---
        pw = QWidget()
        pl = QVBoxLayout(pw)
        row = QHBoxLayout()
        ref = QPushButton("Refresh | تحديث")
        ref.clicked.connect(self.refresh_ports)
        self.pcount = QLabel("")
        row.addWidget(ref)
        row.addWidget(self.pcount, 1)
        pl.addLayout(row)
        self.ptable = QTableWidget(0, 4)
        self.ptable.setHorizontalHeaderLabels(["Proto | Proto", "Port | المنفذ", "PID | PID", "Process | العملية"])
        self.ptable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        pl.addWidget(self.ptable, 1)
        killp = QPushButton("Kill selected port PID | إنهاء العملية على المنفذ")
        killp.clicked.connect(lambda: self._kill(self.ptable, 2))
        pl.addWidget(killp)
        tabs.addTab(pw, "Ports | المنافذ")

        # --- processes tab ---
        cw = QWidget()
        cl = QVBoxLayout(cw)
        row2 = QHBoxLayout()
        self.pfilter = QLineEdit()
        self.pfilter.setPlaceholderText("فلتر | filter…")
        self.pfilter.textChanged.connect(self.refresh_procs)
        ref2 = QPushButton("Refresh | تحديث")
        ref2.clicked.connect(self.refresh_procs)
        row2.addWidget(self.pfilter, 1)
        row2.addWidget(ref2)
        cl.addLayout(row2)
        self.ctable = QTableWidget(0, 4)
        self.ctable.setHorizontalHeaderLabels(["PID", "CPU%", "MEM%", "Command | الأمر"])
        self.ctable.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        cl.addWidget(self.ctable, 1)
        killc = QPushButton("Kill selected | إنهاء العملية")
        killc.clicked.connect(lambda: self._kill(self.ctable, 0))
        cl.addWidget(killc)
        tabs.addTab(cw, "Processes | العمليات")

        self.refresh_ports()
        self.refresh_procs()
        self._timer = QTimer(self, interval=8000)
        self._timer.timeout.connect(self._auto)
        self._timer.start()

    def _auto(self):
        if self.isVisible():
            self.refresh_ports()
            self.refresh_procs()

    def refresh_ports(self):
        rows = _listening()
        self.ptable.setRowCount(len(rows))
        for i, (proto, port, pid, proc) in enumerate(rows):
            for j, val in enumerate((proto, port, pid, proc)):
                self.ptable.setItem(i, j, QTableWidgetItem(val))
        self.pcount.setText(T("%s listening | %s منفذ مفتوح" % (len(rows), len(rows))))

    def refresh_procs(self):
        q = self.pfilter.text().lower()
        rows = [r for r in _processes() if not q or q in r[3].lower()]
        self.ctable.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, val in enumerate(r):
                self.ctable.setItem(i, j, QTableWidgetItem(val))

    def _kill(self, table, pid_col):
        row = table.currentRow()
        if not need(self, row >= 0, "Pick a row in the table first. | اختر سطرًا من الجدول أولًا."):
            return
        pid = table.item(row, pid_col)
        if not need(self, pid is not None and pid.text().isdigit(),
                    "This row has no process id to stop (it may belong to another user). | "
                    "هذا السطر لا يحتوي على رقم عملية يمكن إنهاؤها (قد يكون لمستخدم آخر)."):
            return
        r = QMessageBox.question(self, "Z Code",
                                 f"أُنهي العملية PID {pid.text()}؟ | kill it?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            try:
                os.kill(int(pid.text()), signal.SIGTERM)
                say(self, "Sent stop signal to PID %s. | أُرسلت إشارة إيقاف إلى PID %s." % (pid.text(), pid.text()))
            except OSError as ex:
                QMessageBox.warning(self, "Z Code", str(ex))
        self.refresh_ports()
        self.refresh_procs()
