"""Row 41 / undo for overwriting: saving over a file from the editor keeps the
previous bytes as <name>.bak, and a backup that cannot be made never blocks the save.

The test proves the order too: the copy has to happen BEFORE the editor opens the
file for writing, otherwise the .bak would hold the new text and prove nothing.
"""
import os, sys, tempfile, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.filebackup import backup_before_overwrite

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


d = tempfile.mkdtemp(prefix="bak-")
p = os.path.join(d, "note.md")

# 1) a new file has nothing to keep and leaves no .bak behind
ck(backup_before_overwrite(p) == "", "new file -> no backup, returns ''")
ck(not os.path.exists(p + ".bak"), "new file -> no .bak created")

# 2) an existing file is copied byte for byte before it is replaced
open(p, "w", encoding="utf-8").write("first line\n")
got = backup_before_overwrite(p)
ck(got == p + ".bak", "existing file -> returns <name>.bak")
ck(os.path.exists(p + ".bak"), ".bak exists after the call")
ck(open(p + ".bak", encoding="utf-8").read() == "first line\n",
   ".bak holds the old bytes exactly")

# 3) the editor's real write does not touch the backup: what .bak holds is the
#    content from BEFORE the save, not the content being written now
open(p, "w", encoding="utf-8").write("second line\n")
ck(open(p + ".bak", encoding="utf-8").read() == "first line\n",
   "after a save the .bak still holds the previous version")
ck(open(p, encoding="utf-8").read() == "second line\n", "the file itself got the new text")

# 4) a second overwrite replaces the backup with the version it is about to lose
backup_before_overwrite(p)
open(p, "w", encoding="utf-8").write("third line\n")
ck(open(p + ".bak", encoding="utf-8").read() == "second line\n",
   "second overwrite -> .bak holds the version that was just replaced")

# 5) a backup that cannot be made never blocks the save
real = shutil.copy2
shutil.copy2 = lambda *a, **k: (_ for _ in ()).throw(OSError("denied"))
try:
    ck(backup_before_overwrite(p) == "", "copy failure -> returns '' instead of raising")
    try:
        open(p, "w", encoding="utf-8").write("after failure\n")
        ck(open(p, encoding="utf-8").read() == "after failure\n", "the save still happened")
    except OSError:
        ck(False, "the save still happened")
finally:
    shutil.copy2 = real

# 6) the editor path calls it, and calls it before it opens the file for writing
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src",
                        "zcode", "mainwindow.py"), encoding="utf-8").read()
i = src.find("def save_current")
body = src[i:i + 4000]
j_backup = body.find("backup_before_overwrite(ed.file_path)")
j_write = body.find('open(ed.file_path, "w"')
ck(j_backup != -1, "save_current calls backup_before_overwrite")
ck(j_write != -1 and j_backup < j_write, "the backup call comes before the file is opened for writing")
ck("_last_backup" in body, "save_current keeps the backup path it made")

# 7) a folder that does not exist is not created as a side effect
missing = os.path.join(d, "nope", "x.md")
ck(backup_before_overwrite(missing) == "", "missing path -> no backup, no folder created")
ck(not os.path.exists(os.path.join(d, "nope")), "no folder was created")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
