"""Row 39 / R35e: the Daily note button creates the note once and does not reload it."""
import datetime
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-btn-")
try:
    page = VaultPage(root=root)
    rel = page.vault.daily_rel()
    check("no note before the press", not os.path.exists(page.vault.path_of(rel)))

    page.daily_btn.click()
    check("press creates today's note", os.path.exists(page.vault.path_of(rel)), rel)
    check("the editor shows it", page.current == rel and page.editor.toPlainText().startswith(
        "# " + datetime.date.today().isoformat()), page.editor.toPlainText()[:40])

    page.editor.setPlainText("typed but not saved yet\n")
    page.daily_btn.click()
    check("second press keeps the typed text", page.editor.toPlainText() == "typed but not saved yet\n",
          repr(page.editor.toPlainText()))
    notes = [n for n in page.vault.notes() if n.startswith("daily/")]
    check("still exactly one daily note", len(notes) == 1, str(notes))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
