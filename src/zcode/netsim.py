"""Net Lab simulation core (pure logic, no Qt).
Interfaces with port names, link up/down, static routes, VLANs, DHCP pools,
RIP/OSPF-lite convergence, ARP/MAC derivation, Cisco-like CLI per device,
ping/traceroute with PDU hop events.

Honest simulated scope: L3 path computation + simplified L2. No real IOS,
no STP, no real packet timing. OSPF/RIP here are simplified distance/path
vector exchanges that converge instantly on demand, not wire protocols."""
import ipaddress

PORT_NAMES = {"pc": ["eth0"], "server": ["eth0"], "cloud": ["eth0"], "ap": ["eth0"],
              "firewall": ["Gi0/0", "Gi0/1"],
              "router": ["Gi0/0", "Gi0/1", "Gi0/2", "Gi0/3"],
              "switch": ["Fa0/1", "Fa0/2", "Fa0/3", "Fa0/4", "Fa0/5", "Fa0/6",
                         "Fa0/7", "Fa0/8"]}


def _net(ip, mask):
    try:
        return ipaddress.ip_network("%s/%s" % (ip, mask), strict=False)
    except ValueError:
        return None


class Interface:
    def __init__(self, name):
        self.name = name
        self.ip = ""
        self.mask = ""
        self.up = True
        self.vlan = 1            # access vlan (switches)
        self.mode = "access"     # access | trunk

    def to_dict(self):
        return self.__dict__.copy()

    @staticmethod
    def from_dict(d):
        i = Interface(d["name"])
        i.__dict__.update(d)
        return i


class Device:
    def __init__(self, name, kind, x=0, y=0):
        self.name = name
        self.kind = kind  # pc | router | switch | server
        self.x, self.y = x, y
        self.ports = {p: Interface(p) for p in PORT_NAMES.get(kind, ["eth0"])}
        self.routes = []       # (dest_net, mask, gateway, proto) proto: S|R|O
        self.hostname = name
        self.dhcp_pools = []   # routers: {"name","network","mask","gateway","dns","excluded":[]}
        self.dhcp_clients = {} # port -> True if set to dhcp
        self.arp = {}          # ip -> peer device name (derived, display only)

    def first_free_port(self):
        return next(iter(self.ports), None)

    def iface_for_peer(self, topo, peer):
        link = topo.link_between(self.name, peer)
        if not link:
            return None
        a, pa, b, pb = link
        return self.ports.get(pa if a == self.name else pb)

    def to_dict(self):
        return {"name": self.name, "kind": self.kind, "x": self.x, "y": self.y,
                "ports": {k: v.to_dict() for k, v in self.ports.items()},
                "routes": self.routes, "hostname": self.hostname,
                "dhcp_pools": self.dhcp_pools,
                "dhcp_clients": {k: v for k, v in self.dhcp_clients.items()}}

    @staticmethod
    def from_dict(d):
        dev = Device(d["name"], d["kind"], d.get("x", 0), d.get("y", 0))
        dev.ports = {k: Interface.from_dict(v) for k, v in d.get("ports", {}).items()}
        dev.routes = [tuple(r) for r in d.get("routes", [])]
        dev.hostname = d.get("hostname", d["name"])
        dev.dhcp_pools = d.get("dhcp_pools", [])
        dev.dhcp_clients = d.get("dhcp_clients", {})
        return dev


