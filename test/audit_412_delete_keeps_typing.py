"""Row 412: deleting a note throws away what was typed in the editor, with no way back.

Found 16 Dec 22:06 while giving row 34 an artifact. delete_note() moves the note as it stands
on disk into the trash; the editor's text is never written first. So: type, delete, undo delete,
and the note comes back as the version before the typing. The user's own words are gone and the
trash says the note was restored.

This is the row's proof, not a pass: it asserts the behaviour the user is owed, and it is RED on
the tree until the fix lands (the fix commit turns it green).

    xvfb-run -a python3 test/audit_412_delete_keeps_typing.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_412_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import vaultui, i18n               # noqa: E402

MUT = os.environ.get("ZC412_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
if MUT == "nosave":
    # the behaviour this row was filed against: delete takes the disk copy, never the editor
    vaultui.VaultPage.save = lambda self: False

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


ON_DISK = "# Alpha\n\nfirst version\n"
TYPED = "# Alpha\n\nfirst version\n\nwhat I typed and had not saved yet\n"

d = os.path.join(os.environ["HOME"], "lib")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "alpha.md"), "w", encoding="utf-8") as f:
    f.write(ON_DISK)

p = vaultui.VaultPage()
p.set_root(d, remember=False)
pump()
p.open_note("alpha.md")
pump()
p.editor.setPlainText(TYPED)                 # typed, not saved
pump()
i18n.ask_yes_no = lambda *a, **k: True

p.delete_note()
pump()
ck(not os.path.exists(os.path.join(d, "alpha.md")), "the note went to the trash", d)

p.undo_delete()
pump()
back = os.path.join(d, "alpha.md")
ck(os.path.exists(back), "undo delete brought it back", back)
restored = open(back, encoding="utf-8").read() if os.path.exists(back) else ""

# the measurement, in bytes, so the loss is a number and not a sentence
typed_bytes = len(TYPED.encode("utf-8"))
lost = len(TYPED.encode("utf-8")) - len(restored.encode("utf-8"))
print("  typed %d bytes, restored %d bytes, lost %d bytes" % (typed_bytes, len(restored.encode("utf-8")), lost))
ck(restored == TYPED,
   "what was typed is what comes back (row 412: it is not - the trash holds the disk copy)",
   "restored %r" % (restored[-40:],))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
