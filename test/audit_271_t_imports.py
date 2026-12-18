"""Row 271: no module calls T() without importing it.

A module that calls T() and never imports it raises NameError on the first screen it builds,
and only on that screen. The tree is clean today (i18n.py defines T, so it is the one allowed
file); this test is the lock on that, not a claim that a screen is broken now.

  a  every module that calls T() imports it (or defines it)
  b  the scan actually looked at modules (a scan that checks nothing passes on any tree)

    python3 test/audit_271_t_imports.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

CALL = re.compile(r"(?<![A-Za-z0-9_])T\(")
IMPORT = re.compile(r"from\s+(?:\.|zcode\.)i18n\s+import[^\n]*\bT\b|"
                    r"from\s+\.\s*i18n\s+import[^\n]*\bT\b|"
                    r"^\s*import\s+T\b|\bT\s*=\s*", re.M)

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


files = sorted(f for f in os.listdir(SRC) if f.endswith(".py"))
callers, offenders = [], []
for f in files:
    s = open(os.path.join(SRC, f), encoding="utf-8").read()
    if not CALL.search(s):
        continue
    callers.append(f)
    if f == "i18n.py":
        continue
    if not IMPORT.search(s):
        offenders.append(f)

ck(len(callers) > 50, "b  the scan looked at the modules that call T()",
   "%d modules call T(), %d files scanned" % (len(callers), len(files)))
ck(not offenders, "a  every module that calls T() imports it", ", ".join(offenders[:8]))

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
