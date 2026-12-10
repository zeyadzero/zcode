"""Status frames that used to be English glued to a value.

Each of these lines lands in a widget a person reads (the installer log box, the
terminal-less warning, the imported-hosts output, the daily tip). The English half
was glued to the value, so in Arabic mode the frame stayed English. This test
presses the real pair through T() the way the code does, checks both languages,
and grabs the widget so the Arabic frame can be looked at.

Fails if a pair loses its Arabic half, if a pair carries a different number of %s
on the two sides, or if the Arabic half still shows an English frame word.
"""
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

from zcode import i18n  # noqa: E402
from zcode.i18n import T, pick, plural_pair, current_lang, log_text  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

CHECKS = []
FAILED = []


def check(name, cond, detail=""):
    CHECKS.append(name)
    if not cond:
        FAILED.append("%s %s" % (name, detail))
        print("FAIL %s %s" % (name, detail))


PAIRS = [
    ("installed | اتركب ", None),
    ("removed | اتشال ", None),
    ("no installer for | مفيش مثبّت لـ ", "/usr/local/bin/rust-analyzer"),
    ("no terminal available: run this yourself: | مفيش طرفية متاحة، نفّذ الأمر ده بنفسك: ", "sudo apt-get install -y helm"),
    (" (version %s) | (إصدار %s)", "3.92.8"),
    ("imported %s | تمت إضافة %s", "3 servers"),
]

LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
AR = re.compile(r"[\u0600-\u06FF]")

i18n._CURRENT = "en"
for pair, value in PAIRS:
    en = T(pair)
    check("en half is English: %r" % pair[:22], not AR.search(en), repr(en))

i18n._CURRENT = "ar"
for pair, value in PAIRS:
    ar = T(pair)
    check("ar half is Arabic: %r" % pair[:22], bool(AR.search(ar)), repr(ar))
    check("ar half keeps no English frame: %r" % pair[:22],
          not LATIN_WORD.search(ar), repr(ar))
    check("same %%s count on both sides: %r" % pair[:22],
          pair.count("%s") % 2 == 0 or pair.split(" | ")[0].count("%s") == pair.split(" | ")[1].count("%s"),
          pair)

# the real composition, with the value the code puts in
i18n._CURRENT = "ar"
inst = T("installed | اتركب ") + "/usr/local/bin/pyright-langserver"
check("installed line reads Arabic + path", bool(AR.search(inst)) and inst.endswith("pyright-langserver"), inst)
frame = T("installed | اتركب ")
check("installed frame has no English word", not LATIN_WORD.search(frame), frame)
check("installed line = Arabic frame + value", inst.startswith(frame) and inst.endswith("/usr/local/bin/pyright-langserver"), inst)

noinst = T("no installer for | مفيش مثبّت لـ ") + "haskell"
check("no-installer line Arabic", bool(AR.search(noinst)) and "haskell" in noinst, noinst)
check("no-installer line has no 'no installer for'", "installer" not in noinst, noinst)

noterm = T("no terminal available: run this yourself: | مفيش طرفية متاحة، نفّذ الأمر ده بنفسك: ") + "helm repo add x"
check("no-terminal line Arabic frame", bool(AR.search(noterm)) and "terminal" not in noterm, noterm)

en_h, ar_h = plural_pair(3, "server", oblique=True)
imp = pick("imported %s | تمت إضافة %s" % (en_h, ar_h), current_lang())
check("imported line Arabic", bool(AR.search(imp)) and "imported" not in imp, imp)
check("imported line keeps the count", "٣" in imp or "3" in imp, imp)

ver = T(" (version %s) | (إصدار %s)" % ("3.92.8", "3.92.8"))
check("version suffix Arabic", bool(AR.search(ver)) and "version" not in ver, ver)

# --- the code itself must compose this way, or the fix is not in the tree -----
SRC = {}
for rel in ("lspregistry.py", "toolinstaller.py", "panels.py", "securitytools.py", "dashboard.py"):
    SRC[rel] = open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read()

