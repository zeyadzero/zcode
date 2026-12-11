"""Row 196 -- no waw glued to a Latin word or a digit anywhere in the documents.

A «و» written straight against Latin text or a number renders as a garbled glyph in the
Arabic face, so the rule is a space after it. This sweeps every document the register and the
work log are built from and fails on any glued case, printing the file, the line and the text.

Run: python3 test/test_rows_196.py
"""
import glob
import os
import re
import sys

PAT = re.compile(r"و(?=[A-Za-z0-9])")
ROOT = "/home/sandbox/zcode/zcode-3.56.0-wip"
FILES = ["/downloads/clipnotes/REGISTER-2026-12-11.md",
         "/downloads/clipnotes/rows_work.md"] + glob.glob(os.path.join(ROOT, "docs", "*.md"))

hits = []
scanned = 0
for f in FILES:
    try:
        text = open(f, encoding="utf-8").read()
    except OSError:
        continue
    scanned += 1
    for i, line in enumerate(text.splitlines(), 1):
        for m in PAT.finditer(line):
            hits.append((os.path.basename(f), i, line[max(0, m.start() - 20):m.start() + 20]))

print("files scanned: %d | glued cases: %d" % (scanned, len(hits)))
for f, ln, txt in hits[:15]:
    print("   %s:%d  ...%s..." % (f, ln, txt))
print("ALL GREEN" if not hits else "FAILED")
sys.exit(0 if not hits else 1)
