"""Extensions: a small Python file in the library that adds commands, and a panel
that offers them without breaking when one of them is wrong."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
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

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
