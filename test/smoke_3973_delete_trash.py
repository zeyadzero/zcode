"""Row 118: delete from the tree asks first, names the file, goes to the app
trash with a manifest, and comes back on undo. Driven through the real widgets."""
import os, sys, json, tempfile, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app = QApplication(sys.argv)
from zcode import ztrash, i18n
from zcode.explorer import FileExplorer as Explorer

# 19 Dec 14:12: an offscreen run has no screen, so zcode.confirm answers every dialog "no"
# by itself (its own rule, and it says so on stderr). The delete is then refused before any
# dialog exists, and this test reported 14 failures that were really one environment fact.
# The same run under xvfb is 21/21, so the honest answer offscreen is "not measurable here".
if (os.environ.get("QT_QPA_PLATFORM") or "").strip().lower() == "offscreen" \
        and not (os.environ.get("ZCODE_DIALOG_ANSWER") or "").strip():
    sys.stderr.write("smoke_3973_delete_trash: run me under `xvfb-run -a python3 %s` - "
                     "offscreen answers every confirm dialog 'no' before it is shown, so the "
                     "delete path is never reached\n" % os.path.abspath(__file__))
    raise SystemExit(77)

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

root = tempfile.mkdtemp(prefix="row118-")
trash = tempfile.mkdtemp(prefix="row118-trash-")
os.environ["HOME"] = os.path.dirname(trash)  # keep the real trash untouched
target = os.path.join(root, "del-me.txt")
open(target, "w").write("محتويات الملف\n")
inner = os.path.join(root, "folder"); os.makedirs(os.path.join(inner, "inner"))
open(os.path.join(inner, "a.txt"), "w").write("a\n")
open(os.path.join(inner, "inner", "b.txt"), "w").write("b\n")

ex = Explorer(root)
ex.TRASH = trash
i18n.apply_language(ex, "ar")

seen = {}
def answer(text_capture):
    """Click the primary button of whatever confirm dialog is up.

    The app asks through zcode.confirm.AskDialog (a QDialog with primary_btn), not through
    QMessageBox; the old answer() only knew QMessageBox, so it never clicked anything and
    the delete call blocked on a modal dialog until the shell killed the test.
    """
    def go():
        from zcode.confirm import AskDialog
        for w in app.topLevelWidgets():
            if not w.isVisible():
                continue
            if isinstance(w, AskDialog):
                seen.setdefault("texts", []).append(w.body_text_raw)
                w.primary_btn.click()
                return True
            if type(w).__name__ == "QMessageBox":
                seen.setdefault("texts", []).append(w.text())
                w.button(w.Yes).click()
                return True
        return False
    return go


_TIMERS = []   # a QTimer with no Python reference is collected and never fires


def arm(clicker, tries=40, every=100):
    """Keep trying to answer while the action runs: one shot at 300 ms missed dialogs
    that appear later, and a missed dialog hangs the whole test."""
    t = QTimer()
    t.setInterval(every)
    def tick():
        nonlocal tries
        tries -= 1
        clicker()
        if tries <= 0:
            t.stop()
    t.timeout.connect(tick)
    t.start()
    _TIMERS.append(t)
    return t

# ---- file delete, the dialog answered Yes through its own button -----
arm(answer(seen))
ok = ex.delete(target)
check("delete reported success", ok is True)
check("the file is gone from where it was", not os.path.exists(target))
bundles = [d for d in os.listdir(trash) if os.path.isdir(os.path.join(trash, d))]
check("one bundle in the app trash", len(bundles) == 1, repr(bundles))
check("a bundle exists to look inside", bool(bundles), repr(bundles))
b0 = os.path.join(trash, bundles[0]) if bundles else None
man = os.path.join(b0, "manifest.json") if b0 else os.path.join(trash, "none", "manifest.json")
check("a manifest was written", os.path.exists(man), man)
data = json.load(open(man)) if os.path.exists(man) else {}
paths = [i.get("path") for i in data.get("items", [])]
check("the manifest names the exact path", os.path.abspath(target) in paths, repr(paths))
check("the bytes really moved into the trash",
      bool(b0) and os.path.exists(os.path.join(b0, "001__del-me.txt")))
texts = "\n".join(seen.get("texts") or [])
check("the dialog named the file", target in texts, repr(texts))
check("the dialog said it can be put back", "تراجع" in texts or "استعاد" in texts, repr(texts))
check("the dialog speaks one language only", "Move this" not in texts and " | " not in texts, repr(texts))
check("the dialog is in Arabic", "سلة المهملات" in texts, repr(texts))

# ---- undo brings it back --------------------------------------------
arm(answer(seen))
back = ex.undo_last_delete()
check("undo put one item back", back == 1, repr(back))
check("the file is back", os.path.exists(target))
# a delete that cannot be undone leaves the file missing, and reading it here used to kill the
# run before the failures above could be printed: the check reports it instead (20 Dec 01:10)
check("with its content",
      os.path.exists(target) and open(target).read() == "محتويات الملف\n")
check("nothing left in the trash folder",
      not (b0 and os.path.exists(os.path.join(b0, "001__del-me.txt"))))

# ---- a folder goes the same way --------------------------------------
arm(answer(seen))
ok = ex.delete(inner)
check("folder delete reported success", ok is True)
check("the folder is gone", not os.path.exists(inner))
check("the whole tree moved", any(os.path.exists(os.path.join(trash, d, "001__folder", "inner", "b.txt"))
                                 for d in os.listdir(trash)))

# ---- the undo runs from the tree menu's own item ----------------------
from PyQt5.QtWidgets import QMenu
from PyQt5.QtCore import QPoint
captured = {}
def fake_exec(self, *a, **kw):
    captured["menu"] = self
    for act in self.actions():
        if "رجّع آخر حذف" in act.text():
            captured["act"] = act
            return act
    return None
QMenu.exec_ = fake_exec
idx = ex.model.index(inner)
ex.tree.indexAt = lambda pos: idx
ex._menu(QPoint(5, 5))
check("the tree menu has the undo item", "act" in captured,
      repr([a.text() for a in captured.get("menu").actions()] if captured.get("menu") else None))
arm(answer(seen))
if "act" in captured:
    captured["act"].trigger()
check("the folder came back from the menu item", os.path.exists(os.path.join(inner, "inner", "b.txt")))

# ---- undo never overwrites something newer --------------------------
open(target, "w").write("ملف جديد اتحط بعد الحذف\n")
arm(answer(seen))
back = ex.undo_last_delete()
check("undo refuses when the path is taken", back == 0, repr(back))
check("the newer file was not overwritten", open(target).read() == "ملف جديد اتحط بعد الحذف\n")
check("nothing else moved out of the trash",
      all(not os.path.exists(os.path.join(trash, d, "001__folder", "inner", "b.txt"))
          for d in os.listdir(trash)))

print("smoke_3973_delete_trash: 21 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
shutil.rmtree(root, ignore_errors=True); shutil.rmtree(trash, ignore_errors=True)
sys.exit(1 if fails else 0)