class Topology:
    def __init__(self):
        self.devices = {}
        self.links = []  # (nameA, portA, nameB, portB, up)

    def add(self, name, kind, x=0, y=0):
        self.devices[name] = Device(name, kind, x, y)

    def remove(self, name):
        self.devices.pop(name, None)
        self.links = [l for l in self.links if l[0] != name and l[2] != name]

    def connect(self, a, b):
        if a not in self.devices or b not in self.devices or a == b:
            return None
        da, db = self.devices[a], self.devices[b]
        used_a = {l[1] for l in self.links if l[0] == a} | {l[3] for l in self.links if l[2] == a}
        used_b = {l[1] for l in self.links if l[0] == b} | {l[3] for l in self.links if l[2] == b}
        pa = next((p for p in da.ports if p not in used_a), None)
        pb = next((p for p in db.ports if p not in used_b), None)
        if pa is None or pb is None:
            return None
        self.links.append((a, pa, b, pb, True))
        return (a, pa, b, pb, True)

    def link_between(self, a, b):
        for l in self.links:
            if (l[0] == a and l[2] == b) or (l[0] == b and l[2] == a):
                return l
        return None

    def set_link_up(self, a, b, up):
        for i, l in enumerate(self.links):
            if (l[0] == a and l[2] == b) or (l[0] == b and l[2] == a):
                self.links[i] = (l[0], l[1], l[2], l[3], up)

    def neighbors(self, name, only_up=True):
        out = []
        for a, pa, b, pb, up in self.links:
            if only_up and not up:
                continue
            if a == name:
                out.append((b, pa, pb))
            elif b == name:
                out.append((a, pb, pa))
        return out

    # ---------- L2/L3 helpers ----------
    def _l2_reachable(self, src, dst_name, vlan_ok=True):
        """Walk switches from src until dst_name is found.
        Simplified switching: a frame entering a switch on an access port carries
        that port's VLAN and may only exit access ports of the same VLAN; trunks
        carry any VLAN. Endpoints never forward. Returns True/False."""
        ENDPOINTS = ("pc", "server", "router", "firewall", "cloud", "ap")
        seen = set()
        stack = [(src, None)]  # (node, arrival vlan)
        while stack:
            cur, vl = stack.pop()
            if cur == dst_name:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            dev = self.devices[cur]
            for nb, myport, nbport in self.neighbors(cur):
                if dev.kind == "switch":
                    my_if = dev.ports.get(myport)
                    if my_if is None or not my_if.up:
                        continue
                    if vlan_ok and my_if.mode == "access":
                        if vl is not None and my_if.vlan != vl:
                            continue  # egress vlan must match the frame's vlan
                    nbdev = self.devices[nb]
                    if nbdev.kind == "switch":
                        nb_if = nbdev.ports.get(nbport)
                        nvl = vl if (nb_if and nb_if.mode == "trunk") else (nb_if.vlan if nb_if else vl)
                    else:
                        nvl = vl
                    stack.append((nb, nvl))
                else:
                    if cur != src and dev.kind in ENDPOINTS:
                        continue  # endpoints don't forward at L2
                    nbdev = self.devices[nb]
                    if nbdev.kind == "switch":
                        nb_if = nbdev.ports.get(nbport)
                        nvl = nb_if.vlan if (vlan_ok and nb_if and nb_if.mode == "access") else None
                    else:
                        nvl = None
                    stack.append((nb, nvl))
        return False

    def find_ip(self, ip):
        for name, dev in self.devices.items():
            for p in dev.ports.values():
                if p.ip == ip:
                    return name
        return None

    def route_lookup(self, dev, dst_ip):
        """LPM over connected + static/rip/ospf routes. Returns (kind, next) or None."""
        try:
            dst = ipaddress.ip_address(dst_ip)
        except ValueError:
            return None
        best = None
        for nb, myport, _np in self.neighbors(dev.name, only_up=False):
            iface = dev.ports.get(myport)
            if not iface or not iface.up or not iface.ip:
                continue
            net = _net(iface.ip, iface.mask)
            if net and dst in net:
                if best is None or net.prefixlen > best[0]:
                    best = (net.prefixlen, "connected", nb)
        for r in dev.routes:
            dest_net, mask, gw = r[0], r[1], r[2]
            net = _net(dest_net, mask)
            if net and dst in net:
                if best is None or net.prefixlen >= best[0]:
                    best = (net.prefixlen, "route", gw)
        if best is None:
            return None
        return (best[1], best[2])

    def _arp_resolve(self, src_dev, ip):
        """Simplified ARP: returns device name holding ip if L2-reachable, else None."""
        holder = self.find_ip(ip)
        if holder is None:
            return None
        if holder in [n for n, _p, _q in self.neighbors(src_dev.name)]:
            src_dev.arp[ip] = holder
            return holder
        if self._l2_reachable(src_dev.name, holder):
            src_dev.arp[ip] = holder
            return holder
        return None

    def ping(self, src, dst_ip, ttl_max=30):
        """Returns (ok, events, reason). events: list of PDU dicts for animation."""
        events = []
        if src not in self.devices:
            return False, events, "المصدر غير موجود | unknown source"
        try:
            ipaddress.ip_address(dst_ip)
        except ValueError:
            return False, events, "IP غلط | bad IP"
        cur = src
        visited = set()
        for ttl in range(1, ttl_max + 1):
            dev = self.devices[cur]
            for p in dev.ports.values():
                if p.ip == dst_ip:
                    events.append({"at": cur, "action": "deliver", "ttl": ttl})
                    return True, events, "وصل ✓ | reachable"
            if cur in visited:
                events.append({"at": cur, "action": "loop"})
                return False, events, "routing loop — راجع الجداول | routing loop"
            visited.add(cur)
            r = self.route_lookup(dev, dst_ip)
            if r is None:
                events.append({"at": cur, "action": "drop", "why": "no route"})
                return False, events, "لا يوجد route عند %s | no route" % cur
            kind, nxt = r
            if kind == "connected":
                target = self._arp_resolve(dev, dst_ip)
                if target is None:
                    events.append({"at": cur, "action": "drop", "why": "arp failed"})
                    return False, events, "فشل ARP — الجهاز ليس على الشبكة | ARP failed (host down/vlan?)"
                events.append({"at": cur, "action": "forward", "to": target, "ttl": ttl})
                events.append({"at": target, "action": "deliver", "ttl": ttl})
                return True, events, "وصل ✓ | reachable"
            gw_dev = self._arp_resolve(dev, nxt)
            if gw_dev is None:
                events.append({"at": cur, "action": "drop", "why": "gateway unreachable"})
                return False, events, "البوابة %s غير قابلة للوصول من %s | gateway unreachable" % (nxt, cur)
            events.append({"at": cur, "action": "forward", "to": gw_dev, "ttl": ttl})
            cur = gw_dev
        return False, events, "TTL خلص | TTL exceeded"

    def traceroute(self, src, dst_ip):
        """Per-TTL hops: list of (ttl, device_name or '*')."""
        ok, events, _r = self.ping(src, dst_ip)
        hops = []
        for e in events:
            if e["action"] == "forward":
                hops.append((e.get("ttl", len(hops) + 1), e["to"]))
            elif e["action"] == "deliver" and e["at"] != src:
                if not hops or hops[-1][1] != e["at"]:
                    hops.append((e.get("ttl", len(hops) + 1), e["at"]))
        if not ok and (not hops or hops[-1][1] != "*"):
            hops.append((len(hops) + 1, "*"))
        return hops

    def mac_table(self, switch_name):
        """Derived MAC table for a switch: port -> [device names] learned via L2 walk."""
        sw = self.devices.get(switch_name)
        if not sw or sw.kind != "switch":
            return {}
        out = {}
        for nb, myport, _np in self.neighbors(switch_name):
            learned = set()
            seen = {switch_name}
            stack = [nb]
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                d = self.devices[cur]
                if d.kind != "switch":
                    learned.add(cur)
                    continue
                for n2, _p, _q in self.neighbors(cur):
                    stack.append(n2)
            if learned:
                out[myport] = sorted(learned)
        return out

    # ---------- DHCP ----------
    def dhcp_run(self):
        """Assign IPs from router pools to DHCP clients on the same L2 segment.
        Returns list of (client, port, ip) assigned."""
        assigned = []
        used = set()
        for dev in self.devices.values():
            for p in dev.ports.values():
                if p.ip:
                    used.add(p.ip)
        for rname, rdev in self.devices.items():
            if rdev.kind != "router":
                continue
            for pool in rdev.dhcp_pools:
                net = _net(pool["network"], pool["mask"])
                if not net:
                    continue
                excl = set(pool.get("excluded", [])) | {pool.get("gateway", "")}
                for cname, cdev in self.devices.items():
                    if cdev.kind not in ("pc", "server"):
                        continue
                    for pname, want in cdev.dhcp_clients.items():
                        if not want:
                            continue
                        port = cdev.ports[pname]
                        if port.ip:
                            continue
                        # same segment? pool reachable via some router iface
                        if not any(_net(ri.ip, ri.mask) == net for ri in rdev.ports.values() if ri.ip):
                            continue
                        if not self._l2_reachable(rname, cname):
                            continue
                        for host in net.hosts():
                            ip = str(host)
                            if ip not in used and ip not in excl:
                                port.ip = ip
                                port.mask = pool["mask"]
                                used.add(ip)
                                gw = pool.get("gateway", "")
                                if gw:
                                    cdev.routes = [r for r in cdev.routes if r[3] != "D"]
                                    cdev.routes.append(("0.0.0.0", "0.0.0.0", gw, "D"))
                                assigned.append((cname, pname, ip))
                                break
        return assigned

    # ---------- dynamic routing (simplified) ----------
    def routing_converge(self, protos=("R", "O")):
        """RIP: distance-vector hops over routers. OSPF: same result here but
        metric=1 per link (honest: simplified). Clears and rebuilds dynamic routes."""
        for dev in self.devices.values():
            dev.routes = [r for r in dev.routes if r[3] not in protos]
        changed = True
        rounds = 0
        while changed and rounds < 16:
            changed = False
            rounds += 1
            for name, dev in self.devices.items():
                if dev.kind != "router":
                    continue
                known = {}
                for nb, myport, _np in self.neighbors(name, only_up=False):
                    iface = dev.ports.get(myport)
                    if iface and iface.ip:
                        net = _net(iface.ip, iface.mask)
                        if net:
                            known[str(net.network_address)] = (str(net.netmask), None, 0)
                for r in dev.routes:
                    net = _net(r[0], r[1])
                    if net:
                        metric = 0 if r[3] == "C" else (r[4] if len(r) > 4 else 1)
                        known[str(net.network_address)] = (str(net.netmask), r[2], metric)
                for nb, myport, nbport in self.neighbors(name):
                    ndev = self.devices[nb]
                    if ndev.kind != "router":
                        continue
                    peer_if = ndev.ports.get(nbport)
                    if not peer_if or not peer_if.ip:
                        continue
                    my_if = dev.ports.get(myport)
                    for net_s, (mask, _gw, metric) in list(known.items()):
                        exists = any(_net(r[0], r[1]) and str(_net(r[0], r[1]).network_address) == net_s
                                     for r in ndev.routes)
                        connected = any(str(_net(p.ip, p.mask).network_address) == net_s
                                        for p in ndev.ports.values() if p.ip and _net(p.ip, p.mask))
                        if not exists and not connected and metric + 1 <= 15:
                            ndev.routes.append((net_s, mask, my_if.ip, "R", metric + 1))
                            changed = True

    # ---------- serialization ----------
    def to_dict(self):
        return {"devices": [d.to_dict() for d in self.devices.values()], "links": self.links}

    @staticmethod
    def from_dict(d):
        t = Topology()
        for dd in d.get("devices", []):
            dev = Device.from_dict(dd)
            t.devices[dev.name] = dev
        t.links = [tuple(l) for l in d.get("links", [])]
        return t


