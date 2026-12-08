"""Row 39 / R35e: the template button creates the note and refuses to overwrite."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import vaultui  # noqa: E402
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


class FakeInput:
    """Stands in for QInputDialog: answers the two questions in order.

    The app builds the dialog itself now instead of calling the static helpers
    (so its buttons can be named in the app's language), so this has to answer
    like a dialog and remember which question it was asked.
    """
    template, title = None, None
    asked = []

    def __init__(self, *a, **k):
        self._items = []
        self._default = ""
        self._combo = False

    def setWindowTitle(self, t):
        pass

    def setLabelText(self, t):
        pass

    def setTextValue(self, v):
        self._default = v

    def setComboBoxItems(self, items):
        self._items = list(items)
        self._combo = True

    def setComboBoxEditable(self, b):
        pass

    def setOkButtonText(self, t):
        pass

    def setCancelButtonText(self, t):
        pass

    def exec_(self):
        if self._combo:
            FakeInput.asked.append("template")
            return 1 if FakeInput.template is not None else 0
        FakeInput.asked.append("title")
        return 1 if FakeInput.title is not None else 0

    def textValue(self):
        if self._combo:
            return FakeInput.template or ""
        return FakeInput.title if FakeInput.title is not None else self._default


real = vaultui.QInputDialog
vaultui.QInputDialog = FakeInput
root = tempfile.mkdtemp(prefix="vault-tplbtn-")
try:
    os.makedirs(os.path.join(root, "templates"))
    open(os.path.join(root, "templates", "meeting.md"), "w", encoding="utf-8").write(
        "# {{title}}\n\n{{date}}\n")
    page = VaultPage(root=root)

    # no template chosen: nothing happens, nothing is created
    FakeInput.template, FakeInput.title = None, "x"
    page.tpl_btn.click()
    check("cancelling the template picker creates nothing", page.vault.notes() == [], str(page.vault.notes()))

    # a real pick
    FakeInput.template, FakeInput.title = "meeting", "standup"
    page.tpl_btn.click()
    check("the note is created from the template", "standup.md" in page.vault.notes(), str(page.vault.notes()))
    check("it is open in the editor", page.current == "standup.md", str(page.current))
    body = page.editor.toPlainText()
    check("title filled from the name the user typed", body.startswith("# standup"), body[:30])

    # the same name again must not overwrite
    page.editor.setPlainText("edited by hand\n")
    page.tpl_btn.click()
    check("a second try with the same name does not overwrite", page.vault.read("standup.md").startswith("# standup"))
    check("and the status says why", "بالاسم ده" in page.status.text() or "already there" in page.status.text(),
          page.status.text())
finally:
    vaultui.QInputDialog = real
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
