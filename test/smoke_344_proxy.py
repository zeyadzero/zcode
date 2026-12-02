#!/usr/bin/env python3
"""Smoke: HAProxy + Traefik proxy panel (3.44)."""
import os
import sys
import tempfile

home = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards  # noqa: E402
install_guards()
from zcode.proxypanel import ProxyTabs, _have  # noqa: E402

PASS = []
FAIL = []


def check(name, cond):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name)


px = ProxyTabs()

# 1. haproxy config composition
px.haproxy.mode.setCurrentText("http")
px.haproxy.fname.setText("fe")
px.haproxy.fport.setText("8080")
px.haproxy.bname.setText("be")
px.haproxy.balance.setCurrentText("leastconn")
px.haproxy.servers.setPlainText("a 10.0.0.1:9000\nb 10.0.0.2:9000\nbroken-line")
cfg = px.haproxy.config_text()
check("haproxy frontend", "frontend fe" in cfg and "bind *:8080" in cfg
      and "default_backend be" in cfg)
check("haproxy backend", "backend be" in cfg and "balance leastconn" in cfg)
check("haproxy servers", "server a 10.0.0.1:9000 check" in cfg
      and "server b 10.0.0.2:9000 check" in cfg)
check("haproxy skips broken line", "broken-line" not in cfg)
check("haproxy httpchk", "option httpchk GET /" in cfg)
px.haproxy.mode.setCurrentText("tcp")
check("haproxy tcp mode", "mode tcp" in px.haproxy.config_text()
      and "option tcplog" in px.haproxy.config_text()
      and "httpchk" not in px.haproxy.config_text())
px.haproxy.mode.setCurrentText("http")

# 2. validate falls back honestly when haproxy is absent
px.haproxy._validate()
out = px.haproxy.out.toPlainText()
if not _have("haproxy"):
    check("validate honest fallback", "not installed" in out and "frontend fe" in out)
else:
    check("validate honest fallback (haproxy present, skipped)", True)

# 3. traefik static yaml
px.traefik.ep_web.setChecked(True)
px.traefik.ep_tls.setChecked(True)
px.traefik.dashboard.setChecked(True)
px.traefik.provider.setCurrentText("docker")
st = px.traefik.static_yaml()
check("traefik entrypoints", 'address: ":80"' in st and 'address: ":443"' in st)
check("traefik docker provider", "docker:" in st and "exposedByDefault: false" in st)
check("traefik dashboard", "dashboard: true" in st)
px.traefik.provider.setCurrentText("file")
check("traefik file provider", "filename: /etc/traefik/dynamic.yml" in px.traefik.static_yaml())
px.traefik.provider.setCurrentText("docker")

# 4. traefik dynamic yaml
px.traefik.rname.setText("shop")
px.traefik.rhost.setText("shop.example.com")
px.traefik.urls.setPlainText("http://10.0.0.1:5000\nnot-a-url\nhttp://10.0.0.2:5000")
dy = px.traefik.dynamic_yaml()
check("traefik router", "shop:" in dy and 'Host(`shop.example.com`)' in dy
      and "service: shop-svc" in dy)
check("traefik entrypoints list", "entryPoints: [web, websecure]" in dy)
check("traefik servers", '"http://10.0.0.1:5000"' in dy and '"http://10.0.0.2:5000"' in dy)
check("traefik skips non-url", "not-a-url" not in dy)

# 5. generate shows both files
px.traefik._generate()
out = px.traefik.out.toPlainText()
check("generate shows both", "# traefik.yml" in out and "# dynamic.yml" in out)

# 6. docker run composer is honest about saving first
px.traefik._docker()
check("docker composer", "docker run -d --name traefik" in px.traefik.out.toPlainText()
      and "traefik:latest" in px.traefik.out.toPlainText())

# 7. wiring: Network tab gains the Proxy sub-tab with 2 inner tabs
from zcode.netpanel import NetworkTabsPanel
np_ = NetworkTabsPanel()
titles = [np_.tabs.tabText(i) for i in range(np_.tabs.count())]
check("network proxy tab", any(t.startswith("Proxy") for t in titles))
check("proxy inner tabs", np_.proxy.tabs.count() == 2)

print("PASS: %d  FAIL: %d" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
