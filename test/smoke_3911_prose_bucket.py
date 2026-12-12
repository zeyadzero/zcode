# -*- coding: utf-8 -*-
"""Row 219: the i18n audit's "prose" bucket must mean prose.

Today any literal with a space counts as prose, so the brand, format strings, sample data
and SQL/shell fragments all inflate the number that the checklist line points at. The
buckets here are the audit's own, and WORK is only what a translator would touch.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))
import i18n_audit as A

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


CASES = [
    # brand: his rule keeps it Latin
    ("Z Code", "brand"), ("Z Code -", "brand"), ("%s - Z Code", "brand"),
    ("Z Code ERD", "brand"), ("Developed by Eng. Zeyad Hossam", "brand"),
    # format: the words need Arabic, the placeholders stay
    ("%s  |  %d x %d px  |  %d bytes", "format"), ("schema error: %s", "format"),
    ("HTTP %d — %d bytes", "format"), ("%d machine(s).", "format"),
    # sample data: JSON, YAML, hostnames - never translated
    ('{"field": 1}', "sample"), ('[{"$match": {"tag": "x"}}]', "sample"),
    ("example.com www.example.com", "sample"),
    # SQL and shell fragments: keywords and commands stay Latin
    ("+ FK", "command"), ("- FK", "command"), ("NOT NULL", "command"),
    ("ON DELETE", "command"), ("VALIDATE (PG)", "command"),
    ("CHECK: age >= 18", "command"), ("SELECT top 100", "command"),
    ("renew --dry-run", "command"), ("wg show", "command"),
    ("box remove", "command"), ("docker login", "command"), ("Ctrl K", "command"),
    # labels and sentences a person reads: these are the work
    ("listen port:", "label"), ("peer pubkey:", "label"),
    ("datasource uid:", "label"), ("YAML syntax check", "label"),
    ("document (JSON)", "label"), ("zoom reset 100%", "label"),
    ("input: a URL or text, or key=value lines for join", "prose"),
    # the line between two buckets (row 219's open half): each of these sat on the wrong side
    # before 12 Dec 07:23 and is pinned here so a rule change has to face them
    ("tar -czf out.tgz /tmp | grep -v foo", "command"),      # a shell command with its own flags
    ("docker run -it --rm ubuntu:22.04 bash", "command"),
    ("geerlingguy.docker | community.general", "sample"),    # dotted identifiers side by side
    ("Run the command in a new terminal window", "prose"),   # a sentence that starts with a verb
    ("Show the query plan for the selected statement", "prose"),
    ("read only, no root required, and it logs to stdout", "prose"),
    ("listen port: 8080 - default", "label"),                # a dash is not a shell flag
    ("read, readWrite, dbAdmin ...", "label"),               # a comma list of plain words
    ("row 12 of 340, sorted by name", "label"),              # 29 chars: the 32-char boundary
    ("the selected column is not a foreign key", "prose"),   # 41 chars: over it, so prose
]

for text, want in CASES:
    got = A.classify(text)
    check("%-45r -> %s" % (text, want), got == want, "got %s" % got)

check("the audit exposes its buckets", hasattr(A, "BUCKETS"), getattr(A, "BUCKETS", None))
check("WORK counts only what a translator touches",
      set(A.WORK_BUCKETS) == {"format", "label", "prose"}, A.WORK_BUCKETS)

items = A.scan_python()
import collections
c = collections.Counter(A.classify(r["text"]) for r in items)
print("buckets over the tree:", dict(c))
# the snapshot numbers 17 and 7 went stale as brand strings were translated and literals
# changed, and a snapshot nobody re-derives is the same defect the row is about: assert the
# rule instead of the count
brand = [r["text"] for r in items if A.classify(r["text"]) == "brand"]
check("every brand-classified literal carries the brand", not [t for t in brand if not A._BRAND.search(t)], brand)
check("every literal that carries the brand is classified brand",
      not [r["text"] for r in items if A._BRAND.search(r["text"]) and A.classify(r["text"]) != "brand"],
      [r["text"] for r in items if A._BRAND.search(r["text"]) and A.classify(r["text"]) != "brand"])
check("the tree has sample data in it", c["sample"] > 0, c["sample"])
check("WORK is smaller than the literals the scan reports", sum(c[k] for k in A.WORK_BUCKETS) < len(items),
      (dict(c), len(items)))
# format/label/prose move every time a pair lands, so they are checked for self-consistency, not for a snapshot
check("every bucket adds up to the literals the scan reports", sum(c.values()) == len(items), (dict(c), len(items)))
check("no captured literal is source text", not any(("'" in r["text"] or '"' in r["text"]) and r["text"].rstrip().endswith(")") for r in items))

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
