"""Row 111 -- a real .pkt file imported through the Net Lab's own button.

The row's remaining item was "needs the optional third-party pktlib and a real .pkt file", and
neither was here. pktlib installs with pip --user, so both exist now: this builds a real .pkt with
pktlib (a router and a PC), then drives the panel's import_pkt with the file dialog answered, and
reads the topology back out of the panel.

Run: xvfb-run -a python3 test/test_rows_111_pkt_real.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


try:
    import pktlib
except ImportError:
    print("111 pktlib is not installed (pip install --user pktlib) -- nothing to drive")
    sys.exit(2)

path = os.path.join(tempfile.mkdtemp(prefix="r111-"), "lab.pkt")
net = pktlib.new()
net.add_device("R1", "2911", at=(100, 100))
net.add_device("PC1", "PC-PT", at=(300, 120))
net.save(path)
check("111 a real .pkt file was written", os.path.getsize(path) > 1000, True,
      extra="%d bytes" % os.path.getsize(path))

from zcode import netlab  # noqa: E402

# the panel asks for a file; answer with ours
class FakeDialog(object):
    @staticmethod
    def getOpenFileName(*a, **k):
        return path, ""


netlab.QFileDialog = FakeDialog

panel = netlab.NetLabPanel() if hasattr(netlab, "NetLabPanel") else None
if panel is None:
    for nm in dir(netlab):
        obj = getattr(netlab, nm)
        if isinstance(obj, type) and hasattr(obj, "import_pkt"):
            panel = obj()
            break
check("111 the net lab panel was found", panel is not None, True)

before = len(getattr(panel.topo, "devices", {}) or {})
panel.import_pkt()
app.processEvents()
devices = getattr(panel.topo, "devices", {}) or {}
print("   topology after import: %s" % {k: getattr(v, "kind", v) for k, v in list(devices.items())[:5]})
check("111 the import put the devices on the canvas", len(devices) >= 2, True,
      extra="before=%d after=%d" % (before, len(devices)))
kinds = sorted({str(getattr(v, "kind", "")) for v in devices.values()})
check("111 the router came in as a router", "router" in kinds, True, extra=str(kinds))
check("111 the PC came in as a pc", "pc" in kinds, True, extra=str(kinds))
check("111 no 'experimental: pip install' line when pktlib is there",
      "pip install" not in panel.status.text(), True, extra=panel.status.text()[:60])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
