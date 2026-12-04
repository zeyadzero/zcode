"""3.34.0 Network tab: pure helpers, all four new pages with injected fakes,
panel wiring, icons, i18n sweep. Fully offline. Offscreen-safe."""
import datetime
import os
import re
import sys
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode import netpanel
from zcode.netpanel import (NetworkTabsPanel, LanScanPage, DnsSslPage, UptimePage,
                            NetToolsPage, local_cidrs, parse_arp_table, magic_packet,
                            cert_summary, rdap_summary)

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

AR = re.compile(r"[؀-ۿ]")

# 1. pure helpers
route = """default via 192.168.1.1 dev wlan0 proto dhcp src 192.168.1.50 metric 600
192.168.1.0/24 dev wlan0 proto kernel scope link src 192.168.1.50 metric 600
10.0.0.0/8 dev tun0 proto kernel scope link src 10.0.0.2
127.0.0.0/8 dev lo proto kernel scope link src 127.0.0.1
"""
check("local_cidrs", local_cidrs(route) == ["192.168.1.0/24", "10.0.0.0/8"])
arp = """IP address       HW type     Flags       HW address            Mask     Device
192.168.1.1      0x1         0x2         aa:bb:cc:dd:ee:ff     *        wlan0
192.168.1.99     0x1         0x0         00:00:00:00:00:00     *        wlan0
"""
check("parse_arp_table", parse_arp_table(arp) == [("192.168.1.1", "aa:bb:cc:dd:ee:ff", "wlan0")])
pkt = magic_packet("AA:BB:CC:DD:EE:FF")
check("magic_packet", len(pkt) == 102 and pkt[:6] == b"\xff" * 6
      and pkt[6:12] == bytes.fromhex("AABBCCDDEEFF"))
try:
    magic_packet("not-a-mac")
    check("magic_packet rejects bad mac", False)
except ValueError:
    check("magic_packet rejects bad mac", True)
cert = {"notAfter": "Jan 1 00:00:00 2027 GMT",
        "issuer": ((("organizationName", "Let's Encrypt"),),),
        "subjectAltName": (("DNS", "example.com"), ("DNS", "www.example.com"))}
cs = cert_summary(cert, now=datetime.datetime(2026, 12, 1))
check("cert_summary", cs["issuer"] == "Let's Encrypt" and cs["expires"] == "2027-01-01"
      and cs["days_left"] == 31 and "example.com" in cs["sans"])
rdap = {"ldhName": "example.com",
        "events": [{"eventAction": "registration", "eventDate": "1995-08-14T04:00:00Z"}],
        "status": ["client delete prohibited"],
        "entities": [{"roles": ["registrar"], "vcardArray": ["vcard", [["fn", {}, "text", "IANA"]]]}]}
lines = rdap_summary(rdap)
check("rdap_summary", any("example.com" in l for l in lines)
      and any("registration: 1995-08-14" in l for l in lines) and any("IANA" in l for l in lines))

# 2. LanScanPage with injected sweep
lan = LanScanPage(runner=lambda cidr: ["192.168.1.1", "192.168.1.20"])
lan.cidr.setText("192.168.1.0/24")
lan._scan()
lan._w.wait(3000)
app.processEvents()
check("lan scan fills table", lan.table.rowCount() == 2
      and lan.table.item(0, 0).text() == "192.168.1.1")
check("lan status EN-only", AR.search(lan.status.text()) is None)
lan.cidr.setText("garbage")
lan._scan()
check("lan rejects bad cidr", "valid CIDR" in lan.status.text())

# 3. DnsSslPage with fakes
dns = DnsSslPage(dns_fn=lambda n: {"a": ["1.2.3.4"], "ptr": "host.example"},
                 ssl_fn=lambda h, p: {"issuer": "LE", "expires": "2027-01-01",
                                      "days_left": 30, "sans": "example.com"})
dns.name.setText("example.com")
dns._dns()
dns._w.wait(3000)
app.processEvents()
check("dns shows addresses", "1.2.3.4" in dns.out.toPlainText()
      and "host.example" in dns.out.toPlainText())
dns._ssl()
dns._w.wait(3000)
app.processEvents()
check("ssl shows cert", "LE" in dns.out.toPlainText()
      and "2027-01-01" in dns.out.toPlainText())
check("dns/ssl EN-only", AR.search(dns.out.toPlainText()) is None)
bad = DnsSslPage(dns_fn=lambda n: (_ for _ in ()).throw(OSError("no route")))
bad.name.setText("x")
bad._dns()
bad._w.wait(3000)
app.processEvents()
check("dns failure honest", "failed" in bad.out.toPlainText())

# 4. UptimePage with fake checker + real state file
state = os.path.join(tempfile.mkdtemp(), "uptime.json")
up = UptimePage(check_fn=lambda u: {"code": 200, "ms": 42, "ts": "2026-12-02T00:00:00"},
                state_path=state)
up.url.setText("https://example.com/health")
up._add()
up._check_all()
up._w.wait(3000)
app.processEvents()
check("uptime table", up.table.rowCount() == 1
      and up.table.item(0, 1).text() == "200"
      and "42 ms" in up.table.item(0, 2).text()
      and "1/1 up" in up.table.item(0, 3).text())
up2 = UptimePage(check_fn=lambda u: {"code": 500, "ms": 10, "ts": "t"}, state_path=state)
check("uptime history persisted", up2.table.rowCount() == 1
      and up2.table.item(0, 1).text() == "200")
up2._check_all()
up2._w.wait(3000)
app.processEvents()
check("uptime history accrues", "1/2 up" in up2.table.item(0, 3).text())

# 5. NetToolsPage with fakes
nt = NetToolsPage(rdap_fn=lambda t: rdap, wol_fn=lambda mac, b: 102)
nt.target.setText("example.com")
nt._rdap()
nt._w.wait(3000)
app.processEvents()
check("rdap shows summary", "example.com" in nt.out.toPlainText())
nt.mac.setText("AA:BB:CC:DD:EE:FF")
nt._wol()
check("wol reports send", "102" in nt.out.toPlainText()
      and AR.search(nt.out.toPlainText()) is None)
nt.mac.setText("junk")
nt._wol()
check("wol validates mac", "valid MAC" in nt.out.toPlainText())

# 6. panel + mainwindow wiring + icon + sweep
p = NetworkTabsPanel()
check("7 sub-tabs", p.tabs.count() == 7)
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
check("mainwindow Network tool", isinstance(w.ports_panel, NetworkTabsPanel))
titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
check("tool tab renamed Network", any(t.startswith("Network") for t in titles))
from zcode.hub import _tool_icon
check("Network icon resolves", not _tool_icon("Network", "#E8B33C").isNull())
from zcode.i18n import apply_language
apply_language(w, "en", app)
sub = [w.ports_panel.tabs.tabText(i) for i in range(w.ports_panel.tabs.count())]
check("sub-tab labels EN-only", not any(AR.search(t) for t in sub))

print("FAILS: " + (", ".join(fails) if fails else "none"))
print("TOTAL " + ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
