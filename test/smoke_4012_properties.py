#!/usr/bin/env python3
"""Note properties edited as a table: the header changes, the note does not.

Row 39 / Obsidian's properties editor. Measured on the text itself: key order is
kept, a key set to None disappears, a new key lands at the end, comment lines in the
header survive, and the body comes back byte for byte. The body check is proven able
to fail on a rewrite that drops the body, so it is not a check that always passes.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode.mdvault import parse_properties, set_properties, split_frontmatter

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


NOTE = """---
title: خطة الشهر
status: draft
# ملاحظة كتبتها بنفسي
tags: [a, b]
draft: true
---

# خطة الشهر

سطر أول
سطر تاني
"""

head, body = split_frontmatter(NOTE)
ck(body == "\n# خطة الشهر\n\nسطر أول\nسطر تاني\n", "the body starts after the closing --- exactly")

new = set_properties(NOTE, {"title": "خطة الشهر", "status": None, "tags": ["a", "b"],
                            "draft": True, "owner": "زياد"})
nh, nb = split_frontmatter(new)
ck(nb == body, "the body comes back byte for byte")
ck("status:" not in nh, "a key set to None is gone")
ck("title: خطة الشهر" in nh, "a key that stayed keeps its value")
keys = [l.split(":", 1)[0] for l in nh.splitlines() if ":" in l and not l.startswith("#")]
ck(keys == ["title", "tags", "draft", "owner"],
   "order kept, new key at the end: %r" % (keys,))
ck("# ملاحظة كتبتها بنفسي" in nh, "a comment line in the header survives")
ck(nh.splitlines()[0].startswith("#"), "the comment is not swallowed into a key line: %r" % (nh.splitlines()[0],))

back = parse_properties(new)
ck(back["tags"] == ["a", "b"], "a list reads back as a list")
ck(back["draft"] is True, "true reads back as a boolean")
ck(back["owner"] == "زياد", "the new key reads back")

plain = set_properties("نص من غير هيدر", {"k": "v"})
ck(plain.startswith("---\nk: v\n---\n"), "a note with no header gets one: %r" % (plain[:20],))
ck(plain.count("---") == 2, "and exactly one header, not two")
ck(split_frontmatter(plain)[1] == "نص من غير هيدر", "and its text is still the text")

empty = set_properties("---\na: 1\n---\n\nنص", {"a": None})
ck(split_frontmatter(empty)[1] == "نص", "removing the last key keeps the note")
ck(parse_properties(empty) == {}, "and leaves no header at all, not a broken one")
ck(split_frontmatter(empty)[0] == "", "an emptied header is not left behind as --- ---")

# the body check can go red: a rewrite that forgets the body must fail it
naive = "---\ntitle: خطة الشهر\n---\n"
ck(split_frontmatter(naive)[1] != body, "a header-only rewrite is caught by the body check")

# idempotent: writing the same properties twice changes nothing the second time
twice = set_properties(new, parse_properties(new))
ck(twice == new, "saving the same values again writes the same file")

if fails:
    print("smoke_4012_properties: %d checks, %d failed" % (checks, len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("smoke_4012_properties: %d checks, all green" % checks)
