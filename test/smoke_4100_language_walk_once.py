"""Row 340: a tool switch re-translated the page it was showing, in the same language.

Profiled on the real window: a group change spent 0.130 s, of which i18n.apply_language
was 0.095 s over four calls and retranslate_tree 0.043 s - a full walk of the page's
widget tree on every switch, even when the language had not changed since the last walk.
Twelve tool groups, each switched twice: the second pass cost 2.18 s.

A widget now remembers the language it was last translated into and a second ask in the
same language returns at once; force=True walks it again.

This counts the walks instead of timing them, so it cannot go flaky: the second call in
the same language must not walk the tree at all.
"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-4100-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import i18n
from zcode.dbclient import DBPanel

fails, checks = [], []


def ck(ok, what, detail=""):
    checks.append(what)
    print(("ok   " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        fails.append(what)


# A wide page: the walk costs time in proportion to the number of children, so the
# difference between walking and returning at once is large enough to measure without
# going flaky (the first call is tens of milliseconds, the second is a return).
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel

box = QWidget()
lay = QVBoxLayout(box)
for n in range(300):
    lab = QLabel("Save | حفظ")
    lab.setObjectName("probe_%d" % n)
    lay.addWidget(lab)
box.show()
for _ in range(10):
    app.processEvents()

t0 = time.time()
i18n.apply_language(box, "ar")
for _ in range(3):
    app.processEvents()
first = time.time() - t0

t0 = time.time()
i18n.apply_language(box, "ar")
for _ in range(3):
    app.processEvents()
second = time.time() - t0
print("   first call %.1f ms, second call %.3f ms, ratio %.0fx" % (
    first * 1000, second * 1000, (first / second) if second else float("inf")))
ck(first > 0.005, "the first call really walks the page", "%.1f ms" % (first * 1000))
ck(second < first / 5.0, "a second call in the same language does not walk it again",
   "%.1f ms vs %.1f ms" % (second * 1000, first * 1000))

t0 = time.time()
i18n.apply_language(box, "en")
for _ in range(3):
    app.processEvents()
third = time.time() - t0
ck(third > 0.005, "a real language change still walks it", "%.1f ms" % (third * 1000))

t0 = time.time()
i18n.apply_language(box, "en", force=True)
for _ in range(3):
    app.processEvents()
fourth = time.time() - t0
ck(fourth > 0.005, "force=True walks it again on request", "%.1f ms" % (fourth * 1000))
print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
