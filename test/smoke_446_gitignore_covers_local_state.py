#!/usr/bin/env python3
"""Row 446: no local-state file is tracked, and the ignore rules would stop one that appeared.

Nothing of these kinds was tracked when this was written (0 of 10,029 files); this is a guard,
not a cleanup. It checks the tracked set against the four patterns and against git's own answer
for a path that does not exist yet, so the rules are proven rather than assumed.
"""
import fnmatch
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATTERNS = ["*.log", "*.sqlite", "*.db"]
EXPLICIT = [".vscode/settings.json"]


def run(args):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=120)


tracked = run(["git", "ls-files"]).stdout.split()
print("tracked files: %d" % len(tracked))
hits = [p for p in tracked
        if any(fnmatch.fnmatch(os.path.basename(p), pat) for pat in PATTERNS)
        or p in EXPLICIT or p.endswith("/" + EXPLICIT[0])]
for h in hits:
    print("  TRACKED LOCAL STATE: %s" % h)
print("tracked files matching the four patterns: %d" % len(hits))

# the rules themselves: git must refuse each kind, asked about a path that is not there
uncovered = []
for probe in (".vscode/settings.json", "zcode-probe.log", "zcode-probe.sqlite", "zcode-probe.db"):
    r = run(["git", "check-ignore", "-q", probe])
    if r.returncode != 0:
        uncovered.append(probe)
    print("  %-24s ignored: %s" % (probe, r.returncode == 0))

print("%d checks / %d failed" % (len(PATTERNS) + len(EXPLICIT), len(hits) + len(uncovered)))
sys.exit(1 if (hits or uncovered) else 0)
