"""Rows 79, 80, 218 -- the Command Center data files and tools/i18n_allow.txt.

79:  the two data files (devops_command.json, devops_command_ui.json) load, and every
     untranslated EN/AR pair in them is a recorded decision on the allowlist.
218: that count is 88 gaps (69 unique) and 0 of them are left as work.
80: no allowlist entry is dead -- every entry still matches something in the data.

The audit script's own summary is compared against a recount made here from the data
files, so a script that stops reading a file cannot pass by printing zero.

Run: python3 test/test_rows_79_80_218.py    (no display needed)
"""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
DATA = os.path.join(SRC, "zcode", "data")
sys.path.insert(0, SRC)

spec = importlib.util.spec_from_file_location("i18n_audit", os.path.join(ROOT, "tools", "i18n_audit.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

fails = []


def check(name, got, want):
    ok = got == want
    print("%-52s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


files = [os.path.join(DATA, "devops_command.json"), os.path.join(DATA, "devops_command_ui.json")]

# ---- row 79: both files are valid JSON and have content ----
raw = ""
for f in files:
    txt = open(f, encoding="utf-8").read()
    raw += txt
    try:
        d = json.loads(txt)
        shape = len(d) if isinstance(d, (dict, list)) else 1
    except Exception as e:                       # a broken file is the finding
        shape = -1
        print("   %s: %s" % (os.path.basename(f), e))
    check("79 %s parses" % os.path.basename(f), shape > 0, True)

# ---- row 218: the pair gaps, recounted from the files ----
pairs = []
for f in files:
    pairs += A.scan_pairs(f)
uniq = len({(p["file"], p["text"]) for p in pairs})   # per file, the same rule the audit uses
allow = A.load_allow()
allowed = [p for p in pairs if p["text"].split("|")[-1].strip() in allow or p["text"] in allow]
work = [p for p in pairs if p not in allowed]
check("218 pair gaps in the data", len(pairs), 88)
check("218 unique (file, text) pairs", uniq, 69)
check("218 gaps that are allowlisted", len(allowed), len(pairs))
check("218 gaps left as work", len(work), 0)
for p in work[:5]:
    print("   left as work: %r" % p["text"])

# ---- row 80: no dead allowlist entry ----
dead = [e for e in allow if e not in raw]
check("80 allowlist entries", len(allow), len(set(allow)))
check("80 dead allowlist entries", len(dead), 0)
for e in dead[:10]:
    print("   dead: %r" % e)

# ---- the script's own summary must agree with the recount above ----
summ = None
try:
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        A.main()
    for line in buf.getvalue().splitlines():
        if line.startswith("data pair gaps:"):
            summ = line.strip()
except SystemExit:
    pass
print("   audit script says: %s" % summ)
check("218 script total agrees with the recount", summ is not None and " 88 (69 unique)" in summ, True)
check("218 script work-left is zero", summ is not None and summ.rstrip().endswith("work left: 0"), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
