"""Row 39: the preview button shows the note, and follows what it embeds."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="preview-pane-")
try:
    page = VaultPage(root=root)
    page.vault.write("other.md", "# الملاحظة التانية\n\nنص جوه التانية\n")
    open(os.path.join(root, "shot.png"), "wb").write(b"\x89PNG\r\n\x1a\n")
    page.vault.write("host.md", "# المضيفة\n\n![[other]]\n\n![[shot.png]]\n\n- بند\n")
    page.refresh()

    check("the pane starts closed", not page._preview_on and page.preview.isHidden())
    page.prev_btn.click()
    check("with no note open it asks for one", not page._preview_on
          and ("اختر ملاحظة" in page.status.text() or "pick a note" in page.status.text()),
          page.status.text())

    page.open_note("host.md")
    page.prev_btn.click()
    check("the button opens the pane", page._preview_on and not page.preview.isHidden())
    shown = page.preview.toPlainText()
    check("it shows the note's own text", "المضيفة" in shown, shown[:60])
    check("and the note it embeds", "نص جوه التانية" in shown, shown[:120])
    check("and the list item", "بند" in shown, shown[:200])
    check("an image that exists is drawn as an image", "<img" in page.preview.toHtml(), page.preview.toHtml()[:200])

    page.prev_btn.click()
    check("the button closes it again", not page._preview_on and page.preview.isHidden())

    page.prev_btn.click()
    page.editor.setPlainText("# المضيفة\n\n![[other]]\n\n- بند جديد\n")
    page.save()
    check("a save redraws what the pane is showing", "بند جديد" in page.preview.toPlainText(),
          page.preview.toPlainText()[:120])
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
