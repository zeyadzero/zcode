"""Log viewer: open a log file, follow it live, filter, colored levels."""
import html
import os
import re
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                             QPushButton, QTextEdit, QFileDialog, QCheckBox,
                             QLabel)
from .i18n import T

LEVEL_COLORS = [
    (re.compile(r"\b(ERROR|FATAL|CRITICAL|failed|exception)\b", re.I), "#E06C75"),
    (re.compile(r"\b(WARN|WARNING)\b", re.I), "#E5C07B"),
    (re.compile(r"\b(INFO|NOTICE)\b", re.I), "#61AFEF"),
    (re.compile(r"\b(DEBUG|TRACE)\b", re.I), "#8B97B4"),
]


class LogPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("ملف اللوج | log file path…")
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        openb = QPushButton("Open | فتح")
        openb.setObjectName("accent")
        openb.clicked.connect(self.open_log)
        self.follow = QCheckBox("Follow | متابعة")
        self.follow.setChecked(True)
        clear = QPushButton("Clear | مسح")
        clear.clicked.connect(lambda: self.view.clear())
        row.addWidget(self.path, 1)
        row.addWidget(pick)
        row.addWidget(openb)
        row.addWidget(self.follow)
        row.addWidget(clear)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("فلتر (نص أو regex) | filter…")
        self.filter_edit.textChanged.connect(self._render)
        row2.addWidget(self.filter_edit, 1)
        self.count = QLabel("")
        row2.addWidget(self.count)
        lay.addLayout(row2)

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        from PyQt5.QtGui import QFont
        f = QFont("JetBrains Mono")
        if f.family() != "JetBrains Mono":
            f = QFont("DejaVu Sans Mono")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.view.setFont(f)
        lay.addWidget(self.view, 1)

        self._lines = []
        self._offset = 0
        self._timer = QTimer(self, interval=1000)
        self._timer.timeout.connect(self._tail)

    def _pick(self):
        f, _ = QFileDialog.getOpenFileName(self, "Log | لوج", self.path.text() or os.path.expanduser("~"))
        if f:
            self.path.setText(f)
            self.open_log()

    def open_log(self):
        p = self.path.text().strip()
        if not os.path.isfile(p):
            self.count.setText(T("غير موجود | not found"))
            return
        self._timer.stop()
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            self._lines = f.readlines()[-5000:]
        self._offset = os.path.getsize(p)
        self._render()
        if self.follow.isChecked():
            self._timer.start()

    def _tail(self):
        p = self.path.text().strip()
        try:
            size = os.path.getsize(p)
        except OSError:
            return
        if size < self._offset:  # rotated
            self._offset = 0
            self._lines = []
        if size > self._offset:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                f.seek(self._offset)
                new = f.readlines()
            self._offset = size
            self._lines.extend(new)
            self._lines = self._lines[-5000:]
            self._render()

    def _render(self):
        q = self.filter_edit.text().strip()
        rx = None
        if q:
            try:
                rx = re.compile(q, re.I)
            except re.error:
                rx = None
        shown = 0
        parts = []
        for line in self._lines:
            if q:
                if rx:
                    if not rx.search(line):
                        continue
                elif q.lower() not in line.lower():
                    continue
            color = None
            for lvl_rx, c in LEVEL_COLORS:
                if lvl_rx.search(line):
                    color = c
                    break
            esc = html.escape(line.rstrip("\n"))
            if color:
                parts.append(f'<span style="color:{color}">{esc}</span>')
            else:
                parts.append(esc)
            shown += 1
            if shown >= 2000:
                parts.append("<i>…</i>")
                break
        self.view.setHtml("<br>".join(parts) or "<i>فاضي | empty</i>")
        self.count.setText(T("%s lines | %s سطر" % (shown, shown)))
        sb = self.view.verticalScrollBar()
        sb.setValue(sb.maximum())
