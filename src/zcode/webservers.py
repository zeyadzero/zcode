"""Web Servers panel: nginx and Apache (httpd), a GUI over the real tools.

Read-only checks run directly (nginx -t / -v, apache2ctl configtest / -S / -M,
systemctl is-active, tail of the logs).  Anything that needs root (reload,
restart, enable/disable a site or module, write into /etc) is shown as the exact
command and run in Z Code's terminal after a confirmation, so you type the sudo
password there; Z Code never handles it.  Config files open in the editor.  The
generator writes a virtual-host file to a folder you pick, validated so values
cannot inject directives.  If the server is not installed, every action says so.
"""
import os
import re
import shutil

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QHeaderView, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QTreeWidget,
                             QTreeWidgetItem, QMessageBox, QSplitter, QTabWidget,
                             QFileDialog, QPlainTextEdit, QFormLayout, QSpinBox, QCheckBox)

from .cliwidgets import CliRunner, make_output
from .hint import need, say
from .i18n import T, set_textT

DOMAIN_RE = re.compile(r"^(\*\.)?[A-Za-z0-9]([A-Za-z0-9\-\.]{0,251}[A-Za-z0-9])?$|^_$|^localhost$")
SAFE_PATH_RE = re.compile(r"^/[A-Za-z0-9_\-\./ ~+@:]*$")
SAFE_UPSTREAM_RE = re.compile(r"^(https?://)?[A-Za-z0-9\-\.\[\]:]+(:[0-9]{1,5})?(/[A-Za-z0-9_\-\./]*)?$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-\.]{0,80}$")


from .i18n import pick, current_lang
from . import confirm


def valid_domain(s):
    return bool(s) and bool(DOMAIN_RE.match(s.strip()))


def valid_path(s):
    return bool(s) and bool(SAFE_PATH_RE.match(s)) and ".." not in s.split("/")


def valid_upstream(s):
    return bool(s) and bool(SAFE_UPSTREAM_RE.match(s.strip()))


def _port_ok(p):
    try:
        return 1 <= int(p) <= 65535
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------- nginx ----
def _strip_comments(text):
    return re.sub(r"(?m)^\s*#.*$|(?<=;)\s*#.*$", "", text)


