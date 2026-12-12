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
PAIR = re.compile(r'"([^"|]{2,60})\s\|\s([^"]{2,80})"')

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
        for en, ar in PAIR.findall(line):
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
total_pairs = sum(len(v) for v in by_en.values())
print("distinct English sides: %d | pair lines: %d" % (len(by_en), total_pairs))
print("English sides with more than one Arabic rendering: %d" % len(multi))
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 12
for en in sorted(multi)[:limit]:
    variants = multi[en]
    print("  %-28s %s" % (en, "  vs  ".join("%s (%d×)" % (a, len(l)) for a, l in variants.items())))
print("RESULT: %d terms carry two renderings" % len(multi))
sys.exit(1 if multi else 0)
