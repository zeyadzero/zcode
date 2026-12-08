"""Row 40 / R37a: the library draws pages under their parent."""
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


root = tempfile.mkdtemp(prefix="vault-tree-")
try:
    def w(rel, text):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p) or root, exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)

    w("home.md", "---\ntitle: Home\norder: 1\n---\n")
    w("projects/index.md", "---\ntitle: Projects\nparent: home.md\n---\n")
    w("projects/alpha.md", "---\ntitle: Alpha\nparent: projects/index.md\n---\n")
    w("loose.md", "---\ntitle: Loose\n---\n")

    page = VaultPage(root=root)
    page.refresh()
    tops = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    check("two pages at the top", sorted(tops) == ["Home", "Loose"], str(tops))
    home = [page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())
            if page.tree.topLevelItem(i).text(0) == "Home"][0]
    check("Projects sits under Home", home.childCount() == 1 and home.child(0).text(0) == "Projects",
          str([home.child(i).text(0) for i in range(home.childCount())]))
    check("Alpha sits under Projects", home.child(0).childCount() == 1
          and home.child(0).child(0).text(0) == "Alpha")
    page._open_item(home.child(0).child(0))
    check("a nested page opens by its path", page.current == "projects/alpha.md", str(page.current))

    page.search.setText("Alpha")
    page.fill_tree()
    found = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    check("a search result is listed flat", "Alpha" in found, str(found))
    page.search.setText("")
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
