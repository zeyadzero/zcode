import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.pingmap import *
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
chk(parse_traceroute_line(" 1  192.168.1.1  15.4 ms") == (1, "192.168.1.1", 15.4), "traceroute hop")
chk(parse_traceroute_line(" 2  *") == (2, "", None), "traceroute timeout")
chk(parse_traceroute_line("traceroute to 8.8.8.8") is None, "header ignored")
chk(parse_ping_ttl("From 10.0.0.1 icmp_seq=1 Time to live exceeded", 12.34) == ("10.0.0.1", 12.3, False), "ping ttl exceeded")
chk(parse_ping_ttl("64 bytes from 8.8.8.8: icmp_seq=1 ttl=117 time=9.8 ms", 1) == ("8.8.8.8", 9.8, True), "ping reached")
chk(parse_ping_ttl("", 1) == ("", None, False), "ping silence")
chk(valid_host("8.8.8.8") and valid_host("example.com") and not valid_host("a; rm -rf /") and not valid_host("-oProxy=x") and not valid_host(""), "host validation")
chk(level_color(10) == GOOD and level_color(100) == MID and level_color(400) == BAD and level_color(None) == NONE, "colors")
def wait(c, s=10):
    e = time.time() + s
    while time.time() < e:
        app.processEvents()
        if c(): return True
        time.sleep(0.02)
    return False
TR = "traceroute to 8.8.8.8\n 1  192.168.1.1  1.2 ms\n 2  *\n 3  10.1.1.1  45 ms\n 4  8.8.8.8  120.5 ms\n"
pg = PingMapPage(runner=lambda c, t=30: TR, which=lambda x: "/usr/bin/" + x if x == "traceroute" else None)
pg.host.setText("8.8.8.8"); pg.go.click()
chk(wait(lambda: pg.go.isEnabled() and pg.table.rowCount() == 4), "traceroute path fills 4 rows")
chk(pg.table.item(1, 2).text().startswith("No reply") or "مفيش" in pg.table.item(1, 2).text(), "timeout row says no reply")
chk(pg.table.item(3, 2).text() == "120.5" and "Done" in pg.status.text(), "last hop time and done status")
pg.map.resize(600, 160); pg.map.grab()  # paints without error
PING = {1: "From 192.168.1.1 icmp_seq=1 Time to live exceeded", 2: "", 3: "64 bytes from 1.1.1.1: icmp_seq=1 ttl=60 time=20.1 ms"}
def pr(cmd, t=30):
    return PING[int(cmd[cmd.index("-t") + 1])]
pg2 = PingMapPage(runner=pr, which=lambda x: "/usr/bin/ping" if x == "ping" else None)
pg2.host.setText("1.1.1.1"); pg2.go.click()
chk(wait(lambda: pg2.go.isEnabled() and pg2.table.rowCount() == 3), "ping fallback path 3 hops, stops when reached")
chk(pg2.table.item(2, 1).text() == "1.1.1.1", "destination reached")
pg3 = PingMapPage(runner=pr, which=lambda x: None); pg3.go.click()
chk(wait(lambda: pg3.go.isEnabled()), "no tool: finishes")
chk("traceroute" in pg3.status.text() or "ping" in pg3.status.text(), "no tool message: " + pg3.status.text())
pg4 = PingMapPage(); pg4.host.setText("bad host;"); pg4.go.click()
chk(pg4.table.rowCount() == 0 and pg4.status.text() != "", "invalid host refused")
print("FAILS:", fails or "none"); os._exit(1 if fails else 0)
