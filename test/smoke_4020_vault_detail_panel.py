"""Row 402: a long secret is readable in full inside the vault page.

Measured 16 Dec 15:49: after Reveal, a private key that needs 952 px was drawn on one line in
a column capped at 360 px, the horizontal scrollbar moved the table rather than the cell, and
the only ways to the whole value were the tooltip and Copy. A secrets manager that cannot show
an SSH key is missing a function, not living with a known limitation.

The parent's decision (15 Dec 15:50): a detail panel under the table - select a row, Reveal,
and the whole value is there, wrapped, in a mono font, with Copy beside it. Wrapping inside the
cell was ruled out (it wrecks the rows) and a tooltip alone is not a reading surface.

  a  before Reveal the panel says how to read it, and holds no secret
  b  after Reveal the panel holds the value character for character
  c  a 3000-character RSA key is all there and the panel wraps it over more than one line
  d  Copy puts the full value on the clipboard (read from the clipboard, not the button)
  e  the panel is mono

    xvfb-run -a python3 test/smoke_4020_vault_detail_panel.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_402_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtGui import QFontInfo                                    # noqa: E402
from PyQt5.QtWidgets import QApplication                             # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                                # noqa: E402
from zcode.vaultstore import VaultStore, have_crypto                 # noqa: E402
from zcode import vaultpanel                                         # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if not have_crypto():
    print("SKIP: no crypto backend on this machine, the vault cannot be built")
    sys.exit(0)

LONG = "ghp_" + "A1b2C3d4" * 12          # ~100 chars, the "952 px" case
RSA = ("-----BEGIN OPENSSH PRIVATE KEY-----\n"
       + "\n".join("b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAAB%04d" % i
                   for i in range(60))
       + "\n-----END OPENSSH PRIVATE KEY-----\n")
assert len(RSA) > 3000, len(RSA)

store = VaultStore(os.path.join(tempfile.mkdtemp(prefix="zc402v_"), "vault.json"))
store.create("correct horse battery staple")
store.add("token", LONG, "github")
store.add("id_rsa", RSA, "ssh")

page = vaultpanel.VaultPage(store=store)
page.resize(900, 700)
page.show()
app.processEvents()

rows = page.table.rowCount()
ck(rows == 2, "the vault lists its two entries", "%d rows" % rows)
page.table.selectRow(0)
app.processEvents()
ck(LONG not in page.detail.toPlainText(),
   "before Reveal the panel holds no secret", repr(page.detail.toPlainText()[:40]))
ck(bool(page.detail.toPlainText().strip()), "and says how to read it",
   repr(page.detail.toPlainText()[:60]))

page.reveal_entry()
app.processEvents()
ck(page.detail.toPlainText() == LONG, "after Reveal the panel holds the value exactly",
   "%d chars vs %d" % (len(page.detail.toPlainText()), len(LONG)))

page.table.selectRow(1)
app.processEvents()
ck("BEGIN OPENSSH PRIVATE KEY" not in page.detail.toPlainText(),
   "the second entry starts masked as well")
page.reveal_entry()
app.processEvents()
ck(page.detail.toPlainText() == RSA, "a 3000-character key is all there",
   "%d chars vs %d" % (len(page.detail.toPlainText()), len(RSA)))
lines = page.detail.document().blockCount()
ck(lines > 40, "and the panel wraps it instead of one endless line", "%d lines" % lines)

page.copy_entry()
app.processEvents()
ck(QApplication.clipboard().text() == RSA, "Copy puts the full value on the clipboard",
   "%d chars on the clipboard" % len(QApplication.clipboard().text()))

fam = QFontInfo(page.detail.font()).family().lower()
ck("mono" in fam or "courier" in fam or "dejavu sans mono" in fam,
   "the panel uses a mono font", fam)
page.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
