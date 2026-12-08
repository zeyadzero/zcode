"""Row 39: the note list shows a name (the date for a daily note), not a path tail."""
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


root = tempfile.mkdtemp(prefix="vault-labels-")
try:
    for rel in ("daily/2026-12-08.md", "notes/a.md", "other/a.md", "notes/b.md"):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write("# " + os.path.basename(rel)[:-3] + "\n")
    page = VaultPage(root=root)
    page.refresh()
    labels = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    check("a daily note shows its date", "2026-12-08" in labels, str(labels))
    check("no label is a path", not any("/" in l for l in labels), str(labels))
    check("a unique name stands alone", "b" in labels, str(labels))
    check("two notes with one name keep their folder", "a (notes)" in labels and "a (other)" in labels, str(labels))
    i = labels.index("2026-12-08")
    page._open_item(page.tree.topLevelItem(i))
    check("the label still opens the right note", page.current == "daily/2026-12-08.md", str(page.current))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
