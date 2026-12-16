"""3.28.0 Logs tab: Files (existing viewer) + journalctl browser + stats/aggregation + incident notes -> postmortem.

Real tools only: journalctl when present; pure-python parsing otherwise. No stored credentials.
"""
import re
import shutil
import datetime

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QTableWidget, QTableWidgetItem,
                             QComboBox, QPlainTextEdit, QSpinBox, QMessageBox,
                             QInputDialog, QFileDialog, QHeaderView)
from PyQt5.QtCore import Qt

from .panels import CmdRunner
from .i18n import T
from .logpanel import LogPanel
from . import confirm

LEVELS = ("emerg", "alert", "crit", "err", "warning", "notice", "info", "debug")
_PRI = {"emerg": 0, "alert": 1, "crit": 2, "err": 3, "warning": 4, "notice": 5, "info": 6, "debug": 7}


def level_of(line):
    """Best-effort severity of one log line."""
    l = line.lower()
    for name in ("emerg", "alert", "crit"):
        if name in l:
            return name
    if re.search(r"\b(error|err|fail|exception|traceback)\b", l):
        return "err"
    if re.search(r"\b(warn|warning)\b", l):
        return "warning"
    if re.search(r"\b(notice)\b", l):
        return "notice"
    if re.search(r"\b(debug|trace)\b", l):
        return "debug"
    return "info"


def aggregate_levels(lines):
    """{level: count} for an iterable of log lines."""
    out = {}
    for ln in lines:
        lv = level_of(ln)
        out[lv] = out.get(lv, 0) + 1
    return out


def top_sources(lines, n=10):
    """Most frequent 'source' tokens: word before ':' on syslog-ish lines, else first token."""
    counts = {}
    for ln in lines:
        m = re.match(r"\S+ \S+ \S+ (\S+?)(\[\d+\])?:", ln)
        src = m.group(1) if m else (ln.split(None, 1)[0] if ln.split() else "")
        if src:
            counts[src] = counts.get(src, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])[:n]


def bucket_hours(lines):
    """{hour-string: count} for lines that start with a syslog timestamp or ISO time."""
    buckets = {}
    for ln in lines:
        m = re.match(r"(\w{3} \d+ \d{2}):\d{2}:\d{2}", ln) or re.match(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}):", ln)
        if m:
            buckets[m.group(1)] = buckets.get(m.group(1), 0) + 1
    return dict(sorted(buckets.items()))


def render_postmortem(title, started, notes):
    """notes: [(iso_time, text)] -> markdown postmortem in the active language."""
    from .i18n import T
    lines = ["# Postmortem: %s" % title, "",
             T("started | بدأ") + ": %s" % started,
             T("written | تمت الكتابة") + ": %s" % datetime.datetime.now().isoformat(timespec="seconds"), "",
             "## " + T("Timeline | الخط الزمني"), ""]
    for ts, text in notes:
        lines.append("- %s - %s" % (ts, text))
    lines += ["", "## " + T("What went wrong | ماذا حدث"), "",
              "## " + T("What fixes it | الإصلاح"), ""]
    return "\n".join(lines)