def _blocks(text, name):
    """Yield the body of every top-level-or-nested `name { ... }` block."""
    text = _strip_comments(text)
    for m in re.finditer(r"(?<![\w$])%s\s*\{" % re.escape(name), text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        yield text[m.end():i - 1]


def parse_nginx_servers(text, file=""):
    out = []
    for body in _blocks(text, "server"):
        flat = re.sub(r"\{[^{}]*\}", "", body)   # drop nested location bodies for server-level directives
        listen = re.findall(r"(?:^|[;{}])\s*listen\s+([^;]+);", body)
        names = []
        for n in re.findall(r"(?:^|[;{}])\s*server_name\s+([^;]+);", flat):
            names += n.split()
        root = re.search(r"(?:^|[;{}])\s*root\s+([^;]+);", flat)
        proxy = re.findall(r"(?:^|[;{}])\s*proxy_pass\s+([^;]+);", body)
        out.append({"file": file, "listen": [l.strip() for l in listen], "names": names,
                    "root": root.group(1).strip() if root else "",
                    "proxy": proxy, "ssl": any("ssl" in l or "443" in l for l in listen)})
    return out


def gen_nginx(kind, d):
    """kind: static | proxy | php | redirect. d: validated params."""
    names = " ".join(d["names"])
    ssl = d.get("ssl")
    port = int(d.get("port", 80))
    head = ["server {", "    listen %d;" % port, "    listen [::]:%d;" % port, "    server_name %s;" % names]
    if kind == "redirect":
        return "\n".join(["server {", "    listen 80;", "    listen [::]:80;", "    server_name %s;" % names,
                          "    return 301 https://$host$request_uri;", "}", ""])
    if ssl:
        head = ["server {", "    listen 443 ssl;", "    listen [::]:443 ssl;", "    server_name %s;" % names,
                "    ssl_certificate %s;" % d["cert"], "    ssl_certificate_key %s;" % d["key"],
                "    ssl_protocols TLSv1.2 TLSv1.3;"]
    body = []
    if kind == "static":
        body = ["    root %s;" % d["root"], "    index index.html index.htm;",
                "    location / {", "        try_files $uri $uri/ =404;", "    }"]
    elif kind == "proxy":
        body = ["    location / {", "        proxy_pass %s;" % d["upstream"],
                "        proxy_set_header Host $host;", "        proxy_set_header X-Real-IP $remote_addr;",
                "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
                "        proxy_set_header X-Forwarded-Proto $scheme;", "    }"]
    elif kind == "php":
        body = ["    root %s;" % d["root"], "    index index.php index.html;",
                "    location / {", "        try_files $uri $uri/ /index.php?$query_string;", "    }",
                "    location ~ \\.php$ {", "        include snippets/fastcgi-php.conf;",
                "        fastcgi_pass %s;" % d["upstream"], "    }"]
    return "\n".join(head + body + ["}", ""])


# --------------------------------------------------------------- apache ----
def parse_apache_vhosts(text, file=""):
    out = []
    t = _strip_comments(text)
    for m in re.finditer(r"<VirtualHost\s+([^>]+)>(.*?)</VirtualHost>", t, re.S | re.I):
        addr, body = m.group(1).strip(), m.group(2)
        def one(k):
            r = re.search(r"(?mi)^\s*%s\s+(\S.*?)\s*$" % k, body)
            return r.group(1).strip().strip('"') if r else ""
        names = [one("ServerName")] if one("ServerName") else []
        alias = re.findall(r"(?mi)^\s*ServerAlias\s+(.+)$", body)
        for a in alias:
            names += a.split()
        proxy = re.findall(r"(?mi)^\s*ProxyPass\s+\S+\s+(\S+)", body)
        out.append({"file": file, "listen": [addr], "names": names, "root": one("DocumentRoot"),
                    "proxy": proxy, "ssl": bool(re.search(r"(?mi)^\s*SSLEngine\s+on", body)) or ":443" in addr})
    return out


def parse_apache_modules(text):
    mods = []
    for line in text.splitlines():
        m = re.match(r"^\s*([a-z0-9_]+_module)\s+\((static|shared)\)", line)
        if m:
            mods.append((m.group(1), m.group(2)))
    return mods


def gen_apache(kind, d):
    names = d["names"]
    ssl = d.get("ssl")
    port = 443 if ssl else int(d.get("port", 80))
    L = ["<VirtualHost *:%d>" % port, "    ServerName %s" % names[0]]
    if len(names) > 1:
        L.append("    ServerAlias %s" % " ".join(names[1:]))
    if kind == "redirect":
        return "\n".join(["<VirtualHost *:80>", "    ServerName %s" % names[0],
                          "    Redirect permanent / https://%s/" % names[0], "</VirtualHost>", ""])
    if ssl:
        L += ["    SSLEngine on", "    SSLCertificateFile %s" % d["cert"], "    SSLCertificateKeyFile %s" % d["key"]]
    if kind == "static":
        L += ["    DocumentRoot %s" % d["root"], "    <Directory %s>" % d["root"],
              "        Options -Indexes +FollowSymLinks", "        AllowOverride None", "        Require all granted",
              "    </Directory>"]
    elif kind == "proxy":
        L += ["    ProxyPreserveHost On", "    ProxyPass / %s" % d["upstream"],
              "    ProxyPassReverse / %s" % d["upstream"]]
    elif kind == "php":
        L += ["    DocumentRoot %s" % d["root"], "    <Directory %s>" % d["root"],
              "        AllowOverride All", "        Require all granted", "    </Directory>",
              "    <FilesMatch \\.php$>", "        SetHandler \"proxy:unix:%s|fcgi://localhost\"" % d["upstream"],
              "    </FilesMatch>"]
    L += ["    ErrorLog ${APACHE_LOG_DIR}/%s-error.log" % names[0], "    CustomLog ${APACHE_LOG_DIR}/%s-access.log combined" % names[0],
          "</VirtualHost>", ""]
    return "\n".join(L)


def validate_gen(server, kind, d):
    errs = []
    if not d.get("names") or not all(valid_domain(n) for n in d["names"]):
        errs.append("Server name is empty or invalid. | اسم الخادم فاضي أو غلط.")
    if kind in ("static", "php") and not valid_path(d.get("root", "")):
        errs.append("Root must be an absolute path without '..' or special characters. | يجب أن يكون المسار مطلقًا وبلا رموز خاصة.")
    if kind == "proxy" and not valid_upstream(d.get("upstream", "")):
        errs.append("Upstream must look like http://127.0.0.1:3000 | يجب أن يكون upstream بالشكل http://127.0.0.1:3000")
    if kind == "php":
        up = d.get("upstream", "")
        okp = up.startswith("unix:/") and valid_path(up[5:]) if server == "nginx" else valid_path(up)
        if not okp:
            errs.append("PHP-FPM socket path is invalid. | مسار سوكت PHP-FPM غلط.")
    if not _port_ok(d.get("port", 80)):
        errs.append("Port must be 1-65535. | يجب أن يكون المنفذ رقمًا بين 1 و 65535.")
    if d.get("ssl"):
        for k in ("cert", "key"):
            if not valid_path(d.get(k, "")):
                errs.append("TLS certificate and key paths must be absolute. | يجب أن تكون مسارات الشهادة والمفتاح مطلقة.")
                break
    return errs


# --------------------------------------------------------------- layouts ----
LAYOUTS = {
    "nginx": {"bin": ("nginx",), "root": "/etc/nginx", "main": "nginx.conf", "avail": "sites-available",
              "enabled": "sites-enabled", "extra": ("conf.d",), "unit": "nginx",
              "logs": ("/var/log/nginx/access.log", "/var/log/nginx/error.log")},
    "apache": {"bin": ("apache2ctl", "apachectl", "httpd"), "root": "/etc/apache2", "main": "apache2.conf",
               "avail": "sites-available", "enabled": "sites-enabled", "extra": ("conf-available", "mods-available"),
               "unit": "apache2", "logs": ("/var/log/apache2/access.log", "/var/log/apache2/error.log")},
}


def site_files(layout_root, kind):
    L = LAYOUTS[kind]
    avail = os.path.join(layout_root, L["avail"])
    enabled = os.path.join(layout_root, L["enabled"])
    res = []
    try:
        names = sorted(os.listdir(avail))
    except OSError:
        names = []
    for n in names:
        p = os.path.join(avail, n)
        if not os.path.isfile(p):
            continue
        on = False
        for cand in (n, n + ".conf") if not n.endswith(".conf") else (n,):
            ep = os.path.join(enabled, cand)
            if os.path.lexists(ep):
                on = True
        res.append((n, p, on))
    return res


def priv_command(kind, action, name=None):
    """Exact shell command for a root action (run in the terminal)."""
    u = LAYOUTS[kind]["unit"]
    if action in ("reload", "restart", "start", "stop", "enable", "disable"):
        if action in ("enable", "disable") and name is None:
            return "sudo systemctl %s %s" % (action, u)
        if name is None:
            return "sudo systemctl %s %s" % (action, u)
    if name is not None and NAME_RE.match(name):
        if kind == "apache":
            return {"site_on": "sudo a2ensite %s", "site_off": "sudo a2dissite %s",
                    "mod_on": "sudo a2enmod %s", "mod_off": "sudo a2dismod %s"}[action] % name
        L = LAYOUTS["nginx"]
        src = os.path.join(L["root"], L["avail"], name)
        dst = os.path.join(L["root"], L["enabled"], name)
        if action == "site_on":
            return "sudo ln -s %s %s" % (src, dst)
        if action == "site_off":
            return "sudo rm %s" % dst
    return None


def find_bin(kind, which=shutil.which):
    for b in LAYOUTS[kind]["bin"]:
        p = which(b) or (which(b, path="/usr/sbin:/sbin") if which is shutil.which else None)
        if p:
            return p
    return None


class ServerPage(QWidget):
    def __init__(self, kind, open_file, run_in_terminal, root=None, which=shutil.which, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.L = LAYOUTS[kind]
        self.root = root or self.L["root"]
        self.open_file = open_file
        self.run_in_terminal = run_in_terminal
        self._which = which
        self.bin = find_bin(kind, which)
        self.pretty = "nginx" if kind == "nginx" else "Apache"
        lay = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.buttons = {}
        for key, label, fn in (("test", "Test config | اختبر الإعداد", self.test_config),
                               ("refresh", "Refresh | تحديث", self.refresh),
                               ("reload", "Reload | إعادة تحميل", lambda: self.priv("reload")),
                               ("restart", "Restart | إعادة تشغيل", lambda: self.priv("restart")),
                               ("start", "Start | تشغيل", lambda: self.priv("start")),
                               ("stop", "Stop | إيقاف", lambda: self.priv("stop"))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            self.buttons[key] = b
            row.addWidget(b)
        lay.addLayout(row)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        lay.addWidget(self.tabs, 1)
        self._build_sites()
        self._build_gen()
        self._build_logs()
        if kind == "apache":
            self._build_modules()
        self.out = make_output(3000)
        self.out.setMaximumHeight(130)
        lay.addWidget(self.out)
        self.runner = CliRunner(self.out, self)
        self.runner.capture_err = True
        self.runner.finished.connect(self._job_done)
        self.refresh()

    # ----- status / commands -----
    def refresh(self):
        if not self.bin:
            set_textT(self.status, "%s is not on this machine. Z Code does not install web servers (they start a service); add it from your system software center. | %s غير موجود على هذا الجهاز. لا يثبّت Z Code خوادم الويب (لأنها تشغّل خدمة)؛ أضِفه من مركز البرامج في نظامك." % (
                self.pretty, self.pretty))
        else:
            set_textT(self.status, "%s found: %s | %s موجود: %s" % (self.pretty, self.bin, self.pretty, self.bin))
            self._probes = ["version"] + (["active"] if shutil.which("systemctl") else []) + \
                           (["modules"] if self.kind == "apache" else [])
            self._next_probe()
        for k in ("test", "reload", "restart", "start", "stop"):
            self.buttons[k].setEnabled(bool(self.bin))
        self._fill_sites()

    def _next_probe(self):
        # CliRunner runs one job at a time, so the read-only probes are chained
        if not getattr(self, "_probes", None):
            return
        job = self._probes.pop(0)
        if job == "active":
            self.runner.run(job, "systemctl", ["is-active", self.L["unit"]], quiet=True)
        else:
            self.runner.run(job, self.bin, ["-M"] if job == "modules" else ["-v"], quiet=True)

    def _job_done(self, job, code, out):
        if job in ("version", "active", "modules"):
            QTimer.singleShot(0, self._next_probe)
        if job == "version":
            line = (out.strip().splitlines() or ["?"])[0]
            self._ver = line
            self._set_state()
        elif job == "active":
            self._active = out.strip() or "unknown"
            self._set_state()
        elif job == "modules":
            self._fill_modules(parse_apache_modules(out))
        elif job == "vhosts":
            pass

    def _set_state(self):
        ver = getattr(self, "_ver", "")
        act = getattr(self, "_active", "")
        txt = "%s: %s" % (self.pretty, self.bin)
        if ver:
            txt += "  |  " + ver
        if act:
            txt += "  |  " + act
        self.status.setText(txt)
        self.status._i18n_orig = txt

    def test_config(self):
        if not self.bin:
            self.runner.log("%s is not installed. | %s غير مثبّت." % (self.pretty, self.pretty))
            return
        args = ["-t"] if self.kind == "nginx" else ["configtest"]
        if self.kind == "apache" and os.path.basename(self.bin) == "httpd":
            args = ["-t"]
        self.runner.run("test", self.bin, args)

    def priv(self, action, name=None):
        cmd = priv_command(self.kind, action, name)
        if cmd is None:
            self.runner.log("Invalid name. | الاسم غلط.")
            return False
        if not confirm.ask(self, "Z Code", T("Run this in the terminal (you type the sudo password there)?\n\n%s | "
                                                      "تشغيل هذا الأمر في الطرفية (ستكتب كلمة مرور sudo هناك)؟\n\n%s") % cmd):
            return False
        self.run_in_terminal(cmd)
        return True

    # ----- sites -----
    def _build_sites(self):
        w = QWidget()
        v = QVBoxLayout(w)
        split = QSplitter(Qt.Vertical)
        self.files = QTreeWidget()
        self.files.setHeaderLabels(["File | الملف", "Enabled | مفعّل", "Path | المسار"])
        self.files.setRootIsDecorated(False)
        self.files.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.files.itemDoubleClicked.connect(self._open_item)
        split.addWidget(self.files)
        self.vhosts = QTreeWidget()
        self.vhosts.setHeaderLabels(["Names | الأسماء", "Listen | المنفذ", "Root / Proxy | الجذر / البروكسي", "TLS | التشفير", "File | الملف"])
        self.vhosts.setRootIsDecorated(False)
        self.vhosts.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        split.addWidget(self.vhosts)
        v.addWidget(split, 1)
        r = QHBoxLayout()
        self.btn_open = QPushButton("Open in editor | فتح في المحرر")
        self.btn_open.clicked.connect(lambda: self._open_item(self.files.currentItem(), 0))
        self.btn_on = QPushButton("Enable site | تفعيل الموقع")
        self.btn_on.clicked.connect(lambda: self._toggle(True))
        self.btn_off = QPushButton("Disable site | تعطيل الموقع")
        self.btn_off.clicked.connect(lambda: self._toggle(False))
        for b in (self.btn_open, self.btn_on, self.btn_off):
            r.addWidget(b)
        v.addLayout(r)
        self.tabs.addTab(w, T("Sites | المواقع"))

    def _fill_sites(self):
        self.files.clear()
        self.vhosts.clear()
        main = os.path.join(self.root, self.L["main"])
        entries = []
        if os.path.isfile(main):
            entries.append((self.L["main"], main, None))
        entries += site_files(self.root, self.kind)
        for sub in self.L["extra"][:1]:
            d = os.path.join(self.root, sub)
            if os.path.isdir(d):
                for n in sorted(os.listdir(d)):
                    if os.path.isfile(os.path.join(d, n)):
                        entries.append((sub + "/" + n, os.path.join(d, n), None))
        for name, path, on in entries:
            it = QTreeWidgetItem([name, "" if on is None else (T("yes | نعم") if on else T("no | لا")), path])
            it.setData(0, Qt.UserRole, (path, name, on))
            self.files.addTopLevelItem(it)
            if on is not None or name == self.L["main"] or name.startswith("conf.d/"):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        txt = f.read()
                except OSError:
                    continue
                parse = parse_nginx_servers if self.kind == "nginx" else parse_apache_vhosts
                for s in parse(txt, name):
                    tgt = ", ".join(s["proxy"]) if s["proxy"] else s["root"]
                    self.vhosts.addTopLevelItem(QTreeWidgetItem([
                        " ".join(s["names"]) or "-", ", ".join(s["listen"]), tgt,
                        "TLS" if s["ssl"] else "", name + ("" if on in (None, True) else " (disabled)")]))

    def _open_item(self, it, _c):
        if not need(self, it is not None,
                    "Pick a site file on the left first. | اختر ملف موقع من القائمة أولًا."):
            return
        path = it.data(0, Qt.UserRole)[0]
        self.open_file(path)

    def _toggle(self, on):
        it = self.files.currentItem()
        if not need(self, it is not None,
                    "Pick a site file on the left first. | اختر ملف موقع من القائمة أولًا."):
            return
        path, name, state = it.data(0, Qt.UserRole)
        if state is None:
            self.runner.log("Select a site from sites-available. | اختر موقعًا من sites-available.")
            return
        base = os.path.basename(path)
        self.priv("site_on" if on else "site_off", base)

    # ----- generator -----
    def _build_gen(self):
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.g_kind = QComboBox()
        self.g_kind.addItems(["static", "proxy", "php", "redirect"])
        self.g_names = QLineEdit()
        self.g_names.setPlaceholderText("example.com www.example.com")
        self.g_root = QLineEdit("/var/www/html")
        self.g_up = QLineEdit("http://127.0.0.1:3000")
        self.g_port = QSpinBox()
        self.g_port.setRange(1, 65535)
        self.g_port.setValue(80)
        self.g_ssl = QCheckBox("TLS (HTTPS) | تشفير")
        self.g_cert = QLineEdit("/etc/letsencrypt/live/example.com/fullchain.pem")
        self.g_key = QLineEdit("/etc/letsencrypt/live/example.com/privkey.pem")
        f.addRow("Type | النوع", self.g_kind)
        f.addRow("Server names | الأسماء", self.g_names)
        f.addRow("Root (static/php) | الجذر", self.g_root)
        f.addRow("Upstream / PHP socket | الـ upstream", self.g_up)
        f.addRow("Port | المنفذ", self.g_port)
        f.addRow("", self.g_ssl)
        f.addRow("Certificate | الشهادة", self.g_cert)
        f.addRow("Key | المفتاح", self.g_key)
        v.addLayout(f)
        r = QHBoxLayout()
        b1 = QPushButton("Generate | توليد")
        b1.clicked.connect(self.generate)
        b2 = QPushButton("Save as... | حفظ باسم")
        b2.clicked.connect(self.save_generated)
        b3 = QPushButton("Fill example | ملء مثال")
        b3.setToolTip(T("fills the form with a working example you can edit | يملأ النموذج بمثال يعمل يمكنك تعديله"))
        b3.clicked.connect(self.fill_example)
        r.addWidget(b1)
        r.addWidget(b2)
        r.addWidget(b3)
        v.addLayout(r)
        self.g_out = QPlainTextEdit()
        self.g_out.setPlaceholderText(
            "The generated server block appears here. Fill the fields above (or press Fill example) "
            "and press Generate - no nginx install needed for generation. | "
            "يظهر الإعداد المولَّد هنا. املأ الحقول أعلاه (أو انقر زر ملء مثال) "
            "ثم انقر زر توليد. التوليد لا يحتاج إلى تثبيت nginx.")
        v.addWidget(self.g_out, 1)
        self.tabs.addTab(w, T("Generator | مولّد"))

    def fill_example(self):
        self.g_kind.setCurrentIndex(0)
        self.g_names.setText("example.com www.example.com")
        self.g_root.setText("/var/www/example")
        self.g_up.setText("http://127.0.0.1:3000")
        self.g_port.setValue(80)
        self.g_ssl.setChecked(False)
        self.generate()

    def gen_params(self):
        return {"names": self.g_names.text().split(), "root": self.g_root.text().strip(),
                "upstream": self.g_up.text().strip(), "port": self.g_port.value(),
                "ssl": self.g_ssl.isChecked(), "cert": self.g_cert.text().strip(), "key": self.g_key.text().strip()}

    def generate(self):
        kind, d = self.g_kind.currentText(), self.gen_params()
        errs = validate_gen(self.kind, kind, d)
        if errs:
            self.runner.log(errs[0])
            self.g_out.setPlainText(pick(errs[0], current_lang()))
            return None
        text = (gen_nginx if self.kind == "nginx" else gen_apache)(kind, d)
        self.g_out.setPlainText(text)
        return text

    def save_generated(self):
        text = self.generate()
        if not text:
            return None
        base = (self.gen_params()["names"][0] + (".conf" if self.kind == "apache" else ""))
        path, _ = QFileDialog.getSaveFileName(self, "Save | حفظ", os.path.join(os.path.expanduser("~"), base))
        if not path:
            return None
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            self.runner.log("Cannot write %s: %s | تعذّرت الكتابة في %s: %s" % (path, e, path, e))
            return None
        from .savefeedback import saved
        saved(self, path, note=T("copy it into place, then test the config | انسخه إلى مكانه ثم اختبر الإعداد"))
        self.runner.log("Saved %s. Copy it to %s/%s with sudo, then enable it and run Test config. | تم حفظ %s. انسخه إلى %s/%s باستخدام sudo، ثم فعّله، ثم اختبر الإعداد." % (
            path, self.root, self.L["avail"], path, self.root, self.L["avail"]))
        return path

    # ----- logs -----
    def _build_logs(self):
        w = QWidget()
        v = QVBoxLayout(w)
        r = QHBoxLayout()
        self.log_file = QComboBox()
        self.log_file.setEditable(True)
        self.log_file.addItems(list(self.L["logs"]))
        self.log_n = QSpinBox()
        self.log_n.setRange(10, 5000)
        self.log_n.setValue(300)
        self.log_filter = QLineEdit()
        self.log_filter.setPlaceholderText("Filter | فلتر")
        self.log_filter.textChanged.connect(self._filter_logs)
        b = QPushButton("Load | تحميل")
        b.clicked.connect(self.load_log)
        r.addWidget(self.log_file, 1)
        r.addWidget(self.log_n)
        r.addWidget(self.log_filter, 1)
        r.addWidget(b)
        v.addLayout(r)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(6000)
        v.addWidget(self.log_view, 1)
        self._log_lines = []
        self.tabs.addTab(w, T("Logs | السجلات"))

    def load_log(self):
        path = self.log_file.currentText().strip()
        if not os.path.isfile(path):
            self.log_view.setPlainText(T("Not found: %s | غير موجود: %s" % (path, path)))
            return
        try:
            with open(path, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - 2_000_000))
                data = f.read().decode("utf-8", "replace")
        except OSError as e:
            self.log_view.setPlainText(T("Cannot read %s: %s (log files usually need root or the adm group) | "
                                         "تعذّرت قراءة %s: %s (تحتاج السجلات غالبًا إلى root أو إلى المجموعة adm)") % (path, e))
            return
        self._log_lines = data.splitlines()[-self.log_n.value():]
        self._filter_logs()

    def _filter_logs(self):
        q = self.log_filter.text().lower()
        self.log_view.setPlainText("\n".join(l for l in self._log_lines if q in l.lower()))

    # ----- apache modules -----
    def _build_modules(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.mods = QTreeWidget()
        self.mods.setHeaderLabels(["Loaded module | الموديول", "Type | النوع"])
        self.mods.setRootIsDecorated(False)
        self.mods.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        v.addWidget(self.mods, 1)
        r = QHBoxLayout()
        self.mod_name = QLineEdit()
        self.mod_name.setPlaceholderText("rewrite")
        on = QPushButton("a2enmod")
        on.clicked.connect(lambda: self.priv("mod_on", self.mod_name.text().strip()))
        off = QPushButton("a2dismod")
        off.clicked.connect(lambda: self.priv("mod_off", self.mod_name.text().strip()))
        vh = QPushButton("الاستضافة الافتراضية (-S) | Virtual hosts (-S)")
        vh.clicked.connect(lambda: self.bin and self.runner.run("vhosts", self.bin, ["-S"]))
        for x in (self.mod_name, on, off, vh):
            r.addWidget(x)
        v.addLayout(r)
        self.tabs.addTab(w, T("Modules | الوحدات"))

    def _fill_modules(self, mods):
        self.mods.clear()
        for n, k in mods:
            self.mods.addTopLevelItem(QTreeWidgetItem([n, k]))


class WebServers(QWidget):
    def __init__(self, open_file=None, run_in_terminal=None, root_nginx=None, root_apache=None,
                 which=shutil.which, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        of = open_file or (lambda p: None)
        rt = run_in_terminal or (lambda c: None)
        self.nginx = ServerPage("nginx", of, rt, root_nginx, which)
        self.apache = ServerPage("apache", of, rt, root_apache, which)
        self.tabs.addTab(self.nginx, "nginx")
        self.tabs.addTab(self.apache, "Apache")
        lay.addWidget(self.tabs)
        self.apply_icons()

    def apply_icons(self):
        from .hub import _tool_icon
        for i in range(self.tabs.count()):
            self.tabs.setTabIcon(i, _tool_icon(self.tabs.tabText(i), "#888888"))
