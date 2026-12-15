"""Log lines inside a box, and the node tooltip's labels.

The boxes are what a person reads after a query runs or a debug session ends, and
the tooltip is the node panel's own frame. The English word is the frame; what
comes after it (a statement, an exit code, an image name, a driver) is a value.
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


# (file, exact source snippet, the pair, english frame words that must not survive)
SITES = [
    # the "ok" line is written where the result is formatted, not where the query runs:
    # dbclient._Bg emits a ("ok", result) signal token (dbclient.py:1131), and the text the
    # user reads comes from sqladapter.py:319 (15 Dec 09:07)
    ("sqladapter.py", 'T("ok (%s rows affected) | تمام (%s متأثر)" % (cur.rowcount, rows_ar(cur.rowcount)))',
     "ok (%s rows affected) | تمام (%s متأثر)", ["ok"]),
    ("dbclient.py", 'T("  ERR %s -> %s |  خطأ %s -> %s")', "  ERR %s -> %s |  خطأ %s -> %s", ["ERR"]),
    ("debugpanel.py", 'T("  (exit %s) |  (كود الخروج %s)" % (code, code))', "  (exit %s) |  (كود الخروج %s)", ["exit"]),
    ("busy.py", 'T(" (exit %s): %s |  (كود %s): %s" % (rc, nm, rc, nm))', " (exit %s): %s |  (كود %s): %s", ["exit"]),
    ("mainwindow.py", 'T("diff: | فرق: ")', "diff: | فرق: ", ["diff"]),
    ("linkpanel.py", '_t("image: | الصورة: ")', "image: | الصورة: ", ["image"]),
    ("linkpanel.py", '_t("status: | الحالة: ")', "status: | الحالة: ", ["status"]),
    ("linkpanel.py", '_t("ports: | المنافذ: ")', "ports: | المنافذ: ", ["ports"]),
    ("linkpanel.py", '_t("nets: | الشبكات: ")', "nets: | الشبكات: ", ["nets"]),
    ("linkpanel.py", '_t("cpu: | المعالج: ")', "cpu: | المعالج: ", ["cpu"]),
    ("linkpanel.py", '_t("mem: | الذاكرة: ")', "mem: | الذاكرة: ", ["mem"]),
    ("linkpanel.py", '_t("driver: | السواقة: ")', "driver: | السواقة: ", ["driver"]),
]

SRC = {}
for rel in {s[0] for s in SITES}:
    SRC[rel] = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()

# linkpanel.py defines its own _t(pair): T there is the translation DICT, not the app's T()
# function, so T("...") raised TypeError inside show_details (see the docstring on _t). The
# check is "the label goes through the module's translation helper", and in that module the
# helper is _t - expecting T( there asked for a call that must not exist (15 Dec 09:07).
for rel, snippet, pair, words in SITES:
    check("source composes through T: %s %s" % (rel, pair.strip()), snippet in SRC[rel], "missing")
    check("same %%s count on both sides: %r" % pair.strip(),
          pair.split(" | ")[0].count("%s") == pair.split(" | ")[1].count("%s"), pair)

i18n._CURRENT = "en"
# linkpanel.py defines its own _t(pair): T there is the translation DICT, not the app's T()
# function, so T("...") raised TypeError inside show_details (see the docstring on _t). The
# check is "the label goes through the module's translation helper", and in that module the
# helper is _t - expecting T( there asked for a call that must not exist (15 Dec 09:07).
for rel, snippet, pair, words in SITES:
    got = T(pair)
    check("en half stays English: %r" % pair.strip(), not AR.search(got), repr(got))

i18n._CURRENT = "ar"
# linkpanel.py defines its own _t(pair): T there is the translation DICT, not the app's T()
# function, so T("...") raised TypeError inside show_details (see the docstring on _t). The
# check is "the label goes through the module's translation helper", and in that module the
# helper is _t - expecting T( there asked for a call that must not exist (15 Dec 09:07).
for rel, snippet, pair, words in SITES:
    got = T(pair)
    check("ar half is Arabic: %r" % pair.strip(), bool(AR.search(got)), repr(got))
    for w in words:
        check("ar dropped %r: %r" % (w, pair.strip()), w not in got, repr(got))

# the real compositions with their values, as the boxes print them
i18n._CURRENT = "ar"
lines = [
    T("  ok  |  تمام  ") + "SELECT 1",
    T("  ERR %s -> %s |  خطأ %s -> %s") % ("SELECT 2", "no such table: orders"),
    T("  (exit %s) |  (كود الخروج %s)" % (0, 0)),
    T(" (exit %s): %s |  (كود %s): %s" % (128, "git failed", 128, "git failed")),
    T("diff: | فرق: ") + "mainwindow.py",
]
check("ok line", lines[0].strip().startswith("تمام") and "SELECT 1" in lines[0], lines[0])
check("err line keeps the sql and the error", "SELECT 2" in lines[1] and "no such table" in lines[1], lines[1])
check("exit line Arabic", AR.search(lines[2]) and "(exit" not in lines[2], lines[2])
check("git line Arabic", AR.search(lines[3]) and "git failed" in lines[3], lines[3])
check("diff title Arabic", lines[4].startswith("فرق") and "mainwindow.py" in lines[4], lines[4])

# the tooltip: labels Arabic, values untouched, and every label present once
tip = (T("image: | الصورة: ") + "nginx:1.25" + "<br>" + T("status: | الحالة: ") + "running"
       + "<br>" + T("ports: | المنافذ: ") + "80, 443" + "<br>" + T("nets: | الشبكات: ") + "bridge (172.17.0.2)"
       + "<br>" + T("cpu: | المعالج: ") + "0.5%" + " · " + T("mem: | الذاكرة: ") + "128MiB")
flat = re.sub(r"<br>", " ", tip)
check("tooltip is Arabic", bool(AR.search(flat)), tip)
check("tooltip keeps every value",
      all(v in flat for v in ("nginx:1.25", "running", "80, 443", "172.17.0.2", "0.5%", "128MiB")), flat)
check("tooltip has no English label", not re.search(r"(image|status|ports|nets|cpu|mem):", flat), flat)

box = QPlainTextEdit()
box.resize(760, 150)
box.setPlainText("\n".join(log_text(l) for l in lines))
box.show()
app.processEvents()
txt = box.toPlainText()
check("every line has Arabic", all(AR.search(l) for l in txt.split("\n")), repr(txt[:70]))
shot = "/downloads/reports/r63-logs-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
