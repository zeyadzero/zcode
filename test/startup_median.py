"""Median of the startup marks across several launches, printed from one run.

Row 313: three separate Windows runs were used to get a median, and on a private
repo each one costs 18 billed minutes. The median only needs three launches, not
three runs - this reads startup-1.log .. startup-3.log from one job and prints
each launch plus the median, so a single run answers the same question.

Usage: python test/startup_median.py [dir]   (default: the working directory)
"""
import glob
import os
import re
import statistics
import sys

WANT = [
    "build: every panel built",
    "window shown",
    "window painted",
    "first event-loop turn",
    "first paintEvent",
    "splash finished",
    "LANG new pages only",
    "before explorer",
    "after explorer",
]
MARK = re.compile(r"^\s*(\d+\.\d+)\s+(.*?)\s+\(\+(\d+\.\d+)s\)\s*$")


def read(path):
    got = {}
    for line in open(path, encoding="utf-8", errors="ignore"):
        m = MARK.match(line)
        if not m:
            continue
        label = m.group(2).strip()
        for w in WANT:
            if label.startswith(w):
                got.setdefault(w, float(m.group(3)))
    return got


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "."
    files = sorted(glob.glob(os.path.join(d, "startup-*.log")))
    if not files:
        files = sorted(glob.glob(os.path.join(d, "startup.log")))
    if not files:
        print("no startup-*.log found in %s" % d)
        return 2
    per = [(os.path.basename(f), read(f)) for f in files]
    print("%-24s %s  median" % ("mark", " ".join("%7s" % n.split("-")[-1].split(".")[0] for n, _ in per)))
    for w in WANT:
        vals = [g[w] for _, g in per if w in g]
        if not vals:
            continue
        print("%-24s %s  %6.2f" % (w, " ".join("%7.2f" % g.get(w, float("nan")) for _, g in per),
                                   statistics.median(vals)))
    shown = [g["window shown"] for _, g in per if "window shown" in g]
    turn = [g["first event-loop turn"] for _, g in per if "first event-loop turn" in g]
    if shown and turn:
        print("gap window shown -> first turn: median %.2f" % statistics.median(
            [t - s for s, t in zip(shown, turn)]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
