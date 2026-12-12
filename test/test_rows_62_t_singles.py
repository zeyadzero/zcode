"""Row 62 -- the T() recount: how many calls carry one side only, and where.

The row's numbers (14 addTab, 45 labels) were wrong. The recount on the tree is reproduced here with
a real bracket matcher instead of a grep, so the figure cannot drift again without this test
changing: every T(...) call is read whole (it may span lines and concatenate strings), and a call
whose text has no " | " is single-sided. Interface labels that are single-sided are the defect; the
rest of the list is message fragments, file names and variable names.

Run: python3 test/test_rows_62_t_singles.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def calls(src):
    """Every T(...) call as (start, call_text), with balanced brackets and string literals."""
    out = []
    for m in re.finditer(r"(?<![\w.])T\(", src):
        i = m.end() - 1
        depth = 0
        j = i
        in_str = None
        while j < len(src):
            ch = src[j]
            if in_str:
                if ch == "\\":
                    j += 2
                    continue
                if ch == in_str:
                    in_str = None
            elif ch in "\"'":
                in_str = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append((m.start(), src[m.start():j + 1]))
    return out


total = 0
single = []
for fn in sorted(os.listdir(SRC)):
    if not fn.endswith(".py"):
        continue
    src = open(os.path.join(SRC, fn), encoding="utf-8").read()
    for start, call in calls(src):
        total += 1
        if " | " in call:
            continue
        if '"' not in call and "'" not in call:
            continue      # T(variable): the pair, if any, is in the value, not in the source
        line = src[:start].count("\n") + 1
        before = src[max(0, start - 90):start]
        single.append((fn, line, before.strip().splitlines()[-1][-60:] if before.strip() else "", call[:60]))

print("   T() calls read whole: %d" % total)
print("   single-sided: %d" % len(single))
for s in single:
    print("     %s:%d  %s" % (s[0], s[1], s[3]))

check("62 the tree still has T() calls to count", total > 1000, True, "(%d)" % total)

# the interface-label shapes the row names: addTab and widget constructors
bad_addtab = [s for s in single if "addTab(" in s[2]]
bad_label = [s for s in single if re.search(r"(QLabel|QPushButton|QCheckBox|QGroupBox|QAction)\(", s[2])]
print("   single-sided in addTab: %r" % [(s[0], s[1], s[3]) for s in bad_addtab])
print("   single-sided in widget constructors: %r" % [(s[0], s[1]) for s in bad_label])
check("62 no addTab takes a one-sided T() except the approved product name",
      [(s[0], s[1]) for s in bad_addtab if "JSON" not in s[3]], [])
check("62 no widget constructor takes a one-sided T()", [(s[0], s[1]) for s in bad_label], [])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
