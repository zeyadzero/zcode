#!/usr/bin/env python3
"""Row 85: the checklist's "0 prose flags" is a number the scan can actually meet.

DONE_CHECKLIST.md used to require "i18n scan 0 flags" per tool while the app-wide count was
136, so no tool could honestly claim it. The line now says "0 prose flags" and states what the
scan counts. This runs the scan and reads the numbers back, and it fails if any file carries a
prose literal again - which is what makes the checklist line true or false.

    python3 test/audit_85_i18n_scan.py

The red proof is the state before the allowlist entry for the Shell pair: terminal.py then
reports "prose 1" and check 3 fails (measured 19 Dec 00:18, by removing the entry and running
the scan).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "i18n_audit.py")],
                     capture_output=True, text=True, cwd=ROOT).stdout
lines = out.splitlines()

# 1. the scan ran and printed its own summary
ck(any("files scanned:" in l for l in lines), "1 the scan ran",
   next((l for l in lines if "files scanned:" in l), "no summary"))

# 2. the summary's prose count is zero
prose_line = next((l for l in lines if l.strip().startswith("prose")), "")
m = re.search(r"prose\s+(\d+)", prose_line)
ck(bool(m) and m.group(1) == "0", "2 the scan's own prose count is 0", prose_line.strip())

# 3. and no file carries a prose literal: this is the check that bites
per_file = [l for l in lines if re.search(r"\bprose\s+\d+\b", l) and l.strip().startswith("src/")]
worst = sorted(((int(re.search(r"prose\s+(\d+)", l).group(1)), l.strip()) for l in per_file), reverse=True)
ck(not worst or worst[0][0] == 0, "3 no file carries a prose literal",
   worst[0][1] if worst else "no per-file lines")

# 4. the two other numbers the checklist leans on
ck(any("work left: 0" in l for l in lines), "4 no data-pair work is left",
   next((l for l in lines if "work left:" in l), ""))
ck(any("ALLOWLIST DEAD: 0" in l for l in lines), "5 no allowlist entry is stale",
   next((l for l in lines if "ALLOWLIST DEAD:" in l), ""))

# 5b. row 57, his decision of 17 Dec 09:42: the scan prints a VERDICT, not only a report
verdict = next((l for l in lines if l.startswith("VERDICT:")), "")
ck(verdict.startswith("VERDICT: PASS"), "5b the scan prints a pass/fail verdict", verdict or "no verdict line")

# 6. the checklist line says the same thing the scan measures
chk = open(os.path.join(ROOT, "DONE_CHECKLIST.md"), encoding="utf-8").read()
ck("0 prose flags" in chk, "6 the checklist asks for what the scan counts (prose, not all flags)")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
