#!/usr/bin/env python3
"""An extension can see which note is open, and says so when none is.

Row 39 / the notes library's extension API. Before this, an extension could list,
read and write notes but could not tell which one the person was looking at, so a
command like "stamp this note" had nothing to stamp. Measured on the API object
itself: it hands back the open note, "" when nothing is open, and "" instead of an
error when the panel has gone away.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import extapi

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


class V:
    def __init__(self, root):
        self.root = root

    def notes(self):
        return ["a.md"]

    def read(self, rel):
        return "text"

    def write(self, rel, text):
        self.written = (rel, text)


v = V(tempfile.mkdtemp())

api = extapi.Api(v, current=lambda: "notes/a.md")
ck(api.current_note() == "notes/a.md", "the open note is handed to the extension")

api2 = extapi.Api(v, current=lambda: "")
ck(api2.current_note() == "", "no note open is an empty string, not None")

api3 = extapi.Api(v)
ck(api3.current_note() == "", "an api built without a panel answers empty, not a crash")


def boom():
    raise RuntimeError("the panel is gone")


api4 = extapi.Api(v, current=boom)
ck(api4.current_note() == "", "a panel that raises is an empty answer, not a crash")


# a real extension file that uses it, loaded the way the panel loads one
root = tempfile.mkdtemp(prefix="extcur-")
os.makedirs(os.path.join(root, ".zcode", "extensions"), exist_ok=True)
with open(os.path.join(root, "a.md"), "w", encoding="utf-8") as fh:
    fh.write("سطر\n")
with open(os.path.join(root, ".zcode", "extensions", "stamp.py"), "w", encoding="utf-8") as fh:
    fh.write('''def register(api):
    def stamp():
        rel = api.current_note()
        if not rel:
            api.say("no note")
            return
        api.write_note(rel, api.read_note(rel) + "ختم\\n")
    api.add_command("اختم | stamp", stamp)
''')
vault = V(root)
vault.read = lambda rel: open(os.path.join(root, rel), encoding="utf-8").read()
vault.write = lambda rel, text: open(os.path.join(root, rel), "w", encoding="utf-8").write(text)

commands, problems = extapi.load(vault, current=lambda: "a.md")
ck(len(commands) == 1 and problems == [], "the extension loads: %r %r" % (commands, problems))
extapi.run_command(commands[0])
ck(open(os.path.join(root, "a.md"), encoding="utf-8").read() == "سطر\nختم\n",
   "the command wrote into the open note")

commands2, _ = extapi.load(vault, current=lambda: "")
extapi.run_command(commands2[0])
ck(open(os.path.join(root, "a.md"), encoding="utf-8").read() == "سطر\nختم\n",
   "with no note open the command writes nothing")

# a broken extension is still reported and does not take the good one with it
with open(os.path.join(root, ".zcode", "extensions", "bad.py"), "w", encoding="utf-8") as fh:
    fh.write("def register(api)\n    pass\n")
commands3, problems3 = extapi.load(vault, current=lambda: "a.md")
ck(len(commands3) == 1, "one broken file does not remove the working extension")
ck(len(problems3) == 1 and problems3[0][0] == "bad.py", "and it is named: %r" % (problems3,))

if fails:
    print("smoke_4015_ext_current: %d checks, %d failed" % (checks, len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("smoke_4015_ext_current: %d checks, all green" % checks)
