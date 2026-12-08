"""Row 39: a note keeps the copies it had before, the way the code editor does."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import localhistory, vaultui  # noqa: E402
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-hist-")
store_dir = tempfile.mkdtemp(prefix="vault-hist-store-")
try:
    page = VaultPage(root=root)
    page.hist = localhistory.HistoryStore(store_dir)
    page.vault.write("note.md", "first\n")
    page.open_note("note.md")

    path = page.vault.path_of("note.md")
    check("a fresh note has no history yet", page.hist.entries(path) == [], str(page.hist.entries(path)))

    page.editor.setPlainText("second\n")
    page.save()
    entries = page.hist.entries(path)
    check("saving keeps the version it replaced", len(entries) == 1, str(len(entries)))
    kept = open(entries[0][1], encoding="utf-8").read() if entries else ""
    check("and that version is the text that was there before", kept == "first\n", kept[:20])
    check("the file itself holds the new text", page.vault.read("note.md") == "second\n")

    page.editor.setPlainText("third\n")
    page.save()
    check("a second change keeps a second copy", len(page.hist.entries(path)) == 2,
          str(len(page.hist.entries(path))))

    page.editor.setPlainText("third\n")
    page.save()
    check("saving with no change adds nothing", len(page.hist.entries(path)) == 2,
          str(len(page.hist.entries(path))))

    # the button says what it found instead of opening an empty dialog
    page.current = "note.md"
    page.hist = localhistory.HistoryStore(store_dir)
    check("the history button exists", page.hist_btn.text().endswith("history"), page.hist_btn.text())

    empty_page = VaultPage(root=root)
    empty_page.hist = localhistory.HistoryStore(tempfile.mkdtemp(prefix="vault-hist-empty-"))
    empty_page.open_note("note.md")
    empty_page.note_history()
    check("with no copies it says so on the status line",
          "مفيش نسخ" in empty_page.status.text() or "no earlier copies" in empty_page.status.text(),
          empty_page.status.text())
finally:
    shutil.rmtree(root, ignore_errors=True)
    shutil.rmtree(store_dir, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
