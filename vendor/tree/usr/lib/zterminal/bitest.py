"""0.9.232: property test for bi().

For any literal whose last character is one of the sentence marks in
_BI_TAIL, the isolate must wrap the whole literal, so the rendered order
equals the literal's own order. Run against two builds to get a red/green
pair: python3 bitest.py
"""
import sys
sys.path.insert(0, "/usr/lib/zterminal")
import zterminal as ZT

LITS = ["git add .", "make install;", "ls!", "why?", "cp a b,",
        "/etc/hosts:", "docker ps -a", "git push --force ."]
PROSE = ["ده نص عربي عادي.", "افتح الملف من غير أي أمر."]


def last_isolate(res):
    i, j = res.rfind("\u2068"), res.rfind("\u2069")
    return res[i + 1:j] if 0 <= i < j else None


fails = 0
for lit in LITS:
    res = ZT.bi("أول سطر: " + lit)
    got = last_isolate(res)
    ok = got == lit
    fails += 0 if ok else 1
    print("%-22r %s %r" % (lit, "ok  " if ok else "FAIL", res))
for a in PROSE:
    ok = ZT.bi(a) == a
    fails += 0 if ok else 1
    print("%-22r %s arabic-only unchanged" % (a[:18], "ok  " if ok else "FAIL"))
print("FAILS:", fails, "of", len(LITS) + len(PROSE))
sys.exit(1 if fails else 0)
