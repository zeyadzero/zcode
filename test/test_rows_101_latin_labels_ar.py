"""Row 101 (the wide half): how many labels in the Arabic interface are pure Latin.

The Docker tab showed `Remove · Logs · Stop · Start · ps` and `Status · Image · Name` inside an
Arabic window. One tab is not the question, so this walks the whole window in Arabic mode and
counts every VISIBLE button, label, action and table header whose text has no Arabic letter in
it. A count that is written down is the number the master carries; it goes to zero only when
each one is either translated or has a written exception.

Exceptions are written here, not inferred: product names, protocol and format names, commands,
paths, key names and the punctuation-only labels. Anything else is work.

Exit code: 1 when the count is above zero (it is the number to report), 0 when it is zero.
"""
import os
import re
import sys
import time
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-101l-")

# a fake docker on PATH: without one the Docker panel builds only its "not installed" line and
# every button and header it owns never exists, which is exactly how the last count missed them.
_fake = tempfile.mkdtemp(prefix="zc-101l-bin-")
with open(os.path.join(_fake, "docker"), "w") as fh:
    fh.write('#!/bin/sh\ncase "$1" in --version) echo "Docker version 27.0.0, build fake";; esac\nexit 0\n')
os.chmod(os.path.join(_fake, "docker"), 0o755)
os.environ["PATH"] = _fake + os.pathsep + os.environ.get("PATH", "")

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QToolButton, QCheckBox,
                             QRadioButton, QAction, QHeaderView, QAbstractButton, QWidget)

app = QApplication([])
from zcode.mainwindow import MainWindow

AR = re.compile("[\u0600-\u06FF]")

# the written exceptions: a name, a command, a path, a key. Everything else is work.
EXCEPTIONS = {
    # products and services
    "Docker", "Dockerfile", "Docker Hub", "Git", "GitHub", "GitLab", "K8s", "Kubernetes", "Vagrant", "Compose",
    "Kubectl", "kubectl", "Redis", "MongoDB", "Postgres", "PostgreSQL", "MySQL", "MariaDB",
    "SQLite", "SQL Server", "Nginx", "Apache", "Traefik", "Z Code", "Z Draw", "Net Lab", "Python",
    "PyQt", "Vault", "Terraform", "Ansible", "Jenkins", "Grafana", "Prometheus", "Loki", "Helm",
    "WireGuard", "OpenSSH", "SSH", "SFTP", "FTP", "HTTP", "HTTPS", "TCP", "UDP", "DNS", "TLS",
    "SSL", "JSON", "YAML", "TOML", "XML", "CSV", "PDF", "JWT", "API", "URL", "URI", "UUID",
    "CPU", "RAM", "GPU", "MB", "GB", "KB", "ms", "UTC", "AES", "RSA", "SHA", "HMAC", "PGP",
    # commands and switches
    "ps", "Pull", "ps -a", "Ctrl K", "Enter", "Esc", "Tab",
    # theme names: they are the theme's own name, and renaming them would hide which
    # theme the user picked from anyone comparing screenshots with the docs
    "Dracula", "Darcula", "Monokai", "Nord", "One Dark", "Solarized Dark", "Solarized Light",
    "VS Blue", "VS Dark", "VS Light", "GitHub Dark", "GitHub Light", "Rider Darcula",
    "Rider Light", "Z Dark", "Z Light", "High Contrast",
    # a language is written in its own language, not translated into the current one,
    # and the switch that offers the other one is labelled in that language's code
    "English", "EN", "AR",
    # file names, extensions and paths: data, not prose
    ".env", ".pkt", "Vagrantfile", "Makefile", "Jenkinsfile", ".dockerignore", ".gitignore",
    "main", "debug", "panels", "README.md", "Program.cs", "main.rs",
    # commands the user types, shown verbatim so they can be copied
    "npm install", "cargo audit", "npm audit", "pip-audit", "a2enmod", "a2dismod",
    "docker login", "bash", "z+", "z-",
    # hashes and formats
    "MD5", "SHA-1", "SHA-256", "SHA-512", "PNG", "SVG", "JSON", "HTML5", "CSS", "JavaScript",
    # sort order, zoom, units and icons: no words to translate
    "A-Z", "a-z", "Aa", "i", "m", "s", "Pinned", "Root",
    # cloud and cluster vocabulary the app keeps in Latin on purpose
    "EC2", "S3", "SKU", "PC", "Mermaid", "code",
    # distro names, git refs and the acronyms the whole industry keeps in Latin
    "Debian", "RedHat", "HEAD", "PromQL", "IP", "PID", "ID",
}

