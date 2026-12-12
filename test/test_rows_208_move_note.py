"""Row 208 -- moving a note to another folder, and the links that named it.

The row's gap: a rename only ever changed the name inside the same folder. Moving is the same vault
operation (Vault.rename already makes the target folder and repoints every [[link]]), so it is
driven here on a real vault with two folders and a note that links to the one being moved.

Run: xvfb-run -a python3 test/test_rows_208_move_note.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mdvault import Vault  # noqa: E402
from zcode.vaultui import VaultPage  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r208-")
os.makedirs(os.path.join(d, "projects"), exist_ok=True)
open(os.path.join(d, "target.md"), "w", encoding="utf-8").write("# target\n\nbody\n")
open(os.path.join(d, "ref.md"), "w", encoding="utf-8").write("# ref\n\nsee [[target]] for the details\n")

page = VaultPage(None)
try:
    page.vault = Vault(d)
except Exception:
    pass
page.resize(1100, 700)
page.show()
app.processEvents()
page.fill_tree()
page.open_note("target.md")
app.processEvents()
print("   note open: %r" % page.current)

if not hasattr(page, "move_note"):
    check("208 the page offers a move", False, True)
    sys.exit(1)

newrel = page.move_note(os.path.join(d, "projects"))
app.processEvents()
print("   move_note -> %r" % newrel)
check("208 the note moved to the chosen folder", newrel, os.path.join("projects", "target.md"))
check("208 the file is in the new folder", os.path.exists(os.path.join(d, "projects", "target.md")), True)
check("208 and gone from the old one", os.path.exists(os.path.join(d, "target.md")), False)
ref = open(os.path.join(d, "ref.md"), encoding="utf-8").read()
print("   the linking note now reads: %r" % ref.strip().splitlines()[-1])
# a bare [[target]] resolves by name anywhere in the vault, so it does not need rewriting;
# what matters is that it still resolves to the note in its new folder.
resolved = page.vault.resolve("target")
print("   [[target]] now resolves to: %r" % resolved)
check("208 the link still resolves to the moved note", resolved, os.path.join("projects", "target.md"))
check("208 and the linking note was left as written", "[[target]]" in ref, True)
check("208 the page followed the note", page.current, os.path.join("projects", "target.md"))

# a folder outside the vault is refused
outside = tempfile.mkdtemp(prefix="r208-out-")
check("208 a folder outside the vault is refused", page.move_note(outside), None)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
