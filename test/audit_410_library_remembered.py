"""Row 410: the notes library is remembered between launches.

Decided 16 Dec 19:15. The page could always open a library; what it never did was remember
one, so every launch started on an empty pages screen and the frames rig saw "no library"
every round.

Covered here, each read from the widget and from the file on disk:
  a  save a library, build the page again, and the library is back
  b  the saved folder is gone: empty state, and a line that names the saved path
  c  first run (no settings file at all): empty state, and no missing-library line
  d  a new library overwrites the saved one, and nothing is written inside the user's folder

    xvfb-run -a python3 test/audit_410_library_remembered.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_410_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import vaultui                      # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=10):
    for _ in range(k):
        app.processEvents()


def lib(name):
    d = os.path.join(os.environ["HOME"], name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "alpha.md"), "w", encoding="utf-8") as f:
        f.write("# Alpha\n")
    return d


def tree_titles(page):
    from PyQt5.QtWidgets import QTreeWidget
    out = []
    for t in page.findChildren(QTreeWidget):
        def walk(it):
            for i in range(it.childCount()):
                c = it.child(i)
                out.append(c.text(0))
                walk(c)
        walk(t.invisibleRootItem())
    return out


settings = os.path.join(os.environ["HOME"], ".zcode", "pages_library.json")

# c) first run: nothing saved
ck(not os.path.exists(settings), "first run: no settings file yet")
p = vaultui.VaultPage()
pump()
ck(not tree_titles(p), "first run: the page opens empty", str(tree_titles(p))[:40])
note = getattr(p, "missing_note", None)
ck(note is not None and note.isHidden(), "first run: no missing-library line")

# a) save a library, then build the page again
d1 = lib("lib-one")
p.set_root(d1)
pump()
ck(os.path.exists(settings), "saving a library wrote its path to ~/.zcode", settings)
saved = json.load(open(settings, encoding="utf-8"))
ck(saved.get("root") == d1, "the file holds the path that was opened", str(saved)[:80])
ck(not [f for f in os.listdir(d1) if f.startswith(".zcode")],
   "nothing was written inside the user's library folder", str(os.listdir(d1)))
p2 = vaultui.VaultPage()
pump()
ck(p2.vault.root == d1, "a new page comes back on the saved library", p2.vault.root)
ck("Alpha" in tree_titles(p2), "and the saved library's notes are listed", str(tree_titles(p2))[:40])

# d) a second library overwrites the first
d2 = lib("lib-two")
p2.set_root(d2)
pump()
saved = json.load(open(settings, encoding="utf-8"))
ck(saved.get("root") == d2, "opening another library overwrites the saved path", saved.get("root"))

# b) the saved folder disappears
shutil.rmtree(d2)
p3 = vaultui.VaultPage()
pump()
ck(not tree_titles(p3), "the deleted library leaves the page empty", str(tree_titles(p3))[:40])
note = getattr(p3, "missing_note", None)
ck(note is not None and not note.isHidden(), "and a line says the saved library is missing")
ck(note is not None and d2 in note.text(),
   "the line names the saved path, so it can be found again", note.text()[:90] if note else "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
