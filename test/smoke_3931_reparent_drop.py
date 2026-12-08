"""Row 40 / R37a: dropping a page on another re-parents it, and a loop is refused."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.vaultui import VaultPage, _PageTree  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-drop-")
try:
    open(os.path.join(root, "a.md"), "w", encoding="utf-8").write("---\ntitle: A\n---\n\n# A\n")
    open(os.path.join(root, "b.md"), "w", encoding="utf-8").write("---\ntitle: B\n---\n\n# B\n")
    page = VaultPage(root=root)
    page.refresh()

    check("the tree takes drops", isinstance(page.tree, _PageTree)
          and page.tree.acceptDrops() and page.tree.dragEnabled())

    check("b moves under a", page._reparent("b.md", "a.md") is True)
    check("the frontmatter says so", "parent: a.md" in page.vault.read("b.md"), page.vault.read("b.md")[:40])
    top = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    check("and the tree redrew with b nested", top == ["A"], str(top))
    a = page.tree.topLevelItem(0)
    check("b is a child of a", a.childCount() == 1 and a.child(0).text(0) == "B",
          str([a.child(i).text(0) for i in range(a.childCount())]))

    check("a loop is refused", page._reparent("a.md", "b.md") is False)
    check("and the status says why", "تحت نفسها" in page.status.text() or "under itself" in page.status.text(),
          page.status.text())
    check("the file did not gain a parent", "parent:" not in page.vault.read("a.md"), page.vault.read("a.md")[:40])
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
