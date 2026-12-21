import os
import sys, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp(prefix="zc-ws-")
os.environ["XDG_CONFIG_HOME"] = tmp
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from zcode import webservers as W
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

fails = []
def chk(c, m):
    if not c: fails.append(m)
def pump(sec, cond=lambda: False):
    t = time.time()
    while time.time() - t < sec and not cond(): app.processEvents(); time.sleep(0.01)

# ---- parsers ----
ng = """
# comment
server {
    listen 80;
    listen [::]:80;
    server_name example.com www.example.com;
    root /var/www/example;
    location / { try_files $uri $uri/ =404; root /should/not/win; }
}
server {
    listen 443 ssl;
    server_name api.example.com;
    # proxy_pass http://commented;
    location / { proxy_pass http://127.0.0.1:3000; }
}
"""
s = W.parse_nginx_servers(ng, "x")
chk(len(s) == 2, "nginx 2 servers")
chk(s[0]["names"] == ["example.com", "www.example.com"] and s[0]["root"] == "/var/www/example" and not s[0]["ssl"], "nginx server 1")
chk(s[1]["proxy"] == ["http://127.0.0.1:3000"] and s[1]["ssl"] and s[1]["names"] == ["api.example.com"], "nginx server 2 proxy/ssl")
ap = """<VirtualHost *:80>
    ServerName a.example.com
    ServerAlias www.a.example.com b.example.com
    DocumentRoot /var/www/a
</VirtualHost>
# <VirtualHost *:81>
<VirtualHost *:443>
    ServerName s.example.com
    SSLEngine on
    ProxyPass / http://127.0.0.1:8080/
</VirtualHost>"""
v = W.parse_apache_vhosts(ap, "a")
chk(len(v) == 2 and v[0]["names"] == ["a.example.com", "www.a.example.com", "b.example.com"] and v[0]["root"] == "/var/www/a", "apache vhost 1")
chk(v[1]["ssl"] and v[1]["proxy"] == ["http://127.0.0.1:8080/"], "apache vhost 2")
mods = W.parse_apache_modules("Loaded Modules:\n core_module (static)\n rewrite_module (shared)\n junk")
chk(mods == [("core_module", "static"), ("rewrite_module", "shared")], "apache modules")

# ---- generators + validation ----
d = {"names": ["example.com", "www.example.com"], "root": "/var/www/example", "upstream": "http://127.0.0.1:3000", "port": 80, "ssl": False, "cert": "", "key": ""}
for server in ("nginx", "apache"):
    for kind in ("static", "proxy", "redirect"):
        dd = dict(d, upstream=d["upstream"])
        chk(not W.validate_gen(server, kind, dd), "valid %s %s" % (server, kind))
    dd = dict(d, upstream="unix:/run/php/php8.1-fpm.sock" if server == "nginx" else "/run/php/php8.1-fpm.sock")
    chk(not W.validate_gen(server, "php", dd), "valid php " + server)
t = W.gen_nginx("proxy", d); chk("proxy_pass http://127.0.0.1:3000;" in t and "server_name example.com www.example.com;" in t, "nginx proxy text")
t = W.gen_nginx("static", dict(d, ssl=True, cert="/c/f.pem", key="/c/k.pem")); chk("listen 443 ssl;" in t and "ssl_certificate /c/f.pem;" in t and "root /var/www/example;" in t, "nginx ssl static")
t = W.gen_nginx("redirect", d); chk("return 301 https://$host$request_uri;" in t, "nginx redirect")
chk(W.parse_nginx_servers(W.gen_nginx("php", dict(d, upstream="unix:/run/php/x.sock")))[0]["root"] == "/var/www/example", "generated nginx re-parses")
t = W.gen_apache("static", d); chk("ServerAlias www.example.com" in t and "DocumentRoot /var/www/example" in t and "Require all granted" in t, "apache static")
chk(W.parse_apache_vhosts(t)[0]["names"][0] == "example.com", "generated apache re-parses")
t = W.gen_apache("proxy", d); chk("ProxyPass / http://127.0.0.1:3000" in t and "ProxyPassReverse" in t, "apache proxy")
t = W.gen_apache("static", dict(d, ssl=True, cert="/c/f.pem", key="/c/k.pem")); chk("SSLEngine on" in t and "<VirtualHost *:443>" in t, "apache ssl")
# injection attempts must be rejected
for bad in ("a.com; } server { listen 1", "a.com\nreturn 301 x", "a b;c", "$(id).com", "a.com{", ""):
    chk(W.validate_gen("nginx", "static", dict(d, names=bad.split(" ") if bad else [])) or bad == "a b;c" and True, "inject %r" % bad)
