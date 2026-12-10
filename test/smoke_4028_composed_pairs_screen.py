"""Row 42: a bilingual pair glued to a variable used to reach the screen whole.

`"خطأ | error: " + msg` printed BOTH languages, because nothing ever split it.
Now every such literal goes through T(), which picks one side at creation time.
This test checks the whole tree, then shows the real widget in Arabic.
"""
import os, sys, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import i18n_audit

AR = re.compile(u"[\u0600-\u06ff]")
LAT = re.compile(u"[A-Za-z]")
fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


# 1) whole tree: no composed string still carries an Arabic side and an English side
leaks = [r for r in i18n_audit.scan_composed()
         if " | " in r["text"] and AR.search(r["text"])
         and not AR.search(" | ".join(p for p in r["text"].split(" | ") if not AR.search(p)))]
for r in leaks[:10]:
    print("   leak:", r["file"], r["line"], repr(r["text"][:60]))
ck(not leaks, "no composed literal still holds both languages (%d)" % len(leaks))

# 2) the guard can go red: a synthetic file with the old shape must be caught
import tempfile
d = tempfile.mkdtemp()
bad = os.path.join(d, "old_shape.py")
open(bad, "w", encoding="utf-8").write('x = "خطأ | error: " + str(e)\n')
orig = i18n_audit.py_files
i18n_audit.py_files = lambda: [bad]
try:
    got = [r for r in i18n_audit.scan_composed() if " | " in r["text"]]
finally:
    i18n_audit.py_files = orig
ck(len(got) == 1, "the old shape is still detected (%d)" % len(got))

# 3) cron: the human sentence is one language, and carries the same data
from zcode import cronpanel
from zcode import i18n
i18n._CURRENT = "ar"
ar_line = cronpanel.humanize("0 9 1 * *")
ck(ar_line is not None, "found the cron human sentence function")
if ar_line:
    ck(" | " not in ar_line, "cron sentence has no pipe (%r)" % ar_line)
    ck(not LAT.search(ar_line), "cron sentence in Arabic has no Latin letters (%r)" % ar_line)

# 4) the real subnet widget, in Arabic, on a frame
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.panels import ToolsPanel
p = ToolsPanel()
w = p._subnet_tab()
p.ip_in.setText("192.168.1.10"); p.cidr_in.setValue(24)
p._calc_subnet()
txt = p.sub_out.toPlainText()
print("--- subnet text ---"); print(txt)
ck(" | " not in txt, "subnet output has no pipe")
ck("الشبكة" in txt, "subnet output says الشبكة in Arabic")
ck("الأجهزة" in txt, "subnet output says الأجهزة in Arabic")
ck("254" in txt, "the host count is still there (254)")
w.resize(560, 300)
w.show()
i18n.apply_language(w, "ar")
app.processEvents()
xs = p.sub_out.value_x(w)
print("value x per row:", xs)
ck(len(set(xs)) == 1, "every value starts at the same x (%s)" % (sorted(set(xs)),))
ck(all(x > 0 for x in xs), "no value fell back to x=0")
shot = os.path.join("/downloads/reports", "r42-subnet-ar.png")
w.grab().save(shot)
ck(os.path.getsize(shot) > 5000, "frame written (%d bytes)" % os.path.getsize(shot))
print("frame:", shot)

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails)); sys.exit(1)
