"""Row 34: the notes panel's four actions do what their labels say.

Row 34 was closed on a frame and a session, so it had no repeatable artifact. This drives
the page itself, with no dialog on screen, and reads the result from the file on disk:

  a  the four buttons are on the panel and visible, in both languages
  b  rename moves the file and repoints a [[link]] that named it
  c  export writes the editor's text to the file the user picked
  d  delete asks first, and a "no" leaves the note where it was
  e  delete moves the note to the app trash (not os.remove), and the batch names the path
  f  undo delete puts it back, byte for byte

    xvfb-run -a python3 test/audit_34_notes_actions.py
    ZC34_MUTATION=notrash xvfb-run -a python3 test/audit_34_notes_actions.py   (must go red)
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_34_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication, QInputDialog      # noqa: E402

app = QApplication([])
from zcode import vaultui, ztrash, i18n                    # noqa: E402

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


MUT = os.environ.get("ZC34_MUTATION", "")
print("mutation: %r" % (MUT or "none",))


def library():
    d = os.path.join(os.environ["HOME"], "lib-%d" % n)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "alpha.md"), "w", encoding="utf-8") as f:
        f.write("# Alpha\n\nsee [[alpha]] and [[gamma]]\n")
    with open(os.path.join(d, "gamma.md"), "w", encoding="utf-8") as f:
        f.write("# Gamma\n\nback to [[alpha]]\n")
    return d


def page_for(d):
    p = vaultui.VaultPage()
    p.set_root(d, remember=False)
    pump()
    return p


def set_dialog(value, ok=True):
    """The next QInputDialog.getText answer, without a window."""
    def fake(*a, **k):
        return value, ok
    QInputDialog.getText = staticmethod(fake)


def set_ask(answer):
    i18n.ask_yes_no = lambda *a, **k: answer


# a) the four actions are on the panel
d = library()
p = page_for(d)
ck(p.findChildren(type(p.rename_btn)) and p.rename_btn is not None, "the panel has its action buttons")
for name in ("rename_btn", "export_btn", "delete_btn", "undo_btn"):
    b = getattr(p, name, None)
    ck(b is not None and not b.isHidden(), "%s is on the panel" % name,
       b.text() if b is not None else "missing")
ck(all("/" in getattr(p, nm).text() or "|" in getattr(p, nm).text()
       for nm in ("rename_btn", "export_btn", "delete_btn", "undo_btn")),
   "each label carries both languages, so neither session shows English alone",
   " · ".join(getattr(p, nm).text() for nm in ("rename_btn", "export_btn", "delete_btn")))

# b) rename moves the file and repoints the links that named it
p.open_note("alpha.md")
pump()
ck(p.current == "alpha.md" and "Alpha" in p.editor.toPlainText(), "the note opens in the editor")
set_dialog("beta")
p.rename_note()
pump()
ck(os.path.exists(os.path.join(d, "beta.md")), "rename put beta.md on disk")
ck(not os.path.exists(os.path.join(d, "alpha.md")), "and the old name is gone")
g = open(os.path.join(d, "gamma.md"), encoding="utf-8").read()
ck("[[beta]]" in g and "[[alpha]]" not in g, "a note that linked [[alpha]] now links [[beta]]", g.strip()[:60])
b2 = open(os.path.join(d, "beta.md"), encoding="utf-8").read()
ck("[[beta]]" in b2 and "[[gamma]]" in b2,
   "the renamed note's own links follow it too (gamma untouched)", b2.strip().replace("\n", " ")[:70])

# c) export writes what the editor holds
p.open_note("beta.md")
pump()
p.editor.setPlainText("# Beta\n\nexported body\n")
dest = os.path.join(os.environ["HOME"], "out-beta.md")
p.export_note_to(dest)
ck(os.path.exists(dest), "export wrote the file the user picked", dest)
ck(open(dest, encoding="utf-8").read() == "# Beta\n\nexported body\n",
   "and the bytes are the editor's text, not the version on disk")
html = os.path.join(os.environ["HOME"], "out-beta.html")
p.export_note_to(html)
ck(os.path.exists(html) and "exported body" in open(html, encoding="utf-8").read(),
   "exporting as .html writes the note's html")

# d) delete asks first
p.save()          # flush the edited text, so the trash copy is the note as it stands
pump()
ck(open(os.path.join(d, "beta.md"), encoding="utf-8").read() == "# Beta\n\nexported body\n",
   "saving wrote the editor's text to the note")
set_ask(False)
p.delete_note()
pump()
ck(os.path.exists(os.path.join(d, "beta.md")), "a \"no\" at the question leaves the note in place")

# e) delete goes to the trash, and the batch names the path
if MUT == "notrash":
    # the behaviour this row was filed against: the note is removed outright, so there
    # is no batch to bring back. Every check below reads the trash, so they go red here.
    def _remove_only(rel):
        os.remove(p.vault.path_of(rel))
        return None
    p.vault.delete = _remove_only
before = ztrash.newest()[0]
set_ask(True)
p.delete_note()
pump()
ck(not os.path.exists(os.path.join(d, "beta.md")), "an accepted delete takes the note off the library")
bdir, man = ztrash.newest()
ck(bdir and bdir != before, "and a new trash batch exists", str(bdir))
paths = [str(i.get("path") or "") for i in ((man or {}).get("items") or [])]
ck(any(pth.endswith("beta.md") for pth in paths),
   "the batch records where beta.md came from", str(paths)[:90])
trashed = [os.path.join(bdir, f) for f in os.listdir(bdir)] if bdir else []
ck(any(open(f, encoding="utf-8", errors="replace").read().find("exported body") >= 0
       for f in trashed if os.path.isfile(f)),
   "the trashed copy is the file itself, not an empty stub")

# f) undo puts it back byte for byte
set_ask(True)
p.undo_delete()
pump()
ck(os.path.exists(os.path.join(d, "beta.md")), "undo delete brought the note back")
ck(open(os.path.join(d, "beta.md"), encoding="utf-8").read() == "# Beta\n\nexported body\n",
   "and it is the same bytes it was deleted with")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