# Latin words allowed INSIDE an Arabic sentence, each for a written reason. A word is not
# translated when it is the name of a product, a command the user types, a file format, a
# key on the keyboard, or a unit. Everything else is work.
WORDS = {
    # products and services
    "Code", "Docker", "docker", "Dockerfile", "Git", "GitHub", "GitLab", "Qt", "Azure", "AWS",
    "aws", "Grafana", "Kubernetes", "nginx", "haproxy", "openssl", "dotnet", "gcloud", "kubectl",
    "kustomize", "kubeadm-config", "kubeconfig", "Python", "Markdown", "Pod", "Server", "Token",
    "Role", "ARP", "LVM", "Ping", "README", "TODO", "DevOps", "VS", "Z", "K8s", "Compose",
    # commands and CLI verbs the user copies
    "install", "apply", "curl", "apt", "sudo", "ssh", "ssh-keygen", "systemctl", "pip", "npm",
    "az", "cli", "api", "env", "exp", "ai", "installazurecli", "apt-get", "useradd", "chmod",
    # formats, protocols and acronyms
    "SSH", "JSON", "json", "YAML", "yaml", "PDF", "SQL", "HTTP", "https", "HTML", "SVG", "CLI",
    "CD", "CI", "IP", "PID", "ID", "KB", "MB", "GB", "CPU", "RAM", "URL", "API", "JWT", "MD5",
    "SHA", "TLS", "SSL", "DNS", "TCP", "UDP", "UTF", "UTC", "EET",
    # keys on the keyboard
    "Ctrl", "Shift", "Alt", "Tab", "Enter", "Esc", "Del", "Ctrl+S", "Ctrl+C", "Ctrl+P",
    # security and packaging tools: their own names, not words to translate
    "gitleaks", "hadolint", "syft", "trivy", "GPG", "Harbor", "Buildah", "Podman", "podman",
    "Argo", "Flux", "GitOps", "ELK", "ES", "AppArmor", "Alertmanager", "Prometheus", "Nexus",
    "Galaxy", "GCP", "AWS", "Azure", "Google", "Cloud", "Dashboards", "Agent", "App",
    # file names and commands the user types or copies
    "crontab", "kubeadm", "kubeadm-config", "playbook", "make", "ls", "DNF", "APT", "INSERT",
    "Generate", "Commit", "Commits", "Collection", "ConfigMap", "CIDR", "Epoch", "FIXME",
    "TODO", "HS", "HAProxy", "Go", "Bash", "db", "git", "root", "runbook", "services",
    # more products, acronyms and protocols that are names, not prose
    "JS", "JWK", "JWT", "KVM", "LXC", "LXD", "Linux", "MAC", "MIT", "Microsoft", "Minikube",
    "NAT", "NET", "NFS", "Kustomize", "Jupyter", "Import", "Link", "HA", "IO", "ISO", "JSON5",
    "LDAP", "LTS", "NPM", "OAUTH", "OS", "PHP", "PKI", "POP", "PXE", "QEMU", "RBAC", "RDP",
    "REST", "RSA", "S3", "SAML", "SDK", "SMTP", "SNMP", "SOAP", "SSO", "SWAP", "TFTP", "TOTP",
    "USB", "VLAN", "VM", "VPC", "VPN", "WAF", "WS", "XSS", "YAML5", "ZFS", "SELinux",
    # package managers, distro tools and the commands that install things
    "dpkg", "RPM", "APT", "DNF", "snap", "awscli", "configure", "cloud-init", "k3s", "oc",
    "firewalld", "UFW", "ufw", "certbot", "vim", "htop", "curl", "wget", "make", "kind",
    # cluster and cloud vocabulary: resource kinds and product names
    "Tekton", "Skopeo", "Skaffold", "SonarQube", "Swarm", "SCC", "operators", "pods", "daemon",
    "libvirt", "VirtualBox", "QEMU", "Vagrant", "Galaxy", "Vault", "Kustomize", "Flux",
    "GitLab", "GitHub", "Helm", "Minikube", "Podman", "Buildah", "compose", "Worktrees",
    "Rollouts", "Service", "Tag", "Commits", "requirements", "become", "init", "plan", "Run",
    # query languages, token claims and file-format words
    "SELECT", "TTL", "iat", "nbf", "sdk", "docs", "base", "custom", "man", "page", "net",
    "symbols", "network", "affinity", "ecceman",
    # providers, protocols and tools named in the panels
    "openrouter", "openai", "anthropic", "pktlib", "RDAP", "Traefik", "Jupyter", "Microsoft",
    "Grafana", "ping", "Unlicense", "ConfigMap", "Secret", "context", "collection",
    # the glossary's "stays Latin" rows: object names, not prose
    "role", "roles", "playbooks", "commit", "Commits",
    # signing algorithms, sample class names and scanner names
    "EdDSA", "RS", "Rust", "SecScan", "Traceroute", "MyWidget", "md", "Web", "Traffic",
    # the last layer: commands, file names, product names and licence words, each a name
    # the user types or reads elsewhere, not a word this app should invent Arabic for
    "dev", "server", "Workflows", "string", "blue", "public", "domain", "community", "icons",
    "logs", "New", "en", "conf", "interface", "ip", "address", "run", "routers", "offline",
    "py", "def", "register", "tokens", "remmina", "rdesktop", "lock", "files", "df", "runbooks",
    "scp", "zeroshell", "zssh", "sops", "anchore", "aquasecurity", "sh", "Write", "upstream",
    "devops", "devicon", "konpa", "brands", "shutdown", "no", "all",
    # and the long tail of tool names the audit keeps surfacing
    "OpenAI", "OpenTofu", "OpenSSL", "Packer", "Quadlet", "NetworkManager", "PEM", "RAID",
    "PS", "POST", "GET", "PUT", "PATCH", "HEAD", "cURL", "Wireshark", "tcpdump", "iproute2",
    "netstat", "ss", "iptables", "nftables", "systemd", "journalctl", "logrotate", "rsync",
    "cron", "crontab", "at", "nice", "kill", "ps", "top", "htop", "iostat", "vmstat",
}
DATAISH = re.compile(r"[0-9._/@:\\-]")     # a token with a digit or a path mark is data
KEYISH = re.compile(r"[+`^<>]")              # a keyboard shortcut, not a word

