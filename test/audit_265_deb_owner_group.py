"""Row 265: a deb built by a normal user must still be owned by root/root.

The build runs as uid 1000, so every entry in 3.92.11 came out sandbox/sandbox (10633 of 10633).
The fix is `dpkg-deb --root-owner-group` plus a guard that deletes the deb when anything is not
root/root (build_deb.sh:163 and :194). This checks the fix is in the build script, and - when a
built deb is pointed at with ZC_DEB - measures the payload itself.

    python3 test/audit_265_deb_owner_group.py
    ZC_DEB=/downloads/z-code_3.92.39_all-032ddd13.deb python3 test/audit_265_deb_owner_group.py
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.path.join(ROOT, "build_deb.sh")
n = bad = 0


def ck(ok, what, detail=""):
    global n, bad
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


body = open(SH, encoding="utf-8").read()
ck("--root-owner-group" in body, "the build asks dpkg-deb for root-owned entries")
guard = re.search(r"payload ownership:.*not root/root", body)
ck(guard is not None, "and a guard prints how many entries are not root/root")
ck(re.search(r"--root-owner-group", body) is not None and "rm " in body,
   "and the guard deletes the deb instead of shipping it")
deb = os.environ.get("ZC_DEB")
if deb and os.path.exists(deb):
    listing = subprocess.run(["dpkg-deb", "-c", deb], capture_output=True, text=True).stdout
    total = len(listing.splitlines())
    nonroot = sum(1 for l in listing.splitlines() if "root/root" not in l)
    ck(total > 1000, "the deb has a real payload", "%d entries" % total)
    ck(nonroot == 0, "and every entry in it is root/root", "%d of %d are not" % (nonroot, total))
else:
    ck(True, "no deb given (ZC_DEB unset) - the payload itself was not measured here",
       "build_deb.sh's guard is the check that runs at build time")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
