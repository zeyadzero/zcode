"""A row of columns in a note, kept beside the library and never inside the note.

Same rule as the toggles (main's decision, 10 Dec 05:12): the notes are the user's
markdown files, another editor has to open them and read them exactly as they are,
and nothing new may touch their shape. So a row of columns is a view fact, kept in
<library>/.zcode/page-cols.json, keyed by note path and by the text of the line the
row starts on.

A column is a block: a run of lines with no blank line inside it, which is what the
file already means by a block. The row is therefore "this block and the n-1 blocks
after it, side by side". Outside Z Code those blocks read one under another, which
is the honest cost of keeping the file plain.
"""
import io
import json
import os

DIR = ".zcode"
FILE = "page-cols.json"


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


def groups_for(data, rel):
    """The rows recorded for one note, in the order they were written."""
    rows = data.get(rel) or []
    out = []
    for g in rows:
        if isinstance(g, dict) and g.get("at"):
            try:
                n = int(g.get("n") or 0)
            except (TypeError, ValueError):
                continue
            if n >= 2:
                out.append({"at": g["at"], "n": n})
    return out


def set_group(data, rel, at, n):
    """Record a row of `n` columns starting on the line whose text is `at`."""
    rows = [g for g in (data.get(rel) or []) if isinstance(g, dict)]
    rows = [g for g in rows if g.get("at") != at]
    rows.append({"at": at, "n": int(n)})
    data[rel] = rows
    return data


def drop_group(data, rel, at):
    rows = [g for g in (data.get(rel) or []) if isinstance(g, dict) and g.get("at") != at]
    if rows:
        data[rel] = rows
    else:
        data.pop(rel, None)
    return data