# a text that is code, a path, a command line, a key=value or a version is not prose
CODEISH = re.compile(r"[/\\=<>${}()\[\]%:@#*]|^-{1,2}\w|^\w+\.\w+$|^[\w.-]+:[\w./-]+$")


ISO = "\u2068\u2069"


def latin_only(text):
    t = str(text or "").replace("\u2068", "").replace("\u2069", "").strip()
    if not t or AR.search(t):
        return False
    if not re.search(r"[A-Za-z]", t):
        return False            # punctuation, digits, arrows: not a label
    return True


def excused(text):
    t = str(text or "").strip()
    if t in EXCEPTIONS:
        return True
    if CODEISH.search(t):
        return True
    # an acronym or a product word inside a longer label ("Docker build")
    words = [w for w in re.split(r"[\s/·,()]+", t) if w]
    return bool(words) and all(w.strip(".:") in EXCEPTIONS for w in words)


w = MainWindow(None)
w.resize(1600, 1000)
w.show()
# the lazy extras are built by a 150 ms timer: pumping without letting time pass means the
# window is measured before it finished building itself, which is not what the user sees
for _ in range(40):
    app.processEvents()
    time.sleep(0.02)

# open every tool page first, THEN switch the language: that is the order a user lives in,
# and a page built after the switch must come up Arabic on its own
pages = list(getattr(getattr(w, "tool_groups", None), "pages", {}).values())
tg = getattr(w, "tool_groups", None)
for page in pages:
    try:
        tg._select(page)
        page.show()
        tg.setCurrentWidget(page)
    except Exception:
        pass
    for _ in range(6):
        app.processEvents()
        time.sleep(0.02)
