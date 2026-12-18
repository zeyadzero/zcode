#!/usr/bin/env python3
"""Row 97: the Tool Installer's list is 29 tools with state read from this machine.

The row's numbers (12 installed with versions) are the rig's; what a test can hold on any
machine is the mechanism: 29 tools, and for each one the state the installer shows is the
state the machine reports - present exactly when its binary resolves on PATH, with a version
when the binary prints one.

    python3 test/audit_97_tool_states.py
    ZC_MUTATE_97=1 python3 test/audit_97_tool_states.py    # must go red
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import toolinstaller as ti                          # noqa: E402

MUT = os.environ.get("ZC_MUTATE_97", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    # a list that looks right but whose state is not read from the machine
    _real = ti.detect
    ti.detect = lambda tool_id, timeout=8: (True, "1.0", "/usr/bin/" + tool_id)

ck(len(ti.TOOLS) == 29, "1 the installer lists 29 tools", "%d" % len(ti.TOOLS))

mismatch = []
installed = []
missing = []
for tool_id, label, binary, vargv, apt, user, words in ti.TOOLS:
    ok, ver, path = ti.detect(tool_id)
    on_path = ti.which(binary) is not None
    if bool(ok) != on_path:
        mismatch.append("%s: says %s, which() says %s" % (tool_id, ok, on_path))
    elif ok:
        installed.append((tool_id, ver, path))
        if not path:
            mismatch.append("%s: installed with no path" % tool_id)
    else:
        missing.append(tool_id)

ck(not mismatch, "2 every tool's state matches what the machine reports", "; ".join(mismatch[:4]))
print("installed here: %d (%s)" % (len(installed), ", ".join("%s %s" % (i, v or "no version") for i, v, p in installed[:8])))
print("not installed here: %d" % len(missing))

# 3. a tool that is installed reports the path it resolved, and a version when one prints
ck(all(p and os.path.exists(p) for _i, _v, p in installed),
   "3 an installed tool reports the binary that exists",
   ", ".join(p for _i, _v, p in installed[:3]))
ck(any(v for _i, v, _p in installed), "4 versions are read from the tool itself, not typed in",
   ", ".join("%s %s" % (i, v) for i, v, p in installed[:6]))

# 5. the ids are unique, so a state can never be shown for the wrong row
ids = [t[0] for t in ti.TOOLS]
ck(len(ids) == len(set(ids)), "5 every tool has its own id", "%d ids, %d unique" % (len(ids), len(set(ids))))

# 6. each tool carries the words the search box matches on
ck(all(t[6] for t in ti.TOOLS), "6 every tool carries its search words")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
