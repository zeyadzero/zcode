# -*- coding: utf-8 -*-
"""Row 217: «✗ drop at …» and «✗ loop at …» on screen, from the real routing engine.

No strings are hand-fed to the widget: the events come out of Topology.ping, which walks
routes and ARP, and the panel renders them through its own show_pdu. A drop is a packet
with nowhere to go; a loop is two routers pointing at each other for the same network.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.netsim import Topology
from zcode.netlab import NetLabPanel
from zcode.i18n import apply_language


def clean(t):
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c"):
        t = t.replace(m, "")
    return t


# a real drop: one router, one connected network, and a destination that is not on it
drop_topo = Topology()
drop_topo.add("R1", "router")
drop_topo.devices["R1"].ports["Gi0/0"].ip = "10.0.0.1"
drop_topo.devices["R1"].ports["Gi0/0"].mask = "255.255.255.0"
ok_d, ev_d, why_d = drop_topo.ping("R1", "10.99.99.99")
print("   drop run -> ok=%s why=%r events=%r" % (ok_d, why_d, ev_d))

# a real loop: R1 sends 10.9.0.0/24 to R2, R2 sends it back to R1
loop_topo = Topology()
loop_topo.add("R1", "router")
loop_topo.add("R2", "router")
link = loop_topo.connect("R1", "R2")
pa, pb = link[1], link[3]
loop_topo.devices["R1"].ports[pa].ip = "10.1.0.1"
loop_topo.devices["R1"].ports[pa].mask = "255.255.255.252"
loop_topo.devices["R2"].ports[pb].ip = "10.1.0.2"
loop_topo.devices["R2"].ports[pb].mask = "255.255.255.252"
loop_topo.devices["R1"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.2", "S"))
loop_topo.devices["R2"].routes.append(("10.9.0.0", "255.255.255.0", "10.1.0.1", "S"))
ok_l, ev_l, why_l = loop_topo.ping("R1", "10.9.0.1")
print("   loop run -> ok=%s why=%r events=%r" % (ok_l, why_l, ev_l))

for lang in ("ar", "en"):
    panel = NetLabPanel()
    apply_language(panel, lang, app)
    panel.resize(1200, 800)
    panel.show()
    app.processEvents()
    panel.show_pdu(ev_d)
    app.processEvents()
    drop_rows = [clean(panel.pdu.item(i).text()) for i in range(panel.pdu.count())]
    panel.show_pdu(ev_l)
    app.processEvents()
    loop_rows = [clean(panel.pdu.item(i).text()) for i in range(panel.pdu.count())]
    print("   %s drop rows -> %r" % (lang, drop_rows))
    print("   %s loop rows -> %r" % (lang, loop_rows))
    panel.close()
    if lang == "ar":
        check("ar: the drop line names the router and the reason",
              any(r.startswith("✗ يسقط عند R1") and "no route" in r for r in drop_rows), drop_rows)
        check("ar: the loop line names the router it turned back at",
              any(r.startswith("✗ لفة عند") for r in loop_rows), loop_rows)
        check("ar: every hop is drawn once, not twice",
              len(loop_rows) == len(set(loop_rows)), loop_rows)
        check("ar: neither line carries the English half",
              all("drop at" not in r and "loop at" not in r for r in drop_rows + loop_rows),
              drop_rows + loop_rows)
    else:
        check("en: the drop line names the router and the reason",
              any(r.startswith("✗ drop at R1") and "no route" in r for r in drop_rows), drop_rows)
        check("en: the loop line names the router it turned back at",
              any(r.startswith("✗ loop at") for r in loop_rows), loop_rows)
        check("en: every hop is drawn once, not twice",
              len(loop_rows) == len(set(loop_rows)), loop_rows)
        check("en: neither line carries the Arabic half",
              all("يسقط" not in r and "لفة" not in r for r in drop_rows + loop_rows),
              drop_rows + loop_rows)

print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
