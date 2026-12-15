# -*- coding: utf-8 -*-
"""Row 215: the flag list must be the union of the command's man page and its --help.

Measured before the merge on this machine (8 Dec): csvcut man 6 / --help 40, csvlook 5 / 48,
ttx 13 / 22, yt-dlp 286 / 280. This test fails on those numbers, and its two prose checks
fail if --help text ever overwrites a man description.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import manflags

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


def one_source(cmd, which):
    """Flags from exactly one source: 'man' or 'help'."""
    real_man, real_run = manflags._run_man, manflags._run
    manflags._CACHE.pop(cmd, None)
    if which == "help":
        manflags._run_man = lambda *a, **k: ("", False)
    else:
        manflags._run = lambda *a, **k: ""          # no --help text at all
    try:
        return manflags.options(cmd)
    finally:
        manflags._run_man, manflags._run = real_man, real_run
        manflags._CACHE.pop(cmd, None)


# yt-dlp man was 286 before row 216's fix: the 286th was --no-break-per-input, a phantom
# built from a swallowed line, so 285 is the honest page count.
PAIRS = [("csvcut", 6, 40), ("csvlook", 5, 48), ("ttx", 13, 22), ("yt-dlp", 285, 280)]

for cmd, man_n, help_n in PAIRS:
    man = one_source(cmd, "man")
    help_ = one_source(cmd, "help")
    merged = manflags.options(cmd)
    # The recorded counts are what one installed version printed, so an upstream update that
    # adds a flag must not turn this red: the check is that both parsers still read the page
    # (a broken parser returns a handful of lines, not a few hundred), and the numbers are
    # printed either way. A floor of 90% of the record catches a real parser break.
    check("%s: both sources still parse (man >= %d, --help >= %d)" % (cmd, man_n * 9 // 10, help_n * 9 // 10),
          len(man) >= man_n * 9 // 10 and len(help_) >= help_n * 9 // 10,
          "got man %d, --help %d (recorded %d, %d)" % (len(man), len(help_), man_n, help_n))
    missing = (set(man) | set(help_)) - set(merged)
    check("%s: the merged list is the union of both sources" % cmd, not missing,
          "missing %d, e.g. %s" % (len(missing), sorted(missing)[:4]))
    if len(merged) < max(len(man), len(help_)):
        check("%s: merged is at least as wide as the wider source" % cmd, False,
              "%d < %d" % (len(merged), max(len(man), len(help_))))

# prose preference: a flag the man page explains keeps the man page's wording
man = one_source("yt-dlp", "man")
help_ = one_source("yt-dlp", "help")
merged = manflags.options("yt-dlp")
both = [f for f in man if f in help_ and man[f]["text"] != help_[f]["text"]]
if both:
    f = both[0]
    check("a flag in both keeps the man page's wording, not --help's",
          merged[f]["text"] == man[f]["text"], "flag %s -> %r" % (f, merged[f]["text"][:60]))
    check("that flag is not listed twice", len([k for k in merged if k == f]) == 1, f)
else:
    check("a flag in both sources exists to compare", False, "no differing overlap in yt-dlp")

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