class JournalPage(CmdRunner):
    """journalctl browser: unit, priority, since, tail; read-only."""

    def __init__(self, which=shutil.which):
        super().__init__()
        self.which = which
        lay = QVBoxLayout(self)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setObjectName("hint")
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("unit (e.g. sshd.service) | الوحدة")
        row.addWidget(self.unit, 1)
        self.prio = QComboBox()
        self.prio.addItems(list(LEVELS))
        self.prio.setCurrentText("info")
        row.addWidget(self.prio)
        self.since = QLineEdit()
        self.since.setPlaceholderText("since (e.g. -1h, today) | من امتى")
        self.since.setMaximumWidth(160)
        row.addWidget(self.since)
        self.lines = QSpinBox()
        self.lines.setRange(50, 50000)
        self.lines.setValue(500)
        self.lines.setMaximumWidth(90)
        row.addWidget(self.lines)
        go = QPushButton("Load | تحميل")
        go.setObjectName("accent")
        go.clicked.connect(self.load)
        row.addWidget(go)
        lay.addLayout(row)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(60000)
        lay.addWidget(self.view, 1)
        row2 = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("filter loaded lines | فلتر السطور المحملة")
        self.filter_edit.textChanged.connect(self._render)
        row2.addWidget(self.filter_edit, 1)
        self.count = QLabel("")
        row2.addWidget(self.count)
        lay.addLayout(row2)
        if not self.which("journalctl"):
            self.note.setText(T("journalctl is not available on this system. | journalctl غير موجود على هذا الجهاز."))
        else:
            self.note.setText(T("Read-only journalctl view. Nothing here can change the journal. | عرض journalctl للللقراءة فقط."))

    def load(self):
        if not self.which("journalctl"):
            return
        args = ["journalctl", "--no-pager", "-o", "short-iso",
                "-p", self.prio.currentText(), "-n", str(self.lines.value()), "--output-fields=MESSAGE"]
        if self.unit.text().strip():
            args += ["-u", self.unit.text().strip()]
        if self.since.text().strip():
            args += ["--since", self.since.text().strip()]
        self.run(args, on_done=self._got)

    def _got(self, out, code):
        self._lines = out.splitlines()
        self._render()

    def _render(self):
        lines = getattr(self, "_lines", [])
        f = self.filter_edit.text().strip().lower()
        shown = [l for l in lines if not f or f in l.lower()]
        self.view.setPlainText("\n".join(shown))
        self.count.setText("%d/%d" % (len(shown), len(lines)))


