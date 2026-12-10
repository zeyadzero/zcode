"""Row 71 / file tree: delete moves the item to the app's own trash with a
manifest, and undo puts it back where it was.

The register said the delete was permanent with no trash. The code has had a
trash and an undo since 3.92.x, so this measures the real thing: the item leaves
the tree, lands in the trash under a timestamped folder with a manifest that
records the original path, and comes back byte-identical.
"""
import os, sys, tempfile, json, shutil
HOME = tempfile.mkdtemp(prefix="zc-4021-home-")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.explorer import FileExplorer

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


root = tempfile.mkdtemp(prefix="zc-4021-tree-")
f = os.path.join(root, "keep.txt")
open(f, "w", encoding="utf-8").write("first line\nsecond line\n")
sub = os.path.join(root, "folder")
os.makedirs(sub)
open(os.path.join(sub, "inner.txt"), "w", encoding="utf-8").write("inner\n")

ex = FileExplorer()
ex.set_root(root)
app.processEvents()
trash = ex.TRASH
ck(trash and not os.path.isdir(os.path.join(trash, "nothing")), "the explorer has a trash directory: %s" % trash)

ck(ex.delete(f, confirmed=False) is False, "answering no deletes nothing")
ck(os.path.isfile(f), "the file is still there after no")

ok = ex.delete(f, confirmed=True)
app.processEvents()
ck(ok is True, "answering yes deletes")
ck(not os.path.exists(f), "the file left its place")
entries = sorted(os.listdir(trash)) if os.path.isdir(trash) else []
ck(len(entries) == 1, "one trash entry was made (%d)" % len(entries))
man = os.path.join(trash, entries[0], "manifest.json") if entries else ""
ck(os.path.isfile(man), "the entry carries a manifest")
if os.path.isfile(man):
    m = json.load(open(man, encoding="utf-8"))
    item = (m.get("items") or [{}])[0]
    ck(item.get("path") == os.path.abspath(f), "the manifest records the original path: %s" % item.get("path"))
    ck(os.path.isfile(item.get("trash", "")), "and the file really sits in the trash")

from zcode import i18n as _i18n
_real_ask = _i18n.ask_yes_no
_i18n.ask_yes_no = lambda *a, **k: True      # the undo asks "put it back?" first
n = ex.undo_last_delete()
app.processEvents()
ck(n == 1, "undo brings one item back (%r)" % (n,))
ck(os.path.isfile(f), "the file is back at its own path")
ck(open(f, encoding="utf-8").read() == "first line\nsecond line\n", "with the same bytes")

ok = ex.delete(sub, confirmed=True)
app.processEvents()
ck(ok is True and not os.path.exists(sub), "a folder and everything in it moves too")
n = ex.undo_last_delete()
app.processEvents()
ck(n == 1 and os.path.isfile(os.path.join(sub, "inner.txt")), "and undo brings the folder back with its content")
_i18n.ask_yes_no = _real_ask

asked = {}
real = FileExplorer.delete


def capture(self, p, confirmed=None):
    from zcode import i18n
    orig = i18n.ask_yes_no

    def spy(parent, title, text, *a, **k):
        asked["title"], asked["text"] = title, text
        return False
    i18n.ask_yes_no = spy
    try:
        return real(self, p, confirmed=confirmed)
    finally:
        i18n.ask_yes_no = orig


capture(ex, f)
ck("keep.txt" in asked.get("text", ""), "the confirm sentence names the file it will move")
ck(" | " not in asked.get("title", ""), "the confirm title is one language: %r" % asked.get("title"))

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
