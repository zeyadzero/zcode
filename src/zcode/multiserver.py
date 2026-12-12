"""Multi-server dashboard (41): saved servers, status ping, quick SSH terminal."""
import json
import os
from .hint import need, say
from .i18n import set_textT   # the ping status line is a pair; set_textT was used with no import
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QAbstractItemView)
from PyQt5.QtCore import QProcess, QTimer
from PyQt5.QtGui import QColor

SERVERS_FILE = __import__("zcode.userfile", fromlist=["userfile"]).userfile("servers.json")


def load_servers():
    try:
        with open(SERVERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_servers(rows):
    os.makedirs(os.path.dirname(SERVERS_FILE), exist_ok=True)
    with open(SERVERS_FILE, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)


class MultiServerPanel(QWidget):
    """Columns: name, host, user, port, status. Passwords never stored here."""
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.name = QLineEdit(); self.name.setPlaceholderText("الاسم | name")
        self.host = QLineEdit(); self.host.setPlaceholderText("host or IP | المضيف أو العنوان")
        self.user = QLineEdit(); self.user.setPlaceholderText("user | المستخدم")
        self.port = QLineEdit("22"); self.port.setMaximumWidth(60)
        addb = QPushButton("+ خادم | add")
        addb.setObjectName("accent")
        addb.clicked.connect(self._add)
        for x in (self.name, self.host, self.user, self.port, addb):
            row.addWidget(x)
        lay.addLayout(row)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Name | الاسم", "Host | المضيف", "User | المستخدم", "Port | المنفذ", "Status | الحالة"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        lay.addWidget(self.table, 1)
        row2 = QHBoxLayout()
        for label, fn in (("اختبر الكل | ping all", self._ping_all),
                          ("احذف المحدد | remove", self._remove),
                          ("طرفية SSH | ssh terminal", self._ssh)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row2.addWidget(b)
        row2.addStretch(1)
        lay.addLayout(row2)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self._procs = []
        self._load()
        self.ssh_requested = None  # callable set by main window: (user, host, port) -> opens terminal tab

    def _load(self):
        for s in load_servers():
            self._append_row(s)

    def _append_row(self, s):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, v in enumerate((s.get("name", ""), s.get("host", ""), s.get("user", ""), str(s.get("port", 22)), "?")):
            self.table.setItem(r, c, QTableWidgetItem(v))

    def _rows_data(self):
        out = []
        for r in range(self.table.rowCount()):
            out.append({"name": self.table.item(r, 0).text(), "host": self.table.item(r, 1).text(),
                        "user": self.table.item(r, 2).text(), "port": int(self.table.item(r, 3).text() or 22)})
        return out

    def _add(self):
        ptxt = self.port.text().strip() or "22"
        if not need(self, ptxt.isdigit() and 0 < int(ptxt) < 65536,
                    "Port must be a number between 1 and 65535. | يجب أن يكون المنفذ رقمًا بين 1 و 65535."):
            return
        s = {"name": self.name.text().strip(), "host": self.host.text().strip(),
             "user": self.user.text().strip(), "port": int(ptxt)}
        if not need(self, s["host"], "Type the server address (host) first. | اكتب عنوان الخادم أولًا."):
            return
        self._append_row(s)
        save_servers(self._rows_data())

    def _remove(self):
        r = self.table.currentRow()
        if not need(self, r >= 0, "Pick a server row to remove. | اختر سطر خادم لحذفه."):
            return
        self.table.removeRow(r)
        save_servers(self._rows_data())

    def _ping_all(self):
        if not need(self, self.table.rowCount(),
                    "Add a server first, then ping all. | أضف خادمًا أولًا، ثم اعمل ping للكل."):
            return
        for r in range(self.table.rowCount()):
            host = self.table.item(r, 1).text()
            port = self.table.item(r, 3).text() or "22"
            self.table.item(r, 4).setText("…")
            p = QProcess(self)
            p.setProgram("bash")
            p.setArguments(["-c", "timeout 4 bash -c '</dev/tcp/%s/%s' 2>/dev/null && echo up || echo down" % (host, port)])
            p.readyReadStandardOutput.connect(lambda p=p, r=r: self._ping_done(p, r))
            self._procs.append(p)
            p.start()

    def _ping_done(self, p, row):
        if row >= self.table.rowCount():
            return
        out = bytes(p.readAllStandardOutput()).decode(errors="replace").strip()
        up = out.startswith("up")
        it = self.table.item(row, 4)
        set_textT(it, "up ✓ | شغّال ✓" if up else "down ✗ | واقف ✗")
        from .theme import ui
        it.setForeground(QColor(ui()["string"] if up else ui()["keyword"]))

    def _ssh(self):
        r = self.table.currentRow()
        if not need(self, r >= 0, "Pick a server row first. | اختر سطر خادم أولًا."):
            return
        user = self.table.item(r, 2).text()
        host = self.table.item(r, 1).text()
        port = self.table.item(r, 3).text() or "22"
        if not need(self, host, "This row has no host. | هذا السطر لا يحتوي على مضيف."):
            return
        if not need(self, self.ssh_requested, "The terminal is not available here. | الطرفية غير متاحة هنا."):
            return
        self.ssh_requested(user, host, port)
