"""Row 206: the term gate counts what the app shows, not what a comment says.

`langregistry.py` documents a label as "# \"English | عربي\"". The gate read that comment as a
pair and invented a second rendering for a term nobody translates, which both inflated the
count and hid a real one behind it. A pair that starts after a "#" on the same line is skipped.

Red on the old code: "English" appears among the terms with two renderings.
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
check("a real conflict is still counted (Boxes: حاويات vs الصناديق)",
      any(x.startswith("Boxes") for x in listed), listed[:5])
check("the run is a gate: it exits non-zero while violations exist",
      r.returncode != 0 if m and int(m.group(1)) > 0 else True, r.returncode)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
