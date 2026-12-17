"""Row 340: switching between tool groups must not cost hundreds of milliseconds every time.

Measured 15 Dec 07:40 on xcb: the first visit to a group cost 274-946 ms (4.64 s for the round)
and the second visit still cost 98-144 ms per switch. The profile put 0.130 s of `_group_changed`
in `i18n.apply_language` (4 calls, 0.095 s) and `retranslate_tree` (0.043 s), because
`_lang_new_tab` called `apply_language_soon` on every group show even when the language had not
changed - the whole page was walked on every switch.

  a  the first visit to every group is under FIRST_MS
  b  a second round over the same groups is under SECOND_MS, per switch
  c  the second round is not slower than the first (the page is built by then)

    xvfb-run -a python3 test/audit_340_tool_switch_cost.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_340_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings                              # noqa: E402
from PyQt5.QtWidgets import QApplication                        # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                           # noqa: E402
from zcode import mainwindow as MW                              # noqa: E402

install_guards()

FIRST_MS = 700          # the slowest first visit measured before the fix was 946
SECOND_MS = 120         # measured: 98 ms worst on the fixed tree, 161 ms before the fix

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MW.MainWindow()
w.show()
app.processEvents()

groups = w.tools_tabs.count()
first = []
for i in range(groups):
    t0 = time.perf_counter()
    w.tools_tabs.setCurrentIndex(i)
    app.processEvents()
    first.append((time.perf_counter() - t0) * 1000.0)

second = []
for i in range(groups):
    w.tools_tabs.setCurrentIndex(0)
    app.processEvents()
    t0 = time.perf_counter()
    w.tools_tabs.setCurrentIndex(i)
    app.processEvents()
    second.append((time.perf_counter() - t0) * 1000.0)

print("first  ms: %s" % " ".join("%d" % x for x in first))
print("second ms: %s" % " ".join("%d" % x for x in second))
print("totals: first %.0f ms, second %.0f ms over %d groups" % (sum(first), sum(second), groups))

worst1 = max(first) if first else 0
worst2 = max(second) if second else 0
ck(groups >= 8, "the window really has tool groups to switch", "%d groups" % groups)
ck(worst1 <= FIRST_MS, "the first visit to every group is under %d ms" % FIRST_MS,
   "worst %d ms" % worst1)
ck(worst2 <= SECOND_MS, "a second visit is under %d ms per switch" % SECOND_MS,
   "worst %d ms" % worst2)
ck(sum(second) <= sum(first), "the second round is not slower than the first",
   "%.0f ms vs %.0f ms" % (sum(second), sum(first)))
w.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
