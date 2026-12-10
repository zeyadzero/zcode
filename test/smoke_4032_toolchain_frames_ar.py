"""The tool that runs the build or the debugger reports its failure in Arabic.

Every one of these is raised as an exception and shown in the debug console, so the
frame is interface: "compile failed: <compiler output>". The tool name (gdb, tsc,
cargo, zdb, lsp) is a name and stays exactly as it is; the compiler output after it
is a value and is never touched.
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
LAT_WORD = re.compile(r"[A-Za-z]{3,}")
fails, checks = [], []


def check(name, cond, detail=""):
    checks.append(name)
    if not cond:
        fails.append("%s %s" % (name, detail))


# (file, english fragment that must be in the source, the pair)
SITES = [
    ("cppadapter.py", "gdb did not answer: | gdb ما ردّش: ", "gdb"),
    ("cppadapter.py", "compile failed: | البناء فشل: ", None),
    ("csharpadapter.py", "dotnet build: | بناء dotnet: ", "dotnet"),
    ("jsadapter.py", "tsc produced no output for | tsc مطلعش أي ناتج لـ ", "tsc"),
    ("kotlinadapter.py", "mvn compile: | ترجمة mvn: ", "mvn"),
    ("kotlinadapter.py", "gradle build: | بناء gradle: ", "gradle"),
    ("rustadapter.py", "cargo build: | بناء cargo: ", "cargo"),
    ("rubyadapter.py", "rdbg failed to start: | rdbg مقدرش يبدأ: ", "rdbg"),
    ("phpadapter.py", "xdebug did not answer | xdebug ما ردّش ", "xdebug"),
    ("luaadapter.py", "zdb handshake failed: | مصافحة zdb فشلت: ", "zdb"),
    ("lspclient.py", "lsp request timed out: | طلب lsp عدّى وقته: ", "lsp"),
]

for rel, pair, tool in SITES:
    src = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()
    check("source composes through T: %s %s" % (rel, tool), pair in src, "missing")

i18n._CURRENT = "en"
for rel, pair, tool in SITES:
    got = T(pair)
    check("en half has no Arabic: %s" % tool, not AR.search(got), repr(got))
    if tool:
        check("en half keeps the tool name: %s" % tool, tool in got, repr(got))

i18n._CURRENT = "ar"
lines = []
for rel, pair, tool in SITES:
    got = T(pair)
    check("ar half is Arabic: %s" % tool, bool(AR.search(got)), repr(got))
    if tool:
        check("ar half keeps the tool name: %s" % tool, tool in got, repr(got))
    # the frame word of the English half must not survive into Arabic
    en = pair.split(" | ")[0].strip().rstrip(":")
    for word in ("did not answer", "compile failed", "produced no output",
                 "handshake failed", "request timed out", "failed to start"):
        if word in en:
            check("ar half dropped %r: %s" % (word, tool), word not in got, repr(got))
    value = "/tmp/build.log" if ("compile" in pair or "build" in pair) else "/tmp/x.rs"
    lines.append(log_text(got + value))

check("all 11 lines rendered", len(lines) == len(SITES), str(len(lines)))

box = QPlainTextEdit()
box.resize(700, 210)
box.setPlainText("\n".join(lines))
box.show()
app.processEvents()
txt = box.toPlainText()
check("every line has Arabic", all(AR.search(l) for l in txt.split("\n")), repr(txt[:60]))
check("the value survived", "/tmp/build.log" in txt and "/tmp/x.rs" in txt, txt[:80])
shot = "/downloads/reports/r61-toolchain-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
for f in fails:
    print("  - %s" % f)
sys.exit(1 if fails else 0)