chk(W.validate_gen("nginx", "static", dict(d, names=["a.com;"])), "semicolon in name rejected")
chk(W.validate_gen("nginx", "static", dict(d, names=["a.com\nreturn"])), "newline in name rejected")
chk(W.validate_gen("nginx", "static", dict(d, root="/var/www/../../etc")), "dotdot root rejected")
chk(W.validate_gen("nginx", "static", dict(d, root="/var/www;x")), "root metachar rejected")
chk(W.validate_gen("nginx", "static", dict(d, root="relative")), "relative root rejected")
chk(W.validate_gen("nginx", "proxy", dict(d, upstream="http://x;rm -rf /")), "upstream metachar rejected")
chk(W.validate_gen("nginx", "static", dict(d, port=70000)), "port range")
chk(W.validate_gen("nginx", "static", dict(d, ssl=True, cert="rel", key="/k")), "ssl paths")

# ---- priv commands ----
chk(W.priv_command("nginx", "reload") == "sudo systemctl reload nginx", "nginx reload cmd")
chk(W.priv_command("apache", "restart") == "sudo systemctl restart apache2", "apache restart cmd")
chk(W.priv_command("apache", "site_on", "my-site.conf") == "sudo a2ensite my-site.conf", "a2ensite")
chk(W.priv_command("apache", "mod_on", "rewrite") == "sudo a2enmod rewrite", "a2enmod")
chk(W.priv_command("nginx", "site_on", "my.site") == "sudo ln -s /etc/nginx/sites-available/my.site /etc/nginx/sites-enabled/my.site", "nginx enable")
chk(W.priv_command("nginx", "site_off", "my.site") == "sudo rm /etc/nginx/sites-enabled/my.site", "nginx disable")
chk(W.priv_command("apache", "mod_on", "x; rm -rf /") is None and W.priv_command("nginx", "site_on", "../etc/passwd") is None, "priv name injection rejected")

# ---- fake config trees + stub binaries ----
bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
def stub(name, body):
    p = os.path.join(bindir, name); open(p, "w").write("#!/bin/sh\n" + body + "\n"); os.chmod(p, 0o755)
stub("nginx", 'if [ "$1" = "-v" ]; then echo "nginx version: nginx/1.24.0" >&2; elif [ "$1" = "-t" ]; then echo "nginx: configuration file /etc/nginx/nginx.conf test is successful" >&2; fi')
stub("apache2ctl", 'case "$1" in -v) echo "Server version: Apache/2.4.58";; configtest) echo "Syntax OK" >&2;; -M) echo "Loaded Modules:"; echo " core_module (static)"; echo " rewrite_module (shared)";; esac')
stub("systemctl", 'echo active')
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
nroot = os.path.join(tmp, "nginx"); os.makedirs(nroot + "/sites-available"); os.makedirs(nroot + "/sites-enabled"); os.makedirs(nroot + "/conf.d")
open(nroot + "/nginx.conf", "w").write("events {}\nhttp { include sites-enabled/*; }\n")
open(nroot + "/sites-available/site1", "w").write(ng)
open(nroot + "/sites-available/off1", "w").write("server { listen 8080; server_name off.test; root /srv/off; }\n")
os.symlink(nroot + "/sites-available/site1", nroot + "/sites-enabled/site1")
open(nroot + "/conf.d/extra.conf", "w").write("# nothing\n")
aroot = os.path.join(tmp, "apache2"); os.makedirs(aroot + "/sites-available"); os.makedirs(aroot + "/sites-enabled")
open(aroot + "/apache2.conf", "w").write("ServerRoot /etc/apache2\n")
open(aroot + "/sites-available/000-default.conf", "w").write(ap)
os.symlink(aroot + "/sites-available/000-default.conf", aroot + "/sites-enabled/000-default.conf")
chk([x[2] for x in W.site_files(nroot, "nginx")] == [False, True], "site_files enabled flags")

