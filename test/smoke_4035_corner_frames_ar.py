"""Six frames left in the corners: a terminal that will not start, the installer's
own lines, a completion entry, a debug adapter error, and the crash dialog.

Every one of them is read by a person in a window. The values -- the shell name,
the exception, the package list, the trigger word, the log path -- stay exactly as
they are.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import i18n  # noqa: E402
from zcode.i18n import T, log_text  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


SITES = [
    ("terminal.py", 'T("[Z Code] failed to start | [Z Code] مقدرش يبدأ ")',
     "[Z Code] failed to start | [Z Code] مقدرش يبدأ ", ["failed to start"]),
    ("toolinstaller.py", 'T("== %s %s (no root) == | == %s %s (من غير روت) ==" % (action, label, action, label))',
     "== %s %s (no root) == | == %s %s (من غير روت) ==", ["no root"]),
    ("toolinstaller.py", 'T("  (apt-get install -y %s) |  (تثبيت بـapt-get -y %s)" % (" ".join(apt), " ".join(apt)))',
     "  (apt-get install -y %s) |  (تثبيت بـapt-get -y %s)", ["apt-get install -y"]),
    ("completion.py", 'T("  (snippet) |  (مقتطف)")', "  (snippet) |  (مقتطف)", ["snippet"]),
    ("javaadapter.py", 'T("debug adapter: | محوّل التصحيح: ")',
     "debug adapter: | محوّل التصحيح: ", ["debug adapter"]),
    ("main.py", 'T("\\n\\nLog: | \\n\\nالسجل: ")', "\n\nLog: | \n\nالسجل: ", ["Log"]),
]

SRC = {}
for rel in {s[0] for s in SITES}:
    SRC[rel] = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()

for rel, snippet, pair, words in SITES:
    check("source composes through T: %s %r" % (rel, pair.strip()[:26]), snippet in SRC[rel], "missing")
    check("same %%s count on both sides: %r" % pair.strip()[:26],
          pair.split(" | ")[0].count("%s") == pair.split(" | ")[1].count("%s"), pair)

i18n._CURRENT = "en"
for rel, snippet, pair, words in SITES:
    got = T(pair)
    check("en half stays English: %r" % pair.strip()[:26], not AR.search(got), repr(got))

i18n._CURRENT = "ar"
for rel, snippet, pair, words in SITES:
    got = T(pair)
    check("ar half is Arabic: %r" % pair.strip()[:26], bool(AR.search(got)), repr(got))
    for w in words:
        check("ar dropped %r: %r" % (w, pair.strip()[:26]), w not in got, repr(got))

# the real lines with their values
i18n._CURRENT = "ar"
lines = [
    T("[Z Code] failed to start | [Z Code] مقدرش يبدأ ") + "/bin/zsh: [Errno 2] no such file",
    T("== %s %s (no root) == | == %s %s (من غير روت) ==" % ("install", "helm", "install", "helm")),
    T("apt, sudo prompt in the Terminal | apt مع طلب sudo في الطرفية") + T("  (apt-get install -y %s) |  (تثبيت بـapt-get -y %s)" % ("helm kubectl", "helm kubectl")),
    "for  " + T("  (snippet) |  (مقتطف)"),
    T("debug adapter: | محوّل التصحيح: ") + "%s" % "connection refused",
    "حدث خطأ" + T("\n\nLog: | \n\nالسجل: ") + "/home/zeyad/.zcode/log.txt",
]
check("terminal line Arabic + shell kept", AR.search(lines[0]) and "/bin/zsh" in lines[0], lines[0])
check("no-root line Arabic + label kept", AR.search(lines[1]) and "helm" in lines[1] and "no root" not in lines[1], lines[1])
check("apt line Arabic + package list kept", AR.search(lines[2]) and "helm kubectl" in lines[2], lines[2])
check("snippet entry Arabic + trigger kept", AR.search(lines[3]) and "for" in lines[3] and "snippet" not in lines[3], lines[3])
check("adapter line Arabic + error kept", AR.search(lines[4]) and "connection refused" in lines[4], lines[4])
check("log label Arabic + path kept", AR.search(lines[5]) and "log.txt" in lines[5] and "Log:" not in lines[5], lines[5])

box = QPlainTextEdit()
box.resize(780, 170)
box.setPlainText("\n".join(log_text(l) for l in lines))
box.show()
app.processEvents()
txt = box.toPlainText()
rows = [l for l in txt.split("\n") if l.replace("\u200e", "").strip()]
check("every line has Arabic", all(AR.search(l) for l in rows), repr(txt[:70]))
check("no raw %%s left in any rendered line", "%s" not in txt, repr(txt[:90]))
check("no double spaces from a broken pair", "  (" not in txt.replace("  (مقتطف)", ""), repr(txt[:90]))
# the crash dialog label carries its own blank line ("\n\nLog: "), so the box
# shows 7 rows for 6 messages: that is the pair working, not a lost line
check("all rows rendered (7: the log label adds a blank line)", len(rows) == 7, str(len(rows)))
shot = "/downloads/reports/r64-corners-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
