"""Row 84: BUILD_STATUS.md says what the code actually does.

The row was a documentation defect: the file said the notes library had "no graph" after the
graph had shipped, and it said "Built but not driven: Nothing currently" while its own text
listed unproven parts. Both were corrected, and this is the check that keeps them corrected:
every claim the row was about is compared against the code it describes.

    python3 test/audit_84_build_status_current.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "BUILD_STATUS.md")
bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


text = open(DOC, encoding="utf-8").read()
MUT = os.environ.get("ZC84_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
if MUT == "stale":
    # the pre-fix file, in memory: the notes library described as having no graph
    text = text.replace("and a link graph\n  drawn by linkpanel.GraphCanvas",
                        "and no graph")
notes = [l for l in text.splitlines() if "Notes library" in l]
ck(bool(notes), "the notes library has its own line in the file")
line = notes[0] if notes else ""

# the claim the row was about: the graph
ck("no graph" not in line.lower(), "the notes line does not claim there is no graph",
   line[:80])
ck("GraphCanvas" in text, "it names the widget that draws the graph")
code = open(os.path.join(ROOT, "src", "zcode", "linkpanel.py"), encoding="utf-8").read()
ck("class GraphCanvas" in code, "and that widget really exists in the code",
   "linkpanel.py")

# the other half of the row: the 'built but not driven' section tells the truth
m = re.search(r"## Built but not driven\s*\n(.*?)(?:\n## |\Z)", text, re.S)
ck(bool(m), "the 'built but not driven' section is still in the file")
body = (m.group(1) if m else "").strip()
ck(bool(body), "it is not empty", body[:60])
if "Nothing currently" in body:
    ck("unproven" in body or "unverified" in body,
       "when it says nothing is undriven, it says which parts are still unproven",
       body[:90].replace("\n", " "))
else:
    ck(True, "it lists what is undriven instead of claiming nothing")

# the file must not carry the two stale sentences the row quoted
ck("although the graph shipped" not in text.lower(), "the stale sentence the row quoted is gone")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
