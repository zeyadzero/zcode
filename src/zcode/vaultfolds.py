"""Fold state for toggles, kept beside the library and never inside the note.

The notes are the user's markdown files: another editor has to be able to open them
and read them exactly as they are. So the only thing stored here is which toggles
are closed, in <library>/.zcode/page-folds.json, keyed by note path and by the
toggle line's own text. Outside Z Code a toggle reads expanded, which is the honest
cost of keeping the file plain (main's decision, 10 Dec 05:12).
"""
import io
import json
import os

DIR = ".zcode"
FILE = "page-folds.json"


def path_for(root):
    return os.path.join(root, DIR, FILE)


def load(root):
    p = path_for(root)
    try:
        with io.open(p, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (IOError, ValueError):
        return {}


def save(root, data):
    p = path_for(root)
    d = os.path.dirname(p)
    if not os.path.isdir(d):
        os.makedirs(d)
    with io.open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    return p


def closed_for(data, rel):
    return set(data.get(rel) or [])


def set_closed(data, rel, key, closed):
    keys = set(data.get(rel) or [])
    if closed:
        keys.add(key)
    else:
        keys.discard(key)
    if keys:
        data[rel] = sorted(keys)
    else:
        data.pop(rel, None)
    return data
