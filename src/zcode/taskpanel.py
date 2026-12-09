"""Task and test runner (3.54).

Detects real tasks from the project on disk: package.json scripts, Makefile
targets, .zcode/tasks.json (user-defined), plus test commands for the
toolchains whose marker files are present (pytest/unittest, cargo, go,
npm test). Tasks run as real processes off the UI thread (QProcess) with
live output and an exit code. Nothing is simulated or stored beyond the
user's own tasks.json.
"""
import json
import os
import re
import shutil

from PyQt5.QtCore import Qt, QProcess
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QPlainTextEdit,
)
from .i18n import T

_MAKE_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.\-/]*)\s*:(?!=)")


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def makefile_targets(text):
    out = []
    for line in text.splitlines():
        m = _MAKE_RE.match(line)
        if m and not m.group(1).startswith(".") and m.group(1) not in out:
            out.append(m.group(1))
    return out


def detect_tasks(root):
    """-> list of dicts {source, name, cmd, kind} where kind is task|test."""
    tasks = []
    if not root or not os.path.isdir(root):
        return tasks
    # user-defined
    raw = _read(os.path.join(root, ".zcode", "tasks.json"))
    if raw:
        try:
            for t in json.loads(raw).get("tasks", []):
                if t.get("name") and t.get("command"):
                    tasks.append({"source": "tasks.json", "name": t["name"],
                                  "cmd": t["command"],
                                  "kind": "test" if t.get("test") else "task"})
        except (ValueError, AttributeError):
            pass
    # npm
    raw = _read(os.path.join(root, "package.json"))
    if raw:
        try:
            for name in (json.loads(raw).get("scripts") or {}):
                tasks.append({"source": "npm", "name": name,
                              "cmd": "npm run %s" % name,
                              "kind": "test" if name.startswith("test") else "task"})
        except (ValueError, AttributeError):
            pass
    # make
    for mk in ("Makefile", "makefile", "GNUmakefile"):
        raw = _read(os.path.join(root, mk))
        if raw is not None:
            for t in makefile_targets(raw):
                tasks.append({"source": "make", "name": t, "cmd": "make %s" % t,
                              "kind": "test" if t.startswith("test") or t == "check" else "task"})
            break
    # test commands by marker file
    has = lambda *n: any(os.path.exists(os.path.join(root, x)) for x in n)
    if has("pytest.ini", "pyproject.toml", "setup.py", "setup.cfg", "tox.ini", "tests", "test"):
        cmd = "python3 -m pytest -q" if _have_module("pytest") else "python3 -m unittest discover -v"
        tasks.append({"source": "python", "name": "tests", "cmd": cmd, "kind": "test"})
    if has("Cargo.toml"):
        tasks.append({"source": "cargo", "name": "test", "cmd": "cargo test", "kind": "test"})
        tasks.append({"source": "cargo", "name": "build", "cmd": "cargo build", "kind": "task"})
    if has("go.mod"):
        tasks.append({"source": "go", "name": "test", "cmd": "go test ./...", "kind": "test"})
        tasks.append({"source": "go", "name": "build", "cmd": "go build ./...", "kind": "task"})
    return tasks


def _have_module(name):
    import importlib.util
    return importlib.util.find_spec(name) is not None


def summarize(output, code):
    """One honest line from a run's exit code and output (pytest/unittest/go/cargo)."""
    tail = [l for l in output.strip().splitlines() if l.strip()][-8:]
    for l in reversed(tail):
        if re.search(r"\d+ (passed|failed|error)", l) or l.startswith(("OK", "FAILED", "test result:", "ok ", "FAIL", "PASS")) \
                or re.match(r"Ran \d+ test", l):
            return l.strip()[:120]
    return "exit %d" % code


class TaskPanel(QWidget):
    def __init__(self, mainwindow):
        super().__init__()
        self.mw = mainwindow
        self.proc = None
        self._out = []
        self._tasks = []
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.refresh_btn = QPushButton("refresh | تحديث")
        self.refresh_btn.clicked.connect(self.refresh)
        self.run_btn = QPushButton("run | تشغيل")
        self.run_btn.setObjectName("accent")
        self.run_btn.clicked.connect(self.run_selected)
        self.tests_btn = QPushButton("run all tests | تشغيل كل الاختبارات")
        self.tests_btn.clicked.connect(self.run_tests)
        self.stop_btn = QPushButton("stop | إيقاف")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop)
        for b in (self.refresh_btn, self.run_btn, self.tests_btn, self.stop_btn):
            row.addWidget(b)
        row.addStretch(1)
        self.status = QLabel("")
        row.addWidget(self.status)
        lay.addLayout(row)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _i: self.run_selected())
        self.list.setMinimumHeight(130)
        lay.addWidget(self.list, 1)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(5000)
        lay.addWidget(self.output, 2)
        self.refresh()

    def _root(self):
        return getattr(self.mw.explorer, "root_path", None)

    def refresh(self):
        self._tasks = detect_tasks(self._root())
        self.list.clear()
        for t in self._tasks:
            it = QListWidgetItem("[%s] %s   -   %s" % (t["source"], t["name"], t["cmd"]))
            it.setData(Qt.UserRole, t)
            self.list.addItem(it)
        if not self._tasks:
            self.list.addItem(T("No tasks found. Open a folder with package.json, a Makefile, tests, or .zcode/tasks.json | "
                                "لا توجد مهام. افتح مجلدًا يحتوي package.json أو Makefile أو اختبارات أو .zcode/tasks.json"))
        self.run_btn.setEnabled(bool(self._tasks))
        self.tests_btn.setEnabled(any(t["kind"] == "test" for t in self._tasks))

    def run_selected(self):
        it = self.list.currentItem()
        t = it.data(Qt.UserRole) if it else None
        if t:
            self.run_task(t)

    def run_tests(self):
        tests = [t for t in self._tasks if t["kind"] == "test"]
        if tests:
            self.run_task(tests[0])

    def run_task(self, t):
        if self.proc is not None:
            self.status.setText(T("a task is already running | توجد مهمة قيد التشغيل"))
            return
        root = self._root()
        self._out = []
        self.output.setPlainText("$ %s\n" % t["cmd"])
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.setWorkingDirectory(root)
        p.readyReadStandardOutput.connect(self._read)
        p.finished.connect(lambda code, _s, t=t: self._done(t, code))
        p.errorOccurred.connect(lambda _e: self._failed_start(t))
        self.proc = p
        self.stop_btn.setEnabled(True)
        self.status.setText(T("running... | جارٍ التشغيل..."))
        p.start("bash", ["-c", t["cmd"]])

    def _read(self):
        if self.proc is None:
            return
        txt = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._out.append(txt)
        self.output.moveCursor(self.output.textCursor().End)
        self.output.insertPlainText(txt)

    def _failed_start(self, t):
        if self.proc is not None and self.proc.state() == QProcess.NotRunning and not self._out:
            self.status.setText(T("could not start | تعذّر البدء"))

    def _done(self, t, code):
        text = "".join(self._out)
        self.proc = None
        self.stop_btn.setEnabled(False)
        mark = T("OK | موافق") if code == 0 else T("FAILED | فشل")
        self.status.setText("%s - %s" % (mark, summarize(text, code)))
        self.last_result = (t["name"], code, summarize(text, code))

    def stop(self):
        if self.proc is not None:
            self.proc.terminate()
