"""Row 40: opening a database page in the notes library shows its table, not the text."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode import pages  # noqa: E402
from zcode.mdvault import Vault  # noqa: E402
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vaultdb-")
try:
    vault = Vault(root)
    rel = pages.db_create(vault, "Tasks", [{"name": "Title", "type": "text"},
                                           {"name": "Points", "type": "number"}])
    pages.db_add_row(vault, rel, {"Title": "Ship 1.0", "Points": 5})
    pages.db_add_row(vault, rel, {"Title": "Write docs", "Points": 2})
    note = pages.new_page(vault, "Plain note")

    page = VaultPage(root=root)
    page.resize(1100, 700)
    page.show()
    app.processEvents()

    page.open_note(rel)
    app.processEvents()
    check("a database page opens its table", page.dbview is not None and page.dbview.isVisible())
    check("the markdown editor steps aside for the table", not page.editor.isVisible())
    check("the table carries the rows", page.dbview.table.rowCount() == 2,
          str(page.dbview.table.rowCount()))
    check("the status says it is a database", "Tasks.md" in page.status.text(), page.status.text())

    page.open_note(note)
    app.processEvents()
    check("a plain note opens the editor again", page.editor.isVisible())
    check("the table steps aside", page.dbview is None or not page.dbview.isVisible())
    check("the note's own text is in the editor", page.editor.toPlainText().strip() != "")

    page.open_note(rel)
    app.processEvents()
    check("coming back to the database still shows its table",
          page.dbview.isVisible() and page.dbview.table.rowCount() == 2)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
