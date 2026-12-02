"""Crash recovery (3.49): hot-exit backups of unsaved editor buffers.

While you edit, a debounced copy of every modified file-backed buffer goes to
~/.cache/z-code/recovery/. A clean exit (save, intentional close, or quit)
removes the backup; a crash or kill leaves it behind. On the next start the
app offers to restore whatever was left - VS Code's "hot exit", done with
plain files and no database.
"""
import hashlib
import json
import os
import time

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), ".cache", "z-code", "recovery")


def tighten_private(path, is_dir=False):
    """3.49.1: recovery backups copy buffers verbatim (.env, configs, keys),
    so they must be owner-only no matter the umask. Dir 0700, files 0600."""
    try:
        os.chmod(path, 0o700 if is_dir else 0o600)
    except OSError:
        pass


def _write_private(path, text, binary=False):
    """Write owner-only from creation (no umask window)."""
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb" if binary else "w", encoding=None if binary else "utf-8") as f:
        f.write(text)
    tighten_private(path)


class RecoveryStore:
    def __init__(self, root=None):
        self.root = root or DEFAULT_DIR
        os.makedirs(self.root, mode=0o700, exist_ok=True)
        self._tighten_all()

    def _tighten_all(self):
        """Fix modes on anything an older version left behind (upgrade path)."""
        tighten_private(self.root, is_dir=True)
        tighten_private(os.path.dirname(self.root), is_dir=True)
        try:
            names = os.listdir(self.root)
        except OSError:
            return
        for name in names:
            p = os.path.join(self.root, name)
            if os.path.isfile(p):
                tighten_private(p)

    def _key(self, path):
        return hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()

    def save(self, path, text, cursor_line=0):
        key = self._key(path)
        tmp = os.path.join(self.root, key + ".tmp")
        _write_private(tmp, text)
        os.replace(tmp, os.path.join(self.root, key + ".bak"))  # atomic: no torn backups
        tighten_private(os.path.join(self.root, key + ".bak"))
        _write_private(os.path.join(self.root, key + ".json"),
                       json.dumps({"path": os.path.abspath(path), "cursor": cursor_line,
                                   "ts": time.time()}))

    def clear(self, path):
        key = self._key(path)
        for ext in (".bak", ".json", ".tmp"):
            try:
                os.unlink(os.path.join(self.root, key + ext))
            except OSError:
                pass

    def clear_all(self):
        for name in os.listdir(self.root):
            if name.endswith((".bak", ".json", ".tmp")):
                try:
                    os.unlink(os.path.join(self.root, name))
                except OSError:
                    pass

    def backups(self):
        """Leftover backups, oldest first. Only present after an unclean exit."""
        out = []
        for name in sorted(os.listdir(self.root)):
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(self.root, name), encoding="utf-8") as f:
                    meta = json.load(f)
                bak = os.path.join(self.root, name[:-5] + ".bak")
                if os.path.exists(bak) and meta.get("path"):
                    meta["backup"] = bak
                    out.append(meta)
            except (OSError, ValueError):
                continue
        out.sort(key=lambda m: m.get("ts", 0))
        return out
