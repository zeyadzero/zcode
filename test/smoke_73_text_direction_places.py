# -*- coding: utf-8 -*-
"""Row 73: the text widgets outside the notes editor take their direction from content.

The notes editor is one place; every QPlainTextEdit in the app is forced
left-to-right by i18n._keeps_ltr, which is right for a terminal and wrong for a
tool that reports a sentence in Arabic. textdir.follow_content gives such a
widget the direction of each of its lines, and the rule is the same one the notes
editor uses: the first strong character decides, and a line with none inherits
the line above it.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

app = QApplication([])
from zcode.panels import OutputBox  # noqa: E402
from zcode.textdir import follow_content, first_strong_direction  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


def dirs(widget):
    d = widget.document()
    out = []
    for i in range(d.blockCount()):
        f = d.findBlockByNumber(i).blockFormat().layoutDirection()
        out.append("rtl" if f == Qt.RightToLeft else ("ltr" if f == Qt.LeftToRight else "unset"))
    return out


# the rule itself, on the cases a reader would disagree about
check("an Arabic line is rtl", first_strong_direction("سطر عربي") == "rtl")
check("a Latin line is ltr", first_strong_direction("def main():") == "ltr")
check("digits alone have no direction", first_strong_direction("1234 5678") is None)
check("a leading marker does not decide", first_strong_direction("- سطر عربي") == "rtl")
check("a line that starts with a product name is ltr, like Unicode's own rule",
      first_strong_direction("haproxy غير موجود") == "ltr")
check("an app-written speaker label does not decide the line",
      first_strong_direction("AI: الملف ده بيقرا الكوميتات") == "rtl")
check("a timestamp does not decide the line either",
      first_strong_direction("[12:03] تم الحفظ") == "rtl")

# a tool that reports a sentence: the sentence is Arabic, the command line is not
box = OutputBox()
box.show()
box.setPlainText("haproxy غير موجود على الجهاز. الإعداد يُولَّد عاديًا\n"
                 "kubectl get pods -A\n"
                 "سطر عربي تاني بعد الأمر\n"
                 "1234")
check("an Arabic line in a tool's output is right-to-left", dirs(box)[2] == "rtl", dirs(box))
check("a command line in the same box stays left-to-right", dirs(box)[1] == "ltr", dirs(box))
check("a digits line under an Arabic line inherits right-to-left", dirs(box)[3] == "rtl", dirs(box))

# a token box must not flip: its content is Latin whatever the window language is
tok = follow_content(QPlainTextEdit())
tok.show()
tok.setPlainText("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abc123")
# nothing is written when the text holds no Arabic: the block keeps following
# the widget, which i18n._keeps_ltr holds left-to-right
check("a JWT stays left-to-right", set(dirs(tok)) <= {"ltr", "unset"}, dirs(tok))

# a conversation: the reply in Arabic is prose
chat = follow_content(QPlainTextEdit())
chat.show()
chat.setPlainText("You: اشرح الملف\nAI: الملف ده بيقرا الكوميتات ويطبعها.\nDone.")
check("an Arabic reply line is right-to-left", dirs(chat)[1] == "rtl", dirs(chat))
check("a Latin line in the same conversation stays left-to-right",
      dirs(chat)[2] == "ltr", dirs(chat))

# a log that never held Arabic is left alone: no format written, no work per line
log = follow_content(QPlainTextEdit())
log.show()
for i in range(50):
    log.appendPlainText("step %d: ok" % i)
check("a Latin log writes no direction at all", set(dirs(log)) == {"unset"}, dirs(log)[:3])

print("\n%d checks, %d failed" % (seen[0], len(fails)))
sys.exit(1 if fails else 0)