# ---------------- Cisco-like CLI ----------------
class CLI:
    """Per-device command interpreter. state: > (exec), # (enable), (config)#,
    (config-if)#, (config-router)#, (dhcp-config)#."""
    def __init__(self, topo, dev_name):
        self.topo = topo
        self.dev = topo.devices[dev_name]
        self.mode = "exec"
        self.cur_if = None
        self.dhcp_pool = None
        self.router_proto = None

    def prompt(self):
        h = self.dev.hostname
        return {"exec": h + ">", "enable": h + "#",
                "config": h + "(config)#", "if": h + "(config-if)#",
                "router": h + "(config-router)#", "dhcp": h + "(dhcp-config)#"}[self.mode]

    def run(self, line):
        line = line.strip()
        if not line:
            return ""
        parts = line.split()
        c = parts[0].lower()
        if self.mode == "exec":
            if c == "enable":
                self.mode = "enable"; return ""
            if c == "ping" and len(parts) > 1:
                ok, ev, reason = self.topo.ping(self.dev.name, parts[1])
                return self._ping_out(ok, ev, reason, parts[1])
            if c == "traceroute" and len(parts) > 1:
                return self._trace_out(parts[1])
            if c == "show":
                return self._show(parts[1:])
            return "% غير معروف | unknown command (enable, ping, traceroute, show)"
        if self.mode == "enable":
            if c == "configure" or (c == "conf" and len(parts) > 1 and parts[1].startswith("t")):
                self.mode = "config"; return ""
            if c in ("configure", "conf"):
                self.mode = "config"; return ""
            if c == "disable":
                self.mode = "exec"; return ""
            if c == "ping" and len(parts) > 1:
                ok, ev, reason = self.topo.ping(self.dev.name, parts[1])
                return self._ping_out(ok, ev, reason, parts[1])
            if c == "traceroute" and len(parts) > 1:
                return self._trace_out(parts[1])
            if c == "show":
                return self._show(parts[1:])
            if c == "exit":
                self.mode = "exec"; return ""
            return "% غير معروف | unknown command"
        # config modes
        if c == "exit":
            if self.mode == "if":
                self.mode = "config"; self.cur_if = None
            elif self.mode in ("router", "dhcp"):
                self.mode = "config"; self.router_proto = self.dhcp_pool = None
            else:
                self.mode = "enable"
            return ""
        if c == "end":
            self.mode = "enable"; self.cur_if = None; return ""
        if self.mode == "config":
            if c == "hostname" and len(parts) > 1:
                self.dev.hostname = parts[1]; return ""
            if c == "interface" and len(parts) > 1:
                name = self._norm_if(parts[1])
                if name in self.dev.ports:
                    self.cur_if = name; self.mode = "if"; return ""
                return "% لا يوجد منفذ بهذا الاسم | no such interface (%s)" % ", ".join(self.dev.ports)
            if c == "ip" and len(parts) >= 5 and parts[1] == "route":
                self.dev.routes.append((parts[2], parts[3], parts[4], "S", 1))
                return ""
            if c == "no" and len(parts) >= 5 and parts[1] == "ip" and parts[2] == "route":
                self.dev.routes = [r for r in self.dev.routes
                                   if not (r[0] == parts[3] and r[1] == parts[4])]
                return ""
            if c == "ip" and len(parts) >= 4 and parts[1] == "dhcp" and parts[2] == "pool":
                pool = {"name": parts[3], "network": "", "mask": "", "gateway": "", "dns": "", "excluded": []}
                self.dev.dhcp_pools.append(pool)
                self.dhcp_pool = pool; self.mode = "dhcp"; return ""
            if c == "ip" and len(parts) >= 4 and parts[1] == "dhcp" and parts[2] == "excluded-address":
                for pool in self.dev.dhcp_pools:
                    pool["excluded"].extend(parts[3:])
                return ""
            if c == "router" and len(parts) > 1 and parts[1] in ("rip", "ospf"):
                self.router_proto = parts[1].upper()[0]
                self.mode = "router"; return ""
            if c == "vlan" and len(parts) > 1 and self.dev.kind == "switch":
                return "(vlan %s exists — named via database in this sim)" % parts[1]
            return "% غير معروف هنا | unknown here"
        if self.mode == "if":
            if c == "interface" and len(parts) > 1:
                name = self._norm_if(parts[1])
                if name in self.dev.ports:
                    self.cur_if = name; return ""
                return "% لا يوجد منفذ بهذا الاسم | no such interface"
            iface = self.dev.ports[self.cur_if]
            if c == "ip" and len(parts) >= 3 and parts[1] == "address":
                if parts[2] == "dhcp":
                    self.dev.dhcp_clients[self.cur_if] = True
                    got = self.topo.dhcp_run()
                    if got:
                        return "DHCP: تم الإسناد %s | assigned" % got[-1][2]
                    return "DHCP: لا يوجد عرض | no offer"
                iface.ip, iface.mask = parts[2], parts[3]
                self.dev.dhcp_clients.pop(self.cur_if, None)
                return ""
            if c == "no" and len(parts) > 1 and parts[1] == "shutdown":
                iface.up = True
                self._sync_link(); return ""
            if c == "shutdown":
                iface.up = False
                self._sync_link(); return ""
            if c == "switchport" and self.dev.kind == "switch":
                if len(parts) >= 4 and parts[1] == "access" and parts[2] == "vlan":
                    iface.vlan = int(parts[3]); iface.mode = "access"; return ""
                if len(parts) >= 3 and parts[1] == "mode":
                    iface.mode = "trunk" if parts[2] == "trunk" else "access"; return ""
                return "% switchport access vlan N | switchport mode access|trunk"
            return "% غير معروف هنا | unknown here"
        if self.mode == "dhcp" and self.dhcp_pool is not None:
            if c == "network" and len(parts) >= 3:
                self.dhcp_pool["network"], self.dhcp_pool["mask"] = parts[1], parts[2]; return ""
            if c == "default-router" and len(parts) > 1:
                self.dhcp_pool["gateway"] = parts[1]; return ""
            if c == "dns-server" and len(parts) > 1:
                self.dhcp_pool["dns"] = parts[1]; return ""
            return "% network / default-router / dns-server"
        if self.mode == "router":
            if c == "network" and len(parts) >= 3:
                self.topo.routing_converge()
                return "(converged — routes exchanged)"
            return "% network A.B.C.D W.X.Y.Z"
        return "% ?"

    def _norm_if(self, s):
        low = s.lower()
        for p in self.dev.ports:
            if p.lower() == low or p.lower().startswith(low):
                return p
        abbr = {"gi": "Gi", "fa": "Fa", "eth": "eth"}
        for a, full in abbr.items():
            if low.startswith(a):
                cand = full + s[len(a):]
                if cand in self.dev.ports:
                    return cand
        return s

    def _sync_link(self):
        iface = self.dev.ports[self.cur_if]
        for a, pa, b, pb, _up in self.topo.links:
            if (a == self.dev.name and pa == self.cur_if) or (b == self.dev.name and pb == self.cur_if):
                other_dev = self.topo.devices[b if a == self.dev.name else a]
                other_if = other_dev.ports.get(pb if a == self.dev.name else pa)
                self.topo.set_link_up(a, b, iface.up and (other_if.up if other_if else True))

    def _ping_out(self, ok, events, reason, dst):
        lines = ["PING %s" % dst]
        for e in events:
            if e["action"] == "forward":
                lines.append("  → %s" % e["to"])
            elif e["action"] == "deliver":
                lines.append("  ✓ %s" % e["at"])
            elif e["action"] == "drop":
                lines.append("  ✗ %s (%s)" % (e["at"], e.get("why", "")))
        lines.append(("نجح ✓ | success" if ok else "فشل ✗ | failed") + " — " + reason)
        return "\n".join(lines)

    def _trace_out(self, dst):
        hops = self.topo.traceroute(self.dev.name, dst)
        out = ["traceroute %s" % dst]
        for ttl, name in hops:
            out.append(" %2d  %s" % (ttl, name))
        return "\n".join(out)

    def _show(self, args):
        what = " ".join(args)
        d = self.dev
        if what.startswith("ip interface brief") or what == "ip int brief":
            lines = ["Interface              IP-Address      OK? Method Status"]
            for p in d.ports.values():
                lines.append("%-22s %-15s YES %-6s %s" % (
                    p.name, p.ip or "unassigned",
                    "DHCP" if d.dhcp_clients.get(p.name) else "manual",
                    "up" if p.up else "administratively down"))
            return "\n".join(lines)
        if what.startswith("ip route"):
            lines = ["Codes: C connected, S static, R RIP, O OSPF, D DHCP"]
            for nb, myport, _np in self.topo.neighbors(d.name, only_up=False):
                p = d.ports.get(myport)
                if p and p.ip:
                    net = _net(p.ip, p.mask)
                    if net:
                        lines.append("C    %s/%s is directly connected, %s" % (net.network_address, p.mask, p.name))
            for r in d.routes:
                lines.append("%s    %s/%s via %s" % (r[3], r[0], r[1], r[2]))
            return "\n".join(lines) if len(lines) > 1 else "\n".join(lines)
        if what.startswith("arp"):
            if not d.arp:
                return "(ARP table empty: run a ping first) | (جدول ARP فارغ: شغّل Ping أولًا)"
            return "\n".join("%-16s %s" % (ip, name) for ip, name in d.arp.items())
        if what.startswith("mac"):
            tbl = self.topo.mac_table(d.name)
            if not tbl:
                return "(not a Switch / empty) | (ليس Switch أو لا توجد أجهزة)"
            lines = ["Port      Devices"]
            for port, names in tbl.items():
                lines.append("%-9s %s" % (port, ", ".join(names)))
            return "\n".join(lines)
        if what.startswith("vlan"):
            if d.kind != "switch":
                return "(not a Switch) | (ليس Switch)"
            lines = ["VLAN  Ports"]
            vlans = {}
            for p in d.ports.values():
                if p.mode == "access":
                    vlans.setdefault(p.vlan, []).append(p.name)
            for v, ports in sorted(vlans.items()):
                lines.append("%-5s %s" % (v, ", ".join(ports)))
            return "\n".join(lines)
        if what.startswith("ip dhcp pool") or what.startswith("dhcp"):
            if not d.dhcp_pools:
                return "(no pools)"
            return "\n".join("pool %s: %s/%s gw %s" % (p["name"], p["network"], p["mask"], p["gateway"])
                             for p in d.dhcp_pools)
        return "% show ip route | ip interface brief | arp | mac | vlan | dhcp"
