"""Row 202 -- a long digest shows that it is working, not just a line of text.

The row: there was no progress bar while a repo was cloned or read; the status line was the only
sign of life. The panel now shows an indeterminate bar for the whole job and hides it when the
job ends, whatever the outcome.

Run: xvfb-run -a python3 test/test_rows_202_progress.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import repodigest  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


root = tempfile.mkdtemp(prefix="r202p-")
open(os.path.join(root, "a.py"), "w").write("print(1)\n")

panel = repodigest.RepoDigest()
panel.show()
app.processEvents()
panel.path_e.setText(root)
check("202 the bar starts hidden", panel.bar.isVisibleTo(panel), False)

slow = {"go": True}
real = repodigest.build_digest


def slow_build(*a, **k):
    time.sleep(0.8)
    return real(*a, **k)


repodigest.build_digest = slow_build
panel.build()
app.processEvents()
check("202 the bar shows while the job runs", panel.bar.isVisibleTo(panel), True)
check("202 it is indeterminate, not a fake percentage", (panel.bar.minimum(), panel.bar.maximum()), (0, 0))

end = time.time() + 8
while time.time() < end and panel._bg is not None:
    app.processEvents()
    time.sleep(0.05)
check("202 the bar is gone when the job ends", panel.bar.isVisibleTo(panel), False)
check("202 and the digest is on the page", "## tree" in panel.out.toPlainText(), True)

# a job that fails hides it too
def boom(*a, **k):
    time.sleep(0.3)
    raise RuntimeError("clone failed")


repodigest.build_digest = boom
panel.build()
app.processEvents()
check("202 the bar shows for a job that will fail", panel.bar.isVisibleTo(panel), True)
end = time.time() + 8
while time.time() < end and panel._bg is not None:
    app.processEvents()
    time.sleep(0.05)
check("202 and it is hidden again after the failure", panel.bar.isVisibleTo(panel), False)
check("202 the failure is on the status line", "failed" in panel.status.text() or "فشل" in panel.status.text(), True,
      extra=panel.status.text()[:50])

repodigest.build_digest = real
panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
