"""3.9.0 smoke: Net Lab pro — CLI modes, DHCP, VLANs, MAC table, RIP, serialization, UI wiring."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.netsim import Topology, CLI
from zcode.netlab import NetLabPanel, DeviceItem, LinkItem, demo_topology

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

def cfg(t, name, cmds):
    c = CLI(t, name)
    c.run("enable"); c.run("conf t")
    for cmd in cmds:
        c.run(cmd)
    c.run("end")
    return c

# CLI modes + prompts
t = Topology()
t.add("r1", "router")
c = CLI(t, "r1")
check("exec prompt", c.prompt() == "r1>")
c.run("enable")
check("enable prompt", c.prompt() == "r1#")
c.run("conf t")
c.run("hostname CORE-R1")
check("hostname", c.prompt() == "CORE-R1(config)#")
c.run("interface Gi0/0")
check("if prompt", c.prompt() == "CORE-R1(config-if)#")
c.run("ip address 10.0.0.1 255.255.255.0")
check("ip set", t.devices["r1"].ports["Gi0/0"].ip == "10.0.0.1")
c.run("exit"); c.run("exit")
c.run("show ip interface brief")
out = c.run("show ip interface brief")
check("sh ip int brief", "Gi0/0" in out and "10.0.0.1" in out)
check("unknown cmd honest", "unknown" in c.run("frobnicate"))

# interface switching from within config-if (the bug we fixed)
c.run("conf t"); c.run("interface Gi0/0"); c.run("interface Gi0/1")
c.run("ip address 12.0.0.1 255.255.255.0"); c.run("end")
check("if-switch keeps separate ips", t.devices["r1"].ports["Gi0/0"].ip == "10.0.0.1"
      and t.devices["r1"].ports["Gi0/1"].ip == "12.0.0.1")

# static route via CLI + show ip route
cfg(t, "r1", ["ip route 20.0.0.0 255.255.255.0 12.0.0.2"])
out = c.run("show ip route")
check("static route shown", "S    20.0.0.0/255.255.255.0 via 12.0.0.2" in out)
cfg(t, "r1", ["no ip route 20.0.0.0 255.255.255.0"])
check("no ip route removes", not any(r[0] == "20.0.0.0" for r in t.devices["r1"].routes))

# DHCP
t2 = Topology()
t2.add("r", "router"); t2.add("sw", "switch"); t2.add("pc", "pc")
t2.connect("r", "sw"); t2.connect("sw", "pc")
cfg(t2, "r", ["interface Gi0/0", "ip address 192.168.10.1 255.255.255.0"])
cfg(t2, "r", ["ip dhcp pool LAN", "network 192.168.10.0 255.255.255.0",
              "default-router 192.168.10.1", "exit",
              "ip dhcp excluded-address 192.168.10.1 192.168.10.9"])
cpc = CLI(t2, "pc")
cpc.run("enable"); cpc.run("conf t"); cpc.run("interface eth0")
res = cpc.run("ip address dhcp")
check("dhcp assigned", "192.168.10" in res and t2.devices["pc"].ports["eth0"].ip.startswith("192.168.10"))
check("dhcp not excluded", t2.devices["pc"].ports["eth0"].ip not in
      ("192.168.10.1", "192.168.10.5"))
check("dhcp default route", any(r[3] == "D" for r in t2.devices["pc"].routes))

# VLANs: two pcs on different access vlans cannot ping through one switch
t3 = Topology()
t3.add("a", "pc"); t3.add("sw", "switch"); t3.add("b", "pc")
t3.connect("a", "sw"); t3.connect("sw", "b")
cfg(t3, "a", ["interface eth0", "ip address 10.0.0.1 255.255.255.0"])
cfg(t3, "b", ["interface eth0", "ip address 10.0.0.2 255.255.255.0"])
ok, _e, _r = t3.ping("a", "10.0.0.2")
check("same vlan pings", ok)
csw = cfg(t3, "sw", ["interface Fa0/2", "switchport access vlan 20"])
ok, _e, reason = t3.ping("a", "10.0.0.2")
check("vlan split blocks", not ok)
cfg(t3, "sw", ["interface Fa0/2", "switchport access vlan 1"])
ok, _e, _r = t3.ping("a", "10.0.0.2")
check("vlan restored", ok)
out = CLI(t3, "sw").run("enable") or CLI(t3, "sw").run("show vlan")
c3 = CLI(t3, "sw"); c3.run("enable")
check("show vlan", "20" in c3.run("show vlan") or "1" in c3.run("show vlan"))

# MAC table derived
mt = t3.mac_table("sw")
check("mac table", any("a" in v or "b" in v for v in mt.values()))

# RIP convergence via CLI
t4 = Topology()
for n, k in [("p1", "pc"), ("r1", "router"), ("r2", "router"), ("p2", "pc")]:
    t4.add(n, k)
t4.connect("p1", "r1"); t4.connect("r1", "r2"); t4.connect("r2", "p2")
cfg(t4, "r1", ["interface Gi0/0", "ip address 10.0.0.1 255.255.255.0",
               "interface Gi0/1", "ip address 12.0.0.1 255.255.255.0"])
cfg(t4, "r2", ["interface Gi0/0", "ip address 12.0.0.2 255.255.255.0",
               "interface Gi0/1", "ip address 20.0.0.1 255.255.255.0"])
cfg(t4, "p1", ["interface eth0", "ip address 10.0.0.10 255.255.255.0",
               "exit", "ip route 0.0.0.0 0.0.0.0 10.0.0.1"])
cfg(t4, "p2", ["interface eth0", "ip address 20.0.0.10 255.255.255.0",
               "exit", "ip route 0.0.0.0 0.0.0.0 20.0.0.1"])
cfg(t4, "r1", ["router rip", "network 10.0.0.0 0.0.0.255"])
check("rip route learned", any(r[3] == "R" and r[2] == "12.0.0.2" for r in t4.devices["r1"].routes)
      or any(r[3] == "R" for r in t4.devices["r2"].routes))
ok, ev, reason = t4.ping("p1", "20.0.0.10")
check("rip ping works", ok)

# serialization roundtrip
d = demo_topology().to_dict()
t5 = Topology.from_dict(d)
ok, _e, _r = t5.ping("PC1", "172.16.0.10")
check("serialize roundtrip", ok and t5.devices["PC1"].ports["eth0"].ip == "192.168.1.10")

# UI wiring
p = NetLabPanel()
p.load_demo()
check("demo draws devices", len([i for i in p.canvas._scene.items() if isinstance(i, DeviceItem)]) == 5)
check("demo draws links", len([i for i in p.canvas._scene.items() if isinstance(i, LinkItem)]) == 4)
check("link lights state", all(isinstance(i.up, bool) for i in p.canvas._scene.items() if isinstance(i, LinkItem)))
p.ping_from  # exists
p.open_cli("R1")
check("cli dock opens", "R1" in p._cli_docks and not p.cli_tabs.isHidden())
dock = p._cli_docks["R1"]
dock.inp.setText("show ip route")
dock._run()
check("cli output shown", "192.168.1.0" in dock.out.toPlainText())
dock.inp.setText("ping 172.16.0.10")
dock._run()
check("cli ping + pdu list", "نجح" in dock.out.toPlainText() and p.pdu.count() > 0)
p.toggle_link(next(i for i in p.canvas._scene.items() if isinstance(i, LinkItem)))
check("toggle link", any(not l[4] for l in p.topo.links))

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
