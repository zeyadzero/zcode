"""Row 236 -- a guard against gluing text onto one side of a bilingual pair.

The row: composed messages build both sides by hand, and nothing checked that both are there. This
adds the check for the shape that actually bites -- words appended to the END of a pair literal, so
one language gains a sentence the other never sees. A prefix is not flagged (a command line reads
the same in both languages), and hand-built sides are out of scope; the register says so plainly
instead of claiming full coverage.

Run: python3 test/test_rows_236_one_sided_pair.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import one_sided_pair_lint as lint  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def scan_text(src):
    p = os.path.join(tempfile.mkdtemp(prefix="r236-"), "m.py")
    open(p, "w", encoding="utf-8").write(src)
    return lint.scan(p)


bad = 'x = T("saved | تم الحفظ" + " in the panel")\n'
hits = scan_text(bad)
check("236 a word glued onto the end of a pair is caught", len(hits), 1)
check("236 and the line is named", hits[0][0] if hits else None, 1)

good_prefix = 'x = "git merge --abort\\n\\n" + T("Abort? | إلغاء؟")\n'
check("236 a command prefix is not flagged", len(scan_text(good_prefix)), 0)

good_punct = 'x = T("saved | تم الحفظ") + ":"\n'
check("236 a colon after a pair is not flagged", len(scan_text(good_punct)), 0)

good_both = 'x = T("a %d | أ %d" % (n, n))\n'
check("236 substituting inside the pair is not flagged", len(scan_text(good_both)), 0)

bad_both_sides = 'x = ("%d jobs" % n) + " | " + ("%d مهمة" % n)\n'
check("236 a pair built by hand from two sides is not flagged (out of scope)", len(scan_text(bad_both_sides)), 0)

# the tree itself is clean
import subprocess  # noqa: E402
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "one_sided_pair_lint.py")],
                   capture_output=True, text=True)
check("236 the whole tree passes", r.returncode, 0, extra=(r.stdout or "").strip()[-60:])

# and it runs before every commit
pre = open(os.path.join(ROOT, "tools", "pre-commit"), encoding="utf-8").read()
check("236 the guard is wired into pre-commit", "one_sided_pair_lint.py" in pre, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
