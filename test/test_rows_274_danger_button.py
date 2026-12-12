"""Row 274: the button that destroys must not look like the button that stops.

The question dialog drew both buttons with the same style, so «متابعة» (continue, destroys)
looked exactly like «إلغاء» (cancel). The theme now has a #danger button style, and a question
built with danger=True wears it. Measured by the widget's own identity and by the sheet the
theme actually produces, in both theme families - not by looking at a picture.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-274-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode import confirm
from zcode.theme import qss

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


danger_dlg = confirm.AskDialog(None, "delete | حذف", "delete? | تحذف؟",
                               primary="continue | متابعة", secondary="cancel | إلغاء",
                               danger=True)
check("a destructive question marks its affirmative", danger_dlg.primary_btn.objectName() == "danger",
      repr(danger_dlg.primary_btn.objectName()))
check("and leaves the cancel button alone", danger_dlg.secondary_btn.objectName() != "danger",
      repr(danger_dlg.secondary_btn.objectName()))

plain = confirm.AskDialog(None, "save | حفظ", "save the file? | تحفظ الملف؟")
check("an ordinary question stays ordinary", plain.primary_btn.objectName() != "danger",
      repr(plain.primary_btn.objectName()))

for theme in ("Z Dark", "Z Light"):
    css = qss(theme)
    check("%s styles a danger button" % theme, "QPushButton#danger" in css)
    idx = css.find("QPushButton#danger {")
    block = css[idx:css.find("}", idx) + 1] if idx >= 0 else ""
    check("%s paints it in the error colour" % theme,
          "#E58289" in block or "#C0392B" in block, block.strip()[:70])

# the 59 call sites that come through ask() never say "this is destructive", so the question's
# own words decide. These are the cases that matter: a destroy question must be read as one,
# and an ordinary question must not be dressed up as a warning.
from zcode.confirm import looks_destructive

DESTROYS = [("Drop | حذف", "drop table users?"),
            ("Delete | حذف", "delete this saved connection?"),
            ("Remove repo", "تشيل الريبو x؟"),
            ("truncate | تفريغ", "truncate the table?"),
            ("Restore | استعادة", "restore this backup over the current database?")]
HARMLESS = [("save value | حفظ القيمة", "save 3 rows?"),
            ("Run | شغّل", "run this in the terminal?"),
            ("Merge | دمج", "merge branch a into b?"),
            ("undo | رجّع", "undo the last change?"),
            ("Vault", "show secret values on screen?")]
for t, b in DESTROYS:
    check("read as destructive: %s" % t[:24], looks_destructive(t, b) is True)
for t, b in HARMLESS:
    check("not read as destructive: %s" % t[:24], looks_destructive(t, b) is False)

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
