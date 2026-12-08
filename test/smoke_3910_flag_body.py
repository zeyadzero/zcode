# -*- coding: utf-8 -*-
"""Row 216: a flag's description must stop at the next flag, not swallow its line.

On a machine with no man page every description comes from --help, where argparse prints
the flag head and its prose on separate lines. csvcut's --delimiter was reading
"-t, --tabs            Specify that the input CSV file is delimited with tabs" as its own.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import manflags

fails = []
# a flag head followed by six or more spaces is a page line, never prose (man's own
# justification spaces are 2-3, so a flag merely mentioned in a sentence is not flagged)
HEAD_IN_TEXT = re.compile(r"\s-{1,2}[A-Za-z0-9][\w-]*(?:[= ][\w.<>\[\]|-]+)?\s{6,}")


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


o = manflags.options("csvcut")
d = o.get("--delimiter", {}).get("text", "")
check("csvcut --delimiter does not swallow the --tabs line", "--tabs" not in d, repr(d[:120]))
check("csvcut --tabs keeps its own description",
      o.get("--tabs", {}).get("text", "").startswith("Specify that the input CSV file"), repr(o.get("--tabs", {})))

for cmd in ("csvcut", "csvlook", "ttx", "yt-dlp", "tar", "bwrap", "jq"):
    o = manflags.options(cmd)
    bad = [f for f, v in o.items() if HEAD_IN_TEXT.search(v.get("text") or "")]
    check("%s: no description contains a flag head with its spacing" % cmd, not bad,
          "%d, e.g. %s -> %r" % (len(bad), bad[:3], (o.get(bad[0], {}).get("text", "")[:90] if bad else "")))

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
