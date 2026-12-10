"""The note panel's keys, and the ones a person has changed.

The panel ships with a key per action. This module is the only place that decides
which key wins, so a changed key cannot silently steal another action's key: a
clash is reported and the action keeps the key it had.
"""
import json
import os


def load(path):
    """The saved changes, ignoring anything that is not a key string."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v.strip() for k, v in data.items() if isinstance(v, str) and v.strip()}


def save(path, overrides):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dict(sorted(overrides.items())), fh, ensure_ascii=False, indent=1)
    return path


def merge(base, overrides):
    """Apply the changes to the shipped list.

    base is [(seq, name, button)]; overrides is {name: seq}. Returns
    (rows, problems) where a problem is (name, other_name, seq) for a key that is
    already another action's. A change that would take a key someone else answers
    to is refused and that action keeps the key it shipped with: one key doing two
    things is worse than a change not happening."""
    effective = {name: seq for seq, name, _b in base}
    problems = []
    for seq, name, _b in base:
        want = (overrides.get(name) or "").strip()
        if not want or want == seq:
            continue
        owner = [other for other, key in effective.items() if key == want and other != name]
        if owner:
            problems.append((name, owner[0], want))
            continue
        effective[name] = want
    rows = [(effective[name], name, btn) for _seq, name, btn in base]
    seen = set()
    for key, name, _b in rows:
        if key in seen:
            problems.append((name, "", key))
        seen.add(key)
    return rows, problems
