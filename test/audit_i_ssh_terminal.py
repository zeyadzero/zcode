"""Row 247: the «Shell in terminal» button really opens an interactive shell.

The whole app is built (MainWindow), the remote panel inside it is pointed at a
real paramiko server, the real button is clicked, and the terminal tab the app
wires it to is asked for the server's answers. A button that quietly does
nothing passes every argv test there is, which is why this one is driven.

An interactive shell is not "a command ran": it needs a controlling terminal.
So the tab is asked for `tty` (it must name a /dev/pts, not "not a tty"), for a
background job that `jobs` reports, for Ctrl-Z that stops it and `fg` that
brings it back, and for `sudo -S` that reads a password from the tab itself.

    python3 test/audit_i_ssh_terminal.py
    SSH_MUTATION=term  python3 test/audit_i_ssh_terminal.py     (red proof)
"""
import os
import secrets
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_ssh_term_home_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from ssh_fixture import PW, USER, start         # noqa: E402
from PyQt5.QtWidgets import QApplication        # noqa: E402

app = QApplication([])

from zcode.mainwindow import MainWindow         # noqa: E402

PORT, ROOT, KEY = start(sudo="ok")
MUT = os.environ.get("SSH_MUTATION", "")        # red proof: a button never wired to a terminal
TOKEN = "REMOTE_" + secrets.token_hex(4)        # exists only on the server's HOME
for name, body in (("notes.txt", "row 247\n"), ("README.md", "# remote\n"),
                   ("marker.txt", TOKEN + "\n")):
    with open(os.path.join(ROOT, name), "w") as f:
        f.write(body)
os.makedirs(os.path.join(ROOT, "releases"), exist_ok=True)
print("server on 127.0.0.1:%d, home %s, token %s" % (PORT, ROOT, TOKEN))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def screen_text(term):
    try:
        return "\n".join(term.view.screen.display)
    except Exception:
        return ""


mw = MainWindow()
if MUT == "term":
    mw.remote_ws.run_in_terminal = None         # the defect this test has to catch
mw._offer_recovery = lambda: None
mw.recovery.clear_all()
mw.resize(1400, 900)
mw.show()
pump(1.5)

panel = mw.remote_ws
ck(callable(panel.run_in_terminal),
   "the main window hands the remote panel a terminal to open a shell in",
   repr(panel.run_in_terminal))

panel.kind.setCurrentIndex(0)
panel.user.setText(USER)
panel.host.setText("127.0.0.1")
panel.port.setText(str(PORT))
panel.key.setText(KEY)
panel.connect_btn.click()
for _ in range(300):
    app.processEvents()
    if panel.list.count() >= 4:
        break
    time.sleep(0.01)
ck(panel.list.count() >= 4, "the panel connected and listed the server's files",
   "%d rows" % panel.list.count())

panel.term_btn.click()                          # the real button
pump(1.0)
tab = mw.terminal.current()
ck(tab is not None, "the button left a terminal tab in front")
launch_text = screen_text(tab) if tab is not None else ""
ck("zcuser@127.0.0.1" in launch_text and "ssh" in launch_text,
   "the tab was handed the ssh command for this server, not a local shell",
   repr(launch_text[:160]))


def wait_for(marker, seconds=20, text=None):
    """Pump until `marker` shows on the tab. Returns the screen text."""
    end = time.time() + seconds
    seen = screen_text(tab) if text is None else text
    while time.time() < end:
        app.processEvents()
        seen = screen_text(tab)
        if marker in seen:
            return seen
        time.sleep(0.05)
    return seen


def send(line):
    mw.terminal.run_command(line)


def key(data):
    # TerminalTabs forwards run_command but not write, so the raw bytes go to the tab itself
    t = mw.terminal.current()
    t.write(data)


seen = ""
if tab is not None:
    seen = wait_for("ZC_REMOTE_SHELL_READY", 25)
    ck("ZC_REMOTE_SHELL_READY" in seen, "the tab reached the server's shell", repr(seen[-120:]))
    seen = wait_for(TOKEN, 20, text=seen if TOKEN in seen else "")
    if TOKEN not in seen:
        send("cat ~/marker.txt")
        seen = wait_for(TOKEN, 15)
    ck(TOKEN in seen, "a command typed in that tab read a file that exists only on the server",
       repr(seen[-200:]))

    # 1. a controlling terminal: `tty` must name a device, not say "not a tty"
    send("tty")
    seen = wait_for("/dev/pts/", 15)
    ck("/dev/pts/" in seen and "not a tty" not in seen,
       "the shell inside the tab has a controlling terminal (tty prints /dev/pts/N)",
       repr([l for l in seen.splitlines() if "tty" in l or "/dev/" in l][-3:]))

    # 2. job control: a background job that `jobs` reports
    send("sleep 300 &")
    pump(0.8)
    send("jobs")
    seen = wait_for("Running", 15)
    ck("Running" in seen and "sleep 300" in seen,
       "a background job shows up in jobs", repr([l for l in seen.splitlines() if "sleep 300" in l][-2:]))

    # 3. Ctrl-Z stops the foreground job and fg brings it back
    send("sleep 300")
    pump(0.8)
    key(b"\x1a")                                # Ctrl-Z, through the tab's own pty
    seen = wait_for("Stopped", 15)
    ck("Stopped" in seen, "Ctrl-Z stops the foreground job (the signal reached it)",
       repr(seen[-200:]))
    send("fg")
    pump(0.8)
    key(b"\x03")                                # Ctrl-C kills it again
    pump(0.5)
    send("echo BACK_$((1+1))")                  # a check that can fail: is the prompt listening?
    seen = wait_for("BACK_2", 15)
    ck("BACK_2" in seen, "after fg and Ctrl-C the shell is listening again", repr(seen[-160:]))

    # 4. sudo that asks for a password reads it from this tab
    send("sudo -S id")
    pump(1.0)
    send(PW)                                    # the password, typed into the tab
    seen = wait_for("SUDO_READ:" + PW, 15)
    ck("SUDO_READ:" + PW in seen,
       "sudo that asks for a password read it from the tab itself",
       repr([l for l in seen.splitlines() if "SUDO_READ" in l][-2:]))
    # real sudo turns the tty's echo off while it reads. If the password is on the
    # screen, echo-off did not travel through our pty - that is a real defect.
    leaked = [l for l in seen.splitlines() if PW in l and "SUDO_READ" not in l]
    ck(not leaked, "the password sudo read never appeared on the tab (echo was off)",
       repr(leaked[:2]))

mw.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
