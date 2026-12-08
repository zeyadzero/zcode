"""Row 71: with no RDP/VNC client the remote panel offers the install, and hides it once one exists."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import installcheck  # noqa: E402
from zcode import installdialog, remotedesktop  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


tmp = "/tmp/r71-remote-profiles.json"
if os.path.exists(tmp):
    os.remove(tmp)

p = remotedesktop.RemotePanel(cfg_path=tmp, which=lambda name: None)
p.resize(1000, 600)
p.show()
app.processEvents()

check("with no client the install button is offered", p.install_btn.isHidden() is False)
check("carrying the exact line it names",
      p.install_btn.toolTip() == "sudo apt install freerdp2-x11", p.install_btn.toolTip())
check("and it is on screen inside the panel", installcheck.on_screen(p, p.install_btn),
      installcheck.where(p, p.install_btn))
check("the sentence with the alternatives is still there",
      "freerdp2-x11" in p.status.text() and "tigervnc-viewer" in p.status.text(), p.status.text())

seen = {}


class FakeDialog:
    def __init__(self, hint, parent=None):
        seen["hint"] = hint

    def exec_(self):
        seen["opened"] = True
        return 0


real = installdialog.InstallDialog
installdialog.InstallDialog = FakeDialog
try:
    p.install_btn.click()
finally:
    installdialog.InstallDialog = real
check("clicking it opens the installer with that line", seen.get("hint") == "sudo apt install freerdp2-x11"
      and seen.get("opened") is True, str(seen))
p.close()

q = remotedesktop.RemotePanel(cfg_path=tmp, which=lambda name: "/usr/bin/" + name)
q.resize(1000, 600)
q.show()
app.processEvents()
check("with a client installed the button is gone", q.install_btn.isHidden() is True)
q.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
