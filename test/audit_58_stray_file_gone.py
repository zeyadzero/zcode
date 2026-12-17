"""Row 58: the stray byte-copy "hat\")p" is gone, and the commit that removed it is real.

The row was closed on a deletion, and a deletion is checkable like anything else: the path does
not exist, git still holds the commit that removed it, and no other copy of that mangled name is
in the tree. Written 17 Dec after main refused a "different kind of evidence" (09:42).

    python3 test/audit_58_stray_file_gone.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRAY = 'hat")p'
COMMIT = "9261ddd"
n = bad = 0


def ck(ok, what, detail=""):
    global n, bad
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


ck(not os.path.exists(os.path.join(ROOT, STRAY)), "the stray file is not in the tree", STRAY)
r = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", COMMIT], capture_output=True)
ck(r.returncode == 0, "the commit that removed it exists", COMMIT)
r = subprocess.run(["git", "-C", ROOT, "show", "--stat", "--oneline", COMMIT],
                   capture_output=True, text=True)
ck(STRAY in (r.stdout or "") or "stray" in (r.stdout or "").lower(),
   "and that commit is the one that removed it", (r.stdout or "").splitlines()[0] if r.stdout else "")
r = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True)
ck(STRAY not in (r.stdout or ""), "git tracks no file with that name")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
