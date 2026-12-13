# -*- coding: utf-8 -*-
"""Row 266: the app says who owns the install and never repairs it itself.

The owner's decision (13 Dec 08:08): no silent chown. If the postinst never ran, files under
the install path can belong to uid 1000; the app must say so and give the one command the
user runs by hand, and change nothing.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from zcode import ownership

# a real directory owned by this (non-root) user
d = tempfile.mkdtemp(prefix="own266-")
os.makedirs(os.path.join(d, "sub"), exist_ok=True)
uid_before = os.stat(d).st_uid

bad = ownership.wrong_owner([d])
print("   wrong_owner -> %r (uid %d)" % (bad, uid_before))
check("a directory owned by another user is detected", bad and bad[0][0] == d, bad)

n = ownership.notice([d])
print("   notice -> %r" % n[:160])
check("the notice names the path and the owner it found",
      d in n and str(uid_before) in n, n)
lines = [l for l in n.splitlines() if l.strip()]
print("   lines -> %r" % (lines,))
check("the notice is four lines: problem, the path alone, what to do, the command alone",
      len(lines) == 4, lines)
check("the path sits alone on its own line, with nothing after it",
      lines[1] == d, lines[1])
check("the uid rides on the first line",
      ("uid %d" % uid_before) in lines[0], lines[0])
check("no line is long enough to wrap in an 80-column terminal",
      all(len(l) <= 78 for l in lines), [len(l) for l in lines])
check("the command sits alone on its own line, whole and copyable",
      lines[-1] == ownership.command([d]), lines[-1])
check("the notice says nothing was changed",
      "Nothing was changed" in n, n)

# nothing was touched
check("the app did not change the owner itself", os.stat(d).st_uid == uid_before,
      (uid_before, os.stat(d).st_uid))
check("the subdirectory was not touched either",
      os.stat(os.path.join(d, "sub")).st_uid == uid_before)

# a root-owned path says nothing at all
root_owned = [p for p in ("/etc", "/usr/bin", "/usr") if os.path.isdir(p)]
quiet = [ownership.notice([p]) for p in root_owned]
check("a root-owned install says nothing", all(q == "" for q in quiet), quiet)
check("and it reports no wrong owner", all(ownership.wrong_owner([p]) == [] for p in root_owned))

# a path that does not exist is not an error and not a warning
check("a missing path is not a warning", ownership.notice(["/nope/z-code"]) == "")

# the startup hook exists and is guarded
main_src = open(os.path.join(ROOT, "src", "zcode", "main.py"), encoding="utf-8").read()
check("the startup prints the notice", "ownership import notice" in main_src, "")

print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
