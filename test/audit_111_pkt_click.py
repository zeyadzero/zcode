#!/usr/bin/env python3
"""Row 111: the .pkt import click returns, and says what it needs.

The row's old claim was "the click never hung" and it was not supported: a hang is what the
first driving saw, and a click that never returns is the one failure a test can still catch
without pktlib. This answers the file dialog with a path, runs the click on the real panel,
and requires it to return: with pktlib missing the honest path is the status line plus the
install button, never a traceback and never a blocked call.

    xvfb-run -a python3 test/audit_111_pkt_click.py
    ZC_MUTATE_111=1 xvfb-run -a python3 test/audit_111_pkt_click.py    # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_111_")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QFileDialog         # noqa: E402

app = QApplication([])

from zcode import netlab                                       # noqa: E402

MUT = os.environ.get("ZC_MUTATE_111", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PKT = os.path.join(tempfile.mkdtemp(prefix="zc_111_f_"), "lab.pkt")
open(PKT, "wb").write(b"\x00not a real pkt\x00")
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (PKT, ""))

panel = netlab.NetLabPanel()
app.processEvents()

if MUT:
    # before the fix the click went into the import and never came back
    def _hang(self):
        # the click that never came back: a long block, not a raise
        time.sleep(8)
    netlab.NetLabPanel.import_pkt = _hang

t0 = time.time()
raised = None
try:
    panel.import_pkt()
except Exception as ex:                                        # noqa: BLE001
    raised = ex
dt = time.time() - t0
print("click returned in %.2fs" % dt)

ck(raised is None, "1 the click does not raise", repr(raised)[:80])
ck(dt < 5.0, "2 and it returns instead of hanging", "%.2fs" % dt)
ck(("pktlib" in panel.status.text()) or ("استيراد" in panel.status.text()),
   "3 it says what the import needs", panel.status.text()[:90])
ck(not panel.pktlib_btn.isHidden(), "4 and it offers the install button")
ck(len(panel.topo.devices) == 0, "5 the canvas is untouched by a file it could not read",
   "devices=%d" % len(panel.topo.devices))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
