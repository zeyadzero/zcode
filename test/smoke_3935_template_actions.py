"""Row 40: a template can be kept from a note and edited in the editor."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n, vaultui  # noqa: E402
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


class FakeInput:
    """Stands in for QInputDialog: answers like a dialog, not like a static call."""
    title, pick = None, ""

    def __init__(self, *a, **k):
        self._default = ""
        self._items = []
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
        return 1 if (FakeInput.pick if self._combo else FakeInput.title) is not None else 0

    def textValue(self):
        if self._combo:
            return FakeInput.pick
        return FakeInput.title if FakeInput.title is not None else self._default


real_input, real_yes = vaultui.QInputDialog, i18n.ask_yes_no
answers = {"yes": True}
vaultui.QInputDialog = FakeInput
i18n.ask_yes_no = lambda *a, **k: answers["yes"]
root = tempfile.mkdtemp(prefix="vault-tplact-")
try:
    page = VaultPage(root=root)
    page.vault.write("plan.md", "---\ntitle: Plan\nowner: me\n---\n# الخطة\n\n- بند\n")
    page.open_note("plan.md")

    FakeInput.title = "Plan"
    page.save_as_template()
    tpl = os.path.join(root, "templates", "Plan.md")
    check("the template is written where templates live", os.path.exists(tpl), str(os.listdir(root)))
    text = open(tpl, encoding="utf-8").read() if os.path.exists(tpl) else ""
    check("it keeps the note's body", "# الخطة" in text and "- بند" in text, text[:60])
    check("and not the note's frontmatter", "owner: me" not in text and "title: Plan" not in text, text[:60])
    check("the status says what it did", "قالب" in page.status.text() or "template" in page.status.text(),
          page.status.text())

    FakeInput.title = "   "
    before = sorted(os.listdir(os.path.join(root, "templates")))
    page.save_as_template()
    check("an empty name keeps nothing", sorted(os.listdir(os.path.join(root, "templates"))) == before,
          str(os.listdir(os.path.join(root, "templates"))))

    # replacing an existing template asks first
    answers["yes"] = False
    FakeInput.title = "Plan"
    page.vault.write("other.md", "# تاني\n")
    page.open_note("other.md")
    page.save_as_template()
    check("a no leaves the template alone", open(tpl, encoding="utf-8").read() == text,
          open(tpl, encoding="utf-8").read()[:40])
    answers["yes"] = True
    page.save_as_template()
    check("a yes replaces it", "تاني" in open(tpl, encoding="utf-8").read(),
          open(tpl, encoding="utf-8").read()[:40])

    # editing a template in the editor
    FakeInput.pick = "Plan"
    page.edit_template()
    check("the template opens in the editor", page.current == "templates/Plan.md", str(page.current))
    check("with its text in it", "تاني" in page.editor.toPlainText(), page.editor.toPlainText()[:40])
    page.editor.setPlainText("# قالب معدّل\n")
    page.save()
    check("saving writes it back to the template file",
          open(tpl, encoding="utf-8").read() == "# قالب معدّل\n", open(tpl, encoding="utf-8").read()[:40])

    # and a page made from it now carries the edited text
    FakeInput.title = "من القالب"
    FakeInput.pick = "Plan"
    page.new_page()
    made = [f for f in os.listdir(root) if f.startswith("من القالب")]
    body = open(os.path.join(root, made[0]), encoding="utf-8").read() if made else ""
    check("a new page starts from the edited template", "قالب معدّل" in body, body[:80])
finally:
    vaultui.QInputDialog = real_input
    i18n.ask_yes_no = real_yes
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
