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
    "Docker", "Docker Hub", "Git", "GitHub", "GitLab", "K8s", "Kubernetes", "Vagrant", "Compose",
    "Kubectl", "kubectl", "Redis", "MongoDB", "Postgres", "PostgreSQL", "MySQL", "MariaDB",
    "SQLite", "SQL Server", "Nginx", "Apache", "Traefik", "Z Code", "Z Draw", "Net Lab", "Python",
    "PyQt", "Vault", "Terraform", "Ansible", "Jenkins", "Grafana", "Prometheus", "Loki", "Helm",
    "WireGuard", "OpenSSH", "SSH", "SFTP", "FTP", "HTTP", "HTTPS", "TCP", "UDP", "DNS", "TLS",
    "SSL", "JSON", "YAML", "TOML", "XML", "CSV", "PDF", "JWT", "API", "URL", "URI", "UUID",
    "CPU", "RAM", "GPU", "MB", "GB", "KB", "ms", "UTC", "AES", "RSA", "SHA", "HMAC", "PGP",
    # commands and switches
    "ps", "Pull", "ps -a", "Ctrl K", "Enter", "Esc", "Tab",
}
# a text that is code, a path, a command line, a key=value or a version is not prose
CODEISH = re.compile(r"[/\\=<>${}()\[\]%:@#*]|^-{1,2}\w|^\w+\.\w+$|^[\w.-]+:[\w./-]+$")


def latin_only(text):
    t = str(text or "").strip()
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
for _ in range(40):
    app.processEvents()
w.set_language("ar")
for _ in range(60):
    app.processEvents()

# open every tool page so its labels are built and visible
tg = getattr(w, "tool_groups", None)
pages = list(getattr(tg, "pages", {}).values()) if tg is not None else []

found = {}


def note(where, text):
    t = str(text or "").strip()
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
    try:
        tg._select(page)
    except Exception:
        pass
    try:
        page.show()
        tg.setCurrentWidget(page)
    except Exception:
        pass
    for _ in range(10):
        app.processEvents()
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
    bad = [w for w in words if w not in EXCEPTIONS and not excused(w)]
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
for (where, text), (_, bad) in sorted(mixed.items())[:25]:
    print("     %-24s %-52r %s" % (where, text[:50], bad[:4]))

print()
print("RESULT %d distinct / %d occurrences" % (len(found), total))
sys.exit(0 if total == 0 else 1)
