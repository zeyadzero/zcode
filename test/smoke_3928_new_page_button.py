"""Row 40: the New page button creates a child page under the open page."""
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
    """Stands in for QInputDialog.

    The app builds the dialog itself now instead of calling the static helper
    (so the buttons can be named in the app's language), so the stand-in has to
    behave like a dialog too, not only like the static call.
    """
    title = None
    pick = ""

    def __init__(self, *a, **k):
        self._default = ""
        self._items = []
        self._combo = False

    def setWindowTitle(self, t):
        pass

    def setLabelText(self, t):
        pass

    def setTextValue(self, v):
        # the text the dialog opens with; what the person types wins over it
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
        return 1 if FakeInput.title is not None else 0

    def textValue(self):
        # the title dialog returns what was typed (else what it opened with),
        # the picker returns what was picked
        if self._combo:
            return FakeInput.pick
        return FakeInput.title if FakeInput.title is not None else self._default


real = vaultui.QInputDialog
vaultui.QInputDialog = FakeInput
root = tempfile.mkdtemp(prefix="vault-pagebtn-")
try:
    open(os.path.join(root, "home.md"), "w", encoding="utf-8").write("---\ntitle: Home\n---\n")
    page = VaultPage(root=root)
    page.open_note("home.md")

    FakeInput.title = None
    page.page_btn.click()
    check("cancelling creates nothing", page.vault.notes() == ["home.md"], str(page.vault.notes()))

    FakeInput.title = "Roadmap"
    page.page_btn.click()
    check("the page is created", "Roadmap.md" in page.vault.notes(), str(page.vault.notes()))
    check("with the open page as its parent", "parent: home.md" in page.vault.read("Roadmap.md"),
          page.vault.read("Roadmap.md")[:60])
    check("and it is open", page.current == "Roadmap.md", str(page.current))

    # the second one under the new page
    FakeInput.title = "Q1"
    page.page_btn.click()
    check("a page under the new page", "parent: Roadmap.md" in page.vault.read("Q1.md"),
          page.vault.read("Q1.md")[:60])

    # a vault with templates asks which one to start from
    os.makedirs(os.path.join(root, "templates"))
    open(os.path.join(root, "templates", "Meeting.md"), "w", encoding="utf-8").write(
        "# {{title}}\n\n## الحضور\n")
    FakeInput.title = "Standup"
    FakeInput.pick = "Meeting"
    page.page_btn.click()
    text = page.vault.read("Standup.md") if "Standup.md" in page.vault.notes() else ""
    check("a page can start from a template", "## الحضور" in text, text[:80])
    check("and keeps its own title in the frontmatter", "title: Standup" in text, text[:60])

    FakeInput.title = "Plain"
    FakeInput.pick = ""
    page.page_btn.click()
    plain = page.vault.read("Plain.md") if "Plain.md" in page.vault.notes() else ""
    check("a blank page is still blank", plain.rstrip().endswith("# Plain"), plain[-40:])
finally:
    vaultui.QInputDialog = real
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
