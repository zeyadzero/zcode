#!/usr/bin/env python3
"""Row 435: the canvas vault path must show the home as `~`, and still open what it shows.

Same rule as row 429 (status bar) and row 432 (runbook steps): a path shown to the user names
their own machine, not the account it was captured on. Here the field is also an input, so the
fix has two halves: show `~/vault`, and expand `~` when opening, or the canvas would open
nothing and look broken.
"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

home = tempfile.mkdtemp(prefix="zc435_home_")
os.environ["HOME"] = home
vault = os.path.join(home, "vault")
os.makedirs(vault)
open(os.path.join(vault, "one.md"), "w", encoding="utf-8").write("# واحد\n\nيشير إلى [[two]]\n")
open(os.path.join(vault, "two.md"), "w", encoding="utf-8").write("# اثنان\n\nيشير إلى [[one]]\n")

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.vaultcanvas import NotesCanvasPage

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

p = NotesCanvasPage()
check("the field is empty before a vault is chosen", p.path_e.text() == "", repr(p.path_e.text()))

# what the user types: the home directory as ~
p.path_e.setText("~/vault")
p.open_vault()
for _ in range(5):
    app.processEvents()

check("the vault was opened from the ~ path", p.scene.root == vault, "root=%r" % (p.scene.root,))
check("the two notes are on the board", len(p.scene.boxes) == 2, "boxes=%d" % len(p.scene.boxes))
check("the link between them was read", len(p.scene.edges) >= 1, "edges=%d" % len(p.scene.edges))
check("the field shows the home as ~", p.path_e.text().startswith("~"), "shown=%r" % p.path_e.text())
check("the shooting account name is gone from the field", home not in p.path_e.text(),
      "shown=%r" % p.path_e.text())

# picking a folder from the dialog stores a real path: it must be shown shortened too
p2 = NotesCanvasPage()
p2.open_vault(vault)
for _ in range(5):
    app.processEvents()
check("a picked folder is shown as ~ as well", p2.path_e.text().startswith("~"),
      "shown=%r" % p2.path_e.text())
check("the picked folder still opened", p2.scene.root == vault, "root=%r" % (p2.scene.root,))

print()
print("%d checks, %d failed" % (7, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
