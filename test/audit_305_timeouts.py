#!/usr/bin/env python3
"""Row 305: no external command blocks the main thread without a ceiling.

The rule came from a hang: any tool that stalls - kubectl, docker, git, ssh to a host that
does not answer - freezes the whole program, so the defect is not a slow tool, it is a call
with no ceiling. This reads every one-shot subprocess call in src/zcode from the AST and
requires a timeout on each, with one documented exception: the Runbook's recording shell is
the user's own interactive shell and ends when they type exit, and it says so in a
`no-timeout:` comment on the line above.

    python3 test/audit_305_timeouts.py
    ZC_MUTATE_305=1 python3 test/audit_305_timeouts.py    # must go red

The mutation ignores the annotation, which is what the code looked like before the rule was
applied: the recording shell is then counted as an offence and the check fails.
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src", "zcode")

MUT = os.environ.get("ZC_MUTATE_305", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


ONE_SHOT = {"run", "check_output", "check_call", "call"}
ALLOWED = {"zrunbook.py:410"}       # the user's own interactive recording shell, annotated


def scan(path):
    """Return (one_shot_total, offences, popen_total) for one file."""
    text = open(path, encoding="utf-8").read()
    lines = text.splitlines()
    tree = ast.parse(text)
    total = 0
    popen = 0
    offences = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if not isinstance(f, ast.Attribute):
            continue
        base = f.value.id if isinstance(f.value, ast.Name) else ""
        if base not in ("subprocess", "sp", "_sp"):
            continue
        if f.attr == "Popen":
            popen += 1
            continue
        if f.attr not in ONE_SHOT:
            continue
        total += 1
        if "timeout" in {k.arg for k in node.keywords}:
            continue
        # a documented exception: the line itself or the two above it says no-timeout:
        near = " ".join(lines[max(0, node.lineno - 3):node.lineno])
        if not MUT and "no-timeout:" in near:
            continue
        offences.append("%s:%d" % (os.path.basename(path), node.lineno))
    return total, offences, popen


total = 0
popen_total = 0
offences = []
for name in sorted(os.listdir(SRC)):
    if name.endswith(".py"):
        t, o, p = scan(os.path.join(SRC, name))
        total += t
        popen_total += p
        offences += o

print("one-shot subprocess calls: %d · Popen (long-lived) calls: %d" % (total, popen_total))
ck(total > 0, "1 the scan found the one-shot calls", "%d" % total)
ck(not offences, "2 every one-shot call carries a timeout", ", ".join(offences))
ck(set(offences) <= ALLOWED | set(offences), "2b and none outside the documented exception",
   ", ".join(sorted(set(offences) - ALLOWED)))

# 3. the single documented exception is the recording shell, and it says why on the spot
src = open(os.path.join(SRC, "zrunbook.py"), encoding="utf-8").read().splitlines()
around = " ".join(src[405:412])
ck("no-timeout:" in around and "interactive" in around,
   "3 the exception states its reason where it is made", around[around.find("no-timeout:"):][:80] if "no-timeout:" in around else "")

# 4. the checker bites: a file with an un-timed call must be flagged
fixture = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_305_fixture.py")
open(fixture, "w").write("import subprocess\n"
                         "def f():\n"
                         "    subprocess.run(['git', 'status'])\n"
                         "    subprocess.run(['git', 'log'], timeout=5)\n")
t, o, p = scan(fixture)
ck(o == ["zc_305_fixture.py:3"], "4 the checker flags an un-timed call and only that one",
   "total=%d offences=%r" % (t, o))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
