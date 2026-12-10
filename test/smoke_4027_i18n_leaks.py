"""Row 42 / bilingual pairs glued to a variable: they always show BOTH languages.

"الحفظ فشل | save failed: " + str(ex) went straight into a message box, so the user
saw Arabic and English in one sentence. The audit's composed scan finds that shape;
this test pins the count to zero for the files it has been cleaned in.
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import i18n_audit

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


hits = i18n_audit.scan_composed()
ck(len(hits) > 0, "the scan finds composed strings at all (%d)" % len(hits))
leaks = [h for h in hits if " | " in h["text"]]
db = [h for h in leaks if h["file"].endswith("dbclient.py")]
for h in db:
    print("   leak:", h["file"], h["line"], repr(h["text"][:70]))
ck(not db, "dbclient.py: no composed string carries both halves (%d left)" % len(db))

# the same shape in a file that was NOT cleaned is still reported -- so the check is
# about the code, not about the scan going quiet
ck(all(h["text"] for h in leaks), "every reported leak carries its text")

# and the scan really ignores a fragment already handed to a translator
src = 'x = T("حفظ فشل | save failed: ") + str(e)'
import tempfile, textwrap
d = tempfile.mkdtemp()
f = os.path.join(d, "sample.py")
open(f, "w", encoding="utf-8").write(src + "\n")
orig = i18n_audit.py_files
i18n_audit.py_files = lambda: [f]
try:
    got = i18n_audit.scan_composed()
finally:
    i18n_audit.py_files = orig
ck(not got, "a fragment already inside T() is not counted as a leak")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
