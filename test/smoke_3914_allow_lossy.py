# -*- coding: utf-8 -*-
"""Row 218: an allowlisted pair must not drop the words it excuses.

A pair on tools/i18n_allow.txt is excused because its Latin side is a product,
protocol or format name. That excuse is only honest when the Latin side is the
same name the key carries: "#Quadlet (systemd)|Quadlet" was excused by the entry
"Quadlet" while the Arabic reader lost "(systemd)" - the pair looked like a name
and was really a shortened label.

So: every parenthetical in the key of an allowlisted pair has to appear in its
Latin side. This is the check that would have caught the two pairs the row-218
review found, and it keeps catching the next one.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import i18n_audit as A

fails = []
PAREN = re.compile(r"\(([^()]*)\)")


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


allow = A.load_allow()
pairs = A.scan_pairs(os.path.join(A.DATA, "devops_command.json")) + \
    A.scan_pairs(os.path.join(A.DATA, "devops_command_ui.json"))
allowed = [r for r in pairs
           if r["text"].split("|")[-1].strip() in allow or r["text"] in allow]
check("there are allowlisted pairs to review", len(allowed) > 0, len(allowed))
print("     allowlisted pairs checked: %d" % len(allowed))

lossy = []
for r in allowed:
    key, ar = r["text"].split("|")[0], r["text"].split("|")[-1].strip()
    for group in PAREN.findall(key):
        if group.strip() and group.strip() not in ar:
            lossy.append((r["where"], r["text"], group))
check("no allowlisted pair drops a parenthetical its key carries", not lossy,
      "%d lossy: %s" % (len(lossy), lossy[:4]))

empty = [r["text"] for r in allowed if not r["text"].split("|")[-1].strip()]
check("no allowlisted pair has an empty Latin side", not empty, empty[:4])

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
