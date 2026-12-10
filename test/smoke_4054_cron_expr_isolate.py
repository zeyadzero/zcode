"""A cron expression next to Arabic text keeps its own letter order.

Same defect class as the vault status: a Latin run inside an Arabic window is
reordered unless it is isolated. Measured with QTextLayout on the label text.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_4054_"); os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QTextLayout, QFont
app = QApplication(sys.argv[:1])
import shutil
_which = shutil.which
shutil.which = lambda n, *a: ('/usr/bin/crontab' if n == 'crontab' else _which(n, *a))
from zcode import i18n
from zcode import cronpanel
from zcode.cronpanel import CronPanel
i18n._CURRENT = "ar"

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

class _R:
    stdout = ""; returncode = 1; stderr = ""
cronpanel.subprocess.run = lambda *a, **k: _R()
p = CronPanel()
p.f_min.setText("*/5")
p.f_hour.setText("*"); p.f_dom.setText("*"); p.f_mon.setText("*"); p.f_dow.setText("*")
p._update_preview(); app.processEvents()
shown = p.expr_label.text()
print("EXPR", repr(shown))
ck("*/5" in shown, "the expression is on the label", repr(shown))
ck("\u200e" in shown, "the expression is isolated from the Arabic direction")

lay = QTextLayout(shown, QFont("DejaVu Sans", 12))
lay.beginLayout(); line = lay.createLine(); line.setLineWidth(4000); lay.endLayout()
i = shown.index("*/5")
seq = [round(line.cursorToX(i + k)[0], 1) for k in range(3)]
print("SEQ", seq)
ck(all(seq[k] < seq[k + 1] for k in range(2)), "the three characters advance rightwards", str(seq))

meaning = p.meaning_label.text()
print("MEANING", repr(meaning))
ck("دقائق" in meaning and " | " not in meaning, "the meaning reads 5 دقائق in one language", repr(meaning))

print("%d checks, %d failed" % (4, bad))
sys.exit(1 if bad else 0)
