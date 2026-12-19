"""Row 15 / database: the maintenance commands say they cannot be undone.

ANALYZE / OPTIMIZE / VACUUM have no undo in any tool -- the row kept that as an
honest limit and Ziyad's decision of 10 Dec was (a): they keep asking before they
run, and the screen says there is no way back. This checks the sentence is on the
same status line that reports the result, in both languages, and that it is not a
label somewhere else in the file.

19 Dec 04:11: the row went red on 17 Dec because commit 78b48336 ("382: rewrite
the 98 colloquial UI strings into MSA") changed the Arabic half from
"مفيش رجوع للأمر ده" to "لا رجوع لهذا الأمر". The sentence never left the screen --
the test was reading the old colloquial wording. It now reads the current wording.

The red is kept provable without a second copy of the source: SMOKE_4076_MUTATION
rewrites the slice the checks read, so the same checks that pass on the real file
must fail on the mutated one:
    SMOKE_4076_MUTATION=no-arabic   the Arabic half is missing
    SMOKE_4076_MUTATION=two-strings the halves are glued by hand instead of one pair
    SMOKE_4076_MUTATION=label-only  the sentence is not on the status line
"""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "src", "zcode", "dbclient.py")

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


src = open(SRC, encoding="utf-8").read()
start = src.index("def run_maintenance")
body = src[start:start + 1400]

# the same slice the checks read, mutated on purpose so the red stays provable
_mut = os.environ.get("SMOKE_4076_MUTATION", "").strip()
if _mut:
    if _mut == "no-arabic":
        body = body.replace("— لا رجوع لهذا الأمر | ", "")
    elif _mut == "two-strings":
        body = body.replace('T("— لا رجوع لهذا الأمر | — this command cannot be undone")',
                            'T("— لا رجوع لهذا الأمر") + T("— this command cannot be undone")')
    elif _mut == "label-only":
        body = body.replace("set_textT(self.status, T(\"تم ✓ | done: \") + sql",
                            "self.count.setText(T(\"تم ✓ | done: \") + sql")
    else:
        print("unknown SMOKE_4076_MUTATION: %s" % _mut)
        sys.exit(2)
    print("mutation: %s" % _mut)

ck("cannot be undone" in body, "the English half is on the maintenance path")
ck("لا رجوع لهذا الأمر" in body, "the Arabic half is there too")
ck('T("— لا رجوع لهذا الأمر | — this command cannot be undone")' in body,
   "the two halves are one pair handed to T(), not two strings glued by hand")
ck("set_textT(self.status" in body.split("cannot be undone")[0][-400:],
   "it rides the same status call that reports the result, so it cannot be shown without the command")

ck('+ " " + T(' in body,
   "the space before the sentence sits outside T(), because T() strips both ends")

print("checks: %d | green: %d | red: %d" % (len(checks), len(checks) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
