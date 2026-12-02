"""Git helpers for gutter marks, diff view and branch UI. Pure subprocess, guarded."""
import os
import re
import subprocess
from PyQt5.QtCore import QThread, pyqtSignal

HUNK_RE = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _run(args, cwd, timeout=4):
    try:
        p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True,
                           text=True, timeout=timeout)
        return p.stdout, p.returncode
    except Exception:
        return "", 1


def is_repo(cwd):
    _, code = _run(["rev-parse", "--is-inside-work-tree"], cwd)
    return code == 0


def repo_root(path):
    cwd = path if os.path.isdir(path) else os.path.dirname(path)
    out, code = _run(["rev-parse", "--show-toplevel"], cwd)
    return out.strip() if code == 0 else None


def file_diff(path):
    """Unified diff of one file vs index/HEAD (unstaged + staged fallback)."""
    out, code = _run(["diff", "HEAD", "--", path], os.path.dirname(path) or ".")
    if not out.strip():
        out, _ = _run(["diff", "--", path], os.path.dirname(path) or ".")
    return out


def gutter_marks(path):
    """(added, modified, deleted) as sets of 0-based line numbers, from git diff -U0."""
    out, code = _run(["diff", "-U0", "--", path], os.path.dirname(path) or ".")
    if code != 0 or not out:
        return set(), set(), set()
    added, modified, deleted = set(), set(), set()
    for line in out.splitlines():
        m = HUNK_RE.match(line)
        if not m:
            continue
        old_n = int(m.group(2) or "1")
        new_start = int(m.group(3))
        new_n = int(m.group(4) or "1")
        if new_n == 0:  # pure deletion: mark the line above
            deleted.add(max(new_start - 1, 0))
        elif old_n == 0:
            for i in range(new_start - 1, new_start - 1 + new_n):
                added.add(i)
        else:
            for i in range(new_start - 1, new_start - 1 + new_n):
                modified.add(i)
    return added, modified, deleted


def branches(cwd):
    out, code = _run(["branch", "--format=%(refname:short) %(HEAD)"], cwd)
    cur, names = "", []
    for line in out.splitlines():
        parts = line.split()
        if not parts:
            continue
        names.append(parts[0])
        if len(parts) > 1 and parts[1] == "*":
            cur = parts[0]
    return cur, names


class GutterWorker(QThread):
    """Computes gutter marks off the UI thread."""
    done = pyqtSignal(object, object, object, object)  # editor, added, modified, deleted

    def __init__(self, editor, path, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.path = path

    def run(self):
        a, m, d = gutter_marks(self.path)
        self.done.emit(self.editor, a, m, d)
