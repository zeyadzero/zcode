"""Every action in the note panel answers to a key, and the key is printed on
the button that does the same thing. The panel's actions were mouse-only."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QShortcut
app = QApplication(sys.argv)

from zcode.vaultui import VaultPage

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

root = tempfile.mkdtemp()
page = VaultPage(root=root)
page.resize(1200, 800)
page.show()
app.processEvents()
QTest.qWaitForWindowActive(page, 2000)
app.setActiveWindow(page)
page.activateWindow()
page.raise_()
app.processEvents()

# 1. one shortcut per action, with the documented key
by_name = {}
for sc in page.findChildren(QShortcut):
    n = sc.objectName()
    if n.startswith("vault_shortcut_"):
        by_name[n[len("vault_shortcut_"):]] = sc
for seq, name, _btn in VaultPage.SHORTCUTS:
    sc = by_name.get(name)
    ck(sc is not None, "shortcut %s is missing" % name)
    if sc is not None:
        ck(sc.key().toString() == QKeySequence(seq).toString(),
           "shortcut %s is %r, expected %r" % (name, sc.key().toString(), seq))
        ck(sc.parent() is page, "shortcut %s is not owned by the panel" % name)
ck(len(by_name) == len(VaultPage.SHORTCUTS),
   "expected %d shortcuts, found %d" % (len(VaultPage.SHORTCUTS), len(by_name)))

# 2. the key is written on the button it duplicates
for seq, name, btn_attr in VaultPage.SHORTCUTS:
    if not btn_attr:
        continue
    w = getattr(page, btn_attr)
    ck(seq in w.toolTip(), "%s does not show its key %r (tooltip %r)" % (btn_attr, seq, w.toolTip()))

# 3. a real key press reaches the action: Ctrl+F puts the cursor in the search box
page.editor.setFocus()
app.processEvents()
QTest.keyClick(page.editor, Qt.Key_F, Qt.ControlModifier)
app.processEvents()
ck(app.focusWidget() is page.search, "Ctrl+F did not focus the search box, focus is %r" % (app.focusWidget(),))

# 4. with no note open, Ctrl+Shift+P says so instead of showing an empty pane
ck(page.current is None, "a fresh vault already has a note open")
QTest.keyClick(page, Qt.Key_P, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
ck(page._preview_on is False, "the preview turned on with no note open")
ck(page.status.text().strip() != "", "Ctrl+Shift+P said nothing with no note open")

# 5. with a note open, the same key press turns the preview on
open(os.path.join(root, "t.md"), "w", encoding="utf-8").write("# T\n\nhello\n")
page.refresh()
page.open_note("t.md")
app.processEvents()
ck(page.current is not None, "the note did not open")
QTest.keyClick(page, Qt.Key_P, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
ck(page._preview_on is True, "Ctrl+Shift+P did not turn the preview on")
QTest.keyClick(page, Qt.Key_P, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
ck(page._preview_on is False, "Ctrl+Shift+P did not turn the preview off again")

# 6. the list a person reads comes from the same table, one row per key
rows = page.shortcut_rows()
ck(len(rows) == len(page.SHORTCUTS), "shortcut_rows returned %d rows, expected %d" % (len(rows), len(page.SHORTCUTS)))
for (label, seq), (exp_seq, name, _b) in zip(rows, page.SHORTCUTS):
    ck(seq == exp_seq, "row for %s shows %r, expected %r" % (name, seq, exp_seq))
    ck(label.strip() != "", "row for %s has no action name" % name)
ck(len(set(seq for _l, seq in rows)) == len(rows), "two rows share the same key")
# every key in the table is attached to a real action and shows up in the list
for seq, name, _b in page.SHORTCUTS:
    ck(hasattr(page, name) and callable(getattr(page, name)),
       "the key %s points at %r, which the panel does not have" % (seq, name))
ck(any(seq == "Ctrl+P" for _l, seq in rows), "Ctrl+P is not in the shortcut list")
ck(any(seq == "Ctrl+B" for _l, seq in rows), "Ctrl+B is not in the shortcut list")
# one language at a time, even for a button that was rebuilt after the startup
# language pass and so still carries both sides in its text
from zcode import i18n
page.save_btn.setText("Save | حفظ")
for lang, want in (("ar", "حفظ"), ("en", "Save")):
    i18n.apply_language(page, lang)
    page.save_btn.setText("Save | حفظ")  # rebuilt after the pass, as a status label is
    rows = page.shortcut_rows()
    both = [l for l, _s in rows if " | " in l]
    ck(not both, "the %s shortcut list still shows both languages: %r" % (lang, both[:3]))
    got = [l for l, s2 in rows if s2 == "Ctrl+S"]
    ck(got == [want], "the %s save row read %r, expected %r" % (lang, got, [want]))
i18n.apply_language(page, "ar")

# 7. the three new keys really act, driven as key presses and not as calls
page.open_note("t.md")
app.processEvents()
QTest.keyClick(page.editor, Qt.Key_B, Qt.ControlModifier)
app.processEvents()
ck(page.vault.is_bookmarked("t.md") is True, "Ctrl+B did not bookmark the open note")
QTest.keyClick(page.editor, Qt.Key_B, Qt.ControlModifier)
app.processEvents()
ck(page.vault.is_bookmarked("t.md") is False, "Ctrl+B did not unbookmark it again")
QTest.keyClick(page.editor, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
app.processEvents()
ck(len(page.vault.snapshots("t.md")) == 1, "Ctrl+Shift+S wrote %d snapshots"
   % len(page.vault.snapshots("t.md")))

print("checks: %d" % checks)
if fails:
    print("FAIL")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("OK")
