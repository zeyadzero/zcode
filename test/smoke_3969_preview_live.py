"""The preview draws a markdown table, and follows the box as it is typed."""
import os, re, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode import notepreview
from zcode.mdvault import Vault
from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

root = tempfile.mkdtemp()
open(os.path.join(root, "t.md"), "w", encoding="utf-8").write(
    "# جدول\n\n| الاسم | العدد |\n|:---|:---:|\n| كارت | 3 |\n| سهم | **1** |\n\nبعد الجدول.\n")
v = Vault(root)

body = notepreview.render(v, "t.md")
ck("<table>" in body, "the table was not drawn: %r" % body[:200])
ck(len(re.findall(r"<th[ >]", body)) == 2, "the header row has %d cells, expected 2" % len(re.findall(r"<th[ >]", body)))
ck(len(re.findall(r"<td[ >]", body)) == 4, "the body has %d cells, expected 4" % len(re.findall(r"<td[ >]", body)))
ck('style="text-align:center"' in body, "the centred column lost its alignment")
ck("<b>1</b>" in body, "a bold cell was not drawn bold")
ck("<p>بعد الجدول.</p>" in body, "the paragraph after the table was lost")
ck(("<table>" in body) and body.index("<table>") < body.index("بعد الجدول"), "the table is not before the paragraph")

# a paragraph with a pipe in it is still a paragraph
open(os.path.join(root, "p.md"), "w", encoding="utf-8").write("استخدم | للفصل بين الحقول.\n")
body2 = notepreview.render(v, "p.md")
ck("<table" not in body2, "a paragraph with a pipe became a table: %r" % body2)
ck("بين الحقول" in body2, "the paragraph was dropped")

# a cell is text, not html
open(os.path.join(root, "x.md"), "w", encoding="utf-8").write(
    "| a | b |\n|---|---|\n| <script>x</script> | y |\n")
body3 = notepreview.render(v, "x.md")
ck("<script>" not in body3, "a cell's html was passed through: %r" % body3)
ck("&lt;script&gt;" in body3, "a cell's angle brackets were not escaped")

# the text handed in wins over what is on disk: that is what makes it live
body4 = notepreview.render(v, "t.md", text="## من الصندوق\n")
ck("من الصندوق" in body4, "the text passed in was not drawn")
ck("جدول" not in body4, "the file on disk was drawn instead of the text passed in")

# -- the panel: the preview follows the typing -------------------------
page = VaultPage(root=root)
page.resize(1200, 760)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
page.open_note("t.md")
page.toggle_preview()
ck(page._preview_on, "the preview did not open")
ck("<table" in page.preview.toHtml(), "the open note's table is not in the pane")

# type a word into the box, without saving, and the pane picks it up
page.editor.moveCursor(page.editor.textCursor().End)
page.editor.insertPlainText("\n\n## كتبتها للتو\n")
QTest.qWait(500)
ck("كتبتها للتو" in page.preview.toHtml(),
   "the preview did not follow the typing: %r" % page.preview.toHtml()[-300:])
on_disk = open(os.path.join(root, "t.md"), encoding="utf-8").read()
ck("كتبتها للتو" not in on_disk, "the live preview saved the note behind the person")

# a table typed now is drawn now
page.editor.insertPlainText("\n| س | ص |\n|---|---|\n| 1 | 2 |\n")
QTest.qWait(500)
ck(page.preview.toHtml().count("<table") >= 2,
   "a table typed into the box was not drawn: %d tables" % page.preview.toHtml().count("<table"))

# closing the preview stops the timer work: typing is quiet again
page.toggle_preview()
ck(not page._preview_on, "the preview did not close")
page.editor.insertPlainText("\nسطر آخر\n")
QTest.qWait(300)
ck(not page._preview_on and page.preview.isHidden(), "typing reopened the closed preview")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
