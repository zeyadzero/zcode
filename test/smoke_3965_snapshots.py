"""Snapshots: the note's text kept at a moment, listed newest first, and put back
without losing the text it replaces."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

from zcode.mdvault import Vault
from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

root = tempfile.mkdtemp()
open(os.path.join(root, "n.md"), "w", encoding="utf-8").write("# one\n\nfirst text\n")
v = Vault(root)

ck(v.snapshots("n.md") == [], "a fresh note already has snapshots: %r" % v.snapshots("n.md"))

p1 = v.snapshot("n.md")
ck(os.path.exists(p1), "no snapshot file was written at %r" % p1)
ck(p1.startswith(os.path.join(root, ".zcode", "snapshots")),
   "the snapshot is outside the library: %r" % p1)
ck(open(p1, encoding="utf-8").read() == "# one\n\nfirst text\n",
   "the snapshot does not hold the note's text: %r" % open(p1, encoding="utf-8").read())

# a second snapshot of different text, and the list reads newest first
v.write("n.md", "# one\n\nsecond text\n")
p2 = v.snapshot("n.md")
ck(p2 != p1, "two snapshots of the same note landed on the same path")
rows = v.snapshots("n.md")
ck(len(rows) == 2, "the list has %d snapshots, expected 2" % len(rows))
ck(rows[0] == p2, "the list is not newest first: %r" % rows)

# a snapshot of a note in a subfolder keeps its own folder of snapshots
os.makedirs(os.path.join(root, "sub"))
open(os.path.join(root, "sub", "deep.md"), "w", encoding="utf-8").write("deep\n")
v.snapshot("sub/deep.md")
ck(len(v.snapshots("sub/deep.md")) == 1, "a note in a subfolder kept no snapshot")
ck(v.snapshots("n.md") == rows, "another note's snapshot landed in this note's list")

# restoring puts the older text back AND keeps what it replaced
v.write("n.md", "# one\n\nthird text\n")
keep = v.restore_snapshot("n.md", p1)
ck(open(os.path.join(root, "n.md"), encoding="utf-8").read() == "# one\n\nfirst text\n",
   "the restore did not put the old text back")
ck(open(keep, encoding="utf-8").read() == "# one\n\nthird text\n",
   "the text the restore replaced was not kept: %r" % open(keep, encoding="utf-8").read())
ck(len(v.snapshots("n.md")) == 3, "the restore did not add a snapshot: %d" % len(v.snapshots("n.md")))

try:
    v.restore_snapshot("n.md", os.path.join(root, "nope.md"))
    ck(False, "restoring a snapshot that is not there did not raise")
except FileNotFoundError:
    ck(True, "restoring a snapshot that is not there raises instead of pretending it worked")

# -- the panel ---------------------------------------------------------
page = VaultPage(root=root)
page.resize(1200, 760)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
ck(page.take_snapshot() == "", "a snapshot with no note open returned a path")
ck(page.restore_snapshot() == "", "a restore with no note open returned a path")
ck(page.status.text().strip() != "", "the panel said nothing with no note open")

page.open_note("n.md")
page.editor.setPlainText("# one\n\nunsaved text in the editor\n")
before = len(page.vault.snapshots("n.md"))
path = page.take_snapshot()
ck(bool(path) and os.path.exists(path), "the panel wrote no snapshot: %r" % path)
ck(open(path, encoding="utf-8").read() == "# one\n\nunsaved text in the editor\n",
   "the snapshot missed what was typed and not saved: %r" % open(path, encoding="utf-8").read())
ck(len(page.vault.snapshots("n.md")) == before + 1, "the panel's snapshot is not in the list")

page.editor.setPlainText("# one\n\ntyped after the snapshot\n")
page.vault.write("n.md", "# one\n\ntyped after the snapshot\n")
got = page.restore_snapshot()
ck(got == path, "the panel restored %r, expected the newest snapshot %r" % (got, path))
ck(page.editor.toPlainText() == "# one\n\nunsaved text in the editor\n",
   "the editor does not hold the restored text: %r" % page.editor.toPlainText())
ck(open(os.path.join(root, "n.md"), encoding="utf-8").read()
   == "# one\n\nunsaved text in the editor\n", "the file on disk was not restored")

# the button exists, and its words are one language
ck(hasattr(page, "snap_btn") and page.snap_btn.text().strip() != "", "the panel has no snapshot button")
from zcode import i18n
for lang, want_ar in (("ar", True), ("en", False)):
    i18n.apply_language(page, lang)
    page.retranslate()
    t = page.snap_btn.text()
    ck(" | " not in t, "the %s snapshot button shows both languages: %r" % (lang, t))
    ck(bool(i18n.AR_RE.search(t)) == want_ar,
       "the %s snapshot button is in the other language: %r" % (lang, t))

# and it is in the command palette, so it is findable without the button
names = [r[0] for r in page.palette_commands()]
ck(any("snapshot" in n.lower() or "نسخة" in n for n in names),
   "the command palette does not offer a snapshot: %r" % names)

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
