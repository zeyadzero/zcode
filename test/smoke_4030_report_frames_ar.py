"""Row 59, batch 3: the frame of a report is UI even when the report is technical.

An import report or a command explanation is read in a window, so its labels
("source:", "arg:", "NOT SUPPORTED:") are interface, not values. The values --
the regex, the language id, the command -- stay exactly as they are.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode import i18n

AR = re.compile(u"[\u0600-\u06ff]")
LAT = re.compile(u"[A-Za-z]")
fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


i18n._CURRENT = "ar"

# --- vsix import report: Arabic labels, untouched values ---
from zcode import vsix
import inspect
src = inspect.getsource(vsix)
for english in ('"theme imported: "', '"NOT SUPPORTED: "', '"snippet file skipped: %s"'):
    ck(english not in src, "vsix no longer ships the raw English label %s" % english)
for pair in ("مستورد من | theme imported:", "غير مدعوم | NOT SUPPORTED:"):
    ck(pair in src, "vsix label is a pair: %s" % pair.split(" | ")[0])

frame = i18n.T("مستورد من | theme imported:")
line = frame + " " + "Dracula"
ck(not LAT.search(frame), "imported-theme frame is Arabic only (%r)" % frame)
ck("Dracula" in line, "the theme name survives untouched")
bad = i18n.T("سبب الرفض %s: %s | theme %s skipped: %s") % ("Broken", "no package.json")
ck("Broken" in bad and "no package.json" in bad, "rejection keeps both values (%r)" % bad)
ck(not LAT.search(bad.split("Broken")[0]), "rejection frame is Arabic (%r)" % bad)

# --- grammar report reasons ---
from zcode import tmgrammar
tsrc = inspect.getsource(tmgrammar)
ck('"embedded language: " + inc' not in tsrc, "tmgrammar no longer glues the English reason")
ck("اللغة المدمجة | embedded language: " in tsrc, "tmgrammar reason is a pair")

# --- the real command-explainer pane ---
from zcode.cmdexplain import CmdExplainPanel
p = CmdExplainPanel()
produced = ""
for cmd in ("tar -xzvf file.tar.gz", "ls -la /tmp", "grep -rn foo ."):
    p.edit.setText(cmd)
    p.explain_now()
    produced = p.out.toPlainText()
    if produced.strip():
        break
print("--- explainer output (first 400) ---")
print(produced[:400])
ck(bool(produced.strip()), "the explainer produced output for a real command")
ck("source:" not in produced, "no English 'source:' label left")
ck("    arg:" not in produced, "no English 'arg:' label left")
ck("    note:" not in produced, "no English 'note:' label left")

# --- frame: the real pane ---
p.resize(760, 420)
p.show()
i18n.apply_language(p, "ar")
p.edit.setText("tar -xzvf file.tar.gz")
p.explain_now()
app.processEvents()
shot = os.path.join("/downloads/reports", "r59-explain-ar.png")
p.out.grab().save(shot)
ck(os.path.getsize(shot) > 3000, "frame written (%d bytes)" % os.path.getsize(shot))
print("frame:", shot)

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
