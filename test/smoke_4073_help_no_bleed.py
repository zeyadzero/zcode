"""Row 215: a flag's description never swallows the next flag's line.

The row said the --help parser "can swallow the next flag's line into a description (in
the frame, --delimiter's text ends with '-t, --tabs  Specify that the input CSV file is
delimited with tabs')". Measured on this build (10 Dec 21:09) it does not: the parser
gives --delimiter and --tabs their own text for csvcut, and a sweep of every command this
machine has (17 of them, 1,110 flags parsed) finds no description carrying a neighbour's
flag head.

Two things are locked here:
  * the real commands on this machine: no description carries a flag head followed by a
    column of spaces (the shape a swallowed line has);
  * a synthetic page laid out the way that shape appears, so the parser cannot regress
    into it on a machine whose --help looks different from this one.

Run: python3 test/smoke_4073_help_no_bleed.py
"""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import manflags

fails, checks = [], []


def check(name, ok, detail=""):
    checks.append((name, ok, detail))
    if not ok:
        fails.append(name)


BLEED = re.compile(r"(?:^|\s)-{1,2}[A-Za-z][\w-]*\s{2,}")

CMDS = ["ls", "grep", "tar", "rsync", "git", "python3", "csvcut", "csvlook", "curl",
        "ssh", "sed", "awk", "find", "ffmpeg", "docker", "kubectl", "helm", "npm",
        "node", "psql", "jq", "make"]

total_flags, suspicious, scanned = 0, [], []
for c in CMDS:
    if not shutil.which(c):
        continue
    try:
        txt = manflags._clean(manflags._run([c, "--help"], timeout=4))
    except Exception:
        continue
    if not txt:
        continue
    parsed = manflags._parse(txt)
    if not parsed:
        continue
    scanned.append(c)
    total_flags += len(parsed)
    for flag, rec in parsed.items():
        if BLEED.search(rec["text"]):
            suspicious.append("%s %s -> %s" % (c, flag, rec["text"][:50]))

check("the sweep parsed real help pages", len(scanned) >= 10,
      "%d commands, %d flags" % (len(scanned), total_flags))
check("no description on this machine carries the next flag's head", not suspicious,
      str(suspicious[:3]))

# the layout that produces the bleed: a head with no description of its own, its text on
# the following lines, then the next head indented into the same column
PAGE = (
    "options:\n"
    "  -d DELIMITER, --delimiter DELIMITER\n"
    "                        Delimiting character of the input CSV file.\n"
    "  -t, --tabs            Specify that the input CSV file is delimited with\n"
    "                        tabs. Overrides \"-d\".\n"
)
p = manflags._parse(PAGE)
check("the head with no inline text gets its own description",
      "Delimiting" in (p.get("--delimiter") or {}).get("text", ""),
      str((p.get("--delimiter") or {}).get("text"))[:60])
check("and does not carry the next flag's words",
      "--tabs" not in (p.get("--delimiter") or {}).get("text", ""),
      str((p.get("--delimiter") or {}).get("text"))[:80])
check("the next flag keeps its own description",
      "tabs" in (p.get("--tabs") or {}).get("text", "").lower(),
      str((p.get("--tabs") or {}).get("text"))[:60])

# the detector itself, so a green sweep is not a vacuous one: it must catch the exact
# shape the row reported
check("the bleed detector catches the reported shape",
      bool(BLEED.search("Delimiting character of the input CSV file. -t, --tabs  Specify "
                        "that the input CSV file is delimited with tabs.")),
      "detector matched a known bleed")
check("and does not fire on clean prose",
      not BLEED.search("Delimiting character of the input CSV file."), "clean text")


# row 216: a description line that itself starts with a dash is a description, not a head
DASH_PAGE = (
    "options:\n"
    "  -n COUNT              number of lines\n"
    "                        -1 means unlimited\n"
    "  -v                    verbose\n"
)
dp = manflags._parse(DASH_PAGE)
check("a description line starting with a dash is kept",
      "-1 means unlimited" in (dp.get("-n") or {}).get("text", ""),
      str((dp.get("-n") or {}).get("text"))[:60])
check("and the flag after it still parses on its own",
      (dp.get("-v") or {}).get("text", "") == "verbose",
      str((dp.get("-v") or {}).get("text"))[:40])

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
