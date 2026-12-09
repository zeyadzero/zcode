"""Bookmarks: a star on a note that survives a restart, follows a rename, and
goes when the note goes."""
import json, os, sys, tempfile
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
for name in ("one.md", "two.md", "three.md"):
    open(os.path.join(root, name), "w", encoding="utf-8").write("# %s\n\ntext\n" % name[:-3])
v = Vault(root)

# nothing starred to begin with, and no file invented for it
ck(v.bookmarks() == [], "a fresh library already has bookmarks: %r" % v.bookmarks())
ck(not os.path.exists(v._bookmark_path()), "a bookmarks file was written before anything was starred")
ck(v.is_bookmarked("one.md") is False, "a note read as starred before it was")

ck(v.toggle_bookmark("one.md") is True, "starring one.md did not report it starred")
ck(v.is_bookmarked("one.md") is True, "one.md is not starred after starring it")
ck(v.bookmarks() == ["one.md"], "bookmarks read %r after one star" % v.bookmarks())
ck(os.path.exists(v._bookmark_path()), "no bookmarks file was written")

# it is on disk, not only in memory: a second Vault sees it
ck(Vault(root).bookmarks() == ["one.md"], "a fresh Vault on the same folder lost the star")

# the order is the order they were starred in
v.toggle_bookmark("three.md")
ck(v.bookmarks() == ["one.md", "three.md"], "bookmarks read %r after two stars" % v.bookmarks())

# unstarring removes it and leaves the others alone
ck(v.toggle_bookmark("one.md") is False, "unstarring one.md did not report it unstarred")
ck(v.bookmarks() == ["three.md"], "bookmarks read %r after unstarring" % v.bookmarks())

# a broken file is no bookmarks, not a crash in the middle of drawing the list
with open(v._bookmark_path(), "w", encoding="utf-8") as fh:
    fh.write("{not json")
ck(v.bookmarks() == [], "a broken bookmarks file read %r" % v.bookmarks())
ck(v.is_bookmarked("three.md") is False, "a broken file still reported a star")
v.toggle_bookmark("three.md")
ck(v.bookmarks() == ["three.md"], "starring after a broken file read %r" % v.bookmarks())

# a rename carries the star, and a delete takes it away
v.rename("three.md", "renamed.md")
ck(v.bookmarks() == ["renamed.md"], "after the rename bookmarks read %r" % v.bookmarks())
ck(v.is_bookmarked("renamed.md") is True, "the renamed note is not starred")
ck(v.is_bookmarked("three.md") is False, "the old name is still starred")
v.delete("renamed.md")
ck(v.bookmarks() == [], "after the delete bookmarks read %r" % v.bookmarks())

# the file on disk is real JSON with the notes list
v.toggle_bookmark("two.md")
raw = json.load(open(v._bookmark_path(), encoding="utf-8"))
ck(raw == {"notes": ["two.md"]}, "the file on disk holds %r" % raw)

# clear the star the file check needed, so the panel starts from nothing
v.toggle_bookmark("two.md")
ck(v.bookmarks() == [], "the library was not cleared before the panel part: %r" % v.bookmarks())

# -- the panel ---------------------------------------------------------
page = VaultPage(root=root)
page.resize(1200, 760)
page.show()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.refresh()
ck(page.toggle_bookmark() is None, "bookmarking with no note open did not say pick a note")
ck(page.status.text().strip() != "", "bookmarking with no note open said nothing")

page.open_note("one.md")
ck(page.toggle_bookmark() is True, "the panel did not star the open note")
ck(Vault(root).is_bookmarked("one.md"), "the panel's star did not reach the library")
labels = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
ck(any(l.startswith("★ ") and "one" in l for l in labels),
   "the starred note is not marked in the list: %r" % labels)
ck(not any(l.startswith("★ ") and "two" in l for l in labels),
   "an unstarred note is marked in the list: %r" % labels)
ck(page.toggle_bookmark() is False, "the panel did not unstar the note again")
labels = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
ck(not any(l.startswith("★ ") for l in labels), "the star stayed in the list after unstarring: %r" % labels)

# the button says one thing in one language
from zcode import i18n
for lang, want_ar in (("ar", True), ("en", False)):
    i18n.apply_language(page, lang)
    page.retranslate()
    t = page.star_btn.text()
    ck(" | " not in t, "the %s bookmark button shows both languages: %r" % (lang, t))
    ck(bool(i18n.AR_RE.search(t)) == want_ar,
       "the %s bookmark button is in the other language: %r" % (lang, t))
i18n.apply_language(page, "ar")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
