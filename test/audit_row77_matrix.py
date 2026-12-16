"""Row 77 - the tab-by-tab GUI review, both languages and both theme families.

The review used to be a person looking at screenshots, so it could not say what
it had checked and could not be re-run. This measures the four things a review
is actually looking for, per (theme, language, tab):

  fit       a text does not fit the box it is drawn in, measured with the
            widget's own style metrics - not an eyeball, not a character count
  wrap      a wrapping label needs more height than it has, so its last line
            is cut
  lang      in Arabic mode a Latin-only label or button (a string that was
            never translated), or a label carrying both languages at once
  clash     pixels of the wrong family: light Qt defaults on a dark theme, or
            the reverse, which is what makes one theme look broken in the other

Usage:  xvfb-run -a python3 test/audit_row77_matrix.py <theme> <lang> [--shots]
Writes /tmp/row77_<theme>_<lang>.json and exits 0 when clean, 1 with findings.
"""
import os, sys, re, json, time, tempfile, faulthandler

faulthandler.dump_traceback_later(110, exit=True)
HOME = tempfile.mkdtemp(prefix="zc77_")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtCore import Qt, QSettings, QSize, QRect
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QToolButton,
                             QListWidget, QTreeWidget, QTableWidget, QTreeWidgetItemIterator,
                             QCheckBox, QRadioButton, QGroupBox, QComboBox, QTabBar,
                             QStyle, QStyleOptionButton, QStyleOptionGroupBox,
                             QStyleOptionToolButton, QStyleOptionTab,
                             QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit)

THEME = sys.argv[1] if len(sys.argv) > 1 else "dark"
LANG = sys.argv[2] if len(sys.argv) > 2 else "ar"
SHOTS = "--shots" in sys.argv
OUT = "/downloads/review/audit77"
if SHOTS:
    os.makedirs(OUT, exist_ok=True)

st = QSettings("Zeyad", "Z Code")
st.setValue("theme_name", THEME)
st.sync()

app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.theme import is_dark

