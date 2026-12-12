"""Row 206: one Arabic rendering per English term.

Two different Arabic words for the same English word is a translation defect the reader feels
before they can name it: the same button reads differently on two panels. This lists every
English side that carries more than one Arabic side, and the file/line of each.
"""
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")
PAIR = re.compile(r'"([^"|]{2,60})\s*\|\s*([^"]{2,80})"')

by_en = defaultdict(lambda: defaultdict(list))
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        continue
    for i, line in enumerate(text.splitlines(), 1):
        for _m in PAIR.finditer(line):
            # a pair that starts after a "#" on the same line is an example in a comment,
            # not a string the app shows: counting it invents a second rendering for a term
            # nobody translates (langregistry's "# \"English | عربي\"" did exactly that).
            if "#" in line[: _m.start()]:
                continue
            en, ar = _m.group(1), _m.group(2)
            en = en.strip()
            ar = ar.strip()
            # a "|" inside either side is not a pair boundary: those lines are format
            # strings with several placeholders, and counting them invents duplicates
            if "|" in en or "|" in ar:
                continue
            if not en or not ar or not re.search(r"[\u0600-\u06FF]", ar):
                continue
            by_en[en][ar].append("%s:%d" % (name, i))

multi = {en: v for en, v in by_en.items() if len(v) > 1}


def _bare(ar):
    """The word without the two things that carry a ROLE, not a meaning: a leading
    «ال» (a label) and a trailing colon (a field name). Two renderings that differ
    only by those are a button next to a label, which the rules ask for, not a defect."""
    a = ar.strip().rstrip(":：").strip()
    return a[2:].strip() if a.startswith("ال") else a


# The gate counts a violation, not a distance: same English, same role, two Arabic
# words. A term whose renderings differ only by «ال» or a colon is a button beside a
# label - the rules in the glossary ask for exactly that - so it is reported apart and
# does not fail the gate.
role_pairs = {en: v for en, v in multi.items() if len({_bare(a) for a in v}) == 1}
multi = {en: v for en, v in multi.items() if en not in role_pairs}
total_pairs = sum(len(v) for v in by_en.values())
print("distinct English sides: %d | pair lines: %d" % (len(by_en), total_pairs))
print("English sides with two renderings: %d | violations (same role, two words): %d"
      " | role pairs (button vs label, allowed): %d"
      % (len(multi) + len(role_pairs), len(multi), len(role_pairs)))
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 12
for en in sorted(multi)[:limit]:
    variants = multi[en]
    print("  %-28s %s" % (en, "  vs  ".join("%s (%d×)" % (a, len(l)) for a, l in variants.items())))
print("RESULT: %d violations (the gate) | %d role pairs, allowed and listed in docs/glossary-ar.md"
      % (len(multi), len(role_pairs)))
sys.exit(1 if multi else 0)
