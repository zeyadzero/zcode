"""Row 379: a save dialog never starts in the process's working directory.

The app passed a bare "document.pdf" to Qt's save dialog, so the folder offered was the process's
CWD - launched from /home/sandbox it offered /home/sandbox while the app's own home in the file
tree beside it said /home/zeyad. Every save and export goes through the same helper now: the
folder last used for that kind of save, else Documents or home.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_home_")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
os.makedirs(os.path.join(home, "Documents"), exist_ok=True)
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QFileDialog
app = QApplication([])
from zcode import savepaths

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

odd = tempfile.mkdtemp(prefix="zc_odd_")          # a working directory nobody would choose
os.chdir(odd)

# what the dialog was offered, and a fake answer
offered = []
def fake(parent=None, caption="", directory="", filter="", *a, **k):
    offered.append(directory)
    return os.path.join(os.path.dirname(directory) if directory else "", "picked.pdf"), filter
QFileDialog.getSaveFileName = staticmethod(fake)
# the old behaviour, measured: the dialog is handed the bare name, so Qt resolves it against the CWD
QFileDialog.getSaveFileName(None, "PDF | PDF", "document.pdf", "PDF (*.pdf)")
ck(not os.path.isabs(offered[-1]), "before the fix the dialog was handed a relative name (the CWD)",
   offered[-1:])
savepaths.install()

# 1. a bare file name (the app's own call shape) starts in Documents, not the CWD
path, _f = QFileDialog.getSaveFileName(None, "PDF | PDF", "document.pdf", "PDF (*.pdf)")
ck(offered and offered[-1] == os.path.join(home, "Documents", "document.pdf"),
   "a bare name starts in Documents, not the working directory", offered[-1:])
ck(not offered[-1].startswith(odd), "and never in the process's working directory", offered[-1:])

# 2. the folder is remembered for that kind of save
pick = os.path.join(home, "notes")
os.makedirs(pick, exist_ok=True)
QFileDialog.getSaveFileName(None, "PDF | PDF", os.path.join(pick, "x.pdf"), "PDF (*.pdf)")
QFileDialog.getSaveFileName(None, "PDF | PDF", "document.pdf", "PDF (*.pdf)")
ck(offered[-1] == os.path.join(pick, "document.pdf"), "the next PDF save starts where the last one went", offered[-1:])

# 3. a different kind keeps its own folder
QFileDialog.getSaveFileName(None, "CSV", "result.csv", "CSV (*.csv)")
ck(offered[-1].startswith(os.path.join(home, "Documents")), "a different kind of save has its own place", offered[-1:])

# 4. an absolute directory is left alone
QFileDialog.getSaveFileName(None, "PDF | PDF", os.path.join(pick, "again.pdf"), "PDF (*.pdf)")
ck(offered[-1] == os.path.join(pick, "again.pdf"), "an absolute path is not rewritten", offered[-1:])

# 5. no Documents: home is used, still not the CWD
os.rmdir(os.path.join(home, "Documents"))
ck(savepaths.start_dir("fresh", "a.txt").startswith(home), "without Documents it falls back to home",
   savepaths.start_dir("fresh", "a.txt"))
ck(not savepaths.start_dir("fresh", "a.txt").startswith(odd), "and still not the working directory", "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
