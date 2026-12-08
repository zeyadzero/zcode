"""Local history (3.52): every save keeps a private snapshot of the file.

VS Code's Timeline, done with plain files: on each successful save the new
content goes to ~/.cache/z-code/history/<sha1>/<timestamp>.snap, so any past
saved state can be viewed, diffed against the current buffer, or restored.

Privacy (same rule as 3.49.1 recovery): snapshots copy file contents verbatim,
so the directory is 0700 and every file 0600 from creation, umask-proof.
"""
import hashlib
import os
import time

from .recovery import tighten_private, _write_private

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), ".cache", "z-code", "history")
KEEP_PER_FILE = 30


class HistoryStore:
    def __init__(self, root=None, keep=KEEP_PER_FILE):
        self.root = root or DEFAULT_DIR
        self.keep = keep
        os.makedirs(self.root, mode=0o700, exist_ok=True)
        tighten_private(self.root, is_dir=True)
        tighten_private(os.path.dirname(self.root), is_dir=True)

    def _dir(self, path):
        return os.path.join(self.root, hashlib.sha1(
            os.path.abspath(path).encode("utf-8")).hexdigest())

    def snapshot(self, path, text, now=None):
        """Store one saved state. Identical back-to-back saves are not stored."""
        d = self._dir(path)
        os.makedirs(d, mode=0o700, exist_ok=True)
        tighten_private(d, is_dir=True)
        entries = self.entries(path)
        if entries:
            try:
                with open(entries[-1][1], encoding="utf-8") as f:
                    if f.read() == text:
                        return entries[-1][1]  # nothing changed since the last snapshot
            except OSError:
                pass
        ts = now if now is not None else time.time()
        # Every saved state is kept, including two inside the same second: the
        # texts differ, so losing one would lose a version. The dialog tells two
        # entries from the same second apart instead (entry_labels below).
        # Two saves can land on the very same instant (a clock held still, or two
        # writes inside one tick). The name is the time, so the second one would
        # overwrite the first and a version would vanish. Step forward by a
        # millionth until the name is free: still the same second in the list.
        name = os.path.join(d, "%020.6f.snap" % ts)
        while os.path.exists(name):
            ts += 0.000001
            name = os.path.join(d, "%020.6f.snap" % ts)
        _write_private(name, text)
        # prune oldest beyond the cap
        entries = self.entries(path)
        for _ts, p in entries[:-self.keep]:
            try:
                os.unlink(p)
            except OSError:
                pass
        return name

    def entries(self, path):
        """[(ts, file)] oldest first."""
        d = self._dir(path)
        try:
            names = sorted(n for n in os.listdir(d) if n.endswith(".snap"))
        except OSError:
            return []
        out = []
        for n in names:
            try:
                out.append((float(n[:-5]), os.path.join(d, n)))
            except ValueError:
                continue
        return out

    @staticmethod
    def read(file):
        with open(file, encoding="utf-8") as f:
            return f.read()
