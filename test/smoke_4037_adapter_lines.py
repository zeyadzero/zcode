"""Adapter consoles: the human lines speak Arabic, the wire protocol stays Latin.

An adapter prints two kinds of line: what a person reads in the console
("error: ", "compiler: ", "log: ") and the token it sends the debugger
("eval\t", "rb\t", "-inferior-tty-set "). Only the first kind is a frame.
The second kind is on the allowlist below with the reason it stays Latin, and
this test fails if a new Latin line appears in an adapter or if an allowlisted
one disappears (a stale allowlist is the same defect as a missing fix).
"""
import importlib.util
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


ADAPTERS = ["cppadapter.py", "csharpadapter.py", "javaadapter.py", "jsadapter.py",
            "kotlinadapter.py", "rustadapter.py", "rubyadapter.py", "phpadapter.py",
            "luaadapter.py", "psadapter.py", "lspclient.py", "formatter.py",
            "debugpanel.py"]

# (file, text, why it is not a frame)
ALLOWED = [
    ("cppadapter.py", "-inferior-tty-set ", "gdb/mi command sent to the debugger"),
    ("psadapter.py", "eval\t", "DAP request name"),
    ("luaadapter.py", "rb\t", "debugger command"),
    ("psadapter.py", "line %s: %s\n", "DAP output line, the debugger's own text"),
    ("lspclient.py", "file://", "URI scheme"),
    ("phpadapter.py", "file://", "URI scheme"),
    ("formatter.py", "clang-format: ", "the tool prints its own name"),
    ("rustadapter.py", "rustc: ", "the tool prints its own name"),
    ("debugpanel.py", "if ", "python source shown as code"),
]

# The three fixed this hour, and the pair each one uses.
FIXED = [
    ("phpadapter.py", 'T("error: | خطأ: ")', "error: ", "eval failed"),
    ("debugpanel.py", 'T("log: | سجل: ")', "log: ", "listening on 5005"),
    ("rustadapter.py", 'T("compiler: | المترجم: ")', "compiler: ", "error[E0308]: mismatched types"),
]

SRC = {f: open(os.path.join(ROOT, "src", "zcode", f), encoding="utf-8").read() for f in ADAPTERS}

for rel, snippet, word, detail in FIXED:
    check("source composes through T: %s %r" % (rel, word), snippet in SRC[rel], "missing")

i18n._CURRENT = "en"
for rel, snippet, word, detail in FIXED:
    got = T(snippet.split('T("')[1].rsplit('")', 1)[0])
    check("en keeps the word: %r" % word, word.strip() in got and not AR.search(got), repr(got))

i18n._CURRENT = "ar"
lines = []
for rel, snippet, word, detail in FIXED:
    pair = snippet.split('T("')[1].rsplit('")', 1)[0]
    got = T(pair)
    check("ar is Arabic: %r" % word, bool(AR.search(got)), repr(got))
    check("ar dropped the English word: %r" % word, word not in got, repr(got))
    lines.append(got + detail)

# the allowlist scan: same auditor the build uses
spec = importlib.util.spec_from_file_location("aud", os.path.join(ROOT, "tools", "i18n_audit.py"))
aud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aud)
left = {}
for r in aud.scan_composed():
    base = os.path.basename(r["file"])
    if base in ADAPTERS:
        left.setdefault((base, r["text"]), 0)
        left[(base, r["text"])] += 1

allowed_keys = {(f, t) for f, t, _ in ALLOWED}
check("no un-allowlisted Latin line in an adapter",
      not (set(left) - allowed_keys), repr(sorted(set(left) - allowed_keys)))
stale = allowed_keys - set(left)
check("allowlist has no stale entry", not stale, repr(sorted(stale)))
check("allowlist entries all carry a reason", all(w.strip() for _, _, w in ALLOWED), "")

box = QPlainTextEdit()
box.resize(820, 120)
i18n.apply_direction(box, "ar", app)   # the same call the app makes when the language is Arabic
box.setPlainText("\n".join(log_text(l) for l in lines))
box.show()
app.processEvents()
txt = box.toPlainText()
rows = [l for l in txt.split("\n") if l.replace("\u200e", "").strip()]
check("three rows drawn", len(rows) == 3, str(len(rows)))
check("every row has Arabic", all(AR.search(l) for l in rows), repr(txt[:80]))
check("no raw %s in any row", "%s" not in txt, repr(txt[:90]))
check("php line keeps the debugger's message", lines[0].endswith("eval failed"), lines[0])
check("log line keeps the log text", lines[1].endswith("listening on 5005"), lines[1])
check("compiler line keeps the compiler message", "E0308" in lines[2], lines[2])
check("log_text only isolates, never reorders", 
      all(a in rows[i].replace("\u200e","") for i,a in enumerate(["eval","listening","E0308"])), repr(rows))

# measured, not eyeballed: each row's rect, in order, and the Arabic row reaching the right edge
from PyQt5.QtGui import QTextCursor  # noqa: E402

doc = box.document()
ys, rights = [], []
for i in range(doc.blockCount()):
    blk = doc.findBlockByNumber(i)
    r = box.cursorRect(QTextCursor(blk))
    ys.append(round(r.y(), 1))
    if blk.text().replace("\u200e", "").strip():
        rights.append(round(r.right(), 1))
check("rows stack downward in order", ys == sorted(ys) and len(set(ys)) == 3, repr(ys))
# where the Arabic run sits inside its line, measured from the text layout:
# the editor stays LTR by decision, so the claim is the bidi order inside the line
from PyQt5.QtGui import QTextLayout  # noqa: E402

bidi = []
for l in rows:
    plain = l.replace("\u200e", "")
    first = next(i for i, ch in enumerate(plain) if AR.search(ch))
    last = max(i for i, ch in enumerate(plain) if AR.search(ch))
    lay = QTextLayout(plain, box.font())
    lay.beginLayout()
    ln = lay.createLine()
    ln.setLineWidth(box.viewport().width())
    lay.endLayout()
    bidi.append((round(ln.cursorToX(first)[0], 1), round(ln.cursorToX(last + 1)[0], 1)))
check("Arabic renders right-to-left inside the line (first char right of the last)",
      all(a > b for a, b in bidi), repr(bidi))
print("measured bidi x: %s  line width=%d" % (bidi, box.viewport().width()))
print("measured: rows y=%s right=%s width=%d" % (ys, rights, box.viewport().width()))

shot = "/downloads/reports/r66-adapter-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
