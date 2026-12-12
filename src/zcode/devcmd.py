"""Command: the Zeyad DevOps Command (2.0.1) builder as a Z Code tool.

27 tools, 1,341 commands, 89 file templates. Pick a command, fill the
variables, tick the options, watch the colored command, then copy it or run it
in the Z Code terminal.

One UI language at a time: every label comes from the current language only
(no "EN | AR" pairs, nothing doubled). The layout mirrors in Arabic.
"""
import json
import os
import re

from PyQt5.QtCore import Qt, QSettings, QTimer, QEvent
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QKeySequence
from PyQt5.QtWidgets import (QAbstractScrollArea, QCompleter, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
                             QComboBox, QListWidget, QListWidgetItem, QScrollArea, QFrame,
                             QSplitter, QCheckBox, QPlainTextEdit, QGridLayout, QFileDialog,
                             QMessageBox, QApplication, QSizePolicy, QShortcut, QTabWidget, QTabBar,
                             QInputDialog)

from . import devcmd_engine as E
from .hint import need, say
from .i18n import current_lang
from . import confirm

_UI = None

# own glyphs (no emoji font needed, same look on every machine)
G_HOME = "\u25c6"      # ◆
G_FAV = "\u2605"       # ★
G_GEN = "\u25a3"       # ▓
G_TOOL = "\u25c8"      # ◈
G_RUN = "\u25b6"       # ▶
G_OPT = "\u2699"       # ⚙
G_TERM = "\u2328"      # ⌨
G_CHECK = "\u2713"     # ✓
G_X = "\u2715"         # ✕
G_DOT = "\u25cf"       # ●
G_CHEV = "\u25b8"      # ▸
G_EXT = "\u2197"       # ↗
G_STOP = "\u25a0"      # ■
G_KILL = "\u26a0"      # ⚠
G_BROOM = "\u2715"
G_CLOUD = "\u2601"     # ☁

CAT_GLYPH = {"sys": "\u2699", "pkg": "\u25a4", "net": "\u21c4", "sec": "\u26bf",
             "store": "\u25a3", "vcs": "\u2442", "cont": "\u25a6", "orch": "\u2726",
             "iac": "\u25c7", "cicd": "\u21bb", "mon": "\u25d4", "cloud": "\u2601",
             "web": "\u25ce", "misc": "\u25c8"}

_SYM = re.compile(r"[^\w\s@:/().,+&%#!?=<>\[\]{}|'\"\-\.\u2013\u2014\u00b7]")


def ui():
    global _UI
    if _UI is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "devops_command_ui.json")
        with open(p, "r", encoding="utf-8") as f:
            _UI = json.load(f)
    return _UI


