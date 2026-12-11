#!/usr/bin/env python3
"""How many command descriptions still have no Arabic.

Counts through the same loader the Command Center uses (devcmd_engine.load_tools),
so the number is the one on screen, not a separate scan of the JSON.

  tools/check_cmd_ar.py            -> prints one line, always exit 0
  tools/check_cmd_ar.py --strict   -> exit 1 while any command has no Arabic
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import devcmd_engine as E          # noqa: E402


def counts():
    tools = E.load_tools()
    total = 0
    with_ar = 0
    by_tool = []
    for t in tools:
        n = len(t["cmds"])
        k = sum(1 for c in t["cmds"] if (c.get("ard") or "").strip())
        total += n
        with_ar += k
        by_tool.append((t["id"], k, n))
    return total, with_ar, by_tool


def main(argv):
    total, with_ar, by_tool = counts()
    missing = total - with_ar
    print("cmd_ar: total=%d with_ar=%d missing=%d" % (total, with_ar, missing))
    if "--by-tool" in argv:
        for tid, k, n in by_tool:
            print("  %-10s %4d/%-4d" % (tid, k, n))
    if "--strict" in argv and missing:
        print("BUILD STOPPED: %d command description(s) have no Arabic" % missing)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
