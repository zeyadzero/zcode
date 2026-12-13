"""Shell trace debugger (38): run a script under bash -x, step through the trace."""
import os
import subprocess
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QPlainTextEdit, QListWidget, QFileDialog, QSplitter)
from PyQt5.QtCore import Qt
from .i18n import T


def trace_script(path, timeout=20):
    """Run bash -x, return (trace_lines, rc)."""
    try:
        p = subprocess.run(["bash", "-x", path], capture_output=True, text=True, timeout=timeout)
        return p.stderr.splitlines(), p.returncode
    except FileNotFoundError:
        return ["bash not found"], -1
    except subprocess.TimeoutExpired:
        return ["TIMEOUT"], -1


from .textdir import follow_content  # noqa: E402

class ShellTracePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("سكربت | script .sh")
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        go = QPushButton("تتبّع | trace")
        go.setObjectName("accent")
        go.clicked.connect(self.run)
        for x in (self.path, pick, go):
            row.addWidget(x)
        row.setStretch(0, 1)
        lay.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.steps = QListWidget()
        self.steps.currentRowChanged.connect(self._show)
        split.addWidget(self.steps)
        self.detail = QPlainTextEdit()
        follow_content(self.detail, prose=True)   # row 73: a step is described in words
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText(
            "كل خطوة من التتبع بتظهر هنا لما تختارها من القايمة | "
            "each trace step shows here when you pick it from the list")
        split.addWidget(self.detail)
        split.setStretchFactor(1, 1)
        lay.addWidget(split, 1)
        # an empty panel that says nothing is a dead panel: say what it wants before
        # the first run, so opening the tab is not a guess (row 77 review)
        self.status = QLabel("اختر ملف .sh واضغط تتبّع | pick a .sh file, then press trace")
        lay.addWidget(self.status)
        self._lines = []

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(self, "سكربت | script", os.path.expanduser("~"), "Shell (*.sh);;All (*)")
        if p:
            self.path.setText(p)

    def run(self):
        path = self.path.text().strip()
        if not os.path.isfile(path):
            self.status.setText(T("الملف غير موجود | file not found"))
            return
        lines, rc = trace_script(path)
        self._lines = lines
        self.steps.clear()
        for ln in lines:
            shown = ln if len(ln) < 90 else ln[:87] + "..."
            self.steps.addItem(shown)
        self.status.setText(T("%s steps — exit: %s | %s خطوة — خروج: %s" % (len(lines), rc, len(lines), rc)))

    def _show(self, i):
        if 0 <= i < len(self._lines):
            self.detail.setPlainText(self._lines[i])
