"""Extensions: a small Python file in the library that adds commands, and a panel
that offers them without breaking when one of them is wrong."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtTest import QTest
from PyQt5.QtCore import QPoint
from PyQt5.QtWidgets import QApplication, QFrame
app = QApplication(sys.argv)

from zcode import extapi
from zcode.mdvault import Vault
from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

root = tempfile.mkdtemp()
open(os.path.join(root, "note.md"), "w", encoding="utf-8").write("# note\n")
v = Vault(root)
ext = extapi.extension_dir(root)
os.makedirs(ext, exist_ok=True)

ck(extapi.discover(root) == [], "a library with no extension folder found %r" % extapi.discover(root))
commands, problems = extapi.load(v)
ck(commands == [] and problems == [], "an empty library loaded %r / %r" % (commands, problems))

# a good extension: one command that writes a note, one that reads
open(os.path.join(ext, "hello.py"), "w", encoding="utf-8").write(
    "def register(api):\n"
    "    api.add_command('say hello', lambda: api.say('hello from an extension'))\n"
    "    def stamp():\n"
    "        api.write_note('stamped.md', '# stamped\\n')\n"
    "    api.add_command('stamp a note', stamp)\n")

# a broken one: a syntax error
open(os.path.join(ext, "broken.py"), "w", encoding="utf-8").write("def register(api)\n  pass\n")

# one that raises while registering
open(os.path.join(ext, "angry.py"), "w", encoding="utf-8").write(
    "def register(api):\n    raise RuntimeError('nope')\n")

# one with no register at all
open(os.path.join(ext, "empty.py"), "w", encoding="utf-8").write("X = 1\n")

# a file starting with _ is not an extension
open(os.path.join(ext, "_draft.py"), "w", encoding="utf-8").write("raise SystemExit\n")

ck(len(extapi.discover(root)) == 4, "discover found %d files, expected 4"
   % len(extapi.discover(root)))

commands, problems = extapi.load(v)
ck(len(commands) == 2, "the good extension registered %d commands, expected 2" % len(commands))
ck([c["name"] for c in commands] == ["say hello", "stamp a note"],
   "the commands are %r" % ([c["name"] for c in commands],))
ck(len(problems) == 3, "the broken files were reported as %r" % (problems,))
names = [p[0] for p in problems]
ck("broken.py" in names, "the syntax error was not reported: %r" % names)
ck("angry.py" in names, "the extension that raised was not reported: %r" % names)
ck("empty.py" in names, "the extension with no register was not reported: %r" % names)
ck(any("register" in p[1] for p in problems if p[0] == "empty.py"),
   "the report does not say what was missing: %r" % problems)

# running a command does what it says, and a crash comes back as a sentence
problem = extapi.run_command(commands[1])
ck(problem is None, "a good command reported %r" % problem)
ck(os.path.exists(os.path.join(root, "stamped.md")), "the command did not write its note")
bad = extapi.run_command({"name": "boom", "run": lambda: 1 / 0})
ck(bad is not None and "ZeroDivisionError" in bad, "a crashing command reported %r" % bad)

# the panel: the commands are in the palette and the panel says what loaded
page = VaultPage(root=root)
page.resize(1200, 760)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
cmds, probs = page.load_extensions()
ck(len(cmds) == 2, "the panel loaded %d commands" % len(cmds))
ck(len(probs) == 3, "the panel reported %d problems" % len(probs))
ck("2" in page.status.text() and "3" in page.status.text(),
   "the status line does not carry both counts: %r" % page.status.text())
rows = page.palette_commands()
names = [r[0] for r in rows]
ck(any("say hello" in n for n in names), "the extension command is not in the palette: %r" % names[-4:])
ck(any("Reload extensions" in n or "حدّث الإضافات" in n for n in names),
   "there is no way to reload extensions from the palette")

# running an extension command from the palette says something on the status line
row = [r for r in rows if "say hello" in r[0]][0]
row[2]()
QTest.qWait(100)
ck("hello from an extension" in page.status.text(),
   "the extension's own line did not reach the status: %r" % page.status.text())

# a command that crashes does not take the panel with it
bad_row = ("boom", "", page._extension_runner({"name": "boom", "run": lambda: 1 / 0}))
bad_row[2]()
ck("ZeroDivisionError" in page.status.text(),
   "a crashing extension command said %r" % page.status.text())
ck(page.isVisible(), "the panel went away when an extension crashed")


# the status sentence: it starts with a verb, never with the number, and the
# Latin reason sits on a line of its own
from zcode import i18n
page.status.setText("")
i18n.apply_language(page, "ar")
cmds, probs = page.load_extensions()
line = page.status.text()
ck(line.strip()[:1] not in "0123456789", "the status line starts with a digit: %r" % line)
ck("نجحت" in line, "the status line does not say what succeeded: %r" % line)
ck("\n" in line, "the reason is not on a line of its own: %r" % line)
ck(probs[0][1].split(":")[0] in line, "the reason is missing: %r / %r" % (line, probs[0][1]))

# every button stays inside its bar, at the width in the frame and in a narrower
# window: the row folds instead of running off the edge
from PyQt5.QtWidgets import QPushButton
def clipped():
    bad = []
    for bar in page.findChildren(QFrame):
        if bar.objectName() != "pageBar":
            continue
        for b in bar.findChildren(QPushButton):
            if not b.isVisible():
                continue
            r = b.geometry()
            if r.right() > bar.width() + 1 or r.bottom() > bar.height() + 1 or r.left() < -1:
                bad.append(("outside", b.text()[:18], r.left(), r.right(), bar.width()))
            elif r.width() + 1 < b.sizeHint().width():
                # squeezed below what its own text needs: the label is cut, which is
                # what a plain row does instead of folding
                bad.append(("squeezed", b.text()[:18], r.width(), b.sizeHint().width(), bar.width()))
    return bad
for width in (1250, 1000, 860):
    page.resize(width, 760)
    QTest.qWait(250)
    page.layout().activate()
    QTest.qWait(120)
    bad = clipped()
    ck(not bad, "at %d px these buttons fall outside their bar: %r" % (width, bad[:4]))
    # the panel itself has to fit the window: a plain row of fourteen buttons has a
    # minimum width wider than the window, so it hangs off the edge
    need = page.minimumSizeHint().width()
    ck(need <= width, "at %d px the panel needs %d px of width" % (width, need))
    off = [b.text()[:18] for b in page.findChildren(QPushButton)
           if b.isVisible() and b.mapTo(page, QPoint(0, 0)).x() + b.width() > width + 1]
    ck(not off, "at %d px these buttons are past the window edge: %r" % (width, off[:4]))
ck(page.width() > 0, "the panel has no width")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