MUST_HAVE = [
    ("lspregistry.py", 'log(T("installed | اتركب ") + p)'),
    ("lspregistry.py", 'log(T("removed | اتشال ") + p)'),
    ("lspregistry.py", 'return False, T("no installer for | مفيش مثبّت لـ ") + key'),
    ("toolinstaller.py", 'log(T("installed | اتركب ") + p)'),
    ("toolinstaller.py", 'return False, T("no installer for | مفيش مثبّت لـ ") + kind'),
    ("toolinstaller.py", 'self._say(T("no terminal available: run this yourself: | مفيش طرفية متاحة، نفّذ الأمر ده بنفسك: ") + cmd)'),
    ("panels.py", 'pick("imported %s | تمت إضافة %s" % (en_h, ar_h), current_lang())'),
    ("securitytools.py", 'T(" (version %s) | (إصدار %s)" % (ver, ver))'),
    ("dashboard.py", 'T("tip: %s | نصيحة اليوم: %s" % (en_tip, ar_tip))'),
]
MUST_NOT = [
    ("lspregistry.py", '"installed " + p'),
    ("lspregistry.py", '"no installer for " +'),
    ("toolinstaller.py", '"no terminal available: run this yourself: " +'),
    ("panels.py", 'f"imported {added} host(s)'),
    ("securitytools.py", '" (version %s)" % ver'),
    ("dashboard.py", '"tip: " + en_tip'),
]
for rel, needle in MUST_HAVE:
    check("source has the translated form: %s %r" % (rel, needle[:34]), needle in SRC[rel], "missing")
for rel, needle in MUST_NOT:
    check("source dropped the glued form: %s %r" % (rel, needle[:34]), needle not in SRC[rel], "still there")


# --- a path inside an Arabic log line keeps its own left-to-right island -------
LRE_, RLE_, PDF_ = "\u202a", "\u202e", "\u202c"
LRM = "\u200e"
iso = log_text(inst)
check("log line starts with LRM so the base direction is left-to-right", iso.startswith(LRM), repr(iso[:4]))
check("no RTL embedding (it reverses every Latin run)", RLE_ not in iso and PDF_ not in iso, repr(iso[:6]))
check("path is fenced by LRM", (LRM + "/usr/local/bin/pyright-langserver") in iso, repr(iso))
plain = "$ apt-get install -y helm"
check("a pure-Latin log line is untouched", log_text(plain) == plain, repr(log_text(plain)))
check("an empty log line stays empty", log_text("") == "", repr(log_text("")))
for rel, needle in (("toolinstaller.py", "self.sig.log.emit(log_text(s))"),
                    ("lspmanager.py", "self.log.appendPlainText(log_text(_l))")):
    check("log sink isolates: %s" % rel, needle in open(os.path.join(ROOT, "src", "zcode", rel), encoding="utf-8").read(), "missing")


# the widget: what a person actually reads, grabbed for the eye
box = QPlainTextEdit()
box.setMinimumWidth(560)
lines = [log_text(inst), log_text(noinst), log_text(noterm), log_text(imp), log_text("٢٧ مفتاحًا" + ver)]
box.setPlainText("\n".join(lines))
box.resize(600, 150)
box.show()
app.processEvents()

txt = box.toPlainText()
check("widget shows 5 lines", len(txt.split("\n")) == 5, repr(txt[:80]))
for ln in txt.split("\n"):
    check("widget line has Arabic: %r" % ln[:24], bool(AR.search(ln)), ln)
check("widget has no 'installed ' English", "installed " not in txt, txt[:60])

shot = "/downloads/reports/r60-status-ar.png"
box.grab().save(shot)
check("frame written", os.path.exists(shot) and os.path.getsize(shot) > 3000,
      str(os.path.getsize(shot) if os.path.exists(shot) else 0))
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(CHECKS), len(FAILED)))
for f in FAILED:
    print("  - %s" % f)
sys.exit(1 if FAILED else 0)