AR = re.compile(r"[\u0600-\u06ff]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
# A label that is Latin-only in Arabic mode is a miss unless it is a name a
# translator must not touch: product names, code, units, protocols.
# One Latin word is a name far more often than it is a missed translation
# (JWT, Base64, Cron, Certbot, PNG). A phrase of two or more Latin words, or a
# common English UI noun, is the thing a review is looking for.
UI_NOUN = re.compile(
    r"^(?:save|cancel|close|open|search|copy|clear|add|delete|remove|settings|theme|language|"
    r"help|about|run|stop|start|refresh|reload|export|import|apply|reset|back|next|previous|"
    r"yes|no|edit|view|file|tools|terminal|history|plugins?|live data|sample data|new|rename)$",
    re.I)
# Data the user typed or the app read, not copy the app wrote: a JSON example,
# an image name, a domain, a package, a metric, a tool in a status line. These
# are allowed by rule rather than one by one, and the rule is written down.
CODEY = re.compile(r"[\[\]{}=$@]|://|^[\w.-]+/[\w.-]+|^[\w.-]+:[\w.-]+|^\S+\s*\([~\d]|"
                   r"^(?:file|none|auto)$", re.I)
NAMEY = re.compile(r"^[\w.-]+\s*\(.*\)$|^[\w.-]+\s+(?:[\w.-]+\s*){0,2}[·]\s")
# Written out one by one, not waved through by a pattern: each is a value the
# app displays and did not author. If one of them ever becomes copy, it comes
# off this list. The receipt for this list is the run that reports 0 in Arabic.
DATA_OK = {
    "Docker  ·  Dockerfile",                       # two file names in one label
    "ami-0123456789abcdef0",                       # an AWS machine-image id
    "geerlingguy.docker | community.general",      # ansible role names
    "example.com www.example.com",                 # a domain example
    "node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes",  # metric names
    "DELETE",                                      # an HTTP verb
    "sonar-project.properties",                    # a file name
    "trivy: -   sonar-scanner: -   vault: -",      # tool names in a status line
}
PATHLIKE = re.compile(r"^(?:/|~|\./|\.\./|[A-Za-z]:\\)")
# a command a user types, shown as an example, is code and is not translated
COMMANDY = re.compile(r"^(?:sudo|apt|apt-get|pip3?|npm|yarn|pnpm|git|docker|kubectl|helm|ssh|scp|"
                      r"systemctl|journalctl|curl|wget|make|python3?|go|rustup|cargo|chmod|chown|"
                      r"tar|gzip|unzip|mount|umount|ls|cd|cat|grep|awk|sed|find|ps|kill|df|du|"
                      r"ip|ifconfig|ping|nslookup|dig|netstat|ss|ufw|iptables|nmap)\b")
KEEP_LATIN = re.compile(
    r"^(?:Z Code|Z Terminal|Z Shell|DevOps|SQL|SQLite|PostgreSQL|MySQL|MariaDB|Redis|MongoDB|"
    r"Docker|Compose|Kubernetes|Helm|SSH|SFTP|FTP|HTTP|HTTPS|API|REST|GraphQL|JSON|YAML|TOML|XML|"
    r"CSV|PDF|DOCX|HTML|CSS|JS|TS|Go|Java|Python|Rust|Ruby|PHP|Bash|Zsh|Fish|Git|GitHub|GitLab|"
    r"Debian|Ubuntu|Fedora|Arch|AppImage|DEB|RPM|AWS|Azure|GCP|S3|EC2|IAM|Vagrant|Ansible|Terraform|"
    r"RedHat|Red Hat|Debian|Ubuntu|Fedora|Arch|Alpine|CentOS|Rocky|ZeroShell|Zeroshell|Google Cloud|VirtualBox|VMware|Hyper-V|Libvirt|KVM|QEMU|LSP|DPI|UTF-8|UUID|URL|URI|OAuth|TLS|SSL|VPN|DNS|TCP|UDP|IP|CPU|RAM|"
    r"GB|MB|KB|ms|s|min|h|OK|Cancel|sudo|root|localhost|127\.0\.0\.1)(?:\s|$|[-:/0-9])",
    re.I)

findings = []


def F(kind, where, cls, text, need=None, have=None):
    findings.append(dict(kind=kind, where=where, cls=cls, text=text,
                         need=need, have=have))
    print("FINDING %-6s %-34s %-14s %r need=%s have=%s"
          % (kind, where[:34], cls, text[:60], need, have))
    sys.stdout.flush()


def _avail(x):
    m = x.contentsMargins()
    return x.width() - m.left() - m.right() - 2 * x.frameWidth()


def _texts_of(x):
    """Every string this widget puts in front of the user.

    The first version read text() only, so a tab that was fully English in
    Arabic mode passed: the search box said "Search every command" as a
    placeholder and the filter chips were combo items, and neither is a label.
    """
    cls = x.__class__.__name__
    out = []
    # a table or a tree shows the machine's data (process names, image names),
    # not UI copy: the review is about words the app wrote, so only controls and
    # placeholders are read. This limit is written down in the register.
    if isinstance(x, (QTableWidget, QTreeWidget, QListWidget)):
        return []
    for get in ("text", "placeholderText", "title", "toolTip"):
        f = getattr(x, get, None)
        if callable(f):
            try:
                v = f()
            except Exception:
                v = None
            if isinstance(v, str) and v.strip():
                out.append((get, v))
    if isinstance(x, QComboBox):
        for i in range(x.count()):
            out.append(("item", x.itemText(i)))
    if isinstance(x, (QListWidget, QTreeWidget, QTableWidget)):
        if isinstance(x, QListWidget):
            for i in range(min(x.count(), 200)):
                out.append(("item", x.item(i).text()))
        elif isinstance(x, QTreeWidget):
            it = QTreeWidgetItemIterator(x)
            n = 0
            while it.value() and n < 200:
                for c in range(it.value().columnCount()):
                    out.append(("item", it.value().text(c)))
                it += 1
                n += 1
        else:
            for r in range(min(x.rowCount(), 60)):
                for c in range(min(x.columnCount(), 8)):
                    it = x.item(r, c)
                    if it is not None:
                        out.append(("item", it.text()))
    return out


def check_text(where, x, visible=True):
    cls = x.__class__.__name__
    for field, t in _texts_of(x):
        _check_one(where, x, cls, t, field, visible)


def _check_one(where, x, cls, t, field="text", visible=True):
    if not isinstance(t, str) or not t.strip():
        return
    fm = x.fontMetrics()
    # --- the wrong language -------------------------------------------------
    if LANG == "ar" and field != "toolTip":
        if True:
            plain = t.strip()
            words = [x for x in re.split(r"[\s\u00b7\u2014\-]+", plain) if x]
            latin = [x for x in words if LATIN_WORD.search(x)]
            phrase = len(latin) >= 2 and len(latin) >= len(words) - 1
            if (not AR.search(plain) and latin and not PATHLIKE.match(plain)
                    and not KEEP_LATIN.match(plain) and not COMMANDY.match(plain)
                    and not CODEY.search(plain) and not NAMEY.match(plain)
                    and plain not in DATA_OK
                    and plain.replace("\u2068", "").replace("\u2069", "").strip() not in DATA_OK
                    and (phrase or UI_NOUN.match(plain))):
                F("lang", where, cls, plain)
        if " | " in t and AR.search(t) and LATIN_WORD.search(t.split(" | ")[0]) \
                and field == "text":
            F("both", where, cls, t)
    # --- does it fit --------------------------------------------------------
    # The widget's own sizeHint is what its style says it needs. A layout that
    # gives it less than that is the layout squeezing text out of it. Doing the
    # arithmetic on the rect instead counted every stylesheet padding as missing
    # room and reported every pill in the app as clipped.
    if field not in ("text",) or not visible:
        return
    if isinstance(x, (QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit)):
        # a text box scrolls its content; a narrow box is a design choice, not a
        # clipped label, and its sizeHint is a fixed default that says nothing
        return
    if cls == "QLabel" and x.wordWrap():
        need = x.heightForWidth(x.width())
        if need > x.height() + 1:
            F("wrap", where, cls, t, need, x.height())
    else:
        need = x.sizeHint().width()
        if need > x.width() + 1:
            F("fit", where, cls, t, need, x.width())


def check_tabbar(where, bar):
    fm = bar.fontMetrics()
    for i in range(bar.count()):
        t = bar.tabText(i)
        if not t.strip():
            F("fit", where + "/tab", "QTabBar", "(a tab with no label at all)", 1, 0)
            continue
        # initStyleOption is protected and this bar was built in C++, so ask the
        # style for the padding it adds instead of for the whole tab rect
        opt = QStyleOptionTab()
        opt.text = t
        opt.shape = bar.shape()
        opt.rect = bar.tabRect(i)
        hspace = bar.style().pixelMetric(QStyle.PM_TabBarTabHSpace, opt, bar)
        need = fm.horizontalAdvance(t) + hspace
        have = bar.tabRect(i).width()
        if need > have + 1:
            F("fit", where + "/tab", "QTabBar", t, need, have)
        if LANG == "ar" and not AR.search(t) and not KEEP_LATIN.match(t.strip()):
            if len([x for x in re.split(r"[\s\u00b7\u2014\-]+", t) if LATIN_WORD.search(x)]) >= 2 \
                    or UI_NOUN.match(t.strip()):
                F("lang", where + "/tab", "QTabBar", t)


def scan(where, root):
    for x in [root] + root.findChildren(QWidget):
        # the language rule reads the whole tree, not just what is on screen: a
        # search box that says "Search every command" in Arabic mode is a miss
        # whether or not the row happens to be visible when the walk runs. Fit
        # and clash still need a laid-out, visible widget.
        check_text(where, x, visible=x.isVisible())
        if isinstance(x, QTabBar):
            check_tabbar(where, x)


def clash_fraction(img):
    """Pixels of the opposite family: light on a dark theme, or dark on a light."""
    dark = is_dark(THEME)
    n = bad = 0
    for y in range(0, img.height(), 4):
        for x in range(0, img.width(), 4):
            c = img.pixelColor(x, y)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            n += 1
            if (dark and lum > 200) or ((not dark) and lum < 60):
                bad += 1
    return bad / max(n, 1)


w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.resize(1500, 950)
w.show()
w.set_language(LANG)


def settle(tabs, seconds=6.0):
    """Let the language rebuild finish before reading anything.

    set_language re-creates the tool tabs; a read taken while that is running
    sees tabs whose text is still empty and pages that are still blank, which
    is a measurement of the rebuild, not of the GUI.
    """
    t0 = time.time()
    last = None
    stable = 0
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.05)
        now = (tabs.count(), tuple(tabs.tabText(i) for i in range(tabs.count())))
        if now == last:
            stable += 1
            # plugins add their tabs asynchronously, so a bar that has looked
            # the same for a fifth of a second is not settled yet: a tab added
            # after this returns is read while it still has no label.
            if stable >= 10 and time.time() - t0 > 2.0:
                return True
        else:
            stable = 0
            last = now
    return False


