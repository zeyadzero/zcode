"""Row 38: the notes canvas — one card per note, a line per [[link]], positions saved in the vault.

Every check here reads the scene, not a widget's label: how many cards came out
of a real folder of notes, which links became lines and which were counted as
unresolved, where a moved card lands after a save and a fresh load, and whether
the line still ends on the card it belongs to after the card moves.
"""
import json
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

app = QApplication.instance() or QApplication([])
from zcode.vaultcanvas import (CANVAS_FILE, BOX_H, BOX_W, GRID_STEP_X, GRID_X, GRID_Y,
                               NoteCanvasScene, NotesCanvasPage, links_in)

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-canvas-")
try:
    open(os.path.join(root, "a.md"), "w", encoding="utf-8").write(
        "# A\n\nlinks to [[b]] and to [[c|alias]] and to [[ghost]]\n")
    open(os.path.join(root, "b.md"), "w", encoding="utf-8").write("# B\n\nsee [[c]]\n")
    open(os.path.join(root, "c.md"), "w", encoding="utf-8").write("# C\n\nnothing here\n")
    open(os.path.join(root, "d.md"), "w", encoding="utf-8").write("# D\n\n```\n[[b]]\n```\n")

    check("a note's [[links]] are read in order, alias kept as its target",
          links_in("see [[b]] and [[c|alias]]") == ["b", "c"],
          repr(links_in("see [[b]] and [[c|alias]]")))
    check("a [[link]] inside a fenced code block is not a link",
          links_in("```\n[[b]]\n```\n") == [], repr(links_in("```\n[[b]]\n```\n")))
    check("the same target twice is one link",
          links_in("[[b]] then [[b]]") == ["b"], repr(links_in("[[b]] then [[b]]")))

    scene = NoteCanvasScene()
    n, e, u = scene.load(root)
    check("one card per note in the folder", n == 4 and len(scene.boxes) == 4, "%r" % (n,))
    check("a line for every link whose target is in the vault", e == 3 and len(scene.edges) == 3, "%r" % (e,))
    check("a link to a note that is not in the vault is counted, not drawn", u == 1, "%r" % (u,))
    check("cards with no saved position sit on the grid",
          scene.boxes["a.md"].pos().x() == GRID_X and scene.boxes["a.md"].pos().y() == GRID_Y,
          repr((scene.boxes["a.md"].pos().x(), scene.boxes["a.md"].pos().y())))
    check("the second card is one grid step to the right",
          scene.boxes["b.md"].pos().x() == GRID_X + GRID_STEP_X,
          repr(scene.boxes["b.md"].pos().x()))

    scene.boxes["a.md"].setPos(420.0, 260.0)
    app.processEvents()
    ends = scene.edges[0]._ends()
    moved = [ed for ed in scene.edges if ed.src is scene.boxes["a.md"]]
    check("the line still starts on the card after it moves",
          bool(moved) and moved[0]._ends()[0].x() == 420.0 + BOX_W / 2.0,
          repr(moved[0]._ends()[0].x()) if moved else "no edge from a.md")

    path = scene.save()
    check("the board is saved inside the vault folder",
          os.path.dirname(path) == root and os.path.basename(path) == CANVAS_FILE, path)
    data = json.load(open(path, encoding="utf-8"))
    node = [x for x in data["nodes"] if x["rel"] == "a.md"]
    check("the saved file carries where each card sits",
          bool(node) and node[0]["x"] == 420.0 and node[0]["y"] == 260.0, repr(node))

    again = NoteCanvasScene()
    again.load(root)
    check("a fresh load puts the card back where it was saved",
          (again.boxes["a.md"].pos().x(), again.boxes["a.md"].pos().y()) == (420.0, 260.0),
          repr((again.boxes["a.md"].pos().x(), again.boxes["a.md"].pos().y())))

    # the cards have to actually draw: render the board and count ink, because a
    # paint() that raises still leaves every geometry check above green.
    from PyQt5.QtGui import QImage, QPainter
    img = QImage(700, 400, QImage.Format_ARGB32)
    img.fill(0)
    painter = QPainter(img)
    scene.render(painter)
    painter.end()
    ink = sum(1 for y in range(0, 400, 4) for x in range(0, 700, 4) if img.pixelColor(x, y).alpha() > 0
              and img.pixelColor(x, y).name() != "#000000")
    check("the board draws ink on the canvas, not just geometry", ink > 200, "ink=%d" % ink)

    page = NotesCanvasPage()
    page.resize(900, 600)
    page.open_vault(root)
    check("the page reads the folder and says what it found",
          "4" in page.info.text() and "3" in page.info.text(), page.info.text())
    check("fit leaves a usable zoom",
          abs(page.view.transform().m11()) > 0.05, repr(page.view.transform().m11()))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\nsmoke_3985_vaultcanvas: %d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
