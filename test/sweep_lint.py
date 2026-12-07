"""Polarity lint for Arabic sweeps: a failure string must never become a success string and vice versa.
Usage: python3 test/sweep_lint.py [git-range]   (default HEAD~1..HEAD)"""
import re, subprocess, sys
rng = sys.argv[1] if len(sys.argv) > 1 else "HEAD~1..HEAD"
GITARGS = ["--cached"] if rng == "--cached" else [rng]
NEG = re.compile(r"(?<![\u0600-\u06ff])(مش |مفيش|مقدر|مينفع|ماتـ|ما تـ|فشل|غير قادر|تعذّر|تعذر|لا يوجد|لا توجد|لم |غير |لا يمكن|لا يستطيع)")
OLD_SUCCESS = re.compile(r"^\s*(ات[أ-ي]+|تم )|نجح")
NEW_SUCCESS = re.compile(r"^\s*(تم |تمت |تمّ )|نجح|نجحت")
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
AR = re.compile("[\u0600-\u06ff]")
def lits(line):
    out = []
    for m in LIT.finditer(line):
        b = m.group(1)
        for part in b.split(" | "):
            if AR.search(part): out.append(part)
    return out
d = subprocess.run(["git", "diff", "-U0", *GITARGS, "--", "src"], capture_output=True, text=True).stdout
bad = []; rem = []; add = []; fname = ""
def flush():
    global rem, add
    ro = [x for l in rem for x in lits(l)]; ad = [x for l in add for x in lits(l)]
    if len(ro) == len(ad):
        for o, n in zip(ro, ad):
            if NEG.search(o) and not NEG.search(n) and NEW_SUCCESS.search(n): bad.append((fname, o, n))
            if OLD_SUCCESS.search(o) and not NEG.search(o) and NEG.search(n) and not NEW_SUCCESS.search(n): bad.append((fname, o, n))
    rem = []; add = []
for l in d.split("\n"):
    if l.startswith("+++"): fname = l[6:]
    elif l.startswith("@@"): flush()
    elif l.startswith("-") and not l.startswith("---"): rem.append(l[1:])
    elif l.startswith("+") and not l.startswith("+++"): add.append(l[1:])
flush()
# Reviewed false positive, commit 29256dc: the success status "اتصدر ✓" was replaced by the shared
# saved() box, and a NEW failure branch ("الحفظ فشل") was added in the same hunk. The lint pairs
# literals by position, so it read that as one string flipping. Nothing flipped. Exact tuple only.
# Reviewed false positive, commit bede5a2: save_topo() got a try/except around the write and a
# NEW failure branch ("تعذّر الحفظ في %s: %s") above the success path, which still calls saved()
# with the same status widget. Nothing flipped; the literals are paired by position.
KNOWN = {("src/zcode/dbmigrate.py", "اتصدر ✓", "الحفظ فشل"),
         ("src/zcode/netlab.py", "اتحفظ ✓", "تعذّر الحفظ في %s: %s")}
bad = [b for b in bad if b not in KNOWN]
for b in bad: print("POLARITY FLIP", b)
print("sweep_lint:", "FAIL" if bad else "OK", rng)
sys.exit(1 if bad else 0)
