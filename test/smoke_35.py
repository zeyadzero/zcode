"""3.5.0/3.9.0 smoke: Net Lab topology, routing, ping, failure honesty (netsim API)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import netlab
from zcode.netsim import Topology, CLI

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

t = netlab.demo_topology()
ok, ev, reason = t.ping("PC1", "172.16.0.10")
path = [e.get("to") or e.get("at") for e in ev if e["action"] in ("forward", "deliver")]
check("demo ping across 2 routers + switch", ok and "R2" in path and "PC2" in path)
ok, ev, reason = t.ping("PC1", "10.0.0.2")
check("ping R2 transit ip", ok)
ok, ev, reason = t.ping("PC2", "192.168.1.10")
check("reverse ping", ok)
ok, ev, reason = t.ping("PC1", "bad-ip")
check("bad IP rejected", not ok and "IP" in reason)

t2 = Topology()
t2.add("a", "pc"); t2.add("b", "pc"); t2.connect("a", "b")
t2.devices["a"].ports["eth0"].ip, t2.devices["a"].ports["eth0"].mask = "10.0.0.1", "255.255.255.0"
ok, ev, reason = t2.ping("a", "10.9.9.9")
check("no route honest fail", not ok and "no route" in reason)
ok, ev, reason = t2.ping("a", "10.0.0.1")
check("self ip ok", ok)

t3 = Topology()
t3.add("r1", "router"); t3.add("r2", "router"); t3.connect("r1", "r2")
t3.devices["r1"].ports["Gi0/0"].ip, t3.devices["r1"].ports["Gi0/0"].mask = "10.0.0.1", "255.255.255.0"
t3.devices["r2"].ports["Gi0/0"].ip, t3.devices["r2"].ports["Gi0/0"].mask = "10.0.0.2", "255.255.255.0"
t3.devices["r1"].routes = [("1.0.0.0", "255.0.0.0", "10.0.0.2", "S", 1)]
t3.devices["r2"].routes = [("1.0.0.0", "255.0.0.0", "10.0.0.1", "S", 1)]
ok, ev, reason = t3.ping("r1", "1.2.3.4")
check("routing loop detected", not ok and ("loop" in reason or "TTL" in reason))

# switch pass-through via CLI
t4 = Topology()
t4.add("a", "pc"); t4.add("sw", "switch"); t4.add("b", "pc")
t4.connect("a", "sw"); t4.connect("sw", "b")
c = CLI(t4, "a")
c.run("enable"); c.run("conf t"); c.run("interface eth0")
c.run("ip address 10.0.0.1 255.255.255.0"); c.run("end")
c2 = CLI(t4, "b")
c2.run("enable"); c2.run("conf t"); c2.run("interface eth0")
c2.run("ip address 10.0.0.2 255.255.255.0"); c2.run("end")
ok, ev, reason = t4.ping("a", "10.0.0.2")
check("switch pass-through", ok)

# link down => honest failure
t4.set_link_up("a", "sw", False)
ok, ev, reason = t4.ping("a", "10.0.0.2")
check("link down honest fail", not ok)

# PDU events populated
ok, ev, reason = t.ping("PC1", "172.16.0.10")
check("PDU events", any(e["action"] == "forward" for e in ev) and any(e["action"] == "deliver" for e in ev))

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
