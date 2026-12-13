"""Row 16: no destructive statement runs without its inverse being recorded first.

A drop in DB Studio is only safe if the app can put the object back. The journal is written by
hand at each call site, and a call site added later forgets it silently: the drop still works,
the way back is missing, and nobody notices until the day it matters. So this walks the source
and fails on a destructive statement that has no recording call beside it.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

# statements that destroy something
DESTRUCTIVE = re.compile(
    r"[\"']\s*(DROP\s+(VIEW|PROCEDURE|FUNCTION|EVENT|SEQUENCE|TYPE|INDEX|TABLE)"
    r"|TRUNCATE\s+TABLE"
    r"|ALTER\s+TABLE\s+[^\s\"']+\s+DROP\s+COLUMN)", re.I)

# a call that records the way back
RECORDS = ("_record_drop", "capture(", "run_destructive", "Journal(", "UNDO_LOG.append")

# a destructive statement that cannot be undone, with the reason it cannot
IRREVERSIBLE = {
    "KILL ": "a killed session cannot be restarted: the work in it is gone by definition",
}

FILES = sorted(f for f in os.listdir(SRC) if f.startswith("db") and f.endswith(".py"))


def lines_of(path):
    with open(os.path.join(SRC, path), encoding="utf-8") as fh:
        return fh.readlines()


unrecorded = []
seen = 0
for name in FILES:
    lines = lines_of(name)
    for i, line in enumerate(lines):
        if not DESTRUCTIVE.search(line):
            continue
        seen += 1
        near = "".join(lines[max(0, i - 12):i + 3])
        if any(r in near for r in RECORDS):
            continue
        if any(k in line.upper() for k in IRREVERSIBLE):
            continue
        unrecorded.append((name, i + 1, line.strip()[:90]))

print("destructive statements found: %d in %d files" % (seen, len(FILES)))
for name, ln, text in unrecorded:
    print("  UNRECORDED %s:%d  %s" % (name, ln, text))
print("unrecorded: %d of %d" % (len(unrecorded), seen))
sys.exit(1 if unrecorded else 0)
