#!/usr/bin/env python3
"""Row 102: Net Lab save, load and YAML, and the bad path that used to raise a traceback.

The row was verified by driving: 9 devices saved to lab.json, the canvas wiped, and load
brought all 9 back. The defect found on the way was that save_topo and load_topo opened the
file with no error handling, so a path that does not exist raised a FileNotFoundError
traceback and told the user nothing.

    xvfb-run -a python3 test/audit_102_netlab_roundtrip.py
    ZC_MUTATE_102=1 xvfb-run -a python3 test/audit_102_netlab_roundtrip.py    # must go red

The mutation puts back the unguarded open() in both directions - the code before the fix -
and the three bad-path checks go red.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_102_")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QFileDialog        # noqa: E402

app = QApplication([])

from zcode import netlab                                      # noqa: E402

MUT = os.environ.get("ZC_MUTATE_102", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    # before the fix: the open() calls were not guarded
    def _save_old(self):
        path, _ = QFileDialog.getSaveFileName(self, "save", "topology.json", "JSON (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"topology": self.topo.to_dict(), "icons": self.custom_icons}, f, indent=2)

    def _load_old(self):
        path, _ = QFileDialog.getOpenFileName(self, "load | تحميل", "", "JSON (*.json)")
        if not path:
            return
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if "topology" in data:
            self.topo = netlab.Topology.from_dict(data["topology"])
            self.custom_icons = dict(data.get("icons", {}))
        else:
            self.topo = netlab.Topology.from_dict(data)
            self.custom_icons = {}
        self._redraw_all()
        self._refresh_guide()

    netlab.NetLabPanel.save_topo = _save_old
    netlab.NetLabPanel.load_topo = _load_old

TMP = tempfile.mkdtemp(prefix="zc_102_lab_")
GOOD = os.path.join(TMP, "lab.json")
YAML = os.path.join(TMP, "lab-export.yaml")


def answer(path):
    """Make the next file dialog answer with this path."""
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (path, ""))
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (path, ""))


KINDS = ["router", "switch", "pc", "pc", "server", "cloud", "ap", "firewall", "switch"]
a = netlab.NetLabPanel()
for i, k in enumerate(KINDS):
    a.add_device_at(k, 40 * i, 30 * i)
ck(len(a.topo.devices) == 9, "1 nine devices on the canvas", "devices=%d" % len(a.topo.devices))

# 2. save writes a real topology
answer(GOOD)
a.save_topo()
ck(os.path.exists(GOOD), "2 save wrote the file", GOOD)
data = json.load(open(GOOD, encoding="utf-8")) if os.path.exists(GOOD) else {}
saved_devs = (data.get("topology") or {}).get("devices") or []
ck(len(saved_devs) == 9, "2b the file carries all nine devices", "in file=%d" % len(saved_devs))
ck(all(("kind" in d and "x" in d and "y" in d) for d in saved_devs),
   "2c every device carries its kind and coordinates")

# 3. a fresh panel loads them back
b = netlab.NetLabPanel()
answer(GOOD)
b.load_topo()
ck(len(b.topo.devices) == 9, "3 load brings all nine back", "devices=%d" % len(b.topo.devices))
kinds_back = sorted(d.kind for d in b.topo.devices.values())
ck(kinds_back == sorted(KINDS), "3b the kinds survive the round trip", ",".join(kinds_back))

# 4. a path that does not exist says so instead of raising
raised = None
try:
    answer(os.path.join(TMP, "missing-dir", "lab.json"))
    a.save_topo()
except Exception as ex:            # noqa: BLE001
    raised = ex
ck(raised is None, "4 saving to a missing folder does not raise", repr(raised)[:80])
ck(("could not save" in a.status.text()) or ("تعذّر الحفظ" in a.status.text()),
   "4b and the status line says why", a.status.text()[:90])

raised = None
try:
    answer(os.path.join(TMP, "does-not-exist.json"))
    b.load_topo()
except Exception as ex:            # noqa: BLE001
    raised = ex
ck(raised is None, "5 loading a missing file does not raise", repr(raised)[:80])
ck(("could not open" in b.status.text()) or ("تعذّر الفتح" in b.status.text()),
   "5b and the status line says why", b.status.text()[:90])

# 6. and a file that is not JSON is a message, not a traceback
JUNK = os.path.join(TMP, "junk.json")
open(JUNK, "w").write("{not json")
raised = None
try:
    answer(JUNK)
    b.load_topo()
except Exception as ex:            # noqa: BLE001
    raised = ex
ck(raised is None, "6 a file that is not JSON does not raise", repr(raised)[:80])

# 7. the YAML export carries the devices and says what it is not
answer(YAML)
a.export_yaml()
text = open(YAML, encoding="utf-8").read() if os.path.exists(YAML) else ""
ck(os.path.exists(YAML), "7 the YAML export wrote a file", YAML)
ck(all(("%s" % nm) in text for nm in list(a.topo.devices)[:9]), "7b every device is in the YAML")
ck("clab" in text.lower(), "7c the file says it is not a runnable clab file", text.splitlines()[0][:80] if text else "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