def _clean(s):
    """Drop symbols the app font cannot draw (emoji on a bare system)."""
    s = _SYM.sub("", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def I(key):
    """UI label in the current language only."""
    d = ui()["I"]
    v = d.get(current_lang(), d["en"]).get(key, key)
    return _clean(v) if not key.startswith("ph") else v


_AR = re.compile(r"[\u0600-\u06FF]")
_NON_AR = re.compile(r"[^\u0600-\u06FF\s]+")


def bidi(s):
    """Keep Latin names and their punctuation in reading order inside an RTL line.

    Arabic UI: every Latin/digit run is wrapped in a Unicode isolate (FSI..PDI),
    and a string with no Arabic at all is isolated whole, so ".dockerignore"
    keeps its dot on the left and "(multi-stage)" keeps its brackets in order.
    English UI: returned unchanged. Zero-width, so the stored name is untouched.
    """
    if not s or current_lang() != "ar":
        return s
    if not _AR.search(s):
        return "\u2068" + s + "\u2069"
    return _NON_AR.sub(lambda m: ("\u2068" + m.group(0) + "\u2069")
                       if re.search(r"[0-9A-Za-z]", m.group(0)) else m.group(0), s)


def split_pair(name):
    """'English|العربية' or 'English/العربية' -> (english, arabic); None when one language.

    "|" wins over "/": a template name may itself contain a slash
    ("PersistentVolume (hostPath / NFS)"), so appending " / العربية" would split
    in the wrong place. A separator only counts where the right-hand side is
    Arabic, so a plain name ("Dockerfile — Python (Flask/FastAPI)") stays whole.
    """
    if "|" in name:
        en, _sep, ar = name.partition("|")
        if _AR.search(ar):
            return en.strip(), ar.strip()
    if "/" not in name:
        return None
    for i, ch in enumerate(name):
        if ch == "/" and _AR.search(name[i + 1:]):
            return name[:i].strip(), name[i + 1:].strip()
    return None


CSS = """
#tlRoot { background: @bg; }
#tlRoot QLabel { color: @tx; }
#tlRoot QCheckBox { color: @tx; }
#tlHead { background: @sf; border-bottom: 1px solid @bd; }
QLabel#tlTitle { color: @tx; font-size: 15px; font-weight: 700; }
QLabel#tlHint { color: @mu; font-size: 12px; }
QLabel#tlSec { color: @mu; font-size: 11px; font-weight: 700; }
QLineEdit#tlInput, QComboBox#tlInput { background: @sf2; border: 1px solid @bd; border-radius: 9px;
                                       padding: 4px 9px; color: @tx; }
QLineEdit#tlInput:focus, QComboBox#tlInput:focus { border: 1px solid @ac; }
QListWidget#tlList { background: @sf; border: 1px solid @bd; border-radius: 10px; outline: 0; }
QListWidget#tlList::item { padding: 6px 8px; border-radius: 8px; margin: 1px 4px; color: @tx; }
QListWidget#tlList::item:selected { background: @acs; color: @ac2; font-weight: 600; }
QPlainTextEdit#tlPrev { background: @code; color: @cd; border: 1px solid @bd; border-radius: 10px;
                        font-family: monospace; font-size: 12px; }
QFrame#tlPanel { background: @sf; border: 1px solid @bd; border-radius: 12px; }
#tlBtn { background: @sf2; color: @tx; border: 1px solid @bd; border-radius: 8px; padding: 4px 11px; }
#tlBtn:hover { border-color: @ac; }
#tlGo { background: @ac2; color: @on_ac; border: 1px solid @ac2; border-radius: 8px;
        padding: 4px 12px; font-weight: 600; }
#tlGo:hover { background: @ac; border-color: @ac; }
QTabWidget#tlTabs::pane { border: 0; background: @bg; }
QTabWidget#tlTabs QTabBar::tab { background: @sf2; color: @mu; border: 0; padding: 6px 14px;
                                 border-radius: 9px; margin: 2px; }
QTabWidget#tlTabs QTabBar::tab:selected { background: @ac; color: @on_ac; font-weight: 600; }
"""

# 7 bundles, each a set of template indexes written into one folder
BUNDLES = [
    ("b_docker", ["0", "6", "7"]),
    ("b_k8s", ["80", "14", "21"]),
    ("b_prod", ["11", "12", "13", "21", "25", "22"]),
    ("b_ci", ["52", "86", "6"]),
    ("b_aws", ["49", "46", "48"]),
    ("b_linux", ["55", "57", "61"]),
    ("b_mon", ["69", "70", "73"]),
]


# field labels in each language (the shipped library labels are Arabic only)
LBL = {
    "name": ("Application name", "اسم التطبيق"), "port": ("Port", "المنفذ"),
    "ver": ("Version", "الإصدار"), "image": ("Image", "الصورة"),
    "dbpw": ("DB password", "كلمة مرور قاعدة البيانات"), "replicas": ("Replicas", "عدد النسخ"),
    "ns": ("Namespace", "النطاق"), "cpu": ("CPU limit", "حد المعالج"),
    "mem": ("Memory limit", "حد الذاكرة"), "host": ("Domain", "الدومين"),
    "env": ("Environment", "البيئة"), "size": ("Size", "الحجم"),
    "sched": ("Cron schedule", "الجدولة"), "repo": ("Git repository", "رابط المستودع"),
    "branch": ("Branch", "الفرع"), "path": ("Manifest path", "مسار المانيفست"),
    "pkg": ("Package", "الحزمة"), "user": ("User", "المستخدم"),
    "region": ("Region", "المنطقة"), "itype": ("Instance type", "نوع الخادم"),
    "cidr": ("CIDR range", "نطاق الشبكة"), "bucket": ("Bucket", "الخزنة"),
    "reg": ("Registry", "مستودع الصور"), "cmd": ("Run command", "أمر التشغيل"),
    "dir": ("Folder", "المجلد"),
}


def qss():
    t = theme()
    css = CSS
    for k in sorted(t, key=len, reverse=True):
        css = css.replace("@" + k, str(t[k]))
    return css


def safe_name(name):
    """File name from a template: keep the folder part, drop anything dangerous."""
    name = (name or "file").replace("\\", "/")
    while "/../" in "/" + name + "/" or name.startswith("../"):
        name = re.sub(r"(^|/)\.\.(/|$)", "/", name)
    name = name.lstrip("/")
    return name or "file"


def L(pair):
    """[en, ar] -> the current language side."""
    if not pair:
        return ""
    return pair[1] if current_lang() == "ar" else pair[0]


def plabel(key):
    pd = ui()["PD"].get(key)
    return L(pd) if pd else key.replace("_", " ")


def host_family():
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as f:
            t = f.read().lower()
        if "debian" in t or "ubuntu" in t:
            return "deb"
        if "rhel" in t or "fedora" in t or "centos" in t:
            return "rpm"
    except OSError:
        pass
    return "deb"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def theme():
    """Colours from the live Z Code theme (theme.py), so every palette works."""
    from . import theme as TH
    c = TH.ui()
    acc = QColor(c["accent"])
    accd = QColor(c["accent_dim"])
    on_ac = "#10131C" if acc.lightnessF() > 0.62 else "#FFFFFF"
    acs = "rgba(%d,%d,%d,0.16)" % (acc.red(), acc.green(), acc.blue())
    return {
        "dark": TH.is_dark(TH.current()),
        "bg": c["bg"], "sf": c["panel"], "sf2": c["panel2"],
        "bd": c["border"], "tx": c["text"], "mu": c["dim"],
        "ac": c["accent"], "ac2": c["accent_dim"], "acs": acs, "on_ac": on_ac,
        "code": c["editor_bg"], "cd": c["term_fg"],
        "p1": c["keyword"], "p2": c["cls"], "p3": "#e5484d",
        "l1": "#16a34a", "l2": "#d97706", "l3": "#dc2626",
        "hero1": "#0f766e", "hero2": "#0369a1",   # brand banner keeps its teal identity
        "termbg": c["term_bg"], "termfg": c["term_fg"],
    }


CSS = """
#dcRoot { background: @bg; }
#dcRoot QLabel { color: @tx; }
#dcRoot QCheckBox { color: @tx; }
#dcRoot QCheckBox::indicator { width: 13px; height: 13px; border: 1px solid @bd;
                              border-radius: 3px; background: @sf; }
#dcRoot QCheckBox::indicator:checked { background: @ac; border: 1px solid @ac; }
#dcHeader { background: @sf; border-bottom: 1px solid @bd; }
QLabel#dcLogo { background: @ac; color: @on_ac; border-radius: 9px; font-weight: 800;
          font-family: monospace; font-size: 12px; }
QLabel#dcBrand { font-weight: 700; font-size: 15px; color: @tx; }
#dcSearch { background: @sf2; border: 1px solid @bd; border-radius: 10px; }
#dcSearch:focus-within { border: 1px solid @ac; }
#dcQ { background: transparent; border: 0; padding: 5px 8px; color: @tx; }
QLabel#dcKbd { color: @mu; border: 1px solid @bd; border-radius: 5px; padding: 0 5px;
         background: @sf; font-family: monospace; font-size: 11px; }
#dcSeg { background: @sf2; border: 1px solid @bd; border-radius: 10px; }
#dcSeg QPushButton { background: transparent; border: 0; border-radius: 8px;
                     padding: 5px 11px; color: @mu; }
#dcSeg QPushButton:hover { color: @tx; }
#dcSeg QPushButton:checked { background: @ac; color: @on_ac; font-weight: 600; }
#dcTb, #dcSeg QComboBox { background: @sf2; border: 1px solid @bd; border-radius: 10px;
                          padding: 5px 10px; color: @tx; }
#dcTb:hover { border-color: @ac; }
#dcTb:checked { background: @ac; color: @on_ac; border-color: @ac; }
#dcNav { background: @sf; border: 0; border-right: 1px solid @bd; outline: 0; }
#dcNav::item { padding: 6px 8px; border-radius: 9px; margin: 1px 6px; color: @tx; }
#dcNav::item:hover { background: @sf2; }
#dcNav::item:selected { background: @acs; color: @ac2; font-weight: 600; }
#dcScroll { background: @bg; border: 0; }
#dcHero { border-radius: 16px; background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
          stop:0 @hero1, stop:1 @hero2); }
QLabel#dcHeroT { color: #ffffff; font-size: 22px; font-weight: 700; }
QLabel#dcHeroS { color: #eaf6f4; font-size: 13px; }
QLabel#dcPill { background: rgba(255,255,255,0.20); color: #ffffff; border-radius: 10px;
          padding: 3px 11px; font-size: 12px; }
QLabel#dcSec { font-size: 14px; font-weight: 700; color: @tx; }
#dcLine { background: @bd; max-height: 1px; min-height: 1px; }
#dcCard { background: @sf; border: 1px solid @bd; border-radius: 12px; }
#dcCard:hover { border: 1px solid @ac; }
#dcTcard { background: @sf; border: 1px solid @bd; border-radius: 14px; }
#dcTcard:hover { border: 1px solid @ac; background: @sf2; }
QLabel#dcTicon { background: @acs; color: @ac2; border-radius: 10px; font-size: 20px; }
QLabel#dcTname { font-weight: 700; color: @tx; }
QLabel#dcTdesc { color: @mu; font-size: 12px; }
QLabel#dcTcount { color: @ac2; font-size: 12px; font-weight: 600; }
QLabel#dcCode { background: @code; color: @cd; border-radius: 9px; padding: 8px 11px;
          font-family: monospace; font-size: 13px; }
#dcRun { background: @ac2; color: @on_ac; border: 1px solid @ac2; border-radius: 8px;
         padding: 3px 11px; font-weight: 600; }
#dcRun:hover { background: @ac; border-color: @ac; color: @on_ac; }
#dcBtn { background: @sf2; color: @tx; border: 1px solid @bd; border-radius: 8px;
         padding: 3px 9px; }
#dcBtn:hover { border-color: @ac; }
#dcBtn:checked { background: @acs; color: @ac2; border-color: @ac; }
#dcBtnOn { background: @sf2; color: #f59e0b; border: 1px solid #f59e0b; border-radius: 8px;
           padding: 3px 9px; }
#dcPanel { background: @sf2; border: 1px solid @bd; border-radius: 10px; }
QLabel#dcH { color: @mu; font-size: 11px; font-weight: 700; }
#dcInput { background: @sf; border: 1px solid @bd; border-radius: 8px; padding: 4px 8px;
           color: @tx; font-family: monospace; font-size: 12px; }
#dcInput:focus { border: 1px solid @ac; }
#dcMiss { background: @sf; border: 1px solid @p3; border-radius: 8px; padding: 4px 8px;
          color: @tx; font-family: monospace; font-size: 12px; }
QLabel#dcChip { background: @code; color: @p2; border-radius: 6px; padding: 1px 7px;
          font-family: monospace; font-size: 12px; }
QLabel#dcFname { color: @mu; font-size: 12px; font-family: monospace; }
#dcOut { background: @code; color: @cd; border: 1px solid @bd; border-radius: 10px;
         font-family: monospace; font-size: 13px; }
#dcTerm { background: @termbg; border-top: 2px solid @ac; }
QLabel#dcTab { background: #1b2430; color: #cbd5e1; border-radius: 7px; padding: 2px 9px;
               font-size: 12px; }
QLabel#dcTermLbl { color: #cbd5e1; font-size: 12px; }
#dcStop { background: #7f1d1d; color: #ffffff; border: 1px solid #b91c1c; border-radius: 7px;
          padding: 2px 9px; font-size: 12px; }
#dcKill { background: #450a0a; color: #ffffff; border: 1px solid #7f1d1d; border-radius: 7px;
          padding: 2px 9px; font-size: 12px; }
#dcTermBtn { background: #1b2430; color: #e2e8f0; border: 1px solid #2a3544; border-radius: 7px;
             padding: 2px 9px; font-size: 12px; }
#dcTermBtn:hover { border-color: @ac; }
#dcFlag { border-radius: 7px; }
#dcEtabs::pane { border: 0; background: @termbg; }
#dcEtabs QTabBar::tab { background: #1b2430; color: #cbd5e1; border: 0; padding: 3px 10px;
                        margin: 0 2px 0 0; border-radius: 7px 7px 0 0; font-size: 12px; }
#dcEtabs QTabBar::tab:selected { background: @ac; color: @on_ac; }
#dcEtabs QTabBar::tab:hover { color: #ffffff; }
#dcSub::pane { border: 0; background: @bg; }
#dcSub QTabBar::tab { background: @sf2; color: @mu; border: 0; padding: 6px 16px;
                      margin: 0 2px 0 0; border-radius: 8px 8px 0 0; }
#dcSub QTabBar::tab:selected { background: @ac; color: @on_ac; font-weight: 600; }
#dcSub QTabBar::tab:hover { color: @tx; }
QLabel#dcToast { background: @ac2; color: @on_ac; border-radius: 10px; padding: 3px 12px; }
QLabel#dcEmpty { color: @mu; font-size: 13px; }
QLabel#dcHint { color: @mu; font-size: 12px; }
QLabel#dcArd { color: @tx; font-size: 12px; }
QLabel#dcFard { color: @tx; font-size: 12px; }
QLabel#dcFsrc { color: @mu; font-size: 10px; }
QLabel#dcPkg { color: @mu; font-size: 11px; }
"""


def QSS(t=None):
    t = t or theme()
    css = CSS
    for k in sorted(t, key=len, reverse=True):   # @ac2 before @ac, @sf2 before @sf
        css = css.replace("@" + k, str(t[k]))
    return css


# extra rc for the in-tool terminals: colour-friendly defaults
TERM_RC = """
export CLICOLOR=1
export TERM=xterm-256color
export COLORTERM=truecolor
alias ls='ls --color=auto'
alias ll='ls -lh --color=auto'
alias la='ls -lah --color=auto'
alias grep='grep --color=auto'
alias egrep='egrep --color=auto'
alias fgrep='fgrep --color=auto'
alias diff='diff --color=auto'
alias ip='ip -color=auto'
alias dmesg='dmesg --color=auto'
export LESS='-R'
"""


class Store:
    def __init__(self):
        self.s = QSettings("Zeyad", "Z Code")

    def get(self, k, d):
        v = self.s.value("devcmd/" + k)
        if v is None:
            return d
        try:
            return json.loads(v)
        except (ValueError, TypeError):
            return d

    def set(self, k, v):
        self.s.setValue("devcmd/" + k, json.dumps(v, ensure_ascii=False))


# ---------------------------------------------------------------- small widgets
class ClickLabel(QLabel):
    def __init__(self, on_click=None, parent=None):
        super().__init__(parent)
        self.on_click = on_click
        if on_click:
            self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, ev):
        if self.on_click and ev.button() == Qt.LeftButton:
            self.on_click()
        super().mousePressEvent(ev)