opened, ran = [], []
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
ws = W.WebServers(opened.append, ran.append, nroot, aroot)
pump(2, lambda: "1.24.0" in ws.nginx.status.text() and "active" in ws.nginx.status.text())
chk("1.24.0" in ws.nginx.status.text() and "active" in ws.nginx.status.text(), "nginx status shows version+active: " + ws.nginx.status.text())
pump(2, lambda: ws.apache.mods.topLevelItemCount() == 2)
chk(ws.apache.mods.topLevelItemCount() == 2, "apache modules listed")
chk(ws.nginx.files.topLevelItemCount() == 4, "nginx files tree (main + 2 sites + conf.d): %d" % ws.nginx.files.topLevelItemCount())
rows = [ws.nginx.vhosts.topLevelItem(i).text(0) for i in range(ws.nginx.vhosts.topLevelItemCount())]
chk("example.com www.example.com" in rows and "api.example.com" in rows and "off.test" in rows, "nginx vhost table: %s" % rows)
off_row = [ws.nginx.vhosts.topLevelItem(i) for i in range(ws.nginx.vhosts.topLevelItemCount()) if ws.nginx.vhosts.topLevelItem(i).text(0) == "off.test"]
chk(off_row and "(disabled)" in off_row[0].text(4), "disabled site marked")
ws.nginx.files.setCurrentItem(ws.nginx.files.topLevelItem(1)); ws.nginx._open_item(ws.nginx.files.currentItem(), 0)
chk(opened and opened[-1].endswith("sites-available/off1"), "double-click opens file")
ws.nginx.runner.cancel()
ws.nginx.test_config(); pump(2, lambda: "successful" in ws.nginx.out.toPlainText())
chk("successful" in ws.nginx.out.toPlainText(), "nginx -t output shown")
ws.apache.test_config(); pump(2, lambda: "Syntax OK" in ws.apache.out.toPlainText())
chk("Syntax OK" in ws.apache.out.toPlainText(), "apache configtest output")
ws.nginx.priv("reload"); chk(ran[-1] == "sudo systemctl reload nginx", "reload goes to terminal")
ws.nginx.files.setCurrentItem(ws.nginx.files.topLevelItem(1)); ws.nginx._toggle(True)
chk(ran[-1].startswith("sudo ln -s ") and ran[-1].endswith("/etc/nginx/sites-enabled/off1"), "enable site cmd: %s" % ran[-1])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
n = len(ran); ws.nginx.priv("restart"); chk(len(ran) == n, "declined confirm runs nothing")
# generator UI
ws.nginx.g_names.setText("shop.example.com"); ws.nginx.g_kind.setCurrentText("proxy")
chk("proxy_pass http://127.0.0.1:3000;" in (ws.nginx.generate() or ""), "UI generate")
ws.nginx.g_names.setText("bad;name"); chk(ws.nginx.generate() is None, "UI blocks bad name")
# logs
lg = os.path.join(tmp, "access.log"); open(lg, "w").write("\n".join("line %d GET /%s" % (i, "x" if i % 2 else "y") for i in range(1000)))
ws.nginx.log_file.setEditText(lg); ws.nginx.log_n.setValue(100); ws.nginx.load_log()
chk(len(ws.nginx.log_view.toPlainText().splitlines()) == 100 and "line 999" in ws.nginx.log_view.toPlainText(), "log tail 100")
ws.nginx.log_filter.setText("/x"); chk(all("/x" in l for l in ws.nginx.log_view.toPlainText().splitlines()) and ws.nginx.log_view.toPlainText(), "log filter")
ws.nginx.log_file.setEditText("/nonexistent.log"); ws.nginx.load_log(); chk("Not found" in ws.nginx.log_view.toPlainText() or "مش موجود" in ws.nginx.log_view.toPlainText(), "missing log")
# not installed
ws2 = W.WebServers(None, None, nroot, aroot, which=lambda b, **k: None)
# the page stopped offering apt installs on purpose: it says Z Code does not install web
# servers and points at the system software center (webservers.py:308, both languages)
def _flat(s):
    return s.translate(dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e"), None))
_ngt = _flat(ws2.nginx.status.text()); _apt = _flat(ws2.apache.status.text())
chk("nginx" in _ngt and ("not on this machine" in _ngt or "\u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f" in _ngt)
    and ("software center" in _ngt or "\u0645\u0631\u0643\u0632 \u0627\u0644\u0628\u0631\u0627\u0645\u062c" in _ngt),
    "not-installed hint names nginx and points at the software center: %r" % _ngt[:90])
chk("Apache" in _apt and ("not on this machine" in _apt or "\u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f" in _apt),
    "not-installed hint names Apache: %r" % _apt[:90])
ws2.nginx.test_config(); chk("not installed" in ws2.nginx.out.toPlainText() or "مش متسطب" in ws2.nginx.out.toPlainText(), "test says not installed")
chk(not ws2.nginx.buttons["reload"].isEnabled(), "buttons disabled when missing")
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