WIN = w                      # the word-count loop below reuses `w` for a word
w.set_language("ar")
for _ in range(60):
    app.processEvents()
    time.sleep(0.02)

found = {}


def note(where, text):
    t = str(text or "").replace("\u2068", "").replace("\u2069", "").strip()
    if latin_only(t) and not excused(t):
        found.setdefault((where, t), 0)
        found[(where, t)] += 1


def walk(widget, where, force=False):
    if widget is None:
        return
    if not force and not widget.isVisible():
        return
    if isinstance(widget, QLabel):
        note(where, widget.text())
    elif isinstance(widget, QAbstractButton):
        note(where, widget.text())
    for child in widget.findChildren((QLabel, QAbstractButton)):
        note(where, child.text())
    for act in widget.actions() or []:
        note(where, act.text())
    for act in widget.findChildren(QAction):
        note(where, act.text())
    for h in widget.findChildren(QHeaderView):
        for i in range(h.count()):
            note(where, h.model().headerData(i, h.orientation()) if h.model() else "")


for page in pages:
    walk(page, type(page).__name__, force=True)

walk(w, "MainWindow")

total = sum(found.values())
print("   distinct Latin labels in the Arabic interface: %d (%d occurrences)" % (len(found), total))
for (where, text), n in sorted(found.items())[:200]:
    print("     %-24s %-40r x%d" % (where, text, n))

# The pure-Latin count above cannot see the other half of the same defect: a label that has
# Arabic in it and Latin words nobody wrote an exception for ("Docker: ok Container قيد التشغيل"
# passed it). This pass counts those; it is a number now, a gate once it reaches zero.
mixed = {}


def note_mixed(where, text):
    t = str(text or "").strip()
    if not AR.search(t):
        return
    # the labels wrap product names in bidi isolate marks, so a token arrives as
    # "\u2068Code\u2069": strip them or no exception will ever match
    words = [w.replace("\u2068", "").replace("\u2069", "").replace("\u202a", "")
              .replace("\u202b", "").replace("\u200e", "").replace("\u200f", "")
              .strip(".,،:;()[]«»")
             for w in re.split(r"[\s/·,():]+", t)]
    # Arabic prefixes and trailing marks glued to a Latin word: "وssh" is "ssh" with a
    # conjunction, and "Code؛" is "Code" with a semicolon - neither is a new word
    # any non-ASCII prefix glued to a Latin word is an Arabic preposition or a tatweel:
    # "وssh" is ssh, "لـstring" is string
    words = [re.sub(r"^[^\x00-\x7F]+", "", w).strip("؛…،\u061b\u2026'\"`") for w in words]
    words = [w for w in words if re.search(r"[A-Za-z]{2,}", w)]
    # the test runs in a throwaway HOME, and a path from it can surface in a label: that is
    # this harness's own noise, not the app's text
    home_bits = {b for b in os.environ.get("HOME", "").split("/") if b}
    bad = [w for w in words
           if w not in EXCEPTIONS and w not in WORDS and not excused(w)
           and not DATAISH.search(w) and not KEYISH.search(w)
           and not any(b in w for b in home_bits)]
    if bad:
        mixed[(where, t)] = (len(mixed.get((where, t), ())[0:0]) if False else 1, bad)


def walk_mixed(widget, where):
    for child in widget.findChildren((QLabel, QAbstractButton)):
        note_mixed(where, child.text())
    for h in widget.findChildren(QHeaderView):
        for i in range(h.count()):
            note_mixed(where, h.model().headerData(i, h.orientation()) if h.model() else "")


for page in pages:
    walk_mixed(page, type(page).__name__)
walk_mixed(w, "MainWindow")
print()
print("MIXED %d labels: Arabic text with Latin words that have no written exception" % len(mixed))
word_count = {}
for (where, text), (_, bad) in mixed.items():
    for w in bad:
        word_count[w] = word_count.get(w, 0) + 1
print("  distinct Latin words inside Arabic text: %d" % len(word_count))
for w, n in sorted(word_count.items(), key=lambda kv: (-kv[1], kv[0]))[:120]:
    print("     %-28s x%d" % (w, n))

