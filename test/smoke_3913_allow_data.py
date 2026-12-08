# -*- coding: utf-8 -*-
"""Row 218: the data allowlist must not go stale either.

tools/i18n_allow.txt says "nothing is added here because the audit happened to flag it".
An entry that no longer matches any flagged pair is a decision about a string that is gone,
and it should be removed rather than left to excuse a future string by accident.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import i18n_audit as A

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


allow = A.load_allow()
pairs = A.scan_pairs(os.path.join(A.DATA, "devops_command.json")) + \
    A.scan_pairs(os.path.join(A.DATA, "devops_command_ui.json"))
texts = {r["text"] for r in pairs} | {r["text"].split("|")[-1].strip() for r in pairs}
check("the data allowlist has entries", len(allow) > 0, len(allow))
stale = sorted(a for a in allow if a not in texts)
check("every allowlist entry still matches a flagged pair", not stale,
      "%d stale, e.g. %s" % (len(stale), stale[:5]))

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
