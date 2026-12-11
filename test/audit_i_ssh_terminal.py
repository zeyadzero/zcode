"""Row 247: the «Shell in terminal» button really opens a shell on the server.

The whole app is built (MainWindow), the remote panel inside it is pointed at a
real paramiko server, the real button is clicked, and the terminal tab the app
wires it to is asked for the server's answer. A button that quietly does
nothing passes every argv test there is, which is why this one is driven.

    python3 test/audit_i_ssh_terminal.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_ssh_term_home_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from ssh_fixture import USER, start            # noqa: E402
from PyQt5.QtWidgets import QApplication       # noqa: E402

app = QApplication([])

from zcode.mainwindow import MainWindow        # noqa: E402

PORT, ROOT, KEY = start(sudo="ok")
MUT = os.environ.get("SSH_MUTATION", "")      # red proof: a button that is never wired to a terminal
import secrets                                  # noqa: E402
TOKEN = "REMOTE_" + secrets.token_hex(4)        # exists only on the server's HOME
for name, body in (("notes.txt", "row 247\n"), ("README.md", "# remote\n"),
                   ("marker.txt", TOKEN + "\n")):
    with open(os.path.join(ROOT, name), "w") as f:
        f.write(body)
os.makedirs(os.path.join(ROOT, "releases"), exist_ok=True)
print("server on 127.0.0.1:%d, home %s" % (PORT, ROOT))

bad = 0


def ck(ok, what, detail=""):
    global bad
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
    mw.remote_ws.run_in_terminal = None       # the defect this test has to catch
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
    if panel.list.count() >= 1:
        break
    time.sleep(0.01)
ck(panel.list.count() >= 3, "the panel connected and listed the server's files",
   "%d rows" % panel.list.count())

before = mw.terminal.count() if hasattr(mw.terminal, "count") else None
panel.term_btn.click()                      # the real button
pump(1.0)
tab = mw.terminal.current()
ck(tab is not None, "the button left a terminal tab in front")
launch_text = screen_text(tab) if tab is not None else ""
ck("zcuser@127.0.0.1" in launch_text and "ssh" in launch_text,
   "the tab was handed the ssh command for this server, not a local shell",
   repr(launch_text[:200]))

seen = ""
if tab is not None:
    # the far side announces itself; typing before that lands in the local shell and is lost
    end = time.time() + 25
    while time.time() < end:
        app.processEvents()
        seen = screen_text(tab)
        if "ZC_REMOTE_SHELL_READY" in seen:
            break
        time.sleep(0.05)
    ck("ZC_REMOTE_SHELL_READY" in seen, "the tab reached the server's shell", repr(seen[-120:]))
    # wait for the far side's prompt before typing, then try twice: a line typed into the
    # gap between "connected" and "reading" is lost, and that is the harness's fault
    for attempt in range(2):
        end = time.time() + 12
        while time.time() < end:
            app.processEvents()
            seen = screen_text(tab)
            if attempt == 0 and ("$ " in seen or "# " in seen):
                break
            if TOKEN in seen:
                break
            time.sleep(0.05)
        if TOKEN in seen:
            break
        mw.terminal.run_command("cat ~/marker.txt")
        end = time.time() + 12
        while time.time() < end:
            app.processEvents()
            seen = screen_text(tab)
            if TOKEN in seen:
                break
            time.sleep(0.05)
ck(TOKEN in seen,
   "a command typed in that tab read a file that exists only on the server",
   repr(seen[-300:]) if seen else "empty screen")


mw.close()
print("%d checks, %d failed" % (5, bad))
sys.exit(1 if bad else 0)