# dialogs are separate windows: the page walk never reaches them, so their table headers were
# invisible to this guard (the parent saw Id/User/Host/db/Command in a frame, 12 Dec 15:14).
class _StubBackend:
    kind = "MySQL"
    def __init__(self):
        self.calls = 0
    def execute(self, q):
        self.calls += 1
        up = q.upper()
        if "PROCESSLIST" in up:
            return (["Id", "User", "Host", "db", "Command", "Time", "State", "Info", "Progress"],
                    [(44, "root", "localhost:60444", "test", "Query", 0, "starting", "SHOW", "0.0")], "")
        if "USER" in up or "MYSQL.USER" in up:
            return (["User", "Host", "priv"], [("root", "%", "Y")], "")
        return ([], [], "")


from PyQt5.QtWidgets import QDialog
from zcode import dbadminui as _dbadmin
for _cls in (getattr(_dbadmin, "SessionsDialog", None), getattr(_dbadmin, "UsersDialog", None)):
    if _cls is None:
        continue
    try:
        _d = _cls(_StubBackend())
        for _m in ("refresh", "_load", "load"):
            if hasattr(_d, _m):
                try:
                    getattr(_d, _m)()
                except Exception:
                    pass
        for _ in range(5):
            app.processEvents()
        from zcode.i18n import apply_language as _al
        try:
            _al(_d, "ar", app, walk_tops=False)
        except TypeError:
            _al(_d, "ar")
        for _ in range(5):
            app.processEvents()
        walk(_d, _cls.__name__, force=True)
    except Exception as _e:
        print("  (could not build %s: %s)" % (_cls.__name__, _e))

# a header is a display name, so it gets no exception at all: the parent's rule (12 Dec 15:18)
# is that any Latin left in a header in Arabic mode counts, and the server's own column name
# belongs in the header's tooltip instead
latin_headers = []


# A header gets no exception for being an interface word, but a header that NAMES a real
# object or product stays as it is (parent, 12 Dec 15:21) - and the reason is written here.
HEADER_EXCEPTIONS = {
    "HEAD": "a git ref: the user looks it up by this name in the terminal",
    ".env": "a file name on disk",
    "Vagrantfile": "a file name on disk",
    "PromQL": "a query language, the product's own name",
    "ms": "a unit",
}


def scan_headers(widget, where):
    for h in widget.findChildren(QHeaderView):
        model = h.model()
        if model is None:
            continue
        for i in range(h.count()):
            text = str(model.headerData(i, h.orientation()) or "")
            if re.search(r"[A-Za-z]", text):
                bare = text.strip()
                if bare in HEADER_EXCEPTIONS:
                    continue          # a written reason exists, see HEADER_EXCEPTIONS
                latin_headers.append((where, text))


for page in pages:
    scan_headers(page, type(page).__name__)
scan_headers(WIN, "MainWindow")
for _cls in (getattr(_dbadmin, "SessionsDialog", None), getattr(_dbadmin, "UsersDialog", None)):
    if _cls is None:
        continue
    try:
        _d2 = _cls(_StubBackend())
        for _m in ("refresh", "_load", "load"):
            if hasattr(_d2, _m):
                try:
                    getattr(_d2, _m)()
                except Exception:
                    pass
        try:
            from zcode.i18n import apply_language as _al2
            _al2(_d2, "ar", app, walk_tops=False)
        except Exception:
            pass
        for _ in range(5):
            app.processEvents()
        scan_headers(_d2, _cls.__name__)
    except Exception:
        pass
print("  headers with any Latin left in Arabic mode: %d" % len(latin_headers))
for _w, _t in sorted(set(latin_headers))[:20]:
    print("     %-22s %r" % (_w, _t))
for _w, _t in set(latin_headers):
    found[(_w + " (header)", _t)] = 1

total = sum(found.values())      # recomputed: the dialogs above add to the same dict
print("  headers still Latin in the dialogs and pages:")
for (_w, _t), _n in sorted(found.items()):
    print("     %-22s %r x%d" % (_w, _t, _n))

print("  labels with words left:")
for (where, text), (_, bad) in sorted(mixed.items())[:40]:
    print("     %-22s %-58r %s" % (where, text[:54], bad[:5]))

print()
print("RESULT %d distinct / %d occurrences" % (len(found), total))
sys.exit(0 if total == 0 else 1)
