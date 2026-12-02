"""Live linting as you type. Uses external tools when present
(shellcheck / yamllint / hadolint), built-in checks otherwise.
Runs in a QThread; never blocks the UI."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from PyQt5.QtCore import QThread, pyqtSignal

GCC_RE = re.compile(r"^([^:]+):(\d+):(\d+):\s*(?:error|warning|note)?:?\s*(.*)$")
PYC_RE = re.compile(r"line (\d+)")


def _run(cmd, timeout=10):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout + p.stderr
    except Exception:
        return ""


def lint_text(lang, text, file_path=None):
    """Return [(line0, col0, length, msg)] for the given source text."""
    from . import configfmt
    kind = configfmt.detect(file_path, text)
    if kind:
        # real config formats own their linting (incl. YAML syntax for the yaml ones)
        return configfmt.validate(kind, text)
    rows = []
    if lang in ("bash", "dockerfile"):
        if lang == "bash" and shutil.which("shellcheck"):
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run(["shellcheck", "-f", "gcc", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = GCC_RE.match(line)
                if m:
                    rows.append((int(m.group(2)) - 1, int(m.group(3)) - 1, 1, m.group(4)))
            return rows
        if lang == "dockerfile" and shutil.which("hadolint"):
            with tempfile.NamedTemporaryFile("w", suffix="Dockerfile", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run(["hadolint", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = re.match(r"^[^:]+:(\d+)\s+\S+\s+(.*)$", line)
                if m:
                    rows.append((int(m.group(1)) - 1, 0, 1, m.group(2)))
            return rows
        # fallback: bash -n on a temp file
        if lang == "bash":
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(text)
                tmp = f.name
            out = _run(["bash", "-n", tmp])
            os.unlink(tmp)
            for line in out.splitlines():
                m = PYC_RE.search(line)
                if m:
                    rows.append((int(m.group(1)) - 1, 0, 1, line.strip()))
    elif lang == "python":
        try:
            compile(text, file_path or "<editor>", "exec")
        except SyntaxError as ex:
            ln = (ex.lineno or 1) - 1
            col = (ex.offset or 1) - 1
            rows.append((ln, col, max(1, (ex.end_offset or 1) - (ex.offset or 1)), ex.msg))
    elif lang == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as ex:
            rows.append((ex.lineno - 1, ex.colno - 1, 1, ex.msg))
    elif lang == "yaml":
        try:
            import yaml
            yaml.safe_load(text)
        except ImportError:
            pass
        except Exception as ex:
            mark = getattr(ex, "problem_mark", None)
            if mark is not None:
                rows.append((mark.line, mark.column, 1, getattr(ex, "problem", str(ex))))
    elif lang in ("cpp", "c") and shutil.which("g++"):
        with tempfile.NamedTemporaryFile("w", suffix=".cpp", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["g++", "-fsyntax-only", tmp])
        os.unlink(tmp)
        for line in out.splitlines():
            m = re.match(r"^[^:]+:(\d+):(\d+):\s*(error|warning):\s*(.*)$", line)
            if m:
                rows.append((int(m.group(1)) - 1, int(m.group(2)) - 1, 1, m.group(4)))
    elif lang in ("js", "ts") and shutil.which("node"):
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["node", "--check", tmp])
        os.unlink(tmp)
        cur = None
        for line in out.splitlines():
            m = re.match(r"^\S+:(\d+)$", line.strip())
            if m:
                cur = int(m.group(1)) - 1
            sm = re.match(r"^(\w*Error):\s*(.*)$", line.strip())
            if sm and cur is not None:
                rows.append((cur, 0, 1, sm.group(1) + ": " + sm.group(2)))
                cur = None
    elif lang == "go" and shutil.which("gofmt"):
        with tempfile.NamedTemporaryFile("w", suffix=".go", delete=False) as f:
            f.write(text)
            tmp = f.name
        out = _run(["gofmt", "-e", tmp])
        os.unlink(tmp)
        seen = set()
        rxg = re.compile(r"^" + re.escape(tmp) + r":(\d+):(\d+):\s*(.*)$")
        for line in out.splitlines():
            m = rxg.match(line)
            if m:
                key = (m.group(1), m.group(3))
                if key in seen:
                    continue
                seen.add(key)
                rows.append((int(m.group(1)) - 1, int(m.group(2)) - 1, 1, m.group(3)))


    return rows[:50]


class LintWorker(QThread):
    done = pyqtSignal(object, list)   # editor token, rows

    def __init__(self, token, lang, text, file_path, parent=None):
        super().__init__(parent)
        self.token = token
        self.lang = lang
        self.text = text
        self.file_path = file_path

    def run(self):
        self.done.emit(self.token, lint_text(self.lang, self.text, self.file_path))
