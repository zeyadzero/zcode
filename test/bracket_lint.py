"""Every Arabic string half must have balanced () [] {}. Usage: python3 test/bracket_lint.py [files...]  (default: all of src/zcode)
With --diff RANGE only lines changed in that git range are checked."""
import re, sys, glob, subprocess
AR = re.compile("[\u0600-\u06ff]"); LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
PAIRS = {")": "(", "]": "["}
def balanced(s):
    s = re.sub(r"(?<![\w)])\d+\)", "", s)  # list numbering like 1) 2)
    st = []
    for ch in s:
        if ch in "([": st.append(ch)
        elif ch in PAIRS:
            if not st or st.pop() != PAIRS[ch]: return False
    return not st
def check_line(line):
    bad = []
    for m in LIT.finditer(line):
        body = m.group(1)
        parts = body.split(" | ")
        for p in parts:
            if AR.search(p) and not balanced(p): bad.append(p)
        if AR.search(body) and not balanced(body) and not bad: bad.append(body)
    return bad
args = sys.argv[1:]; bad = []
if args and args[0] == "--diff":
    d = subprocess.run(["git", "diff", "-U0", args[1], "--", "src"], capture_output=True, text=True).stdout; fn = ""
    for l in d.split("\n"):
        if l.startswith("+++"): fn = l[6:]
        elif l.startswith("+") and not l.startswith("+++"):
            for b in check_line(l[1:]): bad.append((fn, b))
else:
    for f in (args or glob.glob("src/zcode/*.py")):
        for i, l in enumerate(open(f, encoding="utf-8"), 1):
            for b in check_line(l): bad.append(("%s:%d" % (f, i), b))
for b in bad: print("UNBALANCED", b)
print("bracket_lint:", "FAIL %d" % len(bad) if bad else "OK")
sys.exit(1 if bad else 0)
