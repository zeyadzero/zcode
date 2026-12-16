#!/usr/bin/env python3
"""smoke_401 (row 401): the Value column is as wide as the real secret, never the mask.

The defect: the column took its width from whatever the cell holds, and until Reveal the
cell holds '••••••••' - eight dots, 94 px. The guide's numbers were viewport 972 · Name 70 ·
Note 808 · Value 94 · needed 102: the first Reveal put a 102 px secret into a 94 px cell and
there was no horizontal scrollbar to reach the rest of it.

What is measured, on the real VaultPage with the app's own font:
  * the column width against the advance of the longest REAL value in the store;
  * the same after Reveal, when the cell actually shows that value;
  * a vault holding only short secrets, so a column that is simply always 360 fails too;
  * the horizontal scrollbar policy, the net for a value longer than the cap.

The table must hold every entry before any width is read: a table that never filled would
satisfy every width check by measuring nothing, so the row count is asserted first.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
os.environ.setdefault("DISPLAY", ":99")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

app = QApplication([])
import zcode.mainwindow as MW

mw = MW.MainWindow()
mw.apply_theme("Z Dark")

from zcode.vaultpanel import VaultPage
from zcode.vaultstore import VaultStore

LONG = "ghp_" + "A1b2C3d4E5" * 3          # 36 chars: the kind of token a person pastes in
fails = 0
checked = 0


def check(ok, what, got, want):
    global fails, checked
    checked += 1
    print("  %-58s %-22s %s" % (what, got, "OK" if ok else "FAIL (want %s)" % want))
    if not ok:
        fails += 1


home = tempfile.mkdtemp()
store = VaultStore(path=os.path.join(home, "vault.enc"))
store.create("master-pass-1")
store.add("github", LONG, "the token")
store.add("short", "abc", "")
store.add("other", "Zx9" * 4, "")

page = VaultPage(store=store)
page.resize(972, 600)
page.show()
app.processEvents()
app.processEvents()

table = page.table
fm = table.fontMetrics()
need = fm.horizontalAdvance(LONG)
rows = table.rowCount()
print("store entries %d | table rows %d | viewport %d | advance(longest) %d"
      % (len(store.entries), rows, table.viewport().width(), need))
check(rows == len(store.entries), "every entry is in the table", rows, len(store.entries))
check(table.columnWidth(2) >= need, "Value column fits the longest real secret",
      table.columnWidth(2), ">= %d" % need)

# before Reveal the cell shows the mask; the column must already be wide enough for the value
cell = table.item(0, 2)
masked = cell.text() if cell else ""
check(masked == "\u2022" * 8, "the cell is masked before Reveal", repr(masked), "'••••••••'")

# Reveal, the way the button does it: the name goes into _revealed and the page refreshes
page._revealed.add("github")
page._refresh()
app.processEvents()
cell = table.item(0, 2)
shown = cell.text() if cell else ""
check(shown == LONG, "Reveal puts the whole value in the cell",
      "%d chars" % len(shown), "%d chars" % len(LONG))
check(table.columnWidth(2) >= fm.horizontalAdvance(shown), "the revealed value fits its column",
      table.columnWidth(2), ">= %d" % fm.horizontalAdvance(shown))
check(table.horizontalScrollBarPolicy() == Qt.ScrollBarAsNeeded,
      "a longer value can be reached by scrolling",
      table.horizontalScrollBarPolicy(), Qt.ScrollBarAsNeeded)

# a vault of short secrets: the column follows its content, it is not a constant 360
home2 = tempfile.mkdtemp()
store2 = VaultStore(path=os.path.join(home2, "vault.enc"))
store2.create("master-pass-1")
store2.add("pin", "1234", "")
store2.add("code", "ab12", "")
page2 = VaultPage(store=store2)
page2.resize(972, 600)
page2.show()
app.processEvents()
app.processEvents()
short_w = page2.table.columnWidth(2)
check(page2.table.rowCount() == 2, "the short vault filled its table", page2.table.rowCount(), 2)
check(short_w < 120, "short secrets keep the column short", short_w, "< 120")

print("checked %d measurements over %d vaults" % (checked, 2))
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.exit(0 if not fails else 1)
