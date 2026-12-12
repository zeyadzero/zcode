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

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