class ToolCard(QFrame):
    """One card in the 4-column tool grid."""

    def __init__(self, panel, tool):
        super().__init__()
        self.p = panel
        self.t = tool
        self.setObjectName("dcTcard")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(96)
        # Row 239: a Fixed height with word-wrapped labels cut the description mid-line
        # ("archives, system info" ending in "archives, system"). The card's height now
        # follows the text it holds at the width it is given.
        _sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        _sp.setHeightForWidth(True)
        self.setSizePolicy(_sp)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 11, 12, 11)
        lay.setSpacing(2)
        ic = QLabel(CAT_GLYPH.get(tool["cat"], G_TOOL))
        ic.setObjectName("dcTicon")
        ic.setFixedSize(34, 34)
        ic.setAlignment(Qt.AlignCenter)
        lay.addWidget(ic)
        nm = QLabel(L(tool["name"]))
        nm.setObjectName("dcTname")
        nm.setWordWrap(True)
        lay.addWidget(nm)
        ds = QLabel(L(tool["desc"]))
        ds.setObjectName("dcTdesc")
        ds.setWordWrap(True)
        lay.addWidget(ds)
        n = len(tool["cmds"])
        cnt = QLabel("%d %s" % (n, I("cmds")))
        cnt.setObjectName("dcTcount")
        lay.addWidget(cnt)
        lay.addStretch(1)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        lay = self.layout()
        return lay.heightForWidth(w) if lay is not None and lay.hasHeightForWidth() else self.sizeHint().height()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.p.go("tool", self.t["id"])
        super().mousePressEvent(ev)


def ard_html(s):
    """Arabic explanation with every `backticked` run set as code."""
    out = []
    for i, part in enumerate(str(s).split("`")):
        if i % 2:
            out.append('<span style="font-family:monospace;font-size:11px;background:#2b3140">%s</span>' % esc(part))
        else:
            out.append(esc(part))
    return "".join(out)