class StatsPage(QWidget):
    """Aggregate a log file: levels, top sources, per-hour buckets."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("log file path | مسار ملف اللوج")
        row.addWidget(self.path, 1)
        go = QPushButton("Analyze | تحليل")
        go.setObjectName("accent")
        go.clicked.connect(self.analyze)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["level | المستوى", "count | العدد"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.sources = QTableWidget(0, 2)
        self.sources.setHorizontalHeaderLabels(["source | المصدر", "count | العدد"])
        self.sources.horizontalHeader().setStretchLastSection(True)
        self.sources.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.sources, 1)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

    def analyze(self):
        try:
            with open(self.path.text().strip(), encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            self.summary.setText(T("cannot read the file | تعذّرت قراءة الملف"))
            return
        levels = aggregate_levels(lines)
        order = sorted(levels.items(), key=lambda kv: _PRI.get(kv[0], 9))
        self.table.setRowCount(len(order))
        for i, (lv, c) in enumerate(order):
            self.table.setItem(i, 0, QTableWidgetItem(lv))
            self.table.setItem(i, 1, QTableWidgetItem(str(c)))
        tops = top_sources(lines)
        self.sources.setRowCount(len(tops))
        for i, (s, c) in enumerate(tops):
            self.sources.setItem(i, 0, QTableWidgetItem(s))
            self.sources.setItem(i, 1, QTableWidgetItem(str(c)))
        errs = levels.get("err", 0) + levels.get("crit", 0) + levels.get("alert", 0) + levels.get("emerg", 0)
        self.summary.setText(T("%d lines - %d errors | الأسطر: %d - الأخطاء: %d" % (len(lines), errs, len(lines), errs)))


class IncidentsPage(QWidget):
    """Timestamped incident notes -> one-click postmortem markdown."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._started = None
        self._notes = []
        lay = QVBoxLayout(self)
        note = QLabel("Take timestamped notes during an incident, then generate the postmortem skeleton. "
                      "| سجّل ملاحظات بتوقيتها أثناء المشكلة، ثم أنشئ هيكل post-mortem بنقرة واحدة.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        start = QPushButton("Start incident | ابدأ مشكلة")
        start.setObjectName("accent")
        start.clicked.connect(self._start)
        row.addWidget(start)
        self.title = QLineEdit()
        self.title.setPlaceholderText("incident title | عنوان المشكلة")
        row.addWidget(self.title, 1)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("what happened / what you did | ماذا حدث / ماذا فعلت")
        self.note_edit.returnPressed.connect(self._add)
        row2.addWidget(self.note_edit, 1)
        add = QPushButton("Add note | إضافة")
        add.clicked.connect(self._add)
        row2.addWidget(add)
        lay.addLayout(row2)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["time | الوقت", "note | الملاحظة"])
        self.table.horizontalHeader().setStretchLastSection(True)
        # the timestamp is ISO and wide: size the column to it instead of cutting it to "2026-12-07T0…"
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 170)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        row3 = QHBoxLayout()
        gen = QPushButton("Generate postmortem | إنشاء تقرير ما بعد الحادث")
        gen.clicked.connect(self._gen)
        row3.addWidget(gen)
        self.save_md = QPushButton("Save .md… | احفظ .md…")
        self.save_md.setEnabled(False)
        self.save_md.clicked.connect(self._save_md)
        row3.addWidget(self.save_md)
        row3.addStretch(1)
        lay.addLayout(row3)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    def _start(self):
        self._started = datetime.datetime.now().isoformat(timespec="seconds")
        self._notes = []
        self.table.setRowCount(0)
        self.out.setPlainText(T("incident started | المشكلة بدأت") + ": " + self._started)

    def _add(self):
        text = self.note_edit.text().strip()
        if not text:
            return
        if self._started is None:
            self._start()
        ts = datetime.datetime.now().isoformat(timespec="seconds")
        self._notes.append((ts, text))
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(ts))
        self.table.setItem(r, 1, QTableWidgetItem(text))
        self.note_edit.clear()

    def _gen(self):
        if not self._notes:
            self.out.setPlainText(T("start an incident and add notes first | ابدأ حادثة وأضف ملاحظات أولًا"))
            self.save_md.setEnabled(False)
            return
        title = self.title.text().strip() or T("incident | مشكلة")
        self.out.setPlainText(render_postmortem(title, self._started, self._notes))
        self.save_md.setEnabled(True)

    def _save_md(self):
        """Write the generated postmortem where the user chooses, then offer it back."""
        text = self.out.toPlainText().strip()
        if not text:
            return
        stem = re.sub(r"[^\w.-]+", "-", (self.title.text().strip() or "incident"))[:40].strip("-") or "incident"
        default = "%s-postmortem-%s.md" % (stem, (self._started or "")[:10] or "incident")
        f, _ = QFileDialog.getSaveFileName(self, T("save postmortem | احفظ postmortem"), default,
                                          "Markdown (*.md)")
        if not f:
            return
        if not f.lower().endswith(".md"):
            f += ".md"
        try:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except OSError as e:
            confirm.notice(self, T("could not write the file | تعذّر كتابة الملف"), str(e))
            return
        from .savefeedback import saved
        saved(self, f, status=self.out, note=T("Markdown: opens in the editor, GitHub and any wiki"
                                               " | Markdown: يفتح في المحرر وعلى GitHub وأي wiki"))


class LogsTabsPanel(QWidget):
    """The Logs tool: flat sub-tabs, no trees."""

    def __init__(self, which=shutil.which, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.files = LogPanel()
        self.journal = JournalPage(which)
        self.stats = StatsPage()
        self.incidents = IncidentsPage()
        self.tabs.addTab(self.files, T("Files | ملفات"))
        self.tabs.addTab(self.journal, T("journalctl | سجل النظام"))
        self.tabs.addTab(self.stats, T("Stats | إحصائيات"))
        self.tabs.addTab(self.incidents, T("Incidents | المشكلات"))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self.__dict__.get("files") or object.__getattribute__(self, "files"), name)
