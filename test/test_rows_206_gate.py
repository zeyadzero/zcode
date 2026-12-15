"""Row 206: the term gate counts what the app shows, not what a comment says.

`langregistry.py` documents a label as "# \"English | عربي\"". The gate read that comment as a
pair and invented a second rendering for a term nobody translates, which both inflated the
count and hid a real one behind it. A pair that starts after a "#" on the same line is skipped.

Red on the old code: "English" appears among the terms with two renderings.

15 Dec 09:29: format placeholders were counted as words, so "%d rows" read as a term and its
two Arabic renderings hid the real word "rows" behind it. The filter now runs where the
counter takes its key, so every scan path gets it.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, "tools", "one_arabic_term.py")

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


r = subprocess.run([sys.executable, TOOL, "400"], capture_output=True, text=True, timeout=180)
out = r.stdout
m = re.search(r"RESULT: (\d+) violations", out)
check("the gate prints a violation count", bool(m), out[-200:])
listed = [ln.split("  ")[1].strip() if "  " in ln else ln.strip()
          for ln in out.splitlines() if ln.startswith("  ")]
check("a term that only a comment renders twice is not counted",
      not any(x.startswith("English") for x in listed), [x for x in listed if "English" in x])
# The example term moved on 15 Dec 09:29: the placeholder filter merged "Boxes" with its
# own format strings and it stopped being a conflict, while 12 real ones it had been
# hiding appeared. The assertion still demands a real conflict; the term it names is the
# one measured now (deleted: تم الحذف vs تم حذف).
check("a real conflict is still counted (deleted: تم الحذف vs تم حذف)",
      any(x.startswith("deleted") for x in listed), listed[:5])
check("a format placeholder is not a word (%d rows is not a term)",
      not any("%" in x for x in listed), [x for x in listed if "%" in x])
check("the run is a gate: it exits non-zero while violations exist",
      r.returncode != 0 if m and int(m.group(1)) > 0 else True, r.returncode)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
