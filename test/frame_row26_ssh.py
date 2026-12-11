"""Row 26 frame: the app's remote panel, connected to a real SSH server.

Not a mock: test/ssh_fixture.py runs a real paramiko server on 127.0.0.1 with a
real host key and a real key, the panel is the app's own WorkspacePanel, and the
file list in the picture came over the wire from that server.

    python3 test/frame_row26_ssh.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from ssh_fixture import USER, start          # noqa: E402
from framekit import _app, shoot            # noqa: E402

APP = _app()                                # one QApplication for the whole script

PORT, ROOT, KEY = start(sudo="ok")
for name, body in (("notes.txt", "row 26\n"), ("deploy.sh", "#!/bin/sh\necho deploy\n"),
                   ("README.md", "# remote\n")):
    with open(os.path.join(ROOT, name), "w") as f:
        f.write(body)
os.makedirs(os.path.join(ROOT, "releases"), exist_ok=True)
print("server on 127.0.0.1:%d, home %s" % (PORT, ROOT))


def build(root=False):
    from zcode.remotepanel import WorkspacePanel
    p = WorkspacePanel()
    p.kind.setCurrentIndex(0)
    p.user.setText(USER)
    p.host.setText("127.0.0.1")
    p.port.setText(str(PORT))
    p.key.setText(KEY)
    p.connect_btn.click()                 # the real button, the real connection
    if root:
        p.root_btn.setChecked(True)       # the real sudo toggle, through sudo -n on the server
    return p


bad = 0
for lang in ("ar", "en"):
    path = "/downloads/reports/r132-ssh-browse-%s.png" % lang
    info = shoot(build, lang, path, size=(1150, 470), title="Z Code - remote panel")
    print("%s %s %s" % (lang, info["capture"], info["path"]))
    if info["capture"] != "scrot":
        bad += 1
info = shoot(lambda: build(root=True), "ar", "/downloads/reports/r133-ssh-root-ar.png",
             size=(1150, 470), title="Z Code - remote panel as sudo")
print("ar root %s %s" % (info["capture"], info["path"]))
if info["capture"] != "scrot":
    bad += 1

# the picture has to contain what the row claims: a listing that came from the server
import time                                        # noqa: E402
w = build()
for _ in range(400):
    APP.processEvents()
    if w.list.count() >= 4:
        break
    time.sleep(0.01)
time.sleep(0.2)
APP.processEvents()
names = [w.list.item(i).text() for i in range(w.list.count())]
want = {"notes.txt", "deploy.sh", "README.md", "releases"}
have = {n.rstrip("/") for n in names}
print("list rows: %r" % (names,))
if want <= have:
    print("PASS the panel listed the server's own files: %s" % ", ".join(sorted(want)))
else:
    print("FAIL the panel did not list the server's files, missing %r" % (sorted(want - have),))
    bad += 1
sys.exit(1 if bad else 0)
