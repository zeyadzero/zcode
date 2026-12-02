"""Workspace sessions: reopen a project with its open files + terminal dirs as left."""
import json
import os

SESSIONS_PATH = os.path.expanduser("~/.local/share/zcode/sessions.json")


def _load_all():
    try:
        with open(SESSIONS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_session(root, open_files, active_file, terminal_dirs):
    if not root:
        return
    os.makedirs(os.path.dirname(SESSIONS_PATH), exist_ok=True)
    data = _load_all()
    data[root] = {
        "open_files": open_files,
        "active_file": active_file,
        "terminal_dirs": terminal_dirs,
    }
    try:
        with open(SESSIONS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def load_session(root):
    return _load_all().get(root)
