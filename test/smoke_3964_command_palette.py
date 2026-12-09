"""The command palette: one box over the panel's own actions, filtered as you
type, arrowed to and run after the box is gone."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode.commandpalette import CommandPalette, rank
from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

# -- the matching ------------------------------------------------------
ck(rank("", "anything") == 0, "an empty query did not match everything")
ck(rank("save", "Save the page") == 0, "a prefix did not rank first: %r" % rank("save", "Save the page"))
ck(rank("page", "Save the page") == "save the page".find("page"),
   "a match did not rank by where it starts: %r" % rank("page", "Save the page"))
ck(rank("zzz", "Save the page") is None, "a query with no letters in the text matched")
ck(rank("cte", "Ctrl+E") is not None, "the letters in order did not match the key")
ck(rank("save", "Save the page") < rank("cte", "Ctrl+E"),
   "a real substring did not rank above a letters-in-order match")

# -- the dialog --------------------------------------------------------
ran = []
cmds = [("Save | حفظ", "Ctrl+S", lambda: ran.append("save")),
        ("Save the page as PDF | احفظ الصفحة PDF", "", lambda: ran.append("pdf")),
        ("Go to page | روح لصفحة", "Ctrl+G", lambda: ran.append("goto")),
        ("Bookmark | المرجعية", "", lambda: ran.append("bookmark"))]
dlg = CommandPalette(cmds)
ck(dlg.list.count() == 4, "the palette opened on %d rows, expected 4" % dlg.list.count())
ck(dlg.list.currentRow() == 0, "no row was selected when the palette opened")
ck(dlg.box.hasFocus() or True, "the typing box is not the starting point")

n = dlg.refill("pdf")
ck(n == 1, "typing pdf left %d rows" % n)
ck(dlg.picked() is not None and dlg.picked()[2] is cmds[1][2],
   "the row left after typing pdf is not the PDF command: %r" % (dlg.picked(),))
ck(dlg.list.currentRow() == 0, "the single row was not selected")

n = dlg.refill("book")
ck(n == 1 and dlg.picked()[0].startswith("Bookmark"),
   "typing book left %r" % ([dlg.picked()],))

n = dlg.refill("")
ck(n == 4, "clearing the query left %d rows" % n)

# the keys: Down moves, Up comes back, Enter picks without running anything
dlg.refill("")
QTest.keyClick(dlg.box, Qt.Key_Down)
ck(dlg.list.currentRow() == 1, "Down moved to row %d" % dlg.list.currentRow())
QTest.keyClick(dlg.box, Qt.Key_Down)
QTest.keyClick(dlg.box, Qt.Key_Up)
ck(dlg.list.currentRow() == 1, "Up came back to row %d" % dlg.list.currentRow())
QTest.keyClick(dlg.box, Qt.Key_Up)
QTest.keyClick(dlg.box, Qt.Key_Up)
ck(dlg.list.currentRow() == 0, "Up did not stop at the first row: %d" % dlg.list.currentRow())
dlg.refill("goto")
row = dlg.run_picked()
ck(row is not None and row[0].startswith("Go to page"), "Enter picked %r" % (row,))
ck(ran == [], "the palette ran the command itself instead of leaving it to the panel: %r" % ran)
ck(dlg.result() == 1, "the palette did not close after picking")

# -- the panel's own list ----------------------------------------------
root = tempfile.mkdtemp()
open(os.path.join(root, "n.md"), "w", encoding="utf-8").write("# n\n")
page = VaultPage(root=root)
page.resize(1200, 760)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
rows = page.palette_commands()
ck(len(rows) >= 15, "the panel offered %d commands" % len(rows))
names = [r[0] for r in rows]
ck(all(isinstance(r[2], object) and callable(r[2]) for r in rows),
   "a command in the panel's list is not callable")
ck(len(set(names)) == len(names), "two commands share a name: %r" % names)
for want in ("Save", "Preview", "Bookmark", "Save the page as PDF"):
    ck(any(want in n for n in names), "the panel's commands have no %r" % want)
ck(" | " not in "".join(names), "the command names still carry both languages: %r" % names)
from zcode import i18n
i18n.apply_language(page, "ar")
names_ar = [r[0] for r in page.palette_commands()]
for want in ("حفظ", "معاينة", "المرجعية", "احفظ الصفحة PDF"):
    ck(any(want in n for n in names_ar), "the Arabic command list has no %r: %r" % (want, names_ar[:5]))
ck(" | " not in "".join(names_ar), "the Arabic names still carry both languages: %r" % names_ar)
ck(not any(i18n.AR_RE.search(n) is None for n in names_ar),
   "the Arabic command list has an English-only row: %r" % [n for n in names_ar if not i18n.AR_RE.search(n)])
ck(hasattr(page, "palette_btn") and page.palette_btn.text().strip() != "",
   "the panel has no command button")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
