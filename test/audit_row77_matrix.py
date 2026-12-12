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
                             QCheckBox, QRadioButton, QGroupBox, QComboBox, QTabBar,
                             QStyle, QStyleOptionButton, QStyleOptionGroupBox,
                             QStyleOptionToolButton, QStyleOptionTab,
                             QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit)

THEME = sys.argv[1]
LANG = sys.argv[2]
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
    r"ZeroShell|Zeroshell|Google Cloud|VirtualBox|VMware|Hyper-V|Libvirt|KVM|QEMU|LSP|DPI|UTF-8|UUID|URL|URI|OAuth|TLS|SSL|VPN|DNS|TCP|UDP|IP|CPU|RAM|"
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


def check_text(where, x):
    cls = x.__class__.__name__
    try:
        t = x.text()
    except Exception:
        return
    if not isinstance(t, str) or not t.strip():
        return
    fm = x.fontMetrics()
    # --- the wrong language -------------------------------------------------
    if LANG == "ar":
        if cls in ("QLabel", "QPushButton", "QToolButton", "QCheckBox", "QRadioButton", "QGroupBox"):
            plain = t.strip()
            words = [x for x in re.split(r"[\s\u00b7\u2014\-]+", plain) if x]
            latin = [x for x in words if LATIN_WORD.search(x)]
            phrase = len(latin) >= 2 and len(latin) >= len(words) - 1
            if (not AR.search(plain) and latin and not PATHLIKE.match(plain)
                    and not KEEP_LATIN.match(plain) and not COMMANDY.match(plain)
                    and (phrase or UI_NOUN.match(plain))):
                F("lang", where, cls, plain)
        if " | " in t and AR.search(t) and LATIN_WORD.search(t.split(" | ")[0]) \
                and cls in ("QLabel", "QPushButton", "QToolButton", "QCheckBox", "QGroupBox"):
            F("both", where, cls, t)
    # --- does it fit --------------------------------------------------------
    # The widget's own sizeHint is what its style says it needs. A layout that
    # gives it less than that is the layout squeezing text out of it. Doing the
    # arithmetic on the rect instead counted every stylesheet padding as missing
    # room and reported every pill in the app as clipped.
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
        if not x.isVisible():
            continue
        check_text(where, x)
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
            F("clash", where, "window", "%.0f%% opposite-family pixels" % (frac * 100), int(frac * 100), 8)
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
