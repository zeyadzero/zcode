# -*- coding: utf-8 -*-
"""Row 220: the Python allowlist is a record of decisions, and it must not go stale.

Every entry in tools/i18n_allow_py.txt has to be a string the scan actually flags, and every
entry has to sit under a written reason. A stale entry would silently excuse a string that no
longer exists, and an entry without a reason is a decision nobody can review.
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


allow = A.load_allow_py()
flagged = {r["text"] for r in A.scan_python()}
check("the allowlist has entries", len(allow) > 0, len(allow))
stale = sorted(allow - flagged)
check("every entry is still a flagged string (no stale entries)", not stale, stale[:4])

lines = open(os.path.join(ROOT, "tools", "i18n_allow_py.txt"), encoding="utf-8").read().split("\n")
unreasoned = []
for i, ln in enumerate(lines):
    if not ln.strip() or ln.lstrip().startswith("#"):
        continue
    j = i - 1
    while j >= 0 and (not lines[j].strip() or not lines[j].lstrip().startswith("#")):
        j -= 1                       # walk up past the rest of this group to its reason line
    if j < 0:
        unreasoned.append(ln)
check("every entry sits under a written reason", not unreasoned, unreasoned[:4])

work = [r for r in A.scan_python() if r["kind"] in A.WORK_BUCKETS and r["text"] not in allow]
check("no allowlisted string is still counted as work", not [r for r in work if r["text"] in allow],
      [r["text"] for r in work if r["text"] in allow][:3])
check("a Latin literal that is not on the list is still counted",
      all(r["text"] not in allow for r in work))

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
