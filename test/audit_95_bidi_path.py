#!/usr/bin/env python3
"""Row 95: a path inside an Arabic sentence keeps its leading slash on the left.

The row was closed by measuring glyph positions by hand on the .env manager dialog. This does
the same measurement from the layout, and it measures BOTH versions of the string, so the
proof is the difference and not the presence of an LRM:

    raw       "مسار الملف هو /home/zeyad/envtest/.env ..."   slash at x=301, 'h' at x=104
    isolated  same sentence through i18n.isolate()            slash at x=104, 'h' at x=110

The first line is the defect (the slash jumps to the far end of the run); the second is the
fix. Both numbers are printed on every run.

    xvfb-run -a python3 test/audit_95_bidi_path.py
    ZC_MUTATE_95=1 xvfb-run -a python3 test/audit_95_bidi_path.py    # must go red

The mutation draws the raw sentence as if isolate() had never been applied, and the three
position checks must fail against it.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                     # noqa: E402
from PyQt5.QtGui import QTextLayout, QFont                    # noqa: E402

app = QApplication([])

from zcode import i18n                                        # noqa: E402

MUT = os.environ.get("ZC_MUTATE_95", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


_alive = []      # a QTextLine dangles once its QTextLayout is collected


def lay(text):
    l = QTextLayout(text, QFont("DejaVu Sans", 11))
    l.beginLayout()
    line = l.createLine()
    line.setLineWidth(2000)
    l.endLayout()
    _alive.append(l)
    return line


def x_of(text, idx):
    return lay(text).cursorToX(idx)[0]


SENT = "مسار الملف هو /home/zeyad/envtest/.env وده اللي اتسجل"
PATH = "/home/zeyad/envtest/.env"

raw = SENT
fixed = SENT if MUT else i18n.isolate(SENT)
if MUT:
    # and the helper's own isolation is off too: this is the code before the fix
    from zcode import danger as _danger
    _danger.isolate = lambda t: t

# 1. the defect itself: without isolation the slash is drawn at the far end of the run
i = raw.index(PATH)
r_slash, r_h = x_of(raw, i), x_of(raw, i + 1)
print("raw      slash=%d h=%d" % (r_slash, r_h))
ck(r_slash > r_h, "1 without isolation the slash jumps to the right of the run",
   "slash=%d h=%d" % (r_slash, r_h))

# 2. with isolation the slash is the leftmost glyph of the path
j = fixed.index(PATH)
f_slash, f_h, f_end = x_of(fixed, j), x_of(fixed, j + 1), x_of(fixed, j + len(PATH))
print("isolated slash=%d h=%d end=%d" % (f_slash, f_h, f_end))
ck(f_slash < f_h, "2 the slash is left of the 'h' that follows it",
   "slash=%d h=%d" % (f_slash, f_h))

# 3. and the run advances left to right to its own end, so nothing inside it is reversed
ck(f_end > f_h > f_slash, "3 the whole path advances left to right",
   "slash=%d h=%d end=%d" % (f_slash, f_h, f_end))

# 4. the fix is the difference, not a side effect of the string being shorter
ck(len(fixed.replace("\u200e", "")) == len(raw),
   "4 isolation adds marks and changes nothing else",
   "raw=%d isolated-without-marks=%d" % (len(raw), len(fixed.replace("\u200e", ""))))

# 5. markup is never isolated: a <code> span came out as literal characters once
code = i18n.isolate("شغّل <code>ls -l /tmp</code> بعد كده")
ck("<code>ls -l /tmp</code>" in code and "\\u200ecode" not in code.replace("\u200e", "\\u200e"),
   "5 a <code> span is left alone", code[:60].encode("unicode_escape").decode())

# 6. the sentence's own punctuation stays outside the island
punct = i18n.isolate("المسار /tmp/x.txt، وبعده كلام")
ck("\u200e/tmp/x.txt\u200e" in punct, "6 the trailing Arabic comma stays outside the island",
   punct[:40].encode("unicode_escape").decode())

# 7. a sentence with no Latin run is returned untouched
plain = "مفيش مسار هنا خالص"
ck(i18n.isolate(plain) == plain, "7 an Arabic-only sentence is untouched")

# 8. the .env manager's overwrite question goes through the helper that isolates
src = open(os.path.join(ROOT, "src", "zcode", "envmanager.py"), encoding="utf-8").read()
ck("from .danger import ask" in src and "ask(self, \"overwrite | استبدال\"" in src,
   "8 the .env manager asks through danger.ask")

# 9. and the body that helper builds for that exact sentence measures left to right, in the
#    widget, not in a frame: this is the dialog the row was proved on
from zcode import danger, confirm                          # noqa: E402
i18n._CURRENT = "ar"
_hold = {}


def _fake_exec(self):
    _hold["dlg"] = self
    return 0


confirm.AskDialog.exec_ = _fake_exec
_target = "/home/zeyad/envtest/.env"
_msg = ("%s will be overwritten with %d keys and the old file is not kept. | "
        "سيُكتب فوق %s بعدد %d مفتاحًا، ولا نسخة من القديم." % (_target, 3, _target, 3))
danger.ask(None, "overwrite | استبدال", _msg)
_body = _hold["dlg"].body_text_raw
if _target not in _body:
    ck(False, "9 the .env overwrite body keeps the path", _body[:80])
else:
    k = _body.index(_target)
    b_slash, b_h = x_of(_body, k), x_of(_body, k + 1)
    ck(b_slash < b_h and "\u200e" in _body,
       "9 the .env overwrite body measures left to right",
       "slash=%d h=%d" % (b_slash, b_h))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
