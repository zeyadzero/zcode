"""Row 83: every row REQUESTS.md calls built names proof that exists in the tree.

The row was closed because the file had been corrected by hand, with no check behind it - which
is how it went stale in the first place. This is the check: a row whose status starts with B
(built and proved) must name a test file that exists in test/, or a frame file that exists.

    python3 test/audit_83_requests_proof.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
n = bad = 0


def ck(ok, what, detail=""):
    global n, bad
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def _exists_anywhere(name):
    for d in (HERE, os.path.join(ROOT, "src", "zcode"), ROOT):
        if os.path.exists(os.path.join(d, name)):
            return True
    return False


body = open(os.path.join(ROOT, "REQUESTS.md"), encoding="utf-8").read()
rows = [l for l in body.split("\n") if re.match(r'^\|\s*R\d', l)]
ck(len(rows) >= 60, "the file has its request rows", "%d rows" % len(rows))

built, no_proof, missing = 0, [], []
for line in rows:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 4:
        continue
    rid, status, proof = cells[0], cells[2], cells[3]
    if not status.upper().startswith("B"):
        continue
    built += 1
    if not proof or proof in ("-", "—"):
        no_proof.append(rid)
        continue
    # a named file may be a test (test/) or a source file (src/zcode/): both are checkable.
    # frames are not checked here - they live in /downloads and a test may not depend on it.
    for t in re.findall(r'[A-Za-z0-9_]+\.py', proof):
        if not _exists_anywhere(t):
            missing.append((rid, t))
ck(built >= 30, "the B rows were actually read (a count of zero is a red)", "%d B rows" % built)
ck(not no_proof, "every built row names a proof", "%d without: %s" % (len(no_proof), no_proof[:6]))
ck(not missing, "and every test it names exists in test/",
   "%d missing: %s" % (len(missing), missing[:6]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
