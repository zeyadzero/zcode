"""Row 71: the shared install button carries the exact line, and the WireGuard panel uses it."""
import io
import os
import shutil
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import certpanel, cliwidgets, installdialog  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import installcheck  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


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
    w = QWidget()
    b = cliwidgets.install_button("sudo apt install clangd", w)
    check("the button shows the line as its tooltip", b.toolTip() == "sudo apt install clangd", b.toolTip())
    b.click()
    check("and opens the installer with it", seen.get("hint") == "sudo apt install clangd"
          and seen.get("opened") is True, str(seen))

    # a hint that is not one "sudo apt install ..." line is refused rather than lied about
    for bad in ("sudo apt install a\nsudo apt install b", "apt install clangd", "", "pip install x"):
        seen.clear()
        bb = cliwidgets.install_button(bad, w)
        bb.click()
        check("a hint %r is refused" % bad,
              bb.isEnabled() is False and not seen.get("opened"), "%s / %s" % (bb.isEnabled(), seen))
finally:
    installdialog.InstallDialog = real

# the WireGuard panel: a button when wg is missing, none when it is there
wg = shutil.which("wg")
p = certpanel.WireGuardPage()
p.resize(700, 420)
p.show()
app.processEvents()
has_btn = hasattr(p, "install_btn")
if wg is None:
    check("wg is missing here, so the panel offers the install", has_btn)
    if has_btn:
        check("with the exact apt line", p.install_btn.toolTip() == "sudo apt install wireguard-tools",
              p.install_btn.toolTip())
        check("and on screen inside the panel", installcheck.on_screen(p, p.install_btn),
              installcheck.where(p, p.install_btn))
        check("the sentence is still there too", "wireguard-tools" in p.status.text(), p.status.text())
else:
    check("wg is installed here, so no install button is offered", not has_btn)
p.close()

src = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "src", "zcode", "certpanel.py"), encoding="utf-8").read()
check("the panel passes the same line its message names",
      'install_button("sudo apt install wireguard-tools"' in src)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
