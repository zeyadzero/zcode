"""Row 77: the shell-trace tab says what it wants before the first run."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n, shelltrace  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def has_arabic(t):
    return any("\u0600" <= ch <= "\u06ff" for ch in t)


panel = shelltrace.ShellTracePanel()
i18n.apply_language(panel, "en", app)
check("in English the panel says what it wants", panel.status.text().startswith("pick a .sh file"),
      panel.status.text())
check("and the empty detail pane explains itself", "trace step" in panel.detail.placeholderText(),
      panel.detail.placeholderText())

i18n.apply_language(panel, "ar", app)
check("in Arabic the same line speaks Arabic", has_arabic(panel.status.text())
      and "ملف" in panel.status.text(), panel.status.text())
check("and the pane hint is Arabic too", has_arabic(panel.detail.placeholderText()),
      panel.detail.placeholderText())

# the hint must not outlive a real run: the status line then reports what happened
panel.path.setText("/definitely/not/here.sh")
panel.run()
check("a run replaces the hint with its own result", panel.status.text() != "" and
      not panel.status.text().startswith("pick a .sh"), panel.status.text())

print("%d checks, %d failed" % (len(ran), len(fails)))
if fails:
    print("FAILS: " + ", ".join(fails))
sys.exit(1 if fails else 0)
