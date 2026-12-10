"""Row 15 / database: the maintenance commands say they cannot be undone.

ANALYZE / OPTIMIZE / VACUUM have no undo in any tool -- the row kept that as an
honest limit and Ziyad's decision of 10 Dec was (a): they keep asking before they
run, and the screen says there is no way back. This checks the sentence is on the
same status line that reports the result, in both languages, and that it is not a
label somewhere else in the file.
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

ck("cannot be undone" in body, "the English half is on the maintenance path")
ck("مفيش رجوع للأمر ده" in body, "the Arabic half is there too")
ck('T("— مفيش رجوع للأمر ده | — this command cannot be undone")' in body,
   "the two halves are one pair handed to T(), not two strings glued by hand")
ck("set_textT(self.status" in body.split("cannot be undone")[0][-400:],
   "it rides the same status call that reports the result, so it cannot be shown without the command")

ck('+ " " + T(' in body,
   "the space before the sentence sits outside T(), because T() strips both ends")

print("checks: %d | green: %d | red: %d" % (len(checks), len(checks) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
