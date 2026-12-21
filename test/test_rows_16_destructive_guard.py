"""Row 16: no destructive statement runs without its inverse being recorded first.

A drop in DB Studio is only safe if the app can put the object back. The journal is written by
hand at each call site, and a call site added later forgets it silently: the drop still works,
the way back is missing, and nobody notices until the day it matters.

This walks the source for the gate itself - every dbundo.run() / dbundo.claim() call whose SQL
destroys something - and asks whether the function around it recorded a journal line first. It
measures execution, not text: the first version matched any string that looked like a DROP and
counted 26 of 28 as unrecorded, almost all of them false (dbmigrate.py returns those very
statements as the inverse, dbclient.py lists keywords, dbstudio.py writes a script to disk, and
two dbtabledesign.py hits are confirmation text). A guard that cries wolf is a guard people learn
to ignore.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

# the gate: the only two ways a destructive statement reaches the server
GATE = re.compile(r"dbundo\.(run|claim)\s*\(")

# what makes a statement destructive
DESTRUCTIVE = re.compile(
    r"DROP\s+(VIEW|PROCEDURE|FUNCTION|EVENT|SEQUENCE|TYPE|INDEX|TABLE)"
    r"|TRUNCATE\s+TABLE"
    r"|ALTER\s+TABLE\s+[^\s\"']+\s+DROP\s+COLUMN", re.I)

# a call that records the way back, in the same function before the gate
RECORDS = ("_journal(", "_record_drop(", "_record_irreversible(", "record_then_run(",
           "UNDO_LOG.append")

# a destructive statement that cannot be undone, with the reason it cannot
IRREVERSIBLE = {
    "KILL ": "a killed session cannot be restarted: the work in it is gone by definition",
}

FILES = sorted(f for f in os.listdir(SRC) if f.startswith("db") and f.endswith(".py"))


def call_text(lines, i):
    """The whole call, from the opening line until its parentheses balance."""
    text = ""
    depth = 0
    for j in range(i, min(len(lines), i + 12)):
        text += lines[j]
        depth += lines[j].count("(") - lines[j].count(")")
        if depth <= 0:
            break
    return text


def enclosing_def(lines, i):
    """The index of the def line that holds line i, or 0."""
    indent = len(lines[i]) - len(lines[i].lstrip())
    for j in range(i, -1, -1):
        s = lines[j]
        if not s.strip():
            continue
        ind = len(s) - len(s.lstrip())
        if ind < indent and s.lstrip().startswith(("def ", "async def ")):
            return j
        if ind == 0 and s.lstrip().startswith(("def ", "async def ")):
            return j
    return 0


sites, unrecorded = 0, []
for name in FILES:
    with open(os.path.join(SRC, name), encoding="utf-8") as fh:
        lines = fh.readlines()
    for i, line in enumerate(lines):
        if not GATE.search(line) or line.lstrip().startswith("#"):
            continue
        call = call_text(lines, i)
        start = enclosing_def(lines, i)
        body = "".join(lines[start:i + 1])
        # the statement is often built in a variable above the call (drop_index does), so the
        # destructive test reads the whole function up to the gate, not only the call's arguments
        if not DESTRUCTIVE.search(body):
            continue
        sites += 1
        before = "".join(lines[start:i])
        if any(r in before for r in RECORDS):
            continue
        if any(k in call.upper() for k in IRREVERSIBLE):
            continue
        unrecorded.append((name, i + 1, " ".join(call.split())[:100]))

print("destructive statements that reach the gate: %d" % sites)
for name, ln, text in unrecorded:
    print("  UNRECORDED %s:%d  %s" % (name, ln, text))
print("unrecorded: %d of %d" % (len(unrecorded), sites))
sys.exit(1 if unrecorded else 0)
