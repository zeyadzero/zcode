"""Row 247 frame: the app's own terminal tab, with a command that ran on the server.

    python3 test/frame_row247_terminal.py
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

from ssh_fixture import PW, USER, start        # noqa: E402
from framekit import _app, shoot               # noqa: E402

APP = _app()
from zcode.mainwindow import MainWindow        # noqa: E402

PORT, ROOT, KEY = start(sudo="ok")
TOKEN = "REMOTE_" + secrets.token_hex(4)
for name, body in (("notes.txt", "row 247\n"), ("marker.txt", TOKEN + "\n")):
    with open(os.path.join(ROOT, name), "w") as f:
        f.write(body)
os.makedirs(os.path.join(ROOT, "releases"), exist_ok=True)
print("server on 127.0.0.1:%d, home %s, token %s" % (PORT, ROOT, TOKEN))


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        APP.processEvents()
        time.sleep(0.01)


def screen_text(term):
    try:
        return "\n".join(term.view.screen.display)
    except Exception:
        return ""


mw = MainWindow()
mw._offer_recovery = lambda: None
mw.recovery.clear_all()
mw.resize(1400, 900)
mw.show()
mw.terminal_dock.setMinimumHeight(470)         # a taller dock, the way a user drags it up,
pump(1.5)                                      # before the tab exists so the pty is born this size

p = mw.remote_ws
p.kind.setCurrentIndex(0)
p.user.setText(USER)
p.host.setText("127.0.0.1")
p.port.setText(str(PORT))
p.key.setText(KEY)
p.connect_btn.click()
for _ in range(300):
    APP.processEvents()
    if p.list.count() >= 4:
        break
    time.sleep(0.01)

p.term_btn.click()                             # the button, the terminal tab, the ssh session
pump(1.0)
tab = mw.terminal.current()
seen = ""
end = time.time() + 25
while time.time() < end:
    APP.processEvents()
    seen = screen_text(tab)
    if "ZC_REMOTE_SHELL_READY" in seen:
        break
    time.sleep(0.05)
mw.terminal.run_command("sleep 300 &")         # job control, the way a tab is used
pump(0.8)
mw.terminal.run_command("jobs")
pump(1.2)
mw.terminal.run_command("sudo -S id")          # a password prompt answered from this tab
pump(1.0)
mw.terminal.run_command(PW)
pump(1.5)
mw.terminal.run_command("tty")                 # last, so it is on the visible screen
end = time.time() + 20
while time.time() < end:
    APP.processEvents()
    seen = screen_text(tab)
    if "SUDO_READ:" + PW in seen:
        break
    time.sleep(0.05)
print("sudo read the password in the tab: %s" % ("SUDO_READ:" + PW in seen))
print("tty said: %r" % [l.strip() for l in seen.splitlines() if "/dev/pts" in l][-1:])
print("list rows: %r" % ([p.list.item(i).text() for i in range(p.list.count())],))

info = shoot(lambda: mw, "ar", "/downloads/reports/r134-ssh-terminal-ar.png",
             size=(1400, 900), title="Z Code - remote shell in the terminal")
print("frame %s %s" % (info["capture"], info["path"]))
sys.exit(0 if ("SUDO_READ:" + PW in seen) and info["capture"] == "scrot" else 1)
