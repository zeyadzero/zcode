"""Row 41 / notebook: deleting a cell is reversible.

The delete used to be final -- the prompt even said so. The removed cell is now
kept until another notebook is opened or another cell is deleted, and the button
that brings it back is enabled only while there is something to bring back.
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from zcode import danger, mlpanel

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


asked = []


def fake_ask(parent, title, text):
    asked.append((title, text))
    return True


danger.ask = fake_ask


class _Kernel(object):
    def alive(self):
        return False


class _Panel(object):
    kernel = _Kernel()


page = mlpanel.NotebooksPage(_Panel())
page.new_nb()
page.nb["cells"] = [{"type": "code", "source": "a = 1\n", "outputs": []},
                    {"type": "markdown", "source": "# عنوان\n", "outputs": []},
                    {"type": "code", "source": "print(a)\n", "outputs": []}]
page._render()

ck(len(page.nb["cells"]) == 3, "three cells to start with")
ck(page.undo_btn.isEnabled() is False, "nothing deleted yet -> undo button disabled")

page.delete_cell(1)
ck(len(page.nb["cells"]) == 2, "delete removed one cell")
ck(page.nb["cells"][1]["source"] == "print(a)\n", "the right cell was removed")
ck(page.undo_btn.isEnabled() is True, "after a delete -> undo button enabled")

page.undo_delete_cell()
ck(len(page.nb["cells"]) == 3, "undo put the cell back")
ck(page.nb["cells"][1]["source"] == "# عنوان\n", "the cell came back at its old index")
ck(page.nb["cells"][1]["type"] == "markdown", "the cell type came back with it")
ck(page.undo_btn.isEnabled() is False, "after undo there is nothing left to undo")

page.undo_delete_cell()
ck(len(page.nb["cells"]) == 3, "pressing undo twice does not duplicate the cell")

# the cell being edited right now is what gets removed, not the text from before
page.nb["cells"][0]["source"] = "old\n"
page._render()
page.cells_box.itemAt(0).widget().src.setPlainText("typed right now\n")
page.delete_cell(0)
page.undo_delete_cell()
ck(page.nb["cells"][0]["source"] == "typed right now\n",
   "undo brings back the text as it was when deleted")

# a cell from another notebook never lands in this one
page.nb["cells"] = [{"type": "code", "source": "x\n", "outputs": []},
                    {"type": "code", "source": "y\n", "outputs": []}]
page._render()
page.delete_cell(0)
page.nb["path"] = "/tmp/other.ipynb"
page.undo_delete_cell()
ck(len(page.nb["cells"]) == 1, "a cell deleted from another notebook is not inserted")
ck(page.undo_btn.isEnabled() is False, "and the button goes back to disabled")

# the confirmation no longer claims the delete cannot be undone
page.nb["path"] = None
page.nb["cells"] = [{"type": "code", "source": "z\n", "outputs": []}]
page._render()
page.delete_cell(0)
title, text = asked[-1]
ck("no undo" not in text.lower(), "the prompt does not say there is no undo")
ck("لا رجوع" not in text, "and the Arabic half does not say it either")
ck("رجّع آخر حذف" in text, "the prompt names the button that brings the cell back")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