def section(text):
    """Section header with the trailing hairline."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 12, 0, 4)
    h.setSpacing(10)
    lab = QLabel(text)
    lab.setObjectName("dcSec")
    h.addWidget(lab)
    ln = QFrame()
    ln.setObjectName("dcLine")
    h.addWidget(ln, 1)
    return w


# ---------------------------------------------------------------- main panel
class CommandPanel(QWidget):
    def __init__(self, runner=None, parent=None, term=None):
        super().__init__(parent)
        self.setObjectName("dcRoot")
        self.ide_runner = runner or (lambda text, enter: None)
        self.runner = self._run          # every card calls this: it picks the target
        self.term = term                 # callback into the IDE terminal dock
        self.store = Store()
        self.term_mode = self.store.get("term_mode", "embed")
        self.etabs = None                # in-tool terminal tabs, created on first use
        self.tools = E.load_tools()
        self.tby = {t["id"]: t for t in self.tools}
        self.cby = {c["id"]: c for t in self.tools for c in t["cmds"]}
        self.total = sum(len(t["cmds"]) for t in self.tools)
        self.tpls = E.templates()
        self.dist = self.store.get("dist", "all")
        self.lvl = int(self.store.get("lvl", 0))
        self.fav = list(self.store.get("fav", []))
        self.recent = list(self.store.get("recent", []))
        self.host = host_family()
        self.cs = {}
        self.view = ("home", None)
        self.confirm = None      # tests may set callable(text)->bool
        self.last_search_count = 0
        self.lang = current_lang()
        self._rt = QTimer(self)
        self._rt.setSingleShot(True)
        self._rt.timeout.connect(self.render)
        self.setStyleSheet(QSS())
        self._build()
        self._sync_strip()
        self._shortcuts()
        self.render()

    # ---------- chrome ----------
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        hd = QFrame()
        hd.setObjectName("dcHeader")
        # Row 241: this row was a QHBoxLayout, so its minimum width was the sum of its
        # children (929 px) and the panel could never be narrower than that -- in a 620 px
        # pane the terminal button was drawn 288 px outside the window. It now wraps.
        from .flowlayout import FlowLayout
        h = FlowLayout(hd, margin=0, spacing=9)
        h.setContentsMargins(12, 7, 12, 7)
        hd.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        hd.sizePolicy().setHeightForWidth(True)
        self.logo = QLabel("Z>_")
        self.logo.setObjectName("dcLogo")
        self.logo.setFixedSize(32, 32)
        self.logo.setAlignment(Qt.AlignCenter)
        self.logo.setLayoutDirection(Qt.LeftToRight)
        h.addWidget(self.logo)
        # a functional name, not the brand: the brand lives in About/splash/deb/footer only
        self.brand = QLabel("DevOps Commands | أوامر DevOps")
        self.brand.setObjectName("dcBrand")
        h.addWidget(self.brand)

        sw = QFrame()
        sw.setObjectName("dcSearch")
        sh = QHBoxLayout(sw)
        sh.setContentsMargins(2, 0, 4, 0)
        sh.setSpacing(4)
        self.q = QLineEdit()
        self.q.setObjectName("dcQ")
        self.q.setPlaceholderText(I("ph"))
        self.q.setClearButtonEnabled(True)
        self.q.installEventFilter(self)
        self._qt = QTimer(self)
        self._qt.setSingleShot(True)
        self._qt.setInterval(140)
        self._qt.timeout.connect(self.render)
        self.q.textChanged.connect(lambda _t: self._qt.start())
        sh.addWidget(self.q)
        kbd = QLabel("Ctrl K")
        kbd.setObjectName("dcKbd")
        kbd.setLayoutDirection(Qt.LeftToRight)
        sh.addWidget(kbd)
        h.addWidget(sw)

        seg = QFrame()
        seg.setObjectName("dcSeg")
        sg = QHBoxLayout(seg)
        sg.setContentsMargins(2, 2, 2, 2)
        sg.setSpacing(0)
        self.dist_btns = {}
        for key, label in (("all", I("all")), ("deb", "Debian"), ("rpm", "RedHat")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(self.dist == key)
            b.clicked.connect(lambda _c=False, k=key: self.set_dist(k))
            self.dist_btns[key] = b
            sg.addWidget(b)
        h.addWidget(seg)

        self.lvl_box = QComboBox()
        self.lvl_box.setObjectName("dcLvl")
        for i in range(4):
            self.lvl_box.addItem(I("lvl%d" % i))
        self.lvl_box.setCurrentIndex(self.lvl)
        self.lvl_box.currentIndexChanged.connect(self.set_lvl)
        h.addWidget(self.lvl_box)

        self.term_box = QComboBox()
        self.term_box.setObjectName("dcLvl")
        self.term_box.setToolTip(I("tmLabel"))
        for key in ("embed", "ide", "ext"):
            self.term_box.addItem(I("tm" + key.capitalize() if key != "ide" else "tmIde"), key)
        self.term_box.setCurrentIndex(max(self.term_box.findData(self.term_mode), 0))
        self.term_box.currentIndexChanged.connect(
            lambda _i: self.set_term_mode(self.term_box.currentData()))
        h.addWidget(self.term_box)
        self.term_btn = QPushButton(G_TERM + " " + I("term"))
        self.term_btn.setObjectName("dcTb")
        self.term_btn.setCheckable(True)
        self.term_btn.clicked.connect(lambda: self._term("toggle"))
        h.addWidget(self.term_btn)
        lay.addWidget(hd)

        sp = QSplitter(Qt.Horizontal)
        sp.setChildrenCollapsible(False)
        self.nav = QListWidget()
        self.nav.setObjectName("dcNav")
        self.nav.setMaximumWidth(270)
        self.nav.setMinimumWidth(190)
        self.nav.setFrameShape(QFrame.NoFrame)
        self.nav.setTextElideMode(Qt.ElideRight)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.itemClicked.connect(self._nav_click)
        sp.addWidget(self.nav)
        self.scroll = QScrollArea()
        self.scroll.viewport().installEventFilter(self)   # row 242: the grid follows this width
        self.scroll.setObjectName("dcScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        sp.addWidget(self.scroll)
        sp.setStretchFactor(1, 1)
        sp.setSizes([240, 900])

        # Command tab holds two sub-tabs: the commands + file generator, and the
        # template library (its own Templates / Bundles tabs).
        self.subtabs = QTabWidget()
        self.subtabs.setObjectName("dcSub")
        self.subtabs._i18n_skip = True   # set_lang owns these two labels
        self.subtabs.addTab(sp, I("subCmd"))
        from .tpllib import TemplateLibrary
        self.tpl_lib = TemplateLibrary()
        self.subtabs.addTab(self.tpl_lib, I("subTpl"))
        lay.addWidget(self.subtabs, 1)

        self.embox = QFrame()
        self.embox.setObjectName("dcTerm")
        self.embox.setMinimumHeight(200)
        self.embox.setMaximumHeight(300)
        self.embox.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        ev = QVBoxLayout(self.embox)
        ev.setContentsMargins(8, 6, 8, 6)
        self.emb_hint = QLabel(I("tmHint"))
        self.emb_hint.setObjectName("dcTermLbl")
        self.emb_hint.setWordWrap(True)
        ev.addWidget(self.emb_hint)
        self.embox.setVisible(False)
        lay.addWidget(self.embox, 0)
        tb = QFrame()
        tb.setObjectName("dcTerm")
        th = QHBoxLayout(tb)
        th.setContentsMargins(10, 5, 10, 5)
        th.setSpacing(6)
        self.tab_lbl = QLabel("bash")
        self.tab_lbl.setObjectName("dcTab")
        self.tab_lbl.setLayoutDirection(Qt.LeftToRight)
        th.addWidget(self.tab_lbl)
        self.new_btn = QPushButton("+")
        self.new_btn.setObjectName("dcTermBtn")
        self.new_btn.setFixedWidth(34)
        self.new_btn.setToolTip(I("newTab"))
        self.new_btn.clicked.connect(lambda: self.new_etab())
        th.addWidget(self.new_btn)
        th.addStretch(1)
        self.strip = {}
        for key, obj in (("stop", "dcStop"), ("kill", "dcKill")):
            b = QPushButton(I(key))
            b.setObjectName(obj)
            b.clicked.connect(lambda _c=False, k=key: self._term(k))
            self.strip[key] = b
            th.addWidget(b)
        for key in ("clear", "ext"):
            b = QPushButton(I(key))
            b.setObjectName("dcTermBtn")
            b.clicked.connect(lambda _c=False, k=key: self._term(k))
            self.strip[key] = b
            th.addWidget(b)
        b = QPushButton(G_X)
        b.setObjectName("dcTermBtn")
        b.setFixedWidth(34)
        b.clicked.connect(lambda: self._term("hide"))
        th.addWidget(b)
        self.tb = tb
        lay.addWidget(tb)

        self.toast = QLabel("")
        self.toast.setObjectName("dcToast")
        self.toast.setVisible(False)
        tw = QHBoxLayout()
        tw.setContentsMargins(12, 4, 12, 6)
        tw.addWidget(self.toast)
        tw.addStretch(1)
        lay.addLayout(tw)
        self._tt = QTimer(self)
        self._tt.setSingleShot(True)
        self._tt.timeout.connect(lambda: self.toast.setVisible(False))

    def shutdown(self):
        """Stop every in-tool terminal tab (called when the app closes)."""
        if getattr(self, "etabs", None) is not None:
            for i in range(self.etabs.count()):
                w = self.etabs.widget(i)
                try:
                    w.shutdown()
                except Exception:
                    pass
            self.etabs = None

    def refresh_theme(self):
        """Called by MainWindow.apply_theme on every theme switch."""
        self.setStyleSheet(QSS())
        if getattr(self, "etabs", None) is not None:
            from . import theme as TH
            for i in range(self.etabs.count()):
                w = self.etabs.widget(i)
                try:
                    w.set_colors(TH.current())
                except Exception:
                    pass
        self._rt.start(120)

    def _shortcuts(self):
        sc = QShortcut(QKeySequence("Ctrl+K"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self.focus_search)
        sc2 = QShortcut(QKeySequence("Ctrl+`"), self)
        sc2.setContext(Qt.WidgetWithChildrenShortcut)
        sc2.activated.connect(lambda: self._term("toggle"))

    def eventFilter(self, obj, ev):
        # the column count has to follow the width of the pane that actually shows the page,
        # and that pane resizes without the panel itself being resized -- watching the panel
        # alone left a wide window showing one column per row
        # getattr with a default does not help here: QWidget has a method called scroll, so a
        # panel that has not built its scroll area yet answers with the method and the call
        # below raises -- inside an event filter, where PyQt prints it and carries on, so the
        # reflow was silently dead. Ask what the attribute is, not whether it exists.
        _sc = getattr(self, "scroll", None)
        if isinstance(_sc, QAbstractScrollArea) and obj is _sc.viewport() \
                and ev.type() == ev.Resize:
            if getattr(self, "_relayout_timer", None) is not None and \
                    self.grid_cols() != getattr(self, "_built_cols", None):
                self._relayout_timer.start()
        if obj is self.q and ev.type() == ev.KeyPress and ev.key() == Qt.Key_Escape:
            self.q.clear()
            self.render()
            return True
        return super().eventFilter(obj, ev)

    def focus_search(self):
        self.q.setFocus()
        self.q.selectAll()

    def ensure_embed(self):
        """Create the in-tool terminal area on first use (it lives in this panel, so detaching keeps it)."""
        if getattr(self, "etabs", None) is None:
            self.etabs = QTabWidget()
            self.etabs.setObjectName("dcEtabs")
            self.etabs.setTabsClosable(True)
            self.etabs.setMovable(True)
            self.etabs.setDocumentMode(True)
            self.etabs.tabCloseRequested.connect(self.close_etab)
            self.etabs.tabBar().tabBarDoubleClicked.connect(self.rename_etab)
            self.etabs.currentChanged.connect(lambda _i: self._sync_strip())
            self.embox.layout().addWidget(self.etabs, 1)
            self.emb_hint.hide()
            self.new_etab()
        self.embox.setVisible(True)
        return self.etabs

    def new_etab(self, name=None):
        from .terminal import PtyTerminal, BASH_RC
        from . import theme as TH
        if getattr(self, "etabs", None) is None:
            self.ensure_embed()
            return self.etabs.currentWidget() if self.etabs is not None else None
        t = PtyTerminal(os.path.expanduser("~"), theme=TH.current(), parent=self.etabs)
        # coloured prompt + colour-aware tools: ls/grep/diff/ip paint only on a real tty,
        # and TERM/COLORTERM are already xterm-256color / truecolor
        t.spawn_shell(rc_content=(BASH_RC + TERM_RC).replace("@@BANNER@@", "Command tab"), force=True)
        idx = self.etabs.addTab(t, name or ("bash %d" % (self.etabs.count() + 1)))
        self.etabs.setCurrentIndex(idx)
        t.view.setFocus()
        self._sync_strip()
        return t

    def close_etab(self, i):
        if self.etabs.count() <= 1:
            t = self.etabs.currentWidget()
            if t is not None:
                t.restart_shell()
            return
        w = self.etabs.widget(i)
        try:
            w.shutdown()
        except Exception:
            pass
        self.etabs.removeTab(i)
        w.deleteLater()
        self._sync_strip()

    def rename_etab(self, i):
        if i < 0:
            return
        name, ok = QInputDialog.getText(self, I("term"), I("renameTab"), text=self.etabs.tabText(i))
        if ok and name.strip():
            self.etabs.setTabText(i, name.strip())
            self._sync_strip()

    def cur_etab(self):
        return self.etabs.currentWidget() if getattr(self, "etabs", None) is not None else None

    def set_term_mode(self, mode, save=True):
        self.term_mode = mode if mode in ("embed", "ide", "ext") else "embed"
        if save:
            self.store.set("term_mode", self.term_mode)
        i = self.term_box.findData(self.term_mode)
        if i >= 0 and i != self.term_box.currentIndex():
            self.term_box.blockSignals(True)
            self.term_box.setCurrentIndex(i)
            self.term_box.blockSignals(False)
        if self.term_mode == "embed":
            if getattr(self, "etabs", None) is not None:
                self.embox.setVisible(True)
        else:
            self.embox.setVisible(False)
        self._sync_strip()

    def _sync_strip(self):
        m = self.term_mode
        if m == "embed" and getattr(self, "etabs", None) is not None:
            i = self.etabs.currentIndex()
            self.tab_lbl.setText(self.etabs.tabText(i) if i >= 0 else "bash")
        else:
            self.tab_lbl.setText({"ide": "bash 1", "ext": "ext"}.get(m, "bash"))
        if m == "ext":
            self.strip["stop"].setVisible(False)
            self.strip["kill"].setVisible(False)
            self.strip["clear"].setVisible(False)
            self.strip["ext"].setVisible(False)
        else:
            self.strip["stop"].setVisible(True)
            self.strip["kill"].setVisible(True)
            self.strip["clear"].setVisible(True)
            self.strip["ext"].setVisible(m == "ide")

    def _run(self, text, enter):
        """Run a command where the user chose: inside the tool, the IDE terminal, or an OS window."""
        m = self.term_mode
        if m == "ext":
            ok = False
            try:
                from .pinning import launch_external
                ok = launch_external(["bash", "-lc", text])
            except Exception:
                ok = False
            if ok:
                return
            self.say(I("tmNoExt"), raw=True)
            m = "ide"
        if m == "ide":
            if self.term is not None:
                self.term("run", text, enter)
            else:
                self.ide_runner(text, enter)
            return
        self.ensure_embed()
        t = self.cur_etab()
        if t is None:
            return
        if enter:
            t.run_command(text)
        else:
            t.write(text.encode("utf-8"))
        t.view.setFocus()

    def _term(self, action):
        if self.term_mode == "embed" or self.term is None:
            if action == "toggle":
                if self.embox.isVisible():
                    self.embox.setVisible(False)
                else:
                    self.ensure_embed()
                return
            if action == "hide":
                self.embox.setVisible(False)
                return
            t = self.cur_etab()
            if t is None:
                self.say("No terminal tab is open. | لا يوجد تبويب طرفية مفتوح.", raw=True)
                return
            if action == "clear":
                t.clear()
            elif action == "stop":
                t.write(b"\x03")
            elif action == "kill":
                t.restart_shell()
            return
        self.term(action)

    def say(self, key_or_text, raw=False):
        txt = key_or_text if raw else I(key_or_text)
        self.toast.setText(txt)
        self.toast.setVisible(True)
        self._tt.start(2400)

    # ---------- language ----------
    def showEvent(self, ev):
        super().showEvent(ev)
        # a panel built before the app applied its language keeps the labels it
        # was born with; re-apply on every show so it cannot stay in the other one
        try:
            from .i18n import current_lang
            if getattr(self, "lang", None) != current_lang():
                self.set_lang(current_lang())
        except Exception:
            pass

    def _i18n_retranslate(self, lang):
        # the app-wide language walk calls this on the widgets it reaches; the
        # panel had set_lang but no hook under this name, so the walk skipped it
        # and an Arabic tab kept "Search every command" and "Inside the tool"
        self.set_lang(lang)

    def set_lang(self, lang):
        from . import i18n
        i18n._CURRENT = lang
        self.lang = lang
        self.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        self.brand.setText("أوامر DevOps" if lang == "ar" else "DevOps Commands")
        self.q.setPlaceholderText(I("ph"))
        self.q.setLayoutDirection(Qt.LeftToRight)
        self.dist_btns["all"].setText(I("all"))
        self.lvl_box.blockSignals(True)
        for i in range(4):
            self.lvl_box.setItemText(i, I("lvl%d" % i))
        self.lvl_box.blockSignals(False)
        # the "where does it run" combo and the terminal button were built once in
        # whatever language was current at import, and set_lang never touched them,
        # so an Arabic Command tab showed "Inside the tool / IDE terminal / Terminal"
        self.term_box.blockSignals(True)
        for i, key in enumerate(("embed", "ide", "ext")):
            self.term_box.setItemText(i, I("tm" + key.capitalize() if key != "ide" else "tmIde"))
        self.term_box.blockSignals(False)
        self.term_box.setToolTip(I("tmLabel"))
        self.term_btn.setText(G_TERM + " " + I("term"))
        self.new_btn.setToolTip(I("newTab"))
        self.lvl_box._i18n_items = None
        self.term_btn.setText(G_TERM + " " + I("term"))
        for i, key in enumerate(("embed", "ide", "ext")):
            self.term_box.setItemText(i, I("tm" + key.capitalize() if key != "ide" else "tmIde"))
        self.term_box.setToolTip(I("tmLabel"))
        self.emb_hint.setText(I("tmHint"))
        st = getattr(self, "subtabs", None)
        if st is not None:
            st.setTabText(0, I("subCmd"))
            st.setTabText(1, I("subTpl"))
        tl = getattr(self, "tpl_lib", None)
        if tl is not None and hasattr(tl, "set_lang"):
            tl.set_lang(lang)
        for k, b in getattr(self, "strip", {}).items():
            b.setText(I(k))
        self.setStyleSheet(QSS())
        self.render()

    # ---------- filters ----------
    def set_dist(self, k):
        self.dist = k
        self.store.set("dist", k)
        for kk, b in self.dist_btns.items():
            b.setChecked(kk == k)
        if self.view[0] == "tool" and not self.vis_tool(self.tby[self.view[1]]):
            self.view = ("home", None)
        self.render()

    def set_lvl(self, i):
        self.lvl = i
        self.store.set("lvl", i)
        self.render()

    def vis_tool(self, t):
        return self.dist == "all" or t["distro"] == "all" or t["distro"] == self.dist

    def vis_cmd(self, c):
        return not self.lvl or c["lvl"] == self.lvl

    def go(self, kind, ident=None):
        self.view = (kind, ident)
        self.q.blockSignals(True)
        self.q.clear()
        self.q.blockSignals(False)
        self.render()

    def _nav_click(self, it):
        d = it.data(Qt.UserRole)
        if d:
            self.go(d[0], d[1])

    # ---------- nav ----------
    def render_nav(self):
        self.nav.clear()
        self.nav._i18n_items = None

        def add(text, data, count=None, head=False):
            label = ("  %s" % text) if not head else ("  " + text.upper())
            if count is not None:
                label += "    %s" % count
            it = QListWidgetItem(label)
            if data:
                it.setData(Qt.UserRole, data)
            else:
                it.setFlags(Qt.NoItemFlags)
            if head:
                f = it.font()
                f.setBold(True)
                f.setPointSizeF(max(f.pointSizeF() * 0.85, 7.0))
                it.setFont(f)
                it.setForeground(QColor(theme()["mu"]))
            self.nav.addItem(it)
            if data and self.view[1] == data[1] and data[0] == self.view[0]:
                self.nav.setCurrentItem(it)

        add(G_HOME + "  " + I("home"), ("home", None))
        add(G_FAV + "  " + I("fav"), ("fav", None), len(self.fav) or None)
        add(G_GEN + "  " + I("gen"), ("gen", None), len(self.tpls))
        for cid, cn in ui()["CATS"]:
            lst = [t for t in self.tools if t["cat"] == cid and self.vis_tool(t)]
            if not lst:
                continue
            add(L(cn), None, head=True)
            for t in lst:
                cnt = ("DEB" if t["distro"] == "deb" else "RPM") if (t["distro"] != "all" and self.dist == "all") \
                    else len(t["cmds"])
                add(CAT_GLYPH.get(t["cat"], G_TOOL) + "  " + L(t["name"]), ("tool", t["id"]), cnt)
                self.nav.item(self.nav.count() - 1).setToolTip(L(t["desc"]))

    # ---------- render ----------
    CARD_MIN = 175   # a tool card's own minimum width, measured on the real card
    GRID_MARGIN = 40  # page margins either side of the grid

    def grid_cols(self):
        """How many tool cards fit side by side: never more than four, never fewer than one.

        The count is the number of columns whose own minimum widths actually fit the
        viewport -- dividing the width by the card width alone still overflowed, because
        the spacing and the page margins were not in the sum.
        """
        try:
            avail = self.scroll.viewport().width() - self.GRID_MARGIN
        except Exception:
            return 4
        if avail <= 0:
            return 4
        for cols in (4, 3, 2):
            if cols * self.CARD_MIN + (cols - 1) * 10 <= avail:
                return cols
        return 1

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        # a column count that follows the width only helps if the page is rebuilt when the
        # width changes; without this the grid keeps the count it was built with
        if getattr(self, "_relayout_timer", None) is None:
            self._relayout_timer = QTimer(self)
            self._relayout_timer.setSingleShot(True)
            self._relayout_timer.setInterval(120)
            self._relayout_timer.timeout.connect(self._relayout_cards)
        if self.grid_cols() != getattr(self, "_built_cols", None):
            self._relayout_timer.start()

    def _relayout_cards(self):
        cols = self.grid_cols()
        if cols != getattr(self, "_built_cols", None):
            self.render()

    def render(self):
        self.render_nav()
        q = self.q.text().strip()
        if q:
            w = self.search_view(q)
        elif self.view[0] == "tool" and self.view[1] in self.tby:
            w = self.tool_view(self.tby[self.view[1]])
        elif self.view[0] == "fav":
            w = self.fav_view()
        elif self.view[0] == "gen":
            w = self.gen_view()
        else:
            w = self.home_view()
        old = self.scroll.takeWidget()
        self.scroll.setWidget(w)
        if old is not None:
            old.deleteLater()
        self.scroll.verticalScrollBar().setValue(0)

    # ---------- views ----------
    def _page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(18, 14, 18, 26)
        lay.setSpacing(8)
        return w, lay

    def _pill_row(self, stats):
        # Row 242: three pills in a QHBoxLayout made the hero's minimum 377 px, and the
        # hero's minimum is the page's minimum -- so in a 366 px viewport the whole page
        # scrolled sideways. The pills wrap instead.
        from .flowlayout import FlowLayout
        row = QWidget()
        h = FlowLayout(row, margin=0, spacing=8)
        row.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        row.sizePolicy().setHeightForWidth(True)
        for s in stats:
            p = QLabel(s)
            p.setObjectName("dcPill")
            h.addWidget(p)
        return row

    def home_view(self):
        w, lay = self._page()
        hero = QFrame()
        hero.setObjectName("dcHero")
        hv = QVBoxLayout(hero)
        hv.setContentsMargins(22, 18, 22, 18)
        hv.setSpacing(4)
        t = QLabel(I("hello"))
        t.setObjectName("dcHeroT")
        t.setWordWrap(True)
        hv.addWidget(t)
        s = QLabel(I("sub"))
        s.setObjectName("dcHeroS")
        s.setWordWrap(True)
        hv.addWidget(s)
        hv.addSpacing(6)
        hv.addWidget(self._pill_row([
            "%d %s" % (len(self.tools), I("tools")),
            "%d %s" % (self.total, I("cmds")),
            "%d %s" % (len(self.tpls), I("tpls")),
        ]))
        lay.addWidget(hero)

        if self.recent:
            lay.addWidget(section(I("recent")))
            for r in self.recent[:6]:
                lay.addWidget(self._cmd_line(r["text"]))

        lay.addWidget(section(I("tools_h")))
        # Row 242: the grid was four fixed columns, so in a 366 px viewport the third and
        # fourth cards were drawn at x 283 and 409 -- outside the pane, reachable only by
        # dragging a horizontal scrollbar. The column count now follows the width.
        grid = QGridLayout()
        grid.setSpacing(10)
        cols = self.grid_cols()
        self._built_cols = cols
        i = 0
        for t2 in self.tools:
            if not self.vis_tool(t2):
                continue
            grid.addWidget(ToolCard(self, t2), i // cols, i % cols)
            i += 1
        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    def _cmd_line(self, text):
        box = QFrame()
        box.setObjectName("dcCard")
        h = QHBoxLayout(box)
        h.setContentsMargins(8, 6, 8, 6)
        h.setSpacing(6)
        code = QLabel(text)
        code.setObjectName("dcCode")
        code.setTextFormat(Qt.PlainText)
        code.setLayoutDirection(Qt.LeftToRight)
        code.setWordWrap(True)
        code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        h.addWidget(code, 1)
        rb = QPushButton(G_RUN + " " + I("run"))
        rb.setObjectName("dcRun")
        rb.clicked.connect(lambda _c=False, x=text: self.execute_plain(x))
        h.addWidget(rb)
        cp = QPushButton(I("copy"))
        cp.setObjectName("dcBtn")
        cp.clicked.connect(lambda _c=False, x=text: self.copy(x))
        h.addWidget(cp)
        return box

    def _tool_head(self, t):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 2)
        h.setSpacing(10)
        ic = QLabel(CAT_GLYPH.get(t["cat"], G_TOOL))
        ic.setObjectName("dcTicon")
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignCenter)
        h.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(1)
        nm = QLabel(L(t["name"]))
        nm.setObjectName("dcHeroT")
        f = nm.font()
        f.setPointSizeF(f.pointSizeF() * 1.15)
        f.setBold(True)
        nm.setFont(f)
        nm.setStyleSheet("color:%s" % theme()["tx"])
        col.addWidget(nm)
        ds = QLabel(L(t["desc"]))
        ds.setObjectName("dcHint")
        ds.setWordWrap(True)
        col.addWidget(ds)
        h.addLayout(col, 1)
        return box

    def tool_view(self, t):
        w, lay = self._page()
        lay.addWidget(self._tool_head(t))
        ins = [i for i in t["ins"] if (self.dist != "rpm" and i["deb"]) or (self.dist != "deb" and i["rpm"])]
        if ins and not self.lvl:
            lay.addWidget(section(I("install")))
            for i in ins:
                pn = QFrame()
                pn.setObjectName("dcPanel")
                pl = QVBoxLayout(pn)
                pl.setContentsMargins(10, 8, 10, 8)
                pl.setSpacing(4)
                head = QLabel(L([i["en"], i["ar"]]))
                f = head.font()
                f.setBold(True)
                head.setFont(f)
                pl.addWidget(head)
                cols = QGridLayout()
                cols.setSpacing(10)
                ci = 0
                for key, cmd in (("deb", i["deb"]), ("rpm", i["rpm"])):
                    if not cmd or (self.dist != "all" and self.dist != key):
                        continue
                    cell = QWidget()
                    cv = QVBoxLayout(cell)
                    cv.setContentsMargins(0, 0, 0, 0)
                    cv.setSpacing(4)
                    lab = I(key) + ("  " + G_FAV + " " + I("hostTag") if self.host == key else "")
                    ll = QLabel(G_CHEV + " " + lab)
                    ll.setObjectName("dcHint")
                    cv.addWidget(ll)
                    code = QLabel(cmd)
                    code.setObjectName("dcCode")
                    code.setTextFormat(Qt.PlainText)
                    code.setLayoutDirection(Qt.LeftToRight)
                    code.setWordWrap(True)
                    code.setTextInteractionFlags(Qt.TextSelectableByMouse)
                    cv.addWidget(code)
                    brow = QHBoxLayout()
                    brow.setSpacing(6)
                    rb = QPushButton(G_RUN + " " + I("run"))
                    rb.setObjectName("dcRun")
                    rb.clicked.connect(lambda _c=False, x=cmd: self.execute_plain(x))
                    brow.addWidget(rb)
                    cp = QPushButton(I("copy"))
                    cp.setObjectName("dcBtn")
                    cp.clicked.connect(lambda _c=False, x=cmd: self.copy(x))
                    brow.addWidget(cp)
                    brow.addStretch(1)
                    cv.addLayout(brow)
                    cols.addWidget(cell, 0, ci)
                    ci += 1
                pl.addLayout(cols)
                lay.addWidget(pn)
        shown = 0
        for sec in t["sections"]:
            cs = [c for c in sec["cmds"] if self.vis_cmd(c)]
            if not cs:
                continue
            lay.addWidget(section("%s  %s" % (L(sec["title"]), G_DOT + " " + str(len(cs)))))
            for c in cs:
                lay.addWidget(CommandCard(self, c))
                shown += 1
        if not shown:
            e = QLabel(I("noRes"))
            e.setObjectName("dcEmpty")
            lay.addWidget(e)
        lay.addStretch(1)
        return w

    def search_view(self, q):
        w, lay = self._page()
        toks = q.lower().split()
        out = []
        for t in self.tools:
            if not self.vis_tool(t):
                continue
            for c in t["cmds"]:
                if not self.vis_cmd(c):
                    continue
                hay = (" ".join(t["name"]) + " " + c["en"] + " " + c["ar"] + " " + c["tpl"] + " " +
                       " ".join(f["text"] + " " + f["en"] + " " + f["ar"] for f in c["flags"])).lower()
                if all(tk in hay for tk in toks):
                    out.append((t, c))
        self.last_search_count = len(out)
        lay.addWidget(section("%d %s" % (len(out), I("results"))))
        if not out:
            e = QLabel(I("noRes"))
            e.setObjectName("dcEmpty")
            lay.addWidget(e)
        last = None
        for t, c in out[:150]:
            if last != t["id"]:
                last = t["id"]
                lay.addWidget(section(L(t["name"])))
            lay.addWidget(CommandCard(self, c))
        lay.addStretch(1)
        return w

    def fav_view(self):
        w, lay = self._page()
        lay.addWidget(section(G_FAV + "  " + I("favT")))
        row = QWidget()
        rh = QHBoxLayout(row)
        rh.setContentsMargins(0, 0, 0, 0)
        ex = QPushButton(I("exportFav"))
        ex.setObjectName("dcBtn")
        ex.clicked.connect(self.export_fav)
        rh.addWidget(ex)
        rh.addStretch(1)
        lay.addWidget(row)
        lst = [self.cby[i] for i in self.fav if i in self.cby]
        if not lst:
            e = QLabel(I("noFav"))
            e.setObjectName("dcEmpty")
            lay.addWidget(e)
        for c in lst:
            lay.addWidget(CommandCard(self, c))
        lay.addStretch(1)
        return w

    def fav_script(self):
        o = "#!/bin/bash\n"
        for i in self.fav:
            c = self.cby.get(i)
            if c:
                o += "\n# " + c["en"] + "\n" + E.build(c, self.state(c))["plain"] + "\n"
        return o

    def export_fav(self):
        path, _ = QFileDialog.getSaveFileName(self, "favorites.sh", os.path.expanduser("~/favorites.sh"))
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.fav_script())
            from .savefeedback import saved
            saved(self, path)

    def gen_view(self):
        return GenView(self)

    # ---------- state / actions ----------
    def state(self, c):
        st = self.cs.get(c["id"])
        if st is None:
            st = self.cs[c["id"]] = {"vals": {}, "fl": set(), "sudo": False, "extra": "",
                                     "pipe": "", "redir": "", "bg": False}
        return st

    def copy(self, text):
        QApplication.clipboard().setText(text)
        self.say("copied")

    def push_recent(self, text):
        self.recent = [{"text": text}] + [r for r in self.recent if r["text"] != text]
        self.recent = self.recent[:30]
        self.store.set("recent", self.recent)

    def confirm_danger(self, text):
        if self.confirm is not None:
            return self.confirm(text)
        dlg = confirm.AskDialog(self, I("confirmT"), I("confirmM") + "\n\n" + text,
                                primary=I("runAnyway"), secondary=I("cancel"))
        dlg.primary_btn.setDefault(False)
        dlg.secondary_btn.setDefault(True)      # Enter must not run the dangerous command
        dlg.exec_()
        return dlg.result() == dlg.Accepted

    def execute_plain(self, text):
        if E.is_dangerous(text) and not self.confirm_danger(text):
            return False
        self.push_recent(text)
        self.runner(text, True)
        self.say("sent")
        return True

    def execute(self, c, paste_only=False):
        b = E.build(c, self.state(c))
        if b["missing"] and not paste_only:
            self.say(I("fill") + ", ".join(b["missing"]), raw=True)
            return {"missing": b["missing"]}
        if paste_only:
            self.runner(b["plain"], False)
            self.say("sent")
            return {"ok": True}
        if E.is_dangerous(b["plain"]) and not self.confirm_danger(b["plain"]):
            return {"cancelled": True}
        self.push_recent(b["plain"])
        self.runner(b["plain"], True)
        self.say("sent")
        return {"ok": True}

    def toggle_fav(self, cid):
        if cid in self.fav:
            self.fav.remove(cid)
        else:
            self.fav.append(cid)
        self.store.set("fav", self.fav)
        self.render_nav()
        if self.view[0] == "fav":
            self.render()


# ---------------------------------------------------------------- command card
class CommandCard(QFrame):
    def __init__(self, panel, cmd):
        super().__init__()
        self.p = panel
        self.c = cmd
        self.st = panel.state(cmd)
        self.setObjectName("dcCard")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(10, 8, 10, 9)
        self.lay.setSpacing(5)

        head = QHBoxLayout()
        head.setSpacing(6)
        dot = QLabel(G_DOT)
        dot.setStyleSheet("color:%s" % {1: theme()["l1"], 2: theme()["l2"], 3: theme()["l3"]}.get(cmd["lvl"], theme()["mu"]))
        dot.setFixedWidth(12)
        head.addWidget(dot)
        title = QLabel(L([cmd["en"], cmd["ar"]]))
        f = title.font()
        f.setBold(True)
        title.setFont(f)
        title.setWordWrap(True)
        head.addWidget(title, 1)

        self.tpl_keys = []
        for tk in cmd["tokens"]:
            if tk["t"] == "param" and tk["key"] not in self.tpl_keys:
                self.tpl_keys.append(tk["key"])

        self.fav = QPushButton(G_FAV)
        self.fav.setCheckable(True)
        self.fav.setChecked(cmd["id"] in panel.fav)
        self.fav.setObjectName("dcBtnOn" if self.fav.isChecked() else "dcBtn")
        self.fav.setToolTip(I("fav"))
        self.fav.setFixedWidth(32)
        self.fav.clicked.connect(self._fav)
        head.addWidget(self.fav)

        n = len(self.tpl_keys) + len(cmd["flags"])
        self.opb = None
        if n:
            self.opb = QPushButton(G_OPT + " %d" % n)
            self.opb.setCheckable(True)
            self.opb.setObjectName("dcBtn")
            self.opb.setToolTip(I("opts"))
            self.opb.clicked.connect(self.toggle_opts)
            head.addWidget(self.opb)

        cp = QPushButton(I("copy"))
        cp.setObjectName("dcBtn")
        cp.clicked.connect(lambda: panel.copy(E.build(cmd, self.st)["plain"]))
        head.addWidget(cp)
        ps = QPushButton(I("paste"))
        ps.setObjectName("dcBtn")
        ps.clicked.connect(lambda: panel.execute(cmd, paste_only=True))
        head.addWidget(ps)
        self.run_btn = QPushButton(G_RUN + " " + I("run"))
        self.run_btn.setObjectName("dcRun")
        self.run_btn.clicked.connect(self.go)
        head.addWidget(self.run_btn)
        self.lay.addLayout(head)

        # Row 1341: the Arabic explanation of the command, shown only in Arabic mode.
        # The command name and its syntax stay Latin above it; this is the line that
        # tells a beginner what the command does.
        self.ardl = None
        if cmd.get("ard") and current_lang() == "ar":
            # a command or a flag inside the sentence is set in a monospace span, so the
            # Latin part reads as code and the Arabic sentence keeps its flow
            self.ardl = QLabel(ard_html(cmd["ard"]))
            self.ardl.setTextFormat(Qt.RichText)
            self.ardl.setObjectName("dcArd")
            self.ardl.setWordWrap(True)
            self.ardl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.lay.addWidget(self.ardl)
            # a sentence that already names the package does not need the line below it
            if cmd.get("pkg") and cmd["pkg"] not in cmd["ard"]:
                pk = QLabel(ard_html("بيجي من حزمة `%s`." % cmd["pkg"]))
                pk.setObjectName("dcPkg")
                pk.setTextFormat(Qt.RichText)
                pk.setWordWrap(True)
                self.lay.addWidget(pk)

        self.pre = ClickLabel(on_click=lambda: panel.copy(self.plain))
        self.pre.setObjectName("dcCode")
        self.pre.setLayoutDirection(Qt.LeftToRight)
        self.pre.setTextFormat(Qt.RichText)
        self.pre.setWordWrap(True)
        self.pre.setMinimumHeight(34)
        self.pre.setToolTip(I("copy"))
        self.lay.addWidget(self.pre)
        self.optbox = None
        self.inputs = {}
        self.update_preview()

    def _fav(self):
        self.p.toggle_fav(self.c["id"])
        self.fav.setObjectName("dcBtnOn" if self.c["id"] in self.p.fav else "dcBtn")
        self.fav.style().unpolish(self.fav)
        self.fav.style().polish(self.fav)

    def update_preview(self):
        b = E.build(self.c, self.st)
        t = theme()
        col = {0: t["cd"], 1: t["p1"], 2: t["p2"], 3: t["p3"]}
        html = "".join("<span style='color:%s'>%s</span>" % (col[s["k"]], esc(s["s"])) for s in b["segs"])
        if not html:
            html = "<span style='color:%s'>&nbsp;</span>" % t["mu"]
        self.pre.setText(html)
        self.plain = b["plain"]
        return b

    def toggle_opts(self):
        if self.optbox is None:
            self.optbox = self._build_opts()
            self.lay.addWidget(self.optbox)
        self.optbox.setVisible(self.opb.isChecked() if self.opb else True)

    def open_opts(self):
        if self.opb:
            self.opb.setChecked(True)
        self.toggle_opts()
        self.optbox.setVisible(True)

    def _input(self, key):
        p = self.c["params"][key]
        cur = self.st["vals"].get(key, p["def"])
        if p["opts"]:
            w = QComboBox()
            w.setObjectName("dcInput")
            for o in p["opts"]:
                w.addItem(o if o != "" else "\u2014", o)
            i = w.findData(cur)
            w.setCurrentIndex(max(i, 0))
            w.currentIndexChanged.connect(lambda _i, k=key, ww=w: self._set(k, ww.currentData()))
        else:
            w = QLineEdit(cur)
            w.setObjectName("dcInput")
            w.setPlaceholderText("\u2026")
            w.setLayoutDirection(Qt.LeftToRight)
            w.textChanged.connect(lambda t, k=key: self._set(k, t))
        w.setProperty("devkey", key)
        self.inputs[key] = w
        box = QWidget()
        h = QVBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        lab = QLabel(plabel(key) + (" (%s)" % I("optional") if p["optional"] else ""))
        lab.setObjectName("dcHint")
        h.addWidget(lab)
        h.addWidget(w)
        return box

    def _set(self, key, val):
        self.st["vals"][key] = val
        w = self.inputs.get(key)
        if w is not None:
            w.setObjectName("dcInput")
            w.style().unpolish(w)
            w.style().polish(w)
        self.update_preview()

    def _build_opts(self):
        box = QFrame()
        box.setObjectName("dcPanel")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)
        c = self.c
        if self.tpl_keys:
            lay.addWidget(self._h(I("params")))
            g = QGridLayout()
            g.setSpacing(8)
            for i, k in enumerate(self.tpl_keys):
                g.addWidget(self._input(k), i // 2, i % 2)
            lay.addLayout(g)
        if c["flags"]:
            lay.addWidget(self._h(I("flags")))
            for i, f in enumerate(c["flags"]):
                rowf = QFrame()
                rowf.setObjectName("dcFlag")
                row = QHBoxLayout(rowf)
                row.setContentsMargins(4, 2, 4, 2)
                row.setSpacing(6)
                on0 = i in self.st["fl"]
                rowf.setStyleSheet("background:%s;" % (theme()["acs"] if on0 else "transparent"))
                cb = QCheckBox("")
                cb.setChecked(on0)
                cb.toggled.connect(lambda on, idx=i, fr=rowf: self._flag_row(idx, on, fr))
                row.addWidget(cb)
                # the chip carries the flag itself, never the placeholder syntax around it
                _ct = "".join(tk["v"] if tk["t"] == "text" else "\u2026" for tk in f["tokens"])
                _ct = re.sub(r"\s*'?\{[^}]*\}'?", "", _ct).strip()
                # a filter whose real text differs from its template chip carries the
                # text the user can actually type
                _chip = ((c.get("fard") or {}).get(f["text"]) or {}).get("chip")
                if _chip:
                    _ct = _chip
                chip = QLabel(_ct)
                chip.setWordWrap(False)
                chip.setMaximumWidth(260)
                if len(_ct) > 18:
                    _f = chip.font()
                    _f.setPointSizeF(max(7.5, _f.pointSizeF() - 2.0))
                    chip.setFont(_f)
                chip.setObjectName("dcChip")
                chip.setLayoutDirection(Qt.LeftToRight)
                row.addWidget(chip)
                info = QWidget()
                iv = QVBoxLayout(info)
                iv.setContentsMargins(0, 0, 0, 0)
                iv.setSpacing(0)
                fd = (c.get("fard") or {}).get(f["text"]) or {}
                if fd.get("ar") and current_lang() == "ar":
                    a = QLabel(ard_html(fd["ar"]))
                    a.setObjectName("dcFard")
                    a.setTextFormat(Qt.RichText)
                    a.setWordWrap(True)
                    iv.addWidget(a)
                    if fd.get("at"):
                        lv = QLabel("خيار عام" if fd["at"] == "global" else "بيتكتب بعد الأمر الفرعي")
                        lv.setObjectName("dcFsrc")
                        iv.addWidget(lv)
                    # a line the man page cut in the middle is replaced by a short summary,
                    # and it says so instead of pretending to be a quote
                    sl = QLabel(("ملخص: " + fd["src"]) if fd.get("sum") else fd.get("src", ""))
                    sl.setObjectName("dcFsrc")
                    sl.setLayoutDirection(Qt.LeftToRight)
                    sl.setWordWrap(True)
                    iv.addWidget(sl)
                else:
                    iv.addWidget(QLabel(L([f["en"], f["ar"]])))
                row.addWidget(info, 1)
                lay.addWidget(rowf)
                for k in dict.fromkeys(tk["key"] for tk in f["tokens"] if tk["t"] == "param"):
                    if k not in self.tpl_keys:
                        lay.addWidget(self._input(k))
        lay.addWidget(self._h(I("more")))
        sd = QCheckBox(I("sudo"))
        sd.setChecked(self.st["sudo"])
        sd.toggled.connect(lambda on: self._extra("sudo", on))
        lay.addWidget(sd)
        bg = QCheckBox(I("bg"))
        bg.setChecked(self.st["bg"])
        bg.toggled.connect(lambda on: self._extra("bg", on))
        lay.addWidget(bg)
        for key, lab, ph in (("extra", I("extra"), I("extraPh")), ("pipe", I("pipe"), I("pipePh")),
                             ("redir", I("redir"), I("redirPh"))):
            lay.addWidget(self._h(lab))
            e = QLineEdit(self.st[key])
            e.setObjectName("dcInput")
            e.setPlaceholderText(ph)
            e.setLayoutDirection(Qt.LeftToRight)
            e.textChanged.connect(lambda t, kk=key: self._extra(kk, t))
            lay.addWidget(e)
        rb = QPushButton(I("reset"))
        rb.setObjectName("dcBtn")
        rb.clicked.connect(self.reset)
        lay.addWidget(rb)
        return box

    def _h(self, text):
        lab = QLabel(text)
        lab.setObjectName("dcH")
        return lab

    def _flag_row(self, i, on, frame=None):
        if frame is not None:
            frame.setStyleSheet("background:%s;" % (theme()["acs"] if on else "transparent"))
        self._flag(i, on)

    def _flag(self, i, on):
        if on:
            self.st["fl"].add(i)
        else:
            self.st["fl"].discard(i)
        self.update_preview()

    def _extra(self, k, v):
        self.st[k] = v
        self.update_preview()

    def reset(self):
        self.p.cs.pop(self.c["id"], None)
        self.p.render()

    def go(self):
        r = self.p.execute(self.c)
        if r and r.get("missing"):
            self.open_opts()
            first = None
            for k in r["missing"]:
                w = self.inputs.get(k)
                if w is not None:
                    w.setObjectName("dcMiss")
                    w.style().unpolish(w)
                    w.style().polish(w)
                    first = first or w
            if first is not None:
                first.setFocus()
        return r


# ---------------------------------------------------------------- file generator
class GenView(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.p = panel
        self.vals = {}
        self.idx = 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 26)
        lay.setSpacing(8)
        lay.addWidget(section("%s  %s %d" % (G_GEN + "  " + I("genT"), G_DOT, len(panel.tpls))))
        s = QLabel(I("genS"))
        s.setObjectName("dcHint")
        s.setWordWrap(True)
        lay.addWidget(s)
        self.sel = QComboBox()
        self.sel.setObjectName("dcInput")
        for i, t in enumerate(panel.tpls):
            pair = split_pair(t["n"])
            nm = (pair[1] if current_lang() == "ar" else pair[0]) if pair else t["n"]
            self.sel.addItem("%s: %s  (%s)" % (t["c"], nm, t["f"]), i)
        self.sel.setEditable(True)
        self.sel.setInsertPolicy(QComboBox.NoInsert)
        comp = QCompleter([self.sel.itemText(i) for i in range(self.sel.count())])
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        # 3.92.x: this is the last stock Qt popup in the app; it follows the field's
        # direction so it does not read as a foreign widget inside an Arabic interface
        comp.popup().setLayoutDirection(self.sel.layoutDirection())
        self.sel.setCompleter(comp)
        self.sel.currentIndexChanged.connect(self.pick)
        lay.addWidget(self.sel)
        self.form_box = QWidget()
        self.form = QGridLayout(self.form_box)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setSpacing(8)
        lay.addWidget(self.form_box)
        self.fname = QLineEdit("")   # editable: this is the name that gets written
        self.fname.setObjectName("dcInput")
        self.fname.setLayoutDirection(Qt.LeftToRight)
        self.fname.textChanged.connect(lambda _t: self.path())
        lay.addWidget(self.fname)
        self.path_lbl = QLabel("")
        self.path_lbl.setObjectName("dcHint")
        self.path_lbl.setWordWrap(True)
        lay.addWidget(self.path_lbl)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        for key, fn in (("copy", self.copy), ("saveAs", self.save_as), ("writeDir", self.save_dir)):
            b = QPushButton(I(key))
            b.setObjectName("dcBtn")
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)
        self.out = QPlainTextEdit()
        self.out.setObjectName("dcOut")
        self.out.setMinimumHeight(340)
        self.out.setLayoutDirection(Qt.LeftToRight)
        lay.addWidget(self.out, 1)
        self.last_dir = ""
        self.draw()

    def tpl(self):
        return self.p.tpls[self.idx]

    def path(self):
        """Where the file will actually land, before you save."""
        from .tpllib import safe_name
        name = (self.fname.text() or "").strip() or self.tpl()["f"]
        name = safe_name(name)
        target = os.path.join(self.last_dir, name) if self.last_dir else name
        txt = "%s %s" % (I("genPath").strip(), target)
        if not self.last_dir:
            txt += "   " + I("genPathNoDir").strip()
        self.path_lbl.setText(txt)

    def pick(self, _i):
        self.idx = self.sel.currentData()
        if self.idx is None:
            self.idx = 0
        # a picked template always brings its own file name back
        self.fname.setText(self.tpl()["f"])
        self.draw()

    def store(self):
        """One value set per template: edits must not leak into the next one."""
        return self.vals.setdefault(self.idx, {})

    def values(self):
        F = E.template_fields()
        saved = self.store()
        return {k: saved.get(k, F[k][1]) for k in F}

    def draw(self):
        while self.form.count():
            it = self.form.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        F = E.template_fields()
        en = ui()["GEN_EN"]
        from .tpllib import LBL
        for i, k in enumerate(self.tpl()["k"]):
            pair = LBL.get(k)
            lab = QLabel(pair[1] if pair and current_lang() == "ar" else en.get(k, k))
            lab.setObjectName("dcHint")
            self.form.addWidget(lab, i // 2 * 2, i % 2)
            e = QLineEdit(self.values()[k])
            e.setObjectName("dcInput")
            e.setLayoutDirection(Qt.LeftToRight)
            e.textChanged.connect(lambda t, kk=k: (self.store().__setitem__(kk, t), self.gen()))
            self.form.addWidget(e, i // 2 * 2 + 1, i % 2)
        rows = max(1, (len(self.tpl()["k"]) + 1) // 2)
        self.form_box.setMinimumHeight(rows * 58)
        self.gen()

    def gen(self):
        t = self.tpl()
        self.out.setPlainText(E.render_template(t, self.values()))
        self.fname.setText(t["f"])
        self.path()

    def copy(self):
        QApplication.clipboard().setText(self.out.toPlainText())
        self.p.say("copied")

    def _fname(self):
        """The name box is editable: whatever is in it is what gets written."""
        from .tpllib import safe_name
        return safe_name((self.fname.text() or "").strip() or self.tpl()["f"])

    def save_as(self):
        name = os.path.basename(self._fname())
        path, _ = QFileDialog.getSaveFileName(self, name, os.path.join(os.path.expanduser("~"), name))
        if path and self._keep(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            self.last_dir = os.path.dirname(path)   # was a bare "d": NameError on every save here
            self.path()
            from .savefeedback import saved
            saved(self, path)

    def _keep(self, path):
        """Never overwrite an existing file without asking."""
        if not os.path.exists(path):
            return True
        from PyQt5.QtWidgets import QMessageBox
        r = confirm.ask(self, I("tplTitle"), I("tplOver") + os.path.basename(path))
        return r

    def save_dir(self):
        d = QFileDialog.getExistingDirectory(self, "", os.path.expanduser("~"))
        if d:
            rel = self._fname()
            path = os.path.join(d, rel)
            if not self._keep(path):
                return
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            self.last_dir = os.path.dirname(path)   # was a bare "d": NameError on every save here
            self.path()
            self.p.say(I("savedTo") + path, raw=True)
            from .savefeedback import saved
            saved(self, path)
