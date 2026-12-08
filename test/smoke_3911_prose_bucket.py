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
check("brand is 17", c["brand"] == 17, c["brand"])
check("sample is 7", c["sample"] == 7, c["sample"])
# format/label/prose move every time a pair lands, so they are checked for self-consistency, not for a snapshot
check("every bucket adds up to the literals the scan reports", sum(c.values()) == len(items), (dict(c), len(items)))
check("no captured literal is source text", not any(("'" in r["text"] or '"' in r["text"]) and r["text"].rstrip().endswith(")") for r in items))

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
