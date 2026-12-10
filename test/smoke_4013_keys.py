#!/usr/bin/env python3
"""Changed keys: one action's key moves, and no key ends up doing two things.

Row 39 / Obsidian's shortcut editor. Measured on the list itself: an override moves
exactly one action, an empty override is ignored, a clash is reported and the second
action keeps its shipped key, and the file round-trips. The clash check is proven able
to fail by feeding it a clash it must catch.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import keys

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


BASE = [("Ctrl+S", "save", "save_btn"),
        ("Ctrl+N", "new_note", "new_btn"),
        ("Ctrl+E", "export_note", "export_btn")]

rows, probs = keys.merge(BASE, {})
ck([r[0] for r in rows] == ["Ctrl+S", "Ctrl+N", "Ctrl+E"], "no changes: every key as shipped")
ck(probs == [], "no changes: nothing to report")
ck([r[1] for r in rows] == ["save", "new_note", "export_note"], "the actions keep their order")

rows, probs = keys.merge(BASE, {"save": "Ctrl+Shift+S"})
ck(rows[0][0] == "Ctrl+Shift+S", "the changed action moved")
ck([r[0] for r in rows[1:]] == ["Ctrl+N", "Ctrl+E"], "and nothing else moved")
ck(probs == [], "a free key is not a problem")
ck(rows[0][2] == "save_btn", "the button the key prints on is kept")

rows, probs = keys.merge(BASE, {"save": "  "})
ck(rows[0][0] == "Ctrl+S", "a blank change is ignored, not applied")

rows, probs = keys.merge(BASE, {"save": "Ctrl+N"})
ck(len(probs) == 1, "a key two actions want is reported: %r" % (probs,))
ck(rows[0][0] == "Ctrl+S", "the clashing action keeps its own key")
ck(rows[1][0] == "Ctrl+N", "the action that had it keeps it")

keys_used = [r[0] for r in rows]
ck(len(keys_used) == len(set(keys_used)), "no key appears twice in the result")

tmp = os.path.join(tempfile.mkdtemp(), "sub", "shortcuts.json")
keys.save(tmp, {"save": "Ctrl+Shift+S"})
ck(keys.load(tmp) == {"save": "Ctrl+Shift+S"}, "the file reads back what was saved")
ck(os.path.isdir(os.path.dirname(tmp)), "the folder is made when it is not there")
ck(keys.load(os.path.join(tempfile.mkdtemp(), "nope.json")) == {}, "a missing file is no changes, not a crash")

with open(tmp, "w", encoding="utf-8") as fh:
    fh.write("not json")
ck(keys.load(tmp) == {}, "a broken file is no changes, not a crash")

# the clash guard can go red: a merge that ignores clashes must be caught by it
bad = [("Ctrl+S", "save", "a"), ("Ctrl+S", "new_note", "b")]
rows2, probs2 = keys.merge(bad, {})
ck(len(probs2) == 1, "two actions shipped on one key is caught too: %r" % (probs2,))

if fails:
    print("smoke_4013_keys: %d checks, %d failed" % (checks, len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("smoke_4013_keys: %d checks, all green" % checks)