for _ in range(10):
    app.processEvents()

w.tools_dock.show()
w.terminal_dock.show()
for _ in range(5):
    app.processEvents()

assert settle(w.tools_tabs), "the tools tab bar never stopped rebuilding"
assert settle(w.bottom_tabs), "the bottom tab bar never stopped rebuilding"
combos = [("tools", w.tools_tabs), ("bottom", w.bottom_tabs)]
for label, tabs in combos:
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        for _ in range(4):
            app.processEvents()
            time.sleep(0.01)
        where = "%s[%d]:%s" % (label, i, tabs.tabText(i))
        _cw = tabs.currentWidget()
        print("VISIT %-28s widgets=%d" % (where[:28], 0 if _cw is None else len(_cw.findChildren(QWidget))))
        sys.stdout.flush()
        if _cw is not None:
            scan(where, _cw)
        wid = tabs.currentWidget()
        tl = wid.mapTo(w, wid.rect().topLeft())
        frac = clash_fraction(w.grab().copy(QRect(tl, wid.size())).toImage())
        if frac > 0.08:
            # the pair was printed backwards (need=<measured percent> have=8, with 8 a constant),
            # which read as "have 8 pixels, need 84" and made every finding look like a broken
            # measurement: the real reading is "measured <pct>% against a threshold of 8%"
            F("clash", where, "window", "%.0f%% opposite-family pixels (threshold 8%%)" % (frac * 100),
              need=8, have=int(frac * 100))
        if SHOTS:
            safe = re.sub(r"[^A-Za-z0-9]+", "_", tabs.tabText(i))[:40] or "tab%d" % i
            w.grab().save("%s/%s_%s_%s_%s.png"
                          % (OUT, label, i, safe, LANG + "-" + re.sub(r"\W+", "", THEME)))

json.dump(dict(theme=THEME, lang=LANG, findings=findings),
          open("/tmp/row77_%s_%s.json" % (re.sub(r"\W+", "", THEME), LANG), "w"),
          ensure_ascii=False, indent=1)
kinds = {}
for f in findings:
    kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
print("RESULT theme=%s lang=%s findings=%d %s" % (THEME, LANG, len(findings), kinds))
sys.stdout.flush()
os._exit(0 if not findings else 1)
