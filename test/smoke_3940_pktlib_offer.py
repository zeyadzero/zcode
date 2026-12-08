"""Row 71: a .pkt import that needs pktlib offers the install instead of only naming it."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QFileDialog  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import installdialog, netlab  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


class Recorder:
    """Stands in for the real dialog so the test never installs anything."""
    calls = []

    def __init__(self, command, parent=None):
        Recorder.calls.append(command)

    def exec_(self):
        return 0


real_dialog = installdialog.InstallDialog
installdialog.InstallDialog = Recorder
sys.modules.pop("pktlib", None)

try:
    panel = netlab.NetLabPanel()
    btn = panel.pktlib_btn
    check("the panel carries an install button for pktlib", btn is not None)
    check("and it is hidden before anything asks for pktlib", btn.isHidden())

    # a real failed import, driven through the panel's own entry point
    real_open = QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("/tmp/does-not-matter.pkt", ""))
    try:
        panel.import_pkt()
    finally:
        QFileDialog.getOpenFileName = real_open
    check("a failed .pkt import shows the offer", not btn.isHidden())
    check("and the status line still names the command", "pktlib" in panel.status.text(),
          panel.status.text())
    check("the offer says what it installs", "pktlib" in btn.text(), btn.text())

    btn.click()
    check("a click hands the exact command to the install dialog",
          Recorder.calls == ["pip install --user pktlib"], str(Recorder.calls))
    check("and the offer stays while pktlib still cannot be imported", not btn.isHidden())

    # once the import works the offer goes away and the line says so
    import types
    sys.modules["pktlib"] = types.ModuleType("pktlib")
    btn.click()
    check("a successful import hides the offer", btn.isHidden())
    check("and the line says the import works now", "pktlib" in panel.status.text(),
          panel.status.text())
finally:
    installdialog.InstallDialog = real_dialog
    sys.modules.pop("pktlib", None)

print("%d checks, %d failed" % (len(ran), len(fails)))
if fails:
    print("FAILS: " + ", ".join(fails))
sys.exit(1 if fails else 0)
