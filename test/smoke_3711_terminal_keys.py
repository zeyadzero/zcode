"""3.71.0: terminal keyboard contract. Real key events against a real PTY:
Ctrl+Shift+C copies the selection to the clipboard, Ctrl+Shift+V pastes
clipboard text into the PTY (bracketed paste when the program enables it),
and Ctrl+Shift+A is forwarded to the shell as the zeroshell select-all
sequence instead of being swallowed as an IDE shortcut."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

app = QApplication([])
from zcode.terminal import TerminalTabs
from zcode.emulator import EmulatorView
from zcode import emulator

tw = TerminalTabs(None)
tw.resize(900, 500)
tw.show()
for _ in range(30):
    app.processEvents()
ed = tw.findChildren(EmulatorView)[0]
ed.setFocus()
time.sleep(1.0)
for _ in range(20):
    app.processEvents()
sent = []
ed.send.connect(lambda b: sent.append(b))

ed.select_all()
sent.clear()
QTest.keyClick(ed, Qt.Key_C, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
chk("Ctrl+Shift+C copies selection to clipboard", bool(app.clipboard().text().strip()))
chk("Ctrl+Shift+C with a selection sends nothing to the PTY", b"".join(sent) == b"", repr(b"".join(sent)))

# zeroshell contract: NO widget selection -> the shell gets the copy sequence
ed.sel = None
app.clipboard().setText("MARKER-UNCHANGED")
sent.clear()
QTest.keyClick(ed, Qt.Key_C, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
data = b"".join(sent)
chk("Ctrl+Shift+C without selection sends zeroshell copy sequence", data == emulator.ZS_COPY, "%r != %r" % (data, emulator.ZS_COPY))
chk("clipboard untouched when the shell owns the copy", app.clipboard().text() == "MARKER-UNCHANGED")

app.clipboard().setText("echo z3711")
sent.clear()
QTest.keyClick(ed, Qt.Key_V, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
data = b"".join(sent)
chk("Ctrl+Shift+V pastes into the PTY", b"echo z3711" in data, repr(data[:50]))
chk("paste uses bracketed paste for a program that asked", data.startswith(b"\x1b[200~"), repr(data[:12]))

sent.clear()
QTest.keyClick(ed, Qt.Key_A, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
data = b"".join(sent)
want = emulator.ZS_SELECT_ALL
chk("Ctrl+Shift+A forwards the zeroshell select-all sequence", data == want, "%r != %r" % (data, want))
chk("select-all sequence is not plain Ctrl+A", data != b"\x01")

# plain Ctrl+A still goes through as readline begin-of-line
sent.clear()
QTest.keyClick(ed, Qt.Key_A, Qt.ControlModifier)
app.processEvents()
chk("plain Ctrl+A still sent as 0x01", b"".join(sent) == b"\x01")

# interactive tabs never inherit SSH_ASKPASS plumbing (zeroshell 1.20.9 leak class)
os.environ["SSH_ASKPASS"] = "/usr/bin/ssh-askpass"
os.environ["SSH_ASKPASS_REQUIRE"] = "prefer"
from zcode.terminal import PtyTerminal
tab = tw.tabs.currentWidget()
term = tab if isinstance(tab, PtyTerminal) else tab.findChild(PtyTerminal)
argv, env = term._argv_env()
chk("SSH_ASKPASS stripped from interactive tab env", "SSH_ASKPASS" not in env)
chk("SSH_ASKPASS_REQUIRE neutralised (absent or never) in interactive tab env", env.get("SSH_ASKPASS_REQUIRE") in (None, "never"))
os.environ.pop("SSH_ASKPASS", None)
os.environ.pop("SSH_ASKPASS_REQUIRE", None)

print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
