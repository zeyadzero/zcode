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
    words = [w for w in re.split(r"[\s/·,():]+", t) if re.search(r"[A-Za-z]{2,}", w)]
    # the test runs in a throwaway HOME, and a path from it can surface in a label: that is
    # this harness's own noise, not the app's text
    home_bits = {b for b in os.environ.get("HOME", "").split("/") if b}
    bad = [w for w in words
           if w not in EXCEPTIONS and not excused(w)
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
for w, n in sorted(word_count.items(), key=lambda kv: (-kv[1], kv[0]))[:40]:
    print("     %-28s x%d" % (w, n))

print()
print("RESULT %d distinct / %d occurrences" % (len(found), total))
sys.exit(0 if total == 0 else 1)
