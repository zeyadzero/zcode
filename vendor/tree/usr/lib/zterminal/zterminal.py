#!/usr/bin/env python3
"""zterminal - Develop By Zeyad Hossam.
A modern terminal: tabs, splits, GUI settings, runbooks, image/transparency."""
import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
import json, os, sys, re
import threading

# ---------------------------------------------------------------------------
# The version lives in zversion.py only. --version, the About dialog, the
# settings export, the crash-log header and the runbook engine all read it.
try:
    from zversion import VERSION, BRAND
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from zversion import VERSION, BRAND

if "--version" in sys.argv:
    print("zterminal " + VERSION + " - " + BRAND); sys.exit(0)
# ---------------------------------------------------------------------------
import shlex
import subprocess
import time
import traceback
import types
import shutil
import tarfile
import zipfile
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Vte', '2.91')
from gi.repository import Gtk, Vte, GLib, Gdk, Gio, Pango, GdkPixbuf, GObject
try:
    import runbook_engine as RB
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import runbook_engine as RB


# set by main() when launched as: zterminal -e cmd args...
_EXEC_CMD = None
_QUAKE = False
_HOLD = False
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from sftp_backend import SFTPBackend, BackendError
except Exception:
    SFTPBackend = None
    class BackendError(Exception):
        pass
try:
    from ftp_backend import FTPBackend
except Exception:
    FTPBackend = None
try:
    from vm_backend import VMBackend
except Exception:
    VMBackend = None
CONF_DIR = os.path.expanduser("~/.config/zterminal")
FALLBACK_DIR = os.path.expanduser("~/.local/share/zterminal")
CONF_PATH = os.path.join(CONF_DIR, "config.json")
RUNBOOK_PATH = os.path.join(CONF_DIR, "runbooks.json")


def conf_read_path(name):
    """Existing config file: primary dir first, then the fallback dir."""
    p = os.path.join(CONF_DIR, name)
    if os.path.exists(p):
        return p
    return os.path.join(FALLBACK_DIR, name)


def conf_write_path(name):
    """Writable config path. If the primary dir is unusable (e.g. root-owned
    after a sudo run), fall back to ~/.local/share/zterminal instead of
    failing - same recovery Z Code uses for ~/.zcode."""
    try:
        os.makedirs(CONF_DIR, exist_ok=True)
        if os.access(CONF_DIR, os.W_OK):
            return os.path.join(CONF_DIR, name)
    except OSError:
        pass
    os.makedirs(FALLBACK_DIR, exist_ok=True)
    return os.path.join(FALLBACK_DIR, name)

DEFAULT_CONF = {"opacity": 100, "bg_image": "",
                "font": "Monospace 11", "shell": "", "language": "en", "color_scheme": "Z Dark"}

STRINGS = {
 "en": {"settings":"Settings","runbooks":"Runbooks","about":"About zterminal",
        "newtab":"New tab (Ctrl+Shift+T)","splith":"Split right","splitv":"Split down",
        "record":"Record runbook","stoprec":"Stop recording","rec_on":"REC",
        "export":"Export runbook","bgc":"Background color","fgc":"Text color",
        "transp":"Transparency %","bgimg":"Background image","font":"Font",
        "shell":"Shell","mkdef":"Make zterminal the default terminal",
        "lang":"Language / اللغة","clear":"Clear","close":"Close","set":"Set",
        "note":"Transparency needs a compositor (standard on GNOME/KDE).",
        "rec_started":"Recording started","rec_stopped":"Recording stopped: %d commands",
        "fmt":"Format","saveas":"Save as"},
 "ar": {"settings":"الإعدادات","runbooks":"دفاتر التشغيل","about":"عن zterminal",
        "newtab":"تبويب جديد (Ctrl+Shift+T)","splith":"تقسيم يمين","splitv":"تقسيم تحت",
        "record":"سجّل رن بوك","stoprec":"وقف التسجيل","rec_on":"● تسجيل",
        "export":"تصدير الرن بوك","bgc":"لون الخلفية","fgc":"لون النص",
        "transp":"الشفافية %","bgimg":"صورة الخلفية","font":"الخط",
        "shell":"الشيل","mkdef":"خلي zterminal الترمينال الافتراضي",
        "lang":"Language / اللغة","clear":"امسح","close":"اقفل","set":"تعيين",
        "note":"الشفافية محتاجة compositor (موجود عادة في GNOME/KDE).",
        "rec_started":"بدأ التسجيل","rec_stopped":"التسجيل وقف: %d أمر",
        "fmt":"الصيغة","saveas":"احفظ باسم"},
}

def tr(app, key):
    lang = app.conf.get("language", "en")
    return STRINGS.get(lang, STRINGS["en"]).get(key, STRINGS["en"].get(key, key))

def _load_zcode_themes():
    """Load the 11 Z Code themes shipped in /usr/share/zterminal/zcode-themes.json."""
    path = os.path.join(os.environ.get("ZTERMINAL_SHARE", "/usr/share/zterminal"),
                        "zcode-themes.json")
    try:
        with open(path) as f:
            d = json.load(f)
    except OSError:
        return {}
    out = {}
    for name, t in d["themes"].items():
        a16 = t.get("ansi16")
        if isinstance(a16, str):
            a16 = d.get(a16)
        ansi = a16 if isinstance(a16, list) and len(a16) == 16 else \
            (d["ansi_dark"] if t.get("is_dark") else d["ansi_light"])
        out[name] = {"label": name, "bg": t["term_bg"], "fg": t["term_fg"],
                     "accent": t["accent"], "panel": t["panel"], "text": t["text"],
                     "caret": t["caret"], "sel": t["sel"], "colors": ansi,
                     "is_dark": bool(t.get("is_dark"))}
    return out

PALETTES = _load_zcode_themes() or {
    "tokyo": {"label": "Tokyo Night", "bg": "#1a1b26", "fg": "#c0caf5", "accent": "#7aa2f7",
        "panel": "#1a1b26", "text": "#c0caf5", "caret": "#c0caf5", "sel": "#33415c",
        "is_dark": True,
        "colors": ["#15161e", "#f7768e", "#9ece6a", "#e0af68", "#7aa2f7", "#bb9af7", "#7dcfff", "#a9b1d6",
                   "#414868", "#f7768e", "#9ece6a", "#e0af68", "#7aa2f7", "#bb9af7", "#7dcfff", "#c0caf5"]},
}

def zeroshell_color_map(pal):
    """Map a zterminal palette onto zeroshell `color set` items so the shell
    text itself (prompt, highlighting, ls, errors) follows the theme."""
    c = pal["colors"]
    return {"prompt.user": pal["accent"], "prompt.host": pal["accent"],
            "prompt.path": c[3], "prompt.git": c[5], "prompt.symbol": c[2],
            "prompt.symbol.error": c[1], "syntax.command": c[4],
            "syntax.unknown": c[1], "syntax.string": c[2],
            "syntax.variable": c[3], "syntax.operator": c[5],
            "autosuggest": c[8], "error": c[1], "ls.dir": c[4],
            "ls.exec": c[2], "ls.link": c[6], "ls.archive": c[1],
            "ls.image": c[5], "ls.file": pal["fg"],
            "ls.ext.py": c[4], "ls.ext.js": c[4], "ls.ext.sh": c[2],
            "ls.ext.md": c[7], "ls.ext.txt": c[7], "ls.ext.json": c[3],
            "ls.ext.yaml": c[3], "ls.ext.toml": c[3], "ls.ext.zip": c[1],
            "ls.ext.tar": c[1], "ls.ext.gz": c[1], "ls.ext.deb": c[1],
            "ls.ext.png": c[5], "ls.ext.jpg": c[5], "ls.ext.svg": c[5],
            "ls.ext.mp3": c[6], "ls.ext.mp4": c[6], "ls.ext.pdf": c[1]}

def _lum(hexc):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    def f(x):
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def contrast_ratio(a, b):
    la, lb = _lum(a), _lum(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)

def readable_on(bg, preferred, min_ratio=4.5):
    """Return preferred if it contrasts with bg, else black/white."""
    if contrast_ratio(bg, preferred) >= min_ratio:
        return preferred
    return "#000000" if _lum(bg) > 0.35 else "#ffffff"

def mix_hex(a, b, t):
    """Blend hex a toward hex b by t (0..1)."""
    ha, hb = a.lstrip("#"), b.lstrip("#")
    out = "#"
    for i in (0, 2, 4):
        ca, cb = int(ha[i:i + 2], 16), int(hb[i:i + 2], 16)
        out += "%02x" % int(ca + (cb - ca) * t)
    return out

EXT_KIND = {}
for _exts, _kind in (
    (("py", "pyw", "js", "ts", "c", "h", "cpp", "rs", "go", "java", "rb", "php", "lua", "pl"), "code"),
    (("sh", "bash", "zsh", "fish", "csh", "ps1", "bat"), "script"),
    (("md", "txt", "rst", "log"), "doc"),
    (("json", "yaml", "yml", "toml", "xml", "ini", "conf", "csv"), "data"),
    (("png", "jpg", "jpeg", "gif", "bmp", "svg", "webp", "ico"), "image"),
    (("zip", "tar", "gz", "xz", "bz2", "7z", "rar", "tgz", "deb", "rpm"), "archive"),
    (("mp3", "wav", "ogg", "flac", "m4a"), "audio"),
    (("mp4", "mkv", "avi", "mov", "webm"), "video"),
    (("pdf", "doc", "docx", "odt", "xls", "xlsx", "ppt", "pptx"), "office"),
    (("ttf", "otf", "woff", "woff2"), "font"),
):
    for _e in _exts:
        EXT_KIND[_e] = _kind

KIND_ICON = {"code": "text-x-script-symbolic", "script": "text-x-script-symbolic",
             "doc": "text-x-generic-symbolic", "data": "text-x-generic-symbolic",
             "image": "image-x-generic-symbolic", "archive": "x-package-archive-symbolic",
             "audio": "audio-x-generic-symbolic", "video": "video-x-generic-symbolic",
             "office": "x-office-document-symbolic", "font": "font-x-generic-symbolic"}
KIND_COLOR_IDX = {"code": 4, "script": 2, "doc": 7, "data": 3, "image": 5,
                  "archive": 1, "audio": 6, "video": 6, "office": 1, "font": 5}

def _kind_of(name):
    if "." not in name:
        return None
    return EXT_KIND.get(name.rsplit(".", 1)[-1].lower())

def file_icon(name, is_dir=False, is_exec=False):
    if is_dir:
        return "folder-symbolic"
    if is_exec:
        return "application-x-executable-symbolic"
    return KIND_ICON.get(_kind_of(name), "text-x-generic-symbolic")

def ext_color(pal, name, is_dir=False, is_exec=False):
    if is_dir:
        return pal["colors"][4]
    if is_exec:
        return pal["colors"][2]
    idx = KIND_COLOR_IDX.get(_kind_of(name))
    return pal["colors"][idx] if idx is not None else pal["fg"]

def effective_palette(conf):
    """Base palette for the current scheme, with the user's color overrides
    layered on top. The base theme is never modified."""
    base = PALETTES.get(conf.get("color_scheme"), next(iter(PALETTES.values())))
    pal = dict(base)
    pal["colors"] = list(base["colors"])
    ovr = conf.get("overrides") or {}
    if ovr.get("term_bg"):
        pal["bg"] = ovr["term_bg"]
    if ovr.get("term_fg"):
        pal["fg"] = ovr["term_fg"]
    if ovr.get("accent"):
        pal["accent"] = ovr["accent"]
    return pal

def chrome_colors(pal, ovr=None):
    """Effective chrome colors: theme + user overrides, with guaranteed
    readable text (WCAG contrast) in every theme."""
    ovr = ovr or {}
    header_bg = ovr.get("header_bg") or pal["panel"]
    header_fg = readable_on(header_bg, ovr.get("header_fg") or pal["text"])
    tab_abg = ovr.get("tab_active_bg") or pal["bg"]
    tab_afg = readable_on(tab_abg, ovr.get("tab_active_fg") or pal["text"])
    tab_fg = readable_on(header_bg, ovr.get("tab_fg") or pal["text"])
    accent = ovr.get("accent") or pal["accent"]
    accent_fg = readable_on(accent, pal["bg"], 3.0)
    return {"header_bg": header_bg, "header_fg": header_fg,
            "tab_abg": tab_abg, "tab_afg": tab_afg, "tab_fg": tab_fg,
            "accent": accent, "accent_fg": accent_fg}

DEFAULT_SHORTCUTS = {"new-tab": "<Ctrl><Shift>t", "split-h": "<Ctrl><Shift>e",
                     "split-v": "<Ctrl><Shift>o", "close-tab": "<Ctrl><Shift>w",
                     "search": "<Ctrl><Shift>f", "files": "F4", "keys": "F6",
                     "zoom-in": "<Ctrl>plus", "zoom-out": "<Ctrl>minus",
                     "zoom-reset": "<Ctrl>0"}
ZOOM_STEP = 1.1
ZOOM_MIN, ZOOM_MAX = 0.5, 3.0
SHORTCUT_LABELS = {"new-tab": "New tab", "split-h": "Split right",
                   "split-v": "Split down", "close-tab": "Close pane",
                   "search": "Search scrollback", "files": "File manager",
                   "keys": "Extra keys row", "zoom-in": "Zoom in (bigger font)",
                   "zoom-out": "Zoom out (smaller font)", "zoom-reset": "Zoom reset"}
# 0.9.7: multi-chord shortcuts - prefix chord, then one of these keys
CHORD_TABLE = {"c": "new-tab", "x": "close-tab", "bar": "split-h",
               "minus": "split-v", "f": "files", "s": "search",
               "k": "keys", "z": "zoom-reset"}
CHORD_HELP = ("chord keys: c new tab, x close pane, bar (|) split right, "
              "minus (-) split down, f files, s search, k keys, z zoom reset")

def merged_shortcuts(conf):
    acc = dict(DEFAULT_SHORTCUTS)
    acc.update(conf.get("shortcuts") or {})
    return acc

def valid_accel(text):
    if not text or not text.strip():
        return False
    key, mods = Gtk.accelerator_parse(text.strip())
    return key != 0

class SafeBackend:
    """Wraps a remote file backend so a failed operation shows a visible
    error line instead of a silent no-op/traceback. ls() passes through
    (the listing code shows its own error)."""
    def __init__(self, inner, show):
        self._inner = inner
        self._show = show

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr) or name in ("ls", "check"):
            return attr
        def wrapped(*a, **k):
            try:
                return attr(*a, **k)
            except BackendError as e:
                self._show(str(e), keep=True)
                return b"" if name == "read_head" else None
        return wrapped

def build_conn_command(p):
    """Build the shell command for an SSH/telnet/serial profile (Tabby-style)."""
    t = p.get("type", "ssh")
    q = GLib.shell_quote
    if t == "telnet":
        return "telnet %s %s" % (q(normalize_ssh_host(p["host"])[0]), q(str(p.get("port") or "23")))
    if t == "serial":
        baud = q(str(p.get("baud") or p.get("port") or "115200"))
        dev = q(p["host"])
        # 0.9.12: our own bridge (stdlib termios) when it is installed, so
        # serial works without picocom; picocom stays as the fallback.
        _zs = shutil.which("zt-serial")
        if not _zs:
            # z-code bundle: zt-serial sits in the private vendor bin next to this copy
            _b = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "zt-serial")
            _zs = os.path.normpath(_b) if os.access(_b, os.X_OK) else ""
        if _zs:
            return "%s %s %s" % (_zs, dev, baud)
        if shutil.which("picocom"):
            return "picocom -b %s %s" % (baud, dev)
        return ("echo 'serial needs zt-serial or picocom: sudo apt install "
                "picocom' ; read -r")
    use_z = p.get("zeroshell")
    if use_z is None:
        try:
            use_z = bool(load_conf().get("remote_zeroshell"))
        except Exception:
            use_z = False
    exe = "zssh" if (use_z and shutil.which("zssh")) else "ssh"
    parts = [exe, "-p", q(str(p.get("port") or "22"))]
    if p.get("key"):
        parts += ["-i", q(p["key"])]
    if p.get("jump"):
        parts += ["-J", q(p["jump"])]
    for fw in (p.get("forwards") or "").split(","):
        fw = fw.strip()
        if not fw:
            continue
        if fw[:1] in ("R", "r") and fw[1:2] == " ":
            parts += ["-R", q(fw[2:].strip())]
        else:
            parts += ["-L", q(fw)]
    parts.append(q(normalize_ssh_host(p["host"])[0]))
    return " ".join(parts)

def migrate_conf(c):
    """Move legacy bg_color/fg_color into the overrides layer (only when the
    user actually changed them away from their theme's colors)."""
    ovr = c.get("overrides")
    if not isinstance(ovr, dict):
        ovr = {}
    pal = PALETTES.get(c.get("color_scheme"), next(iter(PALETTES.values())))
    for legacy, key, base in (("bg_color", "term_bg", pal["bg"]),
                              ("fg_color", "term_fg", pal["fg"])):
        v = c.pop(legacy, None)
        if v and key not in ovr and v.lower() != base.lower():
            ovr[key] = v
    c["overrides"] = ovr
    return c

def rgba_list(hexes):
    out = []
    for h in hexes:
        c = Gdk.RGBA(); c.parse(h); out.append(c)
    return out

SECRET_WORDS = ("password", "passwd", "pass=", "token", "api_key", "apikey",
                "secret", "aws_secret", "private_key", "باسورد", "كلمة السر")

SECRET_VALUE_RX = re.compile(
    r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|glpat-[A-Za-z0-9_\-]{15,}|"
    r"sk-[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)")

def mask_secrets(line):
    """Mask secret values for runbook recording. Handles: key=value where the key
    names a secret, --flag value forms, Bearer/Basic tokens, and well-known
    high-entropy key shapes (AWS/GitHub/GitLab/OpenAI/Slack, PEM headers)."""
    low = line.lower()
    if not any(w in low for w in SECRET_WORDS) and "bearer" not in low \
            and "basic " not in low and not SECRET_VALUE_RX.search(line):
        return line
    if "-----BEGIN" in line:
        # PEM header on the command line: mask from the BEGIN marker onward
        head, _, _ = line.partition("-----BEGIN")
        return head.rstrip() + " ********" if head.strip() else "********"
    out = []
    mask_next = False
    for tok in line.split(" "):
        tl = tok.lower().strip("'\"")
        if mask_next:
            out.append("********")
            mask_next = False
            continue
        if SECRET_VALUE_RX.search(tok):
            out.append("********")
            continue
        if "=" in tok and any(w in tl for w in SECRET_WORDS):
            k = tok.split("=", 1)[0]
            out.append(k + "=********")
            continue
        if tl.startswith("--") and any(w in tl for w in SECRET_WORDS):
            out.append(tok)
            mask_next = True
            continue
        if tl in ("bearer", "basic"):
            out.append(tok)
            mask_next = True
            continue
        if "_" in tl and any(w in tl for w in SECRET_WORDS):
            # underscore-joined names like aws_secret_access_key are CLI/config
            # argument names whose value follows as the next token
            out.append(tok)
            mask_next = True
            continue
        out.append(tok)
    return " ".join(out)

class RunbookRecorder:
    """The full Zeyad Runbook inside zterminal: the same engine, session
    logs and bilingual outputs (md/html/sh/.zrunbook) as the Zeyad Runbook
    app and Z Code's Runbook tab. Secrets are masked BEFORE anything is
    written to disk; raw lines are never kept."""
    def __init__(self, app=None):
        self.app = app
        self.recording = False
        self.log = None
        self.meta = None
        self.count = 0
        self._buf = {}
        self._tui = {}          # leaf -> open TUI session dict
        self._ssh_cap = {}      # leaf -> plain-ssh capture state
        self._tui_timer = None

    def start(self):
        import time as _t
        RB._private_dir(RB.DATA); RB._private_dir(RB.SESSIONS)
        stamp = _t.strftime("%Y%m%d-%H%M%S")
        _n = 2
        while (os.path.exists(os.path.join(RB.SESSIONS, stamp + ".jsonl")) or
               os.path.exists(os.path.join(RB.SESSIONS, stamp + ".meta.json"))):
            stamp = "%s-%d" % (_t.strftime("%Y%m%d-%H%M%S"), _n)
            _n += 1
        self.log = os.path.join(RB.SESSIONS, stamp + ".jsonl")
        self.meta = os.path.join(RB.SESSIONS, stamp + ".meta.json")
        json.dump({"title": "zterminal session " + stamp, "started": _t.time()},
                  RB._private_open(self.meta, "w"), ensure_ascii=False)
        self.recording = True
        self.count = 0
        self._buf = {}
        with open(conf_write_path("recording.env"), "w") as f:
            f.write("ZR_LOG=%s\nZR_PY=%s\n" % (
                self.log, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "runbook_engine.py")))
        self._tui = {}
        self._ssh_cap = {}
        self._tui_timer = GLib.timeout_add(1000, self._poll_tui)

    def stop(self):
        self.recording = False
        if self._tui_timer is not None:
            GLib.source_remove(self._tui_timer)
            self._tui_timer = None
        # close any editor sessions still open so nothing is lost
        import time as _t
        for leaf, sess in list(self._tui.items()):
            self._tui_close(leaf, _t.time())
        self._tui = {}
        self._ssh_cap = {}
        try:
            os.unlink(conf_read_path("recording.env"))
        except OSError:
            pass
        # 0.9.14: drop pulled zssh rows that keystroke capture already
        # recorded for the same tab + command, so a session that has a
        # remote log does not show every command twice
        try:
            rows, seen = [], set()
            for ln in open(self.log, encoding="utf-8"):
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    row = json.loads(ln)
                except ValueError:
                    rows.append(ln)
                    continue
                if row.get("src") == "keys":
                    seen.add((row.get("tab", ""), row.get("cmd", "")))
                rows.append(row)
            out = []
            for row in rows:
                if isinstance(row, str):
                    out.append(row)
                    continue
                if row.get("via") == "zssh" and \
                        (row.get("tab", ""), row.get("cmd", "")) in seen:
                    continue
                out.append(json.dumps(row, ensure_ascii=False))
            tmp = self.log + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                for row in out:
                    f.write((row if isinstance(row, str) else
                             json.dumps(row, ensure_ascii=False)) + "\n")
            os.replace(tmp, self.log)
        except Exception:
            pass
        # the hooks write straight to the session log; count its lines
        try:
            with open(self.log) as f:
                self.count = sum(1 for ln in f if ln.strip())
        except OSError:
            pass
        return self.count

    def feed(self, term, text, hook_covered=False, cwd=""):
        """No-op since 0.8.2: recording comes exclusively from shell hooks
        (bash rcfile hook, zeroshell >= 1.20.6 native hook). The old
        keystroke fallback captured arrow keys, cursor reports and
        completion redraws as if they were commands - the garbage steps
        ('Run [33;1Rls[B'). Kept as a no-op because every VTE pane wires
        its commit signal here."""
        return

    # full-screen programs that EDIT files (subset of RB.TUI_PROGS):
    # these get before/after file diffs as real edit steps
    EDIT_PROGS = {"vi", "vim", "nvim", "view", "vimdiff", "nano", "pico",
                  "emacs", "emacsclient", "micro", "zero", "hx", "helix",
                  "kak", "kakoune", "joe", "mcedit", "ne"}

    # ---------- editor/TUI session capture ----------
    def _leaves(self):
        app = self.app
        if app is not None and hasattr(app, "all_leaves"):
            try:
                return app.all_leaves()
            except Exception:
                return []
        return []

    @staticmethod
    def _fg_pgid(leaf):
        """Foreground process group of a pane's pty, or None."""
        try:
            return os.tcgetpgrp(leaf.term.get_pty().get_fd())
        except Exception:
            return None

    @staticmethod
    def _proc_info(pgid):
        """(prog, argv) for the foreground process, or None."""
        try:
            with open("/proc/%d/cmdline" % pgid, "rb") as f:
                parts = [p.decode("utf-8", "replace") for p in
                         f.read().split(b"\0") if p]
        except OSError:
            return None
        if not parts:
            return None
        return os.path.basename(parts[0]), parts

    _ANSI_STRIP = None

    @staticmethod
    def _snap(leaf):
        """Approximate last screen: ANSI-stripped tail of the pane's
        commit stream (the real screen text is unreadable on VTE 0.68)."""
        import re as _re
        if RunbookRecorder._ANSI_STRIP is None:
            RunbookRecorder._ANSI_STRIP = _re.compile(
                r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07"
                r"|\x1b[()][0-9A-Z]|[\x00-\x08\x0b-\x1f]")
        txt = getattr(leaf, "out_buf", "") or ""
        txt = RunbookRecorder._ANSI_STRIP.sub("", txt)
        lines = [l for l in txt.splitlines() if l.strip()]
        return "\n".join(lines[-24:])[-4000:]

    @staticmethod
    def _read_cap(path, cap=262144):
        try:
            with open(path, "rb") as f:
                data = f.read(cap + 1)
        except OSError:
            return None
        if len(data) > cap:
            return None       # too big to diff sensibly; skip the edit step
        return data.decode("utf-8", "replace")

    def _tui_close(self, leaf, t_end):
        self._ssh_cap.pop(leaf, None)
        sess = self._tui.pop(leaf, None)
        if not sess or not self.log:
            return
        try:
            RB.log_tui(self.log, sess["prog"], sess["argv"], sess["cwd"],
                       sess["t0"], t_end, tab=sess.get("tab"),
                       screen=sess.get("screen", ""),
                       keys="".join(sess.get("keys", [])))
        except Exception:
            pass
        # edit steps: the file the editor was opened on, before vs after,
        # PLUS every other file the editor process held open while it ran
        # (0.9.3: /proc fd watch covers :e / :split / recent-files)
        try:
            path = sess.get("edit_path")
            if path:
                self._emit_edit(sess, path, sess.get("edit_old") or "")
            for wpath, wold in (sess.get("watch") or {}).items():
                if wpath != path:
                    self._emit_edit(sess, wpath, wold or "")
        except Exception:
            pass

    def _emit_edit(self, sess, path, old_t):
        new_t = self._read_cap(path)
        if new_t is None or new_t == old_t:
            return
        import difflib
        diff = "".join(difflib.unified_diff(
            old_t.splitlines(True), new_t.splitlines(True),
            fromfile=path + " (before)", tofile=path + " (after)"))[:8000]
        added = removed = 0
        sm = difflib.SequenceMatcher(None, old_t.splitlines(),
                                     new_t.splitlines(), autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("replace", "delete"):
                removed += i2 - i1
            if tag in ("replace", "insert"):
                added += j2 - j1
        explain = RB.explain_edit(path, old_t, new_t)
        RB.append_edit(self.log, path, diff, added, removed,
                       tab=sess.get("tab"),
                       explain=explain, t=sess["t0"])

    def editor_key(self, leaf, event):
        """0.9.3: keystrokes inside editors, attached to the tui row for
        the command that opened the editor (masked before disk)."""
        sess = self._tui.get(leaf)
        if sess is None or sess.get("prog") not in self.EDIT_PROGS:
            return
        keys = sess.setdefault("keys", [])
        if len(keys) >= 4000:
            return
        try:
            name = Gdk.keyval_name(event.keyval) or ""
        except Exception:
            name = ""
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if ctrl and name:
            tok = "<C-%s>" % name.lower()
        elif name in ("Return", "KP_Enter"):
            tok = "<CR>"
        elif name == "Escape":
            tok = "<Esc>"
        elif name == "BackSpace":
            tok = "<BS>"
        elif (event.string or ""):
            tok = event.string
        elif name:
            tok = "<%s>" % name
        else:
            tok = ""
        if tok:
            keys.append(tok)

    def _scan_editor_fds(self, sess):
        """0.9.3: snapshot every regular file the editor has open (and the
        real file behind vim swap files) so :e/:split edits diff too."""
        pid = sess.get("pgid")
        if not pid:
            return
        try:
            fds = os.listdir("/proc/%d/fd" % pid)
        except OSError:
            return
        watch = sess.setdefault("watch", {})
        for fd in fds:
            try:
                tgt = os.readlink("/proc/%d/fd/%s" % (pid, fd))
            except OSError:
                continue
            self._watch_candidate(sess, watch, tgt)

    def _watch_candidate(self, sess, watch, tgt):
        if not tgt or not tgt.startswith("/"):
            return
        if tgt.startswith(("/dev/", "/proc/", "/sys/")):
            return
        if self.log and os.path.dirname(os.path.abspath(tgt)) == \
                os.path.dirname(os.path.abspath(self.log)):
            return  # never diff the runbook's own session files
        base = os.path.basename(tgt)
        if base.startswith(".") and base.endswith((".swp", ".swo")):
            # vim swap: the real file sits next to it, fully read already;
            # a missing real file means the editor is creating it (empty
            # baseline, so a new file diffs as all-added)
            real = os.path.join(os.path.dirname(tgt), base[1:-4])
            if real not in watch:
                watch[real] = self._read_cap(real) or ""
            return
        if base.endswith("~") or base.startswith("#"):
            return
        if tgt not in watch and os.path.isfile(tgt):
            watch[tgt] = self._read_cap(tgt) or ""


    # --- plain-ssh command capture (0.9.2) ------------------------------
    # No remote install, no pty wrapper: the pane's own keystrokes and
    # echo rebuild each command line. A line with zero echo is a no-echo
    # prompt (password/passphrase) and is NEVER recorded.

    _SSH_SECRET_RX = re.compile(
        r"(?i)password|passphrase|passcode|\botp\b|\bpin\b|secret")
    _SSH_PROMPT_RXS = (
        re.compile(r"^[\w.\-]+@[\w.\-]+:[^\r\n]*?[$#%]\s+"),
        re.compile(r"^\[[^\]\r\n]*\]\s*[$#%]\s+"),
        re.compile(r"^[\w.]+-[\d.]+\s*[$#%]\s+"),
        re.compile(r"^[\w.\-]+@[\w.\-]+\s*>\s+"),
        re.compile(r"^[$#%]\s+"))

    def ssh_key(self, leaf, event):
        cap = self._ssh_cap.get(leaf)
        if cap is None or not self.recording:
            return
        name = Gdk.keyval_name(event.keyval) or ""
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        buf, pos = cap["buf"], cap["pos"]
        if name in ("Return", "KP_Enter"):
            self._ssh_commit_line(leaf, cap)
            return
        if ctrl:
            if name in ("u", "U"):
                del buf[:pos]
                cap["pos"] = 0
            elif name in ("k", "K"):
                del buf[pos:]
            elif name in ("w", "W"):
                i = pos
                while i > 0 and buf[i - 1] == " ":
                    i -= 1
                while i > 0 and buf[i - 1] != " ":
                    i -= 1
                del buf[i:pos]
                cap["pos"] = i
            elif name in ("a", "A"):
                cap["pos"] = 0
            elif name in ("e", "E"):
                cap["pos"] = len(buf)
            return
        if name == "BackSpace":
            if pos > 0:
                del buf[pos - 1]
                cap["pos"] = pos - 1
        elif name == "Delete":
            if pos < len(buf):
                del buf[pos]
        elif name == "Left":
            cap["pos"] = max(0, pos - 1)
        elif name == "Right":
            cap["pos"] = min(len(buf), pos + 1)
        elif name == "Home":
            cap["pos"] = 0
        elif name == "End":
            cap["pos"] = len(buf)
        elif name in ("Up", "Down", "Prior", "Next",
                      "Tab", "ISO_Left_Tab"):
            # history recall / completion: the keystroke buffer no longer
            # matches the real line - scrape the screen at Enter
            cap["uncertain"] = True
        else:
            s = event.string
            if s:
                if not buf:
                    # a new line starts here: only output arriving AFTER
                    # this keystroke counts as echo. The previous line's
                    # trailing CRLF echo lands between lines and must not
                    # mark a no-echo (password) prompt as echoed.
                    cap["echo"] = False
                for ch in s:
                    buf.insert(cap["pos"], ch)
                    cap["pos"] += 1

    def notify_output(self, leaf):
        """Any commit output while capturing = the terminal echoes input,
        so this is not a no-echo (password) prompt."""
        cap = self._ssh_cap.get(leaf)
        if cap is not None:
            cap["echo"] = True

    def ssh_paste_text(self, leaf, text):
        cap = self._ssh_cap.get(leaf)
        if cap is None or not self.recording:
            return
        for ln in (text or "").splitlines():
            if not ln.strip():
                continue
            # pasting into a password prompt must not be stored either
            if self._ssh_screen_secret(leaf):
                continue
            cap["buf"] = list(ln)
            cap["pos"] = len(cap["buf"])
            cap["uncertain"] = False
            self._ssh_commit_line(leaf, cap, pasted=True)

    def _ssh_screen_secret(self, leaf):
        tail = self._snap(leaf)
        return bool(tail and self._SSH_SECRET_RX.search(tail))

    def _ssh_commit_line(self, leaf, cap, pasted=False):
        import time as _t
        text = "".join(cap["buf"]).strip()
        echo = cap["echo"]
        uncertain = cap["uncertain"]
        cap["buf"], cap["pos"] = [], 0
        cap["uncertain"], cap["echo"] = False, False
        if not pasted and not echo:
            return  # zero echo: a no-echo prompt - discard, never store
        cmd = None
        if text and not uncertain:
            cmd = text
        else:
            cmd = self._ssh_scrape(leaf)
        if not cmd:
            return
        if self._SSH_SECRET_RX.search(cmd):
            return
        if cmd.strip().lower() in ("exit", "logout"):
            return
        row = {"t": _t.time(), "src": "keys", "cmd": RB.mask(cmd),
               "via": "ssh-screen", "tab": getattr(leaf, "tab_id", "")}
        try:
            with RB._private_open(self.log, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.count += 1
        except Exception:
            pass

    def _ssh_scrape(self, leaf):
        """Recover the submitted line from the screen after history recall
        or completion: last non-empty screen line minus a recognised
        prompt. Unrecognised prompt shape -> None (skip, never guess)."""
        txt = self._snap(leaf)
        if not txt:
            return None
        lines = [l for l in txt.splitlines() if l.strip()]
        if not lines:
            return None
        line = lines[-1].strip()
        for rx in self._SSH_PROMPT_RXS:
            m = rx.match(line)
            if m:
                rest = line[m.end():].strip()
                return rest or None
        return None

    def _poll_tui(self):
        """1s while recording: a pane whose foreground process is a known
        TUI (vim/nano/zero/emacs/htop/...) opens a session; back to the
        shell closes it. Screen snapshots refresh every 10s."""
        if not self.recording:
            self._tui_timer = None
            return False
        import time as _t
        now = _t.time()
        live = set()
        for leaf in self._leaves():
            if not getattr(leaf, "_spawned", False):
                continue
            live.add(leaf)
            fg = self._fg_pgid(leaf)
            if fg is None:
                continue
            if getattr(leaf, "shell_pgid", None) is None:
                # first sight of this pane: whatever is up front IS the
                # shell unless it is a known TUI program
                info = self._proc_info(fg)
                if not info or info[0] not in RB.TUI_PROGS:
                    leaf.shell_pgid = fg
                    continue
            if fg == getattr(leaf, "shell_pgid", None):
                if leaf in self._tui:
                    self._tui_close(leaf, now)
                continue
            info = self._proc_info(fg)
            if not info:
                continue
            prog, argv = info
            if leaf in self._tui:
                sess = self._tui[leaf]
                if sess["pgid"] != fg:
                    # one TUI replaced another (quit vim, opened htop)
                    self._tui_close(leaf, now)
                else:
                    if now - sess.get("snap_t", 0) >= 10:
                        sess["screen"] = self._snap(leaf)
                        sess["snap_t"] = now
                    if sess["prog"] in self.EDIT_PROGS:
                        self._scan_editor_fds(sess)
                    continue
            if prog not in RB.TUI_PROGS and prog not in ("ssh", "zssh",
                                                         "mosh", "telnet",
                                                         "sftp"):
                continue
            try:
                _pcwd = os.readlink("/proc/%d/cwd" % fg)
            except OSError:
                _pcwd = getattr(leaf, "cwd", "")
            sess = {
                "pgid": fg, "prog": prog,
                "argv": [a for a in argv[1:] if not a.startswith("-")],
                "cwd": _pcwd,
                "tab": getattr(leaf, "tab_id", ""),
                "t0": now, "snap_t": now,
                "screen": self._snap(leaf)}
            if prog in self.EDIT_PROGS:
                # snapshot the file being edited so closing the editor can
                # produce a real edit step (before/after diff + explanation)
                base = sess["cwd"] or os.path.expanduser("~")
                for a in sess["argv"]:
                    p = a if os.path.isabs(a) else os.path.join(base, a)
                    if os.path.isfile(p) or not os.path.exists(p):
                        sess["edit_path"] = os.path.normpath(p)
                        sess["edit_old"] = self._read_cap(p) or ""
                        break
            self._tui[leaf] = sess
            if prog in ("ssh", "zssh", "mosh", "telnet"):
                # 0.9.14: zssh is captured from keystrokes too. Its remote
                # log pull only yields rows when zeroshell is deployed and
                # python3 exists on the far side, so on an ordinary server
                # an ssh/zssh session recorded nothing inside the session
                # (the user's "runbook records nothing after SSH"). Pulled
                # rows are de-duplicated against these at stop().
                self._ssh_cap[leaf] = {"buf": [], "pos": 0,
                                       "uncertain": False, "echo": False}
        # panes that vanished mid-session (tab closed): close them out
        for leaf in list(self._tui):
            if leaf not in live:
                self._tui_close(leaf, now)
        return True

    def build(self, title=None, keep_failed=False):
        """Full Zeyad Runbook build: returns (md, html, sh, zrunbook) paths."""
        import json as _j
        try:
            meta = _j.load(open(self.meta))
        except Exception:
            meta = {}
        return RB.build(self.log, title=title or meta.get("title"),
                        keep_failed=keep_failed)

def load_conf():
    try:
        with open(conf_read_path("config.json")) as f:
            c = json.load(f)
        for k, v in DEFAULT_CONF.items():
            c.setdefault(k, v)
        return migrate_conf(c)
    except Exception:
        return migrate_conf(dict(DEFAULT_CONF))

def save_conf(c):
    with open(conf_write_path("config.json"), "w") as f:
        json.dump(c, f, indent=2)

def load_runbooks():
    try:
        with open(conf_read_path("runbooks.json")) as f:
            return json.load(f)
    except Exception:
        return {}

def save_runbooks(b):
    with open(conf_write_path("runbooks.json"), "w") as f:
        json.dump(b, f, indent=2)

BASHRC = os.environ.get("ZTERMINAL_BASHRC", "/usr/share/zterminal/zterminal-bashrc")

def pick_shell(conf):
    if conf.get("shell") and os.path.exists(conf["shell"]):
        return conf["shell"]
    if os.path.exists("/usr/lib/zeroshell/zeroshell.py"):
        return "/usr/lib/zeroshell/zeroshell.py"
    return os.environ.get("SHELL") or "/bin/bash"

class TermLeaf(Gtk.Box):
    """One VTE terminal; optional background image drawn via CSS underneath."""
    def __init__(self, app, argv=None):
        super().__init__()
        self.app = app
        self.argv = argv
        self.tab_id = app.next_tab_id() if hasattr(app, "next_tab_id") else ""
        self.shell_pgid = None
        self.css = Gtk.CssProvider()
        self.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.term = Vte.Terminal()
        self.term.set_scrollback_lines(10000)
        self.term.set_mouse_autohide(True)
        self.pack_start(self.term, True, True, 0)
        self.dead = False
        self.dead_status = None
        self.term.connect("child-exited", self._dead)
        self.out_buf = ""
        self.term.connect("commit", self._commit)
        try:
            self.term.connect("current-directory-uri-changed", self._cwd_changed)
        except Exception:
            pass
        try:
            rx = Vte.Regex.new_for_match(URL_RX, len(URL_RX.encode()), 0x00080000 | 0x40000000 | 0x00000400)
            self.url_tag = self.term.match_add_regex(rx, 0)
            self.term.match_set_cursor_name(self.url_tag, "pointer")
        except Exception:
            self.url_tag = None
        self.term.connect("button-press-event", self._click)
        self.term.connect("key-press-event", self._key_press)
        self.term.show()
        self.spawn()
        self.apply_conf()
        self.term.connect("notify::has-focus", lambda *a: app.on_focus(self))

    def spawn(self):
        if self.argv:
            cmd = self.argv
        else:
            sh = pick_shell(self.app.conf)
            if sh.endswith("bash") and os.path.exists(BASHRC):
                cmd = [sh, "--rcfile", BASHRC]
            else:
                cmd = [sh]
        self.shell_cmd = " ".join(cmd)
        self.via_hook = bool(
            self.shell_cmd.endswith("--rcfile " + BASHRC)
            or (" bash --rcfile " in " " + self.shell_cmd + " ")
            or ("zeroshell" in self.shell_cmd))   # zeroshell >= 1.20.6 hook
        env = ["TERM=xterm-256color", "COLORTERM=truecolor"]
        if self.tab_id:
            env += ["ZTERM_TAB_ID=" + self.tab_id]
        if self.app.conf.get("notify_long_cmd", True):
            env += ["ZTERM_NOTIFY=1",
                    "ZTERM_NOTIFY_AFTER=%d" % int(self.app.conf.get("notify_after", 10))]
        self._spawned = False
        self._pending_feed = []
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, os.path.expanduser("~"),
                              cmd, env, GLib.SpawnFlags.DEFAULT, None, None, -1,
                              None, self._on_spawn, None)

    def _on_spawn(self, *args):
        term, result = args[0], args[1]
        try:
            term.spawn_finish(result)
        except Exception:
            pass
        self._spawned = True
        pending, self._pending_feed = self._pending_feed, []
        for data in pending:
            term.feed_child(data)
        if self.shell_pgid is None:
            GLib.timeout_add(600, self._grab_shell_pgid)

    def feed_when_ready(self, data):
        """feed_child is silently DROPPED while the async spawn has not
        finished yet; queue the bytes and flush them from the spawn
        callback instead (this is what made SSH-profile Connect look dead)."""
        if self._spawned:
            self.term.feed_child(data)
        else:
            self._pending_feed.append(data)

    def _paste_guard(self):
        """0.9.1: pasting 2+ lines asks first (Tabby-style multiline paste
        warning); a single line pastes straight through. Opt out with
        "paste_warning": false in the conf."""
        try:
            if not self.app.conf.get("paste_warning", True):
                self.term.paste_clipboard()
                return
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            txt = cb.wait_for_text()
        except Exception:
            txt = None
        if not txt:
            return
        lines = [l for l in txt.rstrip("\n").splitlines()]
        if len(lines) <= 1:
            self._ssh_paste_capture(txt)
            self.term.paste_clipboard()
            return
        win = getattr(self.app, "win", None)
        d = Gtk.MessageDialog(
            transient_for=win, flags=Gtk.DialogFlags.MODAL,
            type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text="Paste %d lines?" % len(lines))
        d.format_secondary_text(
            "The clipboard holds more than one line - every line runs as "
            "its own command in the shell. First line: " +
            (lines[0][:80] if lines else ""))
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Paste", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if ok:
            self._ssh_paste_capture(txt)
            self.term.paste_clipboard()

    def _ssh_paste_capture(self, txt):
        """0.9.2: during a plain-ssh capture, clipboard text is replayed
        into the recorder line-wise so pasted commands are logged too."""
        try:
            rec = getattr(self.app, "recorder", None)
            if rec is not None and self in getattr(rec, "_ssh_cap", {}):
                rec.ssh_paste_text(self, txt)
        except Exception:
            pass

    def _key_press(self, term, event):
        if self.dead and event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter,
                                          Gdk.KEY_ISO_Enter):
            self.restart()
            return True
        try:
            if self.app._chord_key(term, event.keyval, event.keycode,
                                   event.state):
                return True
        except Exception:
            pass
        if _QUAKE and event.keyval == Gdk.KEY_Escape:
            self.app.quake_toggle()
            return True
        try:
            rec = getattr(self.app, "recorder", None)
            if rec is not None:
                if self in getattr(rec, "_ssh_cap", {}):
                    rec.ssh_key(self, event)
                rec.editor_key(self, event)
        except Exception:
            pass
        """v0.8.7: Ctrl+Shift+C copies the selection (or, with no terminal
        selection, forwards CSI-u 99;6u so the line editor can copy its own
        highlight), Ctrl+Shift+V pastes (bracketed paste when the app
        enabled it - works over ssh, it is just pty bytes), Ctrl+Shift+A
        forwards CSI-u 97;6u (select-all) to the child."""
        st = event.state
        if (st & Gdk.ModifierType.CONTROL_MASK) and \
                (st & Gdk.ModifierType.SHIFT_MASK):
            kv = event.keyval
            if kv in (Gdk.KEY_C, Gdk.KEY_c):
                if term.get_has_selection():
                    term.copy_clipboard_format(Vte.Format.TEXT)
                else:
                    term.feed_child(b"\x1b[99;6u")
                return True
            if kv in (Gdk.KEY_V, Gdk.KEY_v):
                self._paste_guard()
                return True
            if kv in (Gdk.KEY_A, Gdk.KEY_a):
                term.feed_child(b"\x1b[97;6u")
                return True
        return False

    def _click(self, term, event):
        if event.button == 3:
            self._popup_menu(event)
            return True
        if self.url_tag is None or event.button != 1 or not (event.state & Gdk.ModifierType.CONTROL_MASK):
            return False
        tag, text = None, None
        try:
            text, tag = self.term.match_check_event(event)
        except Exception:
            return False
        if text and tag == self.url_tag:
            Gio.AppInfo.launch_default_for_uri(text, None)
            return True
        return False

    def _ctx_menu(self, has_sel, url):
        m = Gtk.Menu()
        def item(label, cb, sensitive=True):
            it = Gtk.MenuItem(label=label)
            it.connect("activate", cb)
            it.set_sensitive(sensitive)
            m.append(it)
            return it
        item("Copy", lambda *a: self.term.copy_clipboard_format(Vte.Format.TEXT), has_sel)
        item("Paste", lambda *a: self._paste_guard())
        item("Select all", lambda *a: self.term.select_all())
        m.append(Gtk.SeparatorMenuItem())
        item("Open link", lambda *a: Gio.AppInfo.launch_default_for_uri(url, None), bool(url))
        m.append(Gtk.SeparatorMenuItem())
        item("Split right", lambda *a: self.app.split(Gtk.Orientation.HORIZONTAL))
        item("Split down", lambda *a: self.app.split(Gtk.Orientation.VERTICAL))
        item("New tab", lambda *a: self.app.new_tab())
        m.append(Gtk.SeparatorMenuItem())
        item("Zoom in", lambda *a: self.app.zoom(1))
        item("Zoom out", lambda *a: self.app.zoom(-1))
        item("Zoom reset", lambda *a: self.app.zoom(0))
        m.show_all()
        return m

    def _popup_menu(self, event):
        url = None
        if self.url_tag is not None:
            try:
                text, tag = self.term.match_check_event(event)
                if text and tag == self.url_tag:
                    url = text
            except Exception:
                pass
        try:
            has_sel = self.term.get_has_selection()
        except Exception:
            has_sel = False
        self._ctx_menu(has_sel, url).popup_at_pointer(event)

    def apply_conf(self):
        c = self.app.conf
        pal = effective_palette(c)
        bg = Gdk.RGBA(); bg.parse(pal["bg"])
        bg.alpha = c["opacity"] / 100.0
        fg = Gdk.RGBA(); fg.parse(pal["fg"])
        self.term.set_colors(fg, bg, rgba_list(pal["colors"]))
        self.term.set_bold_is_bright(True)
        self.term.set_font(Pango.FontDescription(c["font"]))
        self.term.set_font_scale(float(c.get("font_scale", 1.0)))
        img = c.get("bg_image") or ""
        if img and os.path.exists(img):
            uri = GLib.filename_to_uri(os.path.abspath(img), None)
            self.css.load_from_data((".zterm-bg-%d { background-image: url('%s');"
                                     " background-size: cover; }" % (id(self), uri)).encode())
            ctx = self.get_style_context()
            for cls in ctx.list_classes():
                ctx.remove_class(cls)
            ctx.add_class("zterm-bg-%d" % id(self))
        else:
            self.css.load_from_data(b"")

    def _cwd_changed(self, *a):
        try:
            uri = self.term.get_current_directory_uri()
            if uri:
                from urllib.parse import urlparse, unquote
                self.cwd = unquote(urlparse(uri).path)
        except Exception:
            pass

    def _commit(self, t, txt, size):
        # rolling plain-output buffer: runbook screen snapshots read this
        # (VTE 0.68 get_text returns NULL through the deprecated
        # attributes path, so the widget's text cannot be read back)
        try:
            self.out_buf = (self.out_buf + (txt or ""))[-65536:]
        except Exception:
            pass
        try:
            self.app.recorder.feed(
                t, txt, hook_covered=getattr(self, "via_hook", False),
                cwd=getattr(self, "cwd", ""))
        except Exception:
            pass
        try:
            rec = getattr(self.app, "recorder", None)
            if rec is not None and self in getattr(rec, "_ssh_cap", {}):
                rec.notify_output(self)
        except Exception:
            pass

    def _grab_shell_pgid(self):
        try:
            self.shell_pgid = os.tcgetpgrp(self.term.get_pty().get_fd())
        except Exception:
            pass
        return False

    def _dead(self, term=None, status=None):
        if _HOLD:
            # --hold: keep the pane open after the command exits
            try:
                self.term.feed(("\r\n[process exited - pane held open "
                                "by --hold]\r\n").encode())
            except Exception:
                pass
            return
        # 0.9.14: a shell that dies must never take the window with it. The
        # old code called close_leaf() here, so a shell killed by a broken
        # ~/.bashrc (set -e, an ERR trap, a bad hook) made the whole app
        # disappear while nothing was being typed. Keep the pane, say why,
        # and let Enter start a fresh shell.
        try:
            code = int(status) if status is not None else None
        except Exception:
            code = None
        self.dead = True
        self.dead_status = code
        try:
            log_crash_line("shell exited: tab=%s status=%s cmd=%s"
                           % (self.tab_id, code, self.shell_cmd))
        except Exception:
            pass
        if self.argv:
            # an explicit command (zterminal -e ...) finished: old behaviour
            self.app.close_leaf(self)
            return
        why = ("status %d" % code) if code is not None else "no status"
        msg = ("\r\n[shell exited (%s) - press Enter to start a new shell, "
               "or Ctrl+Shift+W to close this tab]\r\n" % why)
        try:
            self.term.feed(msg.encode())
        except Exception:
            pass

    def restart(self):
        """Start a fresh shell in this pane after the old one exited."""
        if not self.dead:
            return False
        self.dead = False
        self.dead_status = None
        self.shell_pgid = None
        try:
            self.term.reset(True, True)
        except Exception:
            pass
        self.spawn()
        return True

class TermPage(Gtk.Box):
    """A tab page: a binary tree of Gtk.Paned splits with TermLeaf leaves."""
    def __init__(self, app, argv=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app = app
        self.root_leaf = TermLeaf(app, argv)
        self.pack_start(self.root_leaf, True, True, 0)

    def leaves(self):
        out = []
        def walk(w):
            if isinstance(w, TermLeaf):
                out.append(w)
            elif isinstance(w, Gtk.Paned):
                for child in (w.get_child1(), w.get_child2()):
                    if child: walk(child)
        walk(self.root_leaf if self.root_leaf.get_parent() is None else self.get_children()[0])
        return out

    def focused_leaf(self):
        for l in self.leaves():
            if l.term.has_focus():
                return l
        ls = self.leaves()
        return ls[-1] if ls else None

    def split(self, orientation, leaf=None):
        leaf = leaf or self.focused_leaf() or self.root_leaf
        parent = leaf.get_parent()
        paned = Gtk.Paned(orientation=orientation)
        paned.set_wide_handle(True)
        if parent is self:
            self.remove(leaf)
            self.pack_start(paned, True, True, 0)
        else:  # parent is a Gtk.Paned
            pos = 1 if parent.get_child1() is leaf else 2
            parent.remove(leaf)
            if pos == 1: parent.add1(paned)
            else: parent.add2(paned)
        paned.add1(leaf)
        nl = TermLeaf(self.app)
        paned.add2(nl)
        paned.show_all()
        leaf.last_paned = paned
        def _center(p=paned, o=orientation):
            a = p.get_allocation()
            size = a.width if o == Gtk.Orientation.HORIZONTAL else a.height
            if size > 40:
                p.set_position(size // 2)
            return False
        GLib.idle_add(_center)
        nl.term.grab_focus()

    def serialize(self):
        def walk(w):
            if isinstance(w, TermLeaf):
                uri = w.term.get_current_directory_uri()
                cwd = GLib.filename_from_uri(uri)[0] if uri else ""
                return ["leaf", cwd or os.path.expanduser("~")]
            a, b = w.get_child1(), w.get_child2()
            total = w.get_allocated_width() if w.get_orientation() == Gtk.Orientation.HORIZONTAL else w.get_allocated_height()
            pos = w.get_position()
            return ["split", "h" if w.get_orientation() == Gtk.Orientation.HORIZONTAL else "v",
                    (pos / total) if total > 0 else 0.5, walk(a), walk(b)]
        top = self.get_children()[0] if self.get_children() else self.root_leaf
        return walk(top)

    def restore(self, node):
        if node[0] == "leaf":
            return
        # split the root leaf, then restore children into the two panes
        self.split(Gtk.Orientation.HORIZONTAL if node[1] == "h" else Gtk.Orientation.VERTICAL)

    def remove_leaf(self, leaf):
        parent = leaf.get_parent()
        if isinstance(parent, Gtk.Paned):
            sib = parent.get_child1() if parent.get_child2() is leaf else parent.get_child2()
            gp = parent.get_parent()
            parent.remove(sib)
            if isinstance(gp, Gtk.Paned):
                if gp.get_child1() is parent:
                    gp.remove(parent); gp.add1(sib)
                else:
                    gp.remove(parent); gp.add2(sib)
            elif gp is self:
                self.remove(parent)
                self.pack_start(sib, True, True, 0)
            sib.show_all()
        elif parent is self and len(self.leaves()) > 0:
            pass  # last leaf in tab: tab closed by caller

class SearchBar(Gtk.Box):
    """Scrollback search (Ctrl+Shift+F)."""
    def __init__(self, app):
        super().__init__(spacing=6, margin=4)
        self.app = app
        self.entry = Gtk.SearchEntry()
        self.entry.set_size_request(260, -1)
        self.entry.connect("search-changed", lambda e: self.search(0))
        self.entry.connect("activate", lambda e: self.search(1))
        self.pack_start(self.entry, False, False, 0)
        nb = Gtk.Button.new_from_icon_name("go-down-symbolic", Gtk.IconSize.MENU)
        nb.connect("clicked", lambda b: self.search(1))
        pb = Gtk.Button.new_from_icon_name("go-up-symbolic", Gtk.IconSize.MENU)
        pb.connect("clicked", lambda b: self.search(-1))
        xb = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        xb.connect("clicked", lambda b: self.hide())
        for w in (nb, pb, xb):
            self.pack_start(w, False, False, 0)

    def term(self):
        p = self.app.current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            return l.term if l else None
        return None

    def search(self, direction):
        t = self.term()
        q = self.entry.get_text()
        if not t or not q:
            return
        try:
            rx = Vte.Regex.new_for_search(q, len(q.encode()), 0x00080000 | 0x40000000 | 0x00000400)
            t.search_set_regex(rx, 0)
        except Exception:
            try:
                t.search_set_gregex(GLib.Regex.new(q, 0, 0), 0)
            except Exception:
                return
        t.search_set_wrap_around(True)
        if direction >= 0:
            t.search_find_next()
        else:
            t.search_find_previous()

IMG_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico")

FM_LOGO_DIR = "/usr/share/zterminal/logos"
if not os.path.isdir(FM_LOGO_DIR):
    FM_LOGO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "..", "share", "zterminal", "logos")

FM_EXT_LOGO = {
    ".py": "python.png", ".sh": "bash.png", ".bash": "bash.png",
    ".deb": "debian.png",
}
FM_NAME_LOGO = {
    "dockerfile": "docker.png", "docker-compose.yml": "docker.png",
    "docker-compose.yaml": "docker.png", ".git": "git.png",
    ".gitignore": "git.png", "docker": "docker.png", "git": "git.png",
    "python": "python.png", "linux": "linux.png", "ubuntu": "ubuntu.png",
    "debian": "debian.png", "arch": "arch-linux.png", "arch-linux": "arch-linux.png",
}
LOGO_PIX = {}


def fm_logo_pixbuf(name, is_dir):
    """Shipped brand-logo pixbuf for known tech files/dirs, else None."""
    key = FM_NAME_LOGO.get(name.lower())
    if not key and not is_dir:
        key = FM_EXT_LOGO.get(os.path.splitext(name)[1].lower())
    if not key:
        return None
    if key not in LOGO_PIX:
        try:
            LOGO_PIX[key] = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                os.path.join(FM_LOGO_DIR, key), 16, 16, True)
        except Exception:
            LOGO_PIX[key] = None
    return LOGO_PIX[key]


THEME_PIX = {}


def fm_icon_pixbuf(name, is_dir, is_exec):
    """16px pixbuf: brand logo when we ship one, else the theme icon."""
    pb = fm_logo_pixbuf(name, is_dir)
    if pb:
        return pb
    iname = file_icon(name, is_dir, is_exec)
    if iname not in THEME_PIX:
        try:
            THEME_PIX[iname] = Gtk.IconTheme.get_default().load_icon(iname, 16, 0)
        except Exception:
            THEME_PIX[iname] = None
    return THEME_PIX[iname]


def fm_filter_rows(rows, show_hidden, query):
    """rows: (name, is_dir, size, mtime). Drop dotfiles unless show_hidden,
    then case-insensitive substring filter."""
    if not show_hidden:
        rows = [r for r in rows if not r[0].startswith(".")]
    q = (query or "").strip().lower()
    if q:
        rows = [r for r in rows if q in r[0].lower()]
    return rows


def fm_sort_rows(rows, mode):
    """Dirs first always; then name / size / mtime / extension."""
    if mode == "size":
        key = lambda r: (not r[1], -r[2], r[0].lower())
    elif mode == "mtime":
        key = lambda r: (not r[1], -r[3], r[0].lower())
    elif mode == "type":
        key = lambda r: (not r[1], os.path.splitext(r[0])[1].lower(), r[0].lower())
    else:
        key = lambda r: (not r[1], r[0].lower())
    return sorted(rows, key=key)


def bulk_rename_names(names, pattern):
    """Apply a pattern with {name} {base} {ext} {n} to names (1-based n)."""
    out = []
    for i, nm in enumerate(names, 1):
        base, ext = os.path.splitext(nm)
        out.append(pattern.replace("{name}", nm).replace("{base}", base)
                   .replace("{ext}", ext).replace("{n}", str(i)))
    return out


def fm_safe_members(names):
    """Archive member names safe to extract: no absolute paths, no .."""
    ok = []
    for n in names:
        n = n.replace("\\", "/")
        if n.startswith("/") or n.startswith("~"):
            continue
        parts = [p for p in n.split("/") if p not in ("", ".")]
        if any(p == ".." for p in parts):
            continue
        ok.append(n)
    return ok


def fm_is_archive(name):
    ln = name.lower()
    return ln.endswith((".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2",
                       ".tbz2", ".tar.xz", ".txz"))


def fm_parse_mode(spec, cur, isdir):
    """chmod spec -> int mode, or None when invalid.
    Numeric: 755 / 0644. Symbolic: u+x, go-w, a=r, u=rwx,go=rx (rwxXst)."""
    spec = spec.strip()
    if re.fullmatch(r"[0-7]{3,4}", spec):
        return int(spec, 8)
    if not re.fullmatch(r"[ugoa+\-=rwxXst,]+", spec):
        return None
    mode = cur
    for clause in spec.split(","):
        m = re.fullmatch(r"([ugoa]*)([+\-=])([rwxXst]*)", clause)
        if not m or not m.group(3):
            return None
        who, op, perms = m.groups()
        wmask = 0
        who_set = set()
        for w in (who or "a"):
            wmask |= {"u": 0o700, "g": 0o070, "o": 0o007,
                      "a": 0o777}[w]
            who_set |= {"u", "g", "o"} if w == "a" else {w}
        rwx = 0
        for p in perms:
            if p == "r":
                rwx |= 0o444
            elif p == "w":
                rwx |= 0o222
            elif p == "x" or (p == "X" and (isdir or (cur & 0o111))):
                rwx |= 0o111
        bits = rwx & wmask
        if "s" in perms:
            if "u" in who_set:
                bits |= 0o4000
            if "g" in who_set:
                bits |= 0o2000
        if "t" in perms:
            bits |= 0o1000
        if op == "+":
            mode |= bits
        elif op == "-":
            mode &= ~bits
        else:
            mode = (mode & ~(0o777 & wmask)) | bits
    return mode


def fm_chmod_failed(out):
    low = (out or "").lower()
    return any(t in low for t in
               ("couldn't", "denied", "failure", "not permitted",
                "no such file"))


class FilePanel(Gtk.Box):
    """yazi-style file manager sidebar (F4): browse, image/text preview,
    hidden toggle, filter, sort, yank/cut/paste, chmod, archive extract,
    bulk rename, open-with, SFTP remote, cd-to-terminal."""
    SORT_MODES = ("name", "size", "mtime", "type")

    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=4)
        self.app = app
        self.backend = None   # None = local; SFTPBackend = remote
        self.view_remote = False     # Tab flips local<->remote once connected
        self._saved_local_cwd = None
        self._saved_remote_cwd = None
        self.cwd = os.path.expanduser("~")
        self.archive = None
        self.archive_sub = ""
        self._archive_file = None
        # 0.9.18: dotfiles are shown by default (the toggle still hides them)
        self.show_hidden = True
        self.filter_text = ""
        self.sort_mode = "name"
        self.clip = None      # ("copy"|"cut", [local paths])
        self.peer = None      # dual-pane: the other FilePanel
        # 0.9.1: FM tabs - each tab keeps cwd + view side + filter + sort
        self.tabbar = Gtk.Box(spacing=2)
        self.tabbar.set_no_show_all(True)
        self.pack_start(self.tabbar, False, False, 0)
        top = Gtk.Box(spacing=4)
        up = Gtk.Button.new_from_icon_name("go-up-symbolic", Gtk.IconSize.MENU)
        up.connect("clicked", lambda b: self.chdir(os.path.dirname(self.cwd)))
        ref = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.MENU)
        ref.connect("clicked", lambda b: self.reload())
        cdb = Gtk.Button(label="cd")
        cdb.set_tooltip_text("cd the focused terminal here")
        cdb.connect("clicked", self._cd_here)
        self.net_btn = Gtk.Button(label="SSH")
        self.net_btn.set_tooltip_text("browse a remote machine over SFTP")
        self.net_btn.connect("clicked", self._connect_remote)
        self.hid_btn = Gtk.Button(label=".")
        self.hid_btn.set_tooltip_text("show/hide hidden files")
        self.hid_btn.connect("clicked", self._toggle_hidden)
        self.sort_btn = Gtk.Button(label="A-z")
        self.sort_btn.set_tooltip_text("sort: name -> size -> mtime -> type")
        self.sort_btn.connect("clicked", self._cycle_sort)
        self.miller_btn = Gtk.Button(label="|||")
        self.miller_btn.set_tooltip_text(
            "miller columns: parent | here | selection - click to toggle")
        self.miller_btn.connect("clicked", self._toggle_miller)
        for w in (up, ref, cdb, self.net_btn, self.hid_btn, self.sort_btn,
                  self.miller_btn):
            top.pack_start(w, False, False, 0)
        # middle ellipsize keeps the scheme (ftp://ftps://sftp://) AND the
        # tail of the path visible instead of clipping the protocol off.
        # Ctrl+L or a click turns it into an editable entry (~ works).
        self.path = Gtk.Label(xalign=0, ellipsize=2)
        self.path_entry = Gtk.Entry()
        self.path_entry.connect("activate", self._path_done)
        self.path_entry.connect("key-press-event", self._path_entry_key)
        self.path_stack = Gtk.Stack()
        pl = Gtk.EventBox(); pl.add(self.path)
        pl.set_tooltip_text("click or Ctrl+L to type a path")
        pl.connect("button-press-event", lambda w, e: self._edit_path())
        self.path_stack.add_named(pl, "label")
        self.path_stack.add_named(self.path_entry, "entry")
        self.path_stack.show_all()
        self.path_stack.set_visible_child_name("label")
        top.pack_start(self.path_stack, True, True, 0)
        self.bmk = Gtk.MenuButton()
        self.bmk.set_image(Gtk.Image.new_from_icon_name(
            "user-bookmarks-symbolic", Gtk.IconSize.MENU))
        self.bmk.set_tooltip_text("bookmarks")
        self.bmk.set_popup(self._bookmarks_menu())
        top.pack_end(self.bmk, False, False, 0)
        self.jump_btn = Gtk.Button.new_from_icon_name(
            "go-jump-symbolic", Gtk.IconSize.MENU)
        self.jump_btn.set_tooltip_text("quick jump (Ctrl+J)")
        self.jump_btn.connect("clicked", lambda _b: self._jump_dialog())
        top.pack_end(self.jump_btn, False, False, 0)
        self.find_btn = Gtk.Button.new_from_icon_name(
            "edit-find-symbolic", Gtk.IconSize.MENU)
        self.find_btn.set_tooltip_text("find by name or content (fd/rg)")
        self.find_btn.connect("clicked", self._find_toggle)
        top.pack_end(self.find_btn, False, False, 0)
        # async job chrome: spinner + status + cancel for remote ops
        self._jobs = 0
        self._job_lock = threading.Lock()
        self._job_cancelled = False
        self.spinner = Gtk.Spinner()
        self.spinner.set_no_show_all(True)
        top.pack_end(self.spinner, False, False, 0)
        self.prog = Gtk.ProgressBar()
        self.prog.set_no_show_all(True)
        self.prog.set_show_text(True)
        self.prog.set_size_request(240, -1)
        top.pack_end(self.prog, False, False, 0)
        self._prog_total = 1
        self._prog_i = 0
        self._prog_frac = 0.0
        self._prog_visible = False
        self.cancel_btn = Gtk.Button.new_from_icon_name(
            "process-stop-symbolic", Gtk.IconSize.MENU)
        self.cancel_btn.set_tooltip_text("cancel the running transfer")
        self.cancel_btn.set_no_show_all(True)
        self.cancel_btn.connect(
            "clicked", lambda b: setattr(self, "_job_cancelled", True))
        top.pack_end(self.cancel_btn, False, False, 0)
        self.job_status = Gtk.Label(xalign=1, ellipsize=2)
        self.job_status.set_no_show_all(True)
        top.pack_end(self.job_status, False, False, 0)
        self.pack_start(top, False, False, 0)
        self.err_label = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.err_label.set_no_show_all(True)
        self.pack_start(self.err_label, False, False, 0)
        self.filter_entry = Gtk.SearchEntry()
        self.filter_entry.set_placeholder_text("filter...")
        self.filter_entry.connect("search-changed", self._filter_changed)
        self.pack_start(self.filter_entry, False, False, 0)
        # 0.9.1: find bar - name pattern (fd) and/or content text (rg)
        self.find_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                spacing=4)
        self.find_name = Gtk.Entry()
        self.find_name.set_placeholder_text("name pattern (fd)")
        self.find_name.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_name, True, True, 0)
        self.find_text = Gtk.Entry()
        self.find_text.set_placeholder_text("content text (rg)")
        self.find_text.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_text, True, True, 0)
        go = Gtk.Button(label="Find")
        go.connect("clicked", self._find_run)
        self.find_bar.pack_start(go, False, False, 0)
        x = Gtk.Button(label="x")
        x.set_tooltip_text("close find and back to the folder")
        x.connect("clicked", self._find_close)
        self.find_bar.pack_start(x, False, False, 0)
        self.find_bar.set_no_show_all(True)
        self.pack_start(self.find_bar, False, False, 0)
        self.find_active = False
        # pixbuf, name, is_dir, color, size, mtime
        self.store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, bool, str,
                                   GObject.TYPE_INT64, GObject.TYPE_INT64)
        self.view = Gtk.TreeView(model=self.store)
        self.view.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererPixbuf(), pixbuf=0))
        self.view.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=1, foreground=3))
        self.view.set_headers_visible(False)
        self.view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.view.connect("row-activated", self._open_row)
        self.view.connect("key-press-event", self._panel_key)
        self.view.get_selection().connect("changed", self._preview_sel)
        scr = Gtk.ScrolledWindow()
        scr.set_size_request(220, -1)
        scr.add(self.view)
        self.scr_list = scr
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.body.pack_start(scr, True, True, 0)
        self.pack_start(self.body, True, True, 0)
        self.view_mode = "list"   # or "miller"
        self._miller_built = False
        self.preview = Gtk.TextView(editable=False, monospace=True)
        pscr = Gtk.ScrolledWindow()
        pscr.set_size_request(-1, 140)
        pscr.add(self.preview)
        self.image = Gtk.Image()
        self.preview_stack = Gtk.Stack()
        self.preview_stack.add_named(pscr, "text")
        self.preview_stack.add_named(self.image, "image")
        self.preview_stack.set_visible_child_name("text")
        self.body.pack_start(self.preview_stack, False, False, 0)
        ops = Gtk.Box(spacing=4)
        for lbl, fn in (("+dir", self._mkdir), ("+file", self._touch),
                        ("ren", self._rename), ("ren*", self._bulk_rename),
                        ("del", self._delete)):
            b = Gtk.Button(label=lbl); b.connect("clicked", fn); ops.pack_start(b, True, True, 0)
        self.pack_start(ops, False, False, 0)
        ops2 = Gtk.Box(spacing=4)
        for lbl, tip, fn in (("yank", "copy selected", self._yank),
                             ("cut", "cut selected", self._cut),
                             ("paste", "paste here (uploads over SFTP)", self._paste),
                             ("chmod", "change permissions (755 or u+x)", self._chmod),
                             ("xtr", "extract archive here", self._extract),
                             ("open", "open with default app", self._open_with),
                             ("o\u25be", "open with: pick the app", self._open_with_menu),
                             ("link", "link the selection into a folder (symlink/hardlink)", self._link_dialog),
                             ("up^", "upload a local file to the remote", self._upload),
                             ("dnv", "download the selected remote file", self._download)):
            b = Gtk.Button(label=lbl)
            b.set_tooltip_text(tip)
            b.connect("clicked", fn)
            ops2.pack_start(b, True, True, 0)
        b = Gtk.Button(label="c>")
        b.set_tooltip_text("copy the selection to the other pane (dual view)")
        b.connect("clicked", self._copy_to_other)
        ops2.pack_start(b, True, True, 0)
        self.pack_start(ops2, False, False, 0)
        # dual-pane toggle in the top bar
        self.dual_btn = Gtk.Button.new_from_icon_name(
            "view-dual-symbolic", Gtk.IconSize.MENU)
        self.dual_btn.set_tooltip_text("dual pane: side-by-side local|remote")
        self.dual_btn.connect("clicked", lambda _b: self._dual_toggle())
        top.pack_end(self.dual_btn, False, False, 0)
        self._fm_tabs_init()
        self.reload()


    # ---------- miller columns ----------
    def _miller_build(self):
        """parent | current | selection columns (Finder/ranger style)."""
        self.m_store0 = Gtk.ListStore(GdkPixbuf.Pixbuf, str, bool, str,
                                      GObject.TYPE_INT64, GObject.TYPE_INT64)
        self.m_view0 = self._miller_view(self.m_store0)
        scr0 = Gtk.ScrolledWindow()
        scr0.set_size_request(170, -1)
        scr0.add(self.m_view0)
        self.m_store2 = Gtk.ListStore(GdkPixbuf.Pixbuf, str, bool, str,
                                      GObject.TYPE_INT64, GObject.TYPE_INT64)
        self.m_view2 = self._miller_view(self.m_store2)
        scr2 = Gtk.ScrolledWindow()
        scr2.set_size_request(170, -1)
        scr2.add(self.m_view2)
        self.m_stack = Gtk.Stack()
        self.m_stack.add_named(scr2, "dir")
        self.miller_box = Gtk.Box(spacing=2)
        self.miller_box.pack_start(scr0, True, True, 0)
        self.miller_box.pack_start(self.scr_list, True, True, 0)
        self.miller_box.pack_start(self.m_stack, True, True, 0)
        self._miller_built = True

    def _miller_view(self, store):
        v = Gtk.TreeView(model=store)
        v.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererPixbuf(),
                                           pixbuf=0))
        v.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(),
                                           text=1, foreground=3))
        v.set_headers_visible(False)
        v.connect("row-activated", self._miller_open)
        return v

    def _toggle_miller(self, b):
        if self.view_mode == "list":
            self.view_mode = "miller"
            # free widgets from the list layout FIRST (GTK refuses to
            # reparent a widget that still has a parent)
            self.body.remove(self.scr_list)
            self.body.remove(self.preview_stack)
            if not self._miller_built:
                self._miller_build()
            self.m_stack.add_named(self.preview_stack, "file")
            self.m_stack.set_visible_child_name("file")
            self.pack_start(self.miller_box, True, True, 0)
            self.reorder_child(self.miller_box, 3)   # right under filter
            self.body.hide()
            self.miller_box.show_all()
            self._miller_reload()
        else:
            self.view_mode = "list"
            self.miller_box.remove(self.scr_list)
            self.m_stack.remove(self.preview_stack)
            self.body.pack_start(self.scr_list, True, True, 0)
            self.body.pack_start(self.preview_stack, False, False, 0)
            self.remove(self.miller_box)
            self.body.show_all()
            self._miller_built = False   # reparent cleanly next time

    def _miller_fill(self, store, rows):
        store.clear()
        pal = effective_palette(self.app.conf)
        for n, isd, size, mt in rows[:500]:
            full = os.path.join(self.cwd, n)
            exe = (not isd) and not self._remote() and os.access(full, os.X_OK)
            store.append([fm_icon_pixbuf(n, isd, exe), n, isd,
                          ext_color(pal, n, isd, exe), size, mt])

    def _miller_reload(self):
        if self.view_mode != "miller":
            return
        parent = os.path.dirname(self.cwd)
        rows = self._rows_in(parent)
        self._miller_fill(self.m_store0, rows)
        # highlight the row that is the current folder
        base = os.path.basename(self.cwd.rstrip("/"))
        for i, row in enumerate(self.m_store0):
            if row[1] == base:
                self.m_view0.get_selection().select_path(Gtk.TreePath(i))
                self.m_view0.scroll_to_cell(Gtk.TreePath(i), None, False,
                                            0.0, 0.0)
                break
        self._miller_update_third()

    def _rows_in(self, path):
        """rows for an arbitrary directory, honoring filter/sort."""
        save = self.cwd
        try:
            self.cwd = path
            rows = self._rows()
        finally:
            self.cwd = save
        return fm_sort_rows(fm_filter_rows(rows, self.show_hidden,
                                           self.filter_text),
                            self.sort_mode)

    def _miller_update_third(self):
        if self.view_mode != "miller":
            return
        sel = self.selected()
        if not sel:
            self.m_stack.set_visible_child_name("file")
            return
        full, isd = sel
        if isd:
            self._miller_fill(self.m_store2, self._rows_in(full))
            self.m_stack.set_visible_child_name("dir")
        else:
            self.m_stack.set_visible_child_name("file")

    def _miller_open(self, view, path, col):
        store = view.get_model()
        row = store[path]
        name, isd = row[1], row[2]
        if view is self.m_view0:
            full = os.path.join(os.path.dirname(self.cwd), name)
        else:
            sel = self.selected()
            full = os.path.join(sel[0] if sel else self.cwd, name)
        if isd:
            self.chdir(full)

    # ---------- listing ----------
    def _remote(self):
        """True when the panel shows the REMOTE side right now."""
        return self.backend is not None and self.view_remote

    def _flip_view(self):
        """Tab: switch between the local machine and the live remote
        session, keeping both cwds and the connection itself."""
        if self.backend is None:
            return
        if self.view_remote:
            self._saved_remote_cwd = self.cwd
            self.view_remote = False
            self.cwd = self._saved_local_cwd or os.path.expanduser("~")
        else:
            self._saved_local_cwd = self.cwd
            self.view_remote = True
            self.cwd = self._saved_remote_cwd or \
                getattr(self.backend, "home", "") or "."
        self.reload()

    def _path_entry_key(self, entry, ev):
        from gi.repository import Gdk as _Gdk
        if _Gdk.keyval_name(ev.keyval) == "Escape":
            self.path_stack.set_visible_child_name("label")
            self.view.grab_focus()
            return True
        return False

    def _bookmarks_menu(self):
        menu = Gtk.Menu()

        def item(label, fn):
            it = Gtk.MenuItem(label=label)
            it.connect("activate", lambda *_a: fn())
            menu.append(it)
        item("Home (~)", lambda: self.chdir(os.path.expanduser("~")))
        item("Root (/)", lambda: self.chdir("/"))
        item("Remote home", self._go_remote_home)
        item("Local home", self._go_local_home)
        menu.show_all()
        return menu

    def _go_remote_home(self):
        if self.backend is None:
            return
        if not self.view_remote:
            self._flip_view()
        self.chdir(getattr(self.backend, "home", "") or ".")

    def _go_local_home(self):
        if self.view_remote:
            self._flip_view()
        self.chdir(os.path.expanduser("~"))

    def _edit_path(self, *_a):
        """Ctrl+L / click: turn the path bar into an editable entry."""
        self.path_entry.set_text(self.cwd)
        self.path_entry.select_region(0, -1)
        self.path_stack.set_visible_child_name("entry")
        self.path_entry.grab_focus()

    def _path_done(self, entry):
        t = entry.get_text().strip()
        self.path_stack.set_visible_child_name("label")
        if not t:
            return
        if self._remote():
            home = getattr(self.backend, "home", "") or "/"
            t = home + t[1:] if t.startswith("~") else t
            self.chdir(t)
        else:
            self.chdir(os.path.expanduser(t))

    def _path_cancel(self, entry):
        self.path_stack.set_visible_child_name("label")
        return True

    def _panel_key(self, w, ev):
        from gi.repository import Gdk as _Gdk
        key = _Gdk.keyval_name(ev.keyval)
        ctrl = ev.state & _Gdk.ModifierType.CONTROL_MASK
        if ctrl and key in ("l", "L"):
            self._edit_path()
            return True
        if ctrl and key in ("j", "J"):
            self._jump_dialog()
            return True
        if key == "Tab" and self.backend is not None:
            self._flip_view()
            return True
        return False

    def _rows(self):
        if self._remote():
            try:
                rows = self.backend.ls(self.cwd)
                self._show_err("")
                return rows
            except BackendError as e:
                self._show_err(str(e))
                return []
            except Exception as e:
                self._show_err("%s: %s" % (type(e).__name__, e))
                return []
        if getattr(self, "archive", None):
            return fm_archive_list(self.archive, self.archive_sub)
        try:
            names = os.listdir(self.cwd)
        except OSError:
            return []
        rows = []
        for n in names:
            full = os.path.join(self.cwd, n)
            isd = os.path.isdir(full)
            try:
                st = os.stat(full)
                rows.append((n, isd, 0 if isd else st.st_size, int(st.st_mtime)))
            except OSError:
                rows.append((n, isd, 0, 0))
        return rows

    _err_active = False
    _note_active = False

    def _show_note(self, text):
        """Neutral (amber) status line: empty listing, hidden-only dir, ..."""
        self._err_active = False
        self._note_active = True
        self.err_label.set_markup('<span foreground="#e0af68">%s</span>'
                                  % GLib.markup_escape_text(text))
        self.err_label.show()

    def _hide_note(self):
        self._note_active = False
        if not self._err_active:
            self.err_label.hide()

    def _show_err(self, text, keep=False):
        """Visible error line under the path bar (never a silent empty list)."""
        if keep:
            self._keep_err = True
        elif not text and getattr(self, "_keep_err", False):
            self._keep_err = False
            return
        if text:
            self._err_active = True
            self._note_active = False
            self.err_label.set_markup('<span foreground="#ff6b6b">%s</span>'
                                      % GLib.markup_escape_text(text))
            self.err_label.show()
        else:
            self._err_active = False
            if not self._note_active:
                self.err_label.hide()

    # ---------- async jobs: remote ops NEVER run on the GTK main loop ----------
    def _start_job(self, label, work, on_done=None, on_error=None,
                   cancellable=False):
        """Run work() in a worker thread behind the panel lock (one op on
        the connection at a time). Spinner + status while any job runs.
        on_done(result) runs on the main loop; errors go to on_error or
        the panel error line."""
        self._jobs += 1
        self.job_status.set_text(label)
        self.job_status.show()
        self.spinner.show()
        self.spinner.start()
        if cancellable:
            self.cancel_btn.show()

        def runner():
            res, err = None, None
            with self._job_lock:
                try:
                    res = work()
                except Exception as e:
                    err = e
            GLib.idle_add(self._finish_job, label, res, err,
                          on_done, on_error)
        threading.Thread(target=runner, daemon=True).start()

    def _finish_job(self, label, res, err, on_done, on_error):
        self._jobs -= 1
        if self._jobs <= 0:
            self._jobs = 0
            self.spinner.stop()
            self.spinner.hide()
            self.cancel_btn.hide()
            self.job_status.set_text("")
            self.job_status.hide()
            self._prog_hide()
            self._job_cancelled = False
        if err is not None:
            if on_error:
                on_error(err)
            else:
                self._show_err("%s failed: %s" % (label, err))
        elif on_done:
            on_done(res)
        return False

    # ---------- per-file transfer progress (0.9.6) ----------
    def _prog_reset(self, total):
        self._prog_total = max(1, int(total))
        self._prog_i = 0
        self._prog_frac = 0.0
        self._prog_visible = True
        GLib.idle_add(self._prog_show, 0.0, "0 / %d" % self._prog_total)

    def _prog_show(self, frac, text):
        try:
            self.prog.set_fraction(max(0.0, min(1.0, frac)))
            self.prog.set_text(text)
            if getattr(self, "_prog_visible", False):
                self.prog.show()
        except Exception:
            pass
        return False

    def _prog_file(self, name):
        self._prog_i += 1
        self._prog_frac = 0.0
        self._prog_done = 0
        GLib.idle_add(self._prog_show,
                      (self._prog_i - 1) / float(self._prog_total),
                      "%d / %d  %s" % (self._prog_i, self._prog_total, name))

    def _prog_bytes(self, done, size):
        if not size:
            # server did not report a size: show bytes moved, no fraction
            if done - getattr(self, "_prog_done", 0) < 256 * 1024:
                return
            self._prog_done = done
            GLib.idle_add(self._prog_show, self._prog_frac,
                          "%d / %d  %s" % (self._prog_i, self._prog_total,
                                           fm_hsize(done)))
            return
        f = min(1.0, done / float(size))
        if f < 1.0 and f <= self._prog_frac + 0.02:
            return
        self._prog_frac = f
        GLib.idle_add(
            self._prog_show,
            (self._prog_i - 1 + f) / float(self._prog_total),
            "%d / %d  %s / %s" % (self._prog_i, self._prog_total,
                                  fm_hsize(done), fm_hsize(size)))

    def _prog_hide(self):
        self._prog_visible = False
        try:
            self.prog.hide()
            self.prog.set_fraction(0.0)
            self.prog.set_text("")
        except Exception:
            pass

    def _xfer_cb(self, size=None):
        """cancel + byte counter for one file; raising aborts the transfer"""
        state = {"done": 0}

        def cb(block):
            self._check_cancel()
            try:
                state["done"] += len(block)
            except TypeError:
                pass
            self._prog_bytes(state["done"], size)
        return cb

    def _count_files(self, local):
        if not os.path.isdir(local):
            return 1
        n = 0
        for _root, _dirs, files in os.walk(local):
            n += len(files)
        return max(1, n)

    def _check_cancel(self, _block=None):
        """transfer callback: raising here aborts the FTP/SFTP transfer"""
        if self._job_cancelled:
            raise BackendError("cancelled")

    def reload(self):
        self.find_active = False
        self.store.clear()
        if getattr(self, "view_mode", "list") == "miller":
            self._miller_reload()
        self.path.set_text((((("ftps" if getattr(self.backend, "tls", False) else "ftp") if getattr(self.backend, "kind", "sftp") == "ftp" else "sftp") + "://" + self.backend.host) if self._remote() else "") + self.cwd)
        if self._remote():
            self._start_job("list " + self.cwd, self._fetch_rows,
                            self._populate)
        else:
            self._populate(self._rows())

    def _fetch_rows(self):
        """worker-thread listing; raises so the job machinery reports it"""
        return self.backend.ls(self.cwd)

    def _populate(self, raw_rows):
        self._show_err("")   # a good listing clears any prior error line
        rows = fm_sort_rows(fm_filter_rows(raw_rows, self.show_hidden,
                                           self.filter_text), self.sort_mode)
        if not rows and not self._err_active:
            if raw_rows:
                self._show_note("%d hidden item(s) in %s - press . to show "
                                "hidden files" % (len(raw_rows), self.cwd))
            else:
                self._show_note("0 entries in %s" % self.cwd)
        elif rows and self._note_active:
            self._hide_note()
        pal = effective_palette(self.app.conf)
        for n, isd, size, mt in rows[:500]:
            full = os.path.join(self.cwd, n)
            exe = (not isd) and not self._remote() and os.access(full, os.X_OK)
            self.store.append([fm_icon_pixbuf(n, isd, exe), n, isd,
                               ext_color(pal, n, isd, exe), size, mt])

    # ---------- find (fd/rg) ----------
    def _find_toggle(self, _b=None):
        if self.find_bar.get_visible():
            self._find_close(None)
        else:
            self.find_bar.set_no_show_all(False)
            self.find_bar.show_all()
            self.find_name.grab_focus()

    def _find_close(self, _b):
        self.find_bar.hide()
        self.find_bar.set_no_show_all(True)
        self.find_active = False
        self.reload()

    def _find_run(self, _b=None):
        name_pat = self.find_name.get_text().strip()
        text_pat = self.find_text.get_text().strip()
        if not name_pat and not text_pat:
            return
        if self._remote():
            self._show_err("find works on local folders only (the remote "
                           "side has no shell)")
            return
        self._start_job(
            "find",
            lambda: self._find_work(name_pat, text_pat),
            self._find_populate)

    def _find_work(self, name_pat, text_pat):
        """worker thread: fd for names, rg for content; find/grep
        fallbacks. Returns a capped list of relative paths."""
        import subprocess

        def run(argv):
            try:
                out = subprocess.run(
                    argv, cwd=self.cwd, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, timeout=15).stdout
            except (OSError, subprocess.TimeoutExpired):
                return None
            return [l for l in out.decode("utf-8", "replace").splitlines()
                    if l.strip()]

        name_hits = text_hits = None
        if name_pat:
            argv = None
            for fd in ("fd", "fdfind"):
                if any(os.access(os.path.join(d, fd), os.X_OK)
                       for d in os.environ.get("PATH", "").split(os.pathsep)):
                    argv = [fd, "--color", "never", "--max-results", "2000"]
                    if self.show_hidden:
                        argv.append("--hidden")
                    argv += ["--", name_pat]
                    break
            name_hits = run(argv) if argv else None
            if name_hits is None:   # find fallback (also on fd error)
                name_hits = run(["find", ".", "-iname", "*%s*" % name_pat])
            name_hits = [p[2:] if p.startswith("./") else p
                         for p in (name_hits or [])]
        if text_pat:
            argv = None
            for rg in ("rg",):
                if any(os.access(os.path.join(d, rg), os.X_OK)
                       for d in os.environ.get("PATH", "").split(os.pathsep)):
                    argv = [rg, "-l", "-S", "--color", "never", "--",
                            text_pat]
                    break
            text_hits = run(argv) if argv else None
            if text_hits is None:   # grep fallback
                text_hits = run(["grep", "-rIl", "--exclude-dir=.git",
                                 "--", text_pat, "."])
            text_hits = [p[2:] if p.startswith("./") else p
                         for p in (text_hits or [])]
        if name_hits is not None and text_hits is not None:
            keep = set(text_hits)
            hits = [p for p in name_hits if p in keep]
        else:
            hits = name_hits if name_hits is not None else (text_hits or [])
        return hits[:500]

    def _find_populate(self, hits):
        self.find_active = True
        self.store.clear()
        self._show_err("")
        if not hits:
            self._show_note("no matches")
            return
        if self._note_active:
            self._hide_note()
        pal = effective_palette(self.app.conf)
        shown = 0
        for rel in hits:
            full = os.path.join(self.cwd, rel)
            try:
                st = os.stat(full)
            except OSError:
                continue
            isd = os.path.isdir(full)
            exe = (not isd) and os.access(full, os.X_OK)
            self.store.append([fm_icon_pixbuf(rel, isd, exe), rel, isd,
                               ext_color(pal, rel, isd, exe),
                               int(st.st_size), int(st.st_mtime)])
            shown += 1
        self.path.set_text("find: %d match(es) in %s" % (shown, self.cwd))

    # ---------- quick jump ----------
    def _jump_candidates(self):
        """zoxide when installed, else the panel's own visited-dirs
        history (most recent first)."""
        import subprocess
        for z in ("zoxide",):
            if any(os.access(os.path.join(d, z), os.X_OK)
                   for d in os.environ.get("PATH", "").split(os.pathsep)):
                try:
                    out = subprocess.run(
                        [z, "query", "-l"], stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, timeout=4).stdout
                    dirs = [l for l in out.decode("utf-8", "replace")
                            .splitlines() if os.path.isdir(l)]
                    if dirs:
                        return dirs
                except (OSError, subprocess.TimeoutExpired):
                    pass
        return list(self.app.conf.get("dir_history", []))

    def _jump_dialog(self):
        win = getattr(self.app, "win", None)
        d = Gtk.Dialog(title="Jump to folder", transient_for=win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        entry = Gtk.SearchEntry()
        entry.set_placeholder_text("type to filter...")
        box.pack_start(entry, False, False, 0)
        lb = Gtk.ListBox()
        scr = Gtk.ScrolledWindow()
        scr.set_size_request(380, 260)
        scr.add(lb)
        box.pack_start(scr, True, True, 0)
        cands = self._jump_candidates()

        def refill(*_a):
            q = entry.get_text().lower()
            for ch in list(lb.get_children()):
                lb.remove(ch)
            n = 0
            for p in cands:
                if q and q not in p.lower():
                    continue
                row = Gtk.ListBoxRow()
                row.path = p
                row.add(Gtk.Label(label=p, xalign=0, margin=4))
                lb.add(row)
                n += 1
                if n >= 200:
                    break
            lb.show_all()

        def jump(_lb, row):
            if row is not None and os.path.isdir(row.path):
                if self._remote():
                    self._flip_view()
                self.chdir(row.path)
                d.destroy()

        lb.connect("row-activated", jump)
        entry.connect("search-changed", refill)
        entry.connect("activate", lambda _e: jump(
            lb, lb.get_selected_row() or lb.get_row_at_index(0)))
        refill()
        d.show_all()
        entry.grab_focus()
        d.run()
        d.destroy()

    def _toggle_hidden(self, b):
        self.show_hidden = not self.show_hidden
        self.reload()

    def _cycle_sort(self, b):
        i = (self.SORT_MODES.index(self.sort_mode) + 1) % len(self.SORT_MODES)
        self.sort_mode = self.SORT_MODES[i]
        self.sort_btn.set_label({"name": "A-z", "size": "Sz", "mtime": "Tm",
                                 "type": "Ty"}[self.sort_mode])
        self.reload()

    def _filter_changed(self, e):
        self.filter_text = e.get_text()
        self.reload()

    # ---------- dual pane ----------
    def _dual_toggle(self):
        app = self.app
        if hasattr(app, "_fm_dual_toggle"):
            app._fm_dual_toggle()
        else:
            self._show_err("dual view needs the full zterminal window")

    def _copy_to_other(self, _b=None):
        peer = getattr(self, "peer", None)
        if peer is None:
            self._show_err("no second pane - press the dual-pane button first")
            return
        rows = self._selected_rows()
        if not rows:
            return
        src_remote = self._remote()
        dst_remote = peer._remote()
        if src_remote and dst_remote:
            self._show_err("both panes show the remote; nothing to copy "
                           "between")
            return

        def work():
            import shutil
            self._prog_reset(len(rows))
            for full, isd, _name in rows:
                self._prog_file(os.path.basename(full))
                dst = os.path.join(peer.cwd, os.path.basename(full))
                if src_remote:
                    self.backend.get(full, dst, callback=self._xfer_cb())
                elif dst_remote:
                    peer.backend.put(full, dst, callback=self._xfer_cb())
                elif isd:
                    shutil.copytree(full, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(full, dst)

        self._start_job("copy to other pane", work, lambda _r: peer.reload())

    # ---------- FM tabs ----------
    def _fm_tab_state(self):
        return {"cwd": self.cwd, "view_remote": self.view_remote,
                "filter": self.filter_text, "sort": self.sort_mode,
                "hidden": self.show_hidden}

    def _fm_tabs_init(self):
        self.fm_tabs = [self._fm_tab_state()]
        self.fm_tab_idx = 0
        self._fm_tabbar_rebuild()

    def _fm_tab_apply(self, st):
        self.cwd = st["cwd"]
        self.view_remote = st["view_remote"] and self.backend is not None
        self.filter_text = st["filter"]
        self.sort_mode = st["sort"]
        self.show_hidden = st["hidden"]
        self.filter_entry.handler_block_by_func(self._filter_changed)
        self.filter_entry.set_text(self.filter_text)
        self.filter_entry.handler_unblock_by_func(self._filter_changed)
        self.reload()

    def _fm_tabbar_rebuild(self):
        for ch in list(self.tabbar.get_children()):
            self.tabbar.remove(ch)
        self.tabbar.set_no_show_all(False)
        for i, st in enumerate(self.fm_tabs):
            lab = os.path.basename(st["cwd"].rstrip("/")) or "/"
            if st.get("view_remote"):
                lab += " @"
            b = Gtk.ToggleButton(label=lab)
            b.set_active(i == self.fm_tab_idx)
            b.connect("clicked", lambda _b, j=i: self._fm_tab_switch(j))
            self.tabbar.pack_start(b, False, False, 0)
            if len(self.fm_tabs) > 1:
                x = Gtk.Button(label="x")
                x.set_tooltip_text("close this folder tab")
                x.connect("clicked", lambda _b, j=i: self._fm_tab_close(j))
                self.tabbar.pack_start(x, False, False, 0)
        plus = Gtk.Button(label="+")
        plus.set_tooltip_text("new folder tab")
        plus.connect("clicked", lambda _b: self._fm_tab_new())
        self.tabbar.pack_start(plus, False, False, 0)
        self.tabbar.show_all()

    def _fm_tab_switch(self, j):
        if j == self.fm_tab_idx:
            self._fm_tabbar_rebuild()
            return
        self.fm_tabs[self.fm_tab_idx] = self._fm_tab_state()
        self.fm_tab_idx = j
        self._fm_tab_apply(self.fm_tabs[j])
        self._fm_tabbar_rebuild()

    def _fm_tab_new(self):
        self.fm_tabs[self.fm_tab_idx] = self._fm_tab_state()
        self.fm_tabs.append({"cwd": os.path.expanduser("~"),
                             "view_remote": False, "filter": "",
                             "sort": "name", "hidden": False})
        self.fm_tab_idx = len(self.fm_tabs) - 1
        self._fm_tab_apply(self.fm_tabs[self.fm_tab_idx])
        self._fm_tabbar_rebuild()

    def _fm_tab_close(self, j):
        self.fm_tabs[self.fm_tab_idx] = self._fm_tab_state()
        del self.fm_tabs[j]
        if not self.fm_tabs:
            self.fm_tabs.append({"cwd": os.path.expanduser("~"),
                                 "view_remote": False, "filter": "",
                                 "sort": "name", "hidden": False})
        self.fm_tab_idx = min(self.fm_tab_idx, len(self.fm_tabs) - 1)
        self._fm_tab_apply(self.fm_tabs[self.fm_tab_idx])
        self._fm_tabbar_rebuild()

    # ---------- selection ----------
    def _selected_rows(self):
        m, paths = self.view.get_selection().get_selected_rows()
        out = []
        for p in paths:
            it = m.get_iter(p)
            out.append((os.path.join(self.cwd, m[it][1]), m[it][2], m[it][1]))
        return out

    def selected(self):
        m, paths = self.view.get_selection().get_selected_rows()
        if not paths:
            return (None, False)
        it = m.get_iter(paths[0])
        return (os.path.join(self.cwd, m[it][1]), m[it][2])

    # ---------- remote ----------
    def _connect_remote(self, b):
        if self.backend is not None:
            self.backend = None
            self.view_remote = False
            self._saved_remote_cwd = None
            self._saved_local_cwd = None
            self.cwd = os.path.expanduser("~")
            self.net_btn.set_label("SSH")
            self.reload()
            return
        if SFTPBackend is None:
            return
        d = Gtk.Dialog(title="Browse remote (SFTP / FTP / FTPS)", transient_for=self.app.win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=10)
        proto = Gtk.ComboBoxText()
        for pid, lab in (("sftp", "SFTP (over SSH, port 22)"),
                         ("ftp", "FTP (plain, port 21)"),
                         ("ftps", "FTPS (FTP over TLS, port 21)"),
                         ("ftpsi", "FTPS implicit (port 990)")):
            proto.append(pid, lab)
        proto.set_active_id("sftp")
        host = Gtk.Entry(); host.set_placeholder_text("user@host")
        port = Gtk.Entry(); port.set_placeholder_text("port (22)")
        pw = Gtk.Entry(); pw.set_visibility(False)
        pw.set_placeholder_text("password (optional - empty uses key/agent)")
        keyf = Gtk.Entry()
        keyf.set_placeholder_text("key file (optional, SFTP: e.g. ~/.ssh/id_ed25519)")
        def _proto(c):
            p = c.get_active_id()
            port.set_placeholder_text("port (%s)" % (
                "22" if p == "sftp" else "990" if p == "ftpsi" else "21"))
            pw.set_placeholder_text("password (optional - empty uses key/agent)"
                                    if p == "sftp" else
                                    "password (leave user+password empty = anonymous)")
        proto.connect("changed", _proto)
        bx.pack_start(proto, False, False, 0)
        bx.pack_start(host, False, False, 0)
        bx.pack_start(port, False, False, 0)
        bx.pack_start(pw, False, False, 0)
        bx.pack_start(keyf, False, False, 0)
        try:
            with open(conf_read_path("ssh.json")) as f:
                profs = json.load(f)
        except Exception:
            profs = {}
        combo = Gtk.ComboBoxText()
        for n in profs:
            combo.append(n, n)
        def _pick(c):
            pid = c.get_active_id()
            if pid:
                host.set_text(profs[pid]["host"])
                port.set_text(profs[pid].get("port", "22"))
                if profs[pid].get("key"):
                    keyf.set_text(profs[pid]["key"])
        combo.connect("changed", _pick)
        if profs:
            bx.pack_start(combo, False, False, 0)
        d.get_content_area().pack_start(bx, True, True, 0)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK and host.get_text().strip():
            pid = proto.get_active_id()
            htxt = host.get_text().strip()

            def _mk():
                if pid == "sftp":
                    nb = SFTPBackend(htxt, port.get_text().strip() or "22",
                                     password=pw.get_text() or None,
                                     key=keyf.get_text().strip() or None)
                    nb.ls(".")   # fail NOW with a readable error
                else:
                    if FTPBackend is None:
                        raise BackendError("FTP support is missing from this install")
                    user, _, hh = htxt.rpartition("@")
                    nb = FTPBackend(
                        hh,
                        port.get_text().strip()
                        or ("990" if pid == "ftpsi" else "21"),
                        user, pw.get_text(), tls=pid.startswith("ftps"),
                        implicit=(pid == "ftpsi"))
                    nb.check()
                return nb

            def _connected(nb):
                self.backend = SafeBackend(nb, self._show_err)
                self.view_remote = True
                # anchor at the remote's REAL home (absolute): "." made
                # dirname() collapse to "" and the up button felt dead
                self.cwd = getattr(nb, "home", "") or "."
                self.net_btn.set_label("Local")
                self.reload()

            def _conn_err(e):
                # 0.9.18: the failure detail is multi-line (methods tried,
                # why each failed, ssh -v lines), so show it in a scrollable
                # selectable view instead of a one-line secondary text.
                m = Gtk.Dialog(title="Could not connect",
                               transient_for=self.app.win,
                               flags=Gtk.DialogFlags.MODAL)
                m.add_button("Close", Gtk.ResponseType.CLOSE)
                m.set_default_size(640, 360)
                tv = Gtk.TextView()
                tv.set_editable(False)
                tv.set_monospace(True)
                tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
                tv.get_buffer().set_text(str(e))
                sw = Gtk.ScrolledWindow()
                sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
                sw.add(tv)
                m.get_content_area().pack_start(sw, True, True, 0)
                m.show_all()
                m.run(); m.destroy()

            d.destroy()
            self._start_job("connect " + htxt, _mk, _connected, _conn_err)
            return
        d.destroy()
        self.reload()

    def _upload(self, b):
        if getattr(self, "archive", None):
            self._show_err("archive view is read-only - leave it (up^) to "
                           "extract or change files")
            return
        if not self._remote():
            return
        d = Gtk.FileChooserDialog(title="Upload to remote", transient_for=self.app.win,
                                  action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Upload", Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            srcf = d.get_filename()
            dstf = os.path.join(self.cwd, os.path.basename(srcf))
            d.destroy()
            self._prog_reset(self._count_files(srcf))
            self._start_job(
                "upload " + os.path.basename(srcf),
                lambda: self._put_recursive(srcf, dstf),
                lambda _r: self.reload(), cancellable=True)
            return
        d.destroy()

    def _put_recursive(self, local, remote):
        self._check_cancel()
        if os.path.isdir(local):
            self.backend.mkdir(remote)
            for n in sorted(os.listdir(local)):
                self._put_recursive(os.path.join(local, n),
                                    remote.rstrip("/") + "/" + n)
        else:
            self._prog_file(os.path.basename(local))
            try:
                size = os.path.getsize(local)
            except OSError:
                size = None
            self.backend.put(local, remote, callback=self._xfer_cb(size))

    def _download(self, b):
        if getattr(self, "archive", None):
            self._show_err("archive view is read-only - leave it (up^) to "
                           "extract or change files")
            return
        if not self._remote():
            return
        full, isd = self.selected()
        if not full or isd:
            return
        d = Gtk.FileChooserDialog(title="Download to", transient_for=self.app.win,
                                  action=Gtk.FileChooserAction.SAVE)
        d.set_current_name(os.path.basename(full))
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            dstf = d.get_filename()
            d.destroy()
            self._prog_reset(1)
            self._prog_file(os.path.basename(full))
            try:
                rsize = self.backend.size(full)
            except Exception:
                rsize = None
            self._start_job(
                "download " + os.path.basename(full),
                lambda: self.backend.get(full, dstf,
                                         callback=self._xfer_cb(rsize)),
                None, cancellable=True)
            return
        d.destroy()

    # ---------- navigation / preview ----------
    def archive_path_saved(self):
        return getattr(self, "_archive_file", None)

    def chdir(self, path):
        if getattr(self, "archive", None):
            root = self.archive + "!/"
            if path.startswith(root):
                self.archive_sub = path[len(root):]
                self.cwd = path if path.endswith("/") else path + "/"
                self.reload()
            else:
                # stepping out of the archive back to the real directory
                self.archive = None
                self.archive_sub = ""
                self.cwd = os.path.dirname(self.archive_path_saved()
                                           or os.path.expanduser("~"))
                self.reload()
            return
        if self._remote():
            self.cwd = path
            self.reload()
            return
        if os.path.isdir(path):
            self.cwd = path
            self.reload()
            # visited-dirs history feeds Ctrl+J quick jump
            try:
                hist = self.app.conf.get("dir_history") or []
                if path in hist:
                    hist.remove(path)
                hist.insert(0, path)
                self.app.conf["dir_history"] = hist[:50]
                save_conf(self.app.conf)
            except Exception:
                pass

    def _open_row(self, tv, path, col):
        full, isd = self.selected()
        if not full:
            return
        if getattr(self, "archive", None):
            if isd:
                self.chdir(full)
            return
        if isd:
            self.chdir(full)
        elif not self._remote():
            if fm_is_archive(os.path.basename(full)):
                self._archive_file = full
                self.archive = full
                self.archive_sub = ""
                self.cwd = full + "!/"
                self.reload()
                self._show_note("archive view (read-only) - up^ to leave")
            else:
                self._open_with(None)

    def _preview_sel(self, sel):
        if getattr(self, "view_mode", "list") == "miller":
            GLib.idle_add(self._miller_update_third)
        full, isd = self.selected()
        buf = self.preview.get_buffer()
        if not full or isd:
            buf.set_text("")
            self.preview_stack.set_visible_child_name("text")
            return
        if not self.backend and full.lower().endswith(IMG_EXTS):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(full, 220, 140, True)
                self.image.set_from_pixbuf(pb)
                self.preview_stack.set_visible_child_name("image")
                return
            except Exception:
                pass
        self.preview_stack.set_visible_child_name("text")
        if self._remote():
            buf.set_text(self.backend.read_head(full).decode("utf-8", "replace"))
            return
        try:
            if os.path.getsize(full) < 100000:
                with open(full, "rb") as f:
                    data = f.read(8000)
                buf.set_text(data.decode("utf-8", "replace"))
            else:
                buf.set_text("(file too large to preview)")
        except OSError:
            buf.set_text("")

    def _cd_here(self, b):
        p = self.app.current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            if l:
                l.term.feed_child(("cd %s\n" % GLib.shell_quote(self.cwd)).encode())

    def _ask(self, title, placeholder=""):
        d = Gtk.Dialog(title=title, transient_for=self.app.win, flags=Gtk.DialogFlags.MODAL)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        e = Gtk.Entry(margin=8); e.set_placeholder_text(placeholder); e.set_size_request(220, -1)
        d.get_content_area().pack_start(e, True, True, 0)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        val = e.get_text().strip()
        d.destroy()
        return val if ok else None

    # ---------- file ops ----------
    def _mkdir(self, b):
        n = self._ask("New folder")
        if not n:
            return
        if self._remote():
            dst = os.path.join(self.cwd, n)
            self._start_job("mkdir " + n,
                            lambda: self.backend.mkdir(dst),
                            lambda _r: self.reload())
            return
        try: os.makedirs(os.path.join(self.cwd, n), exist_ok=True)
        except OSError: pass
        self.reload()

    def _touch(self, b):
        n = self._ask("New file")
        if not n:
            return
        if self._remote():
            dst = os.path.join(self.cwd, n)
            self._start_job("touch " + n,
                            lambda: self.backend.touch(dst),
                            lambda _r: self.reload())
            return
        try: open(os.path.join(self.cwd, n), "a").close()
        except OSError: pass
        self.reload()

    def _rename(self, b):
        if getattr(self, "archive", None):
            self._show_err("archive view is read-only - leave it (up^) to "
                           "extract or change files")
            return
        full, _ = self.selected()
        if not full:
            return
        n = self._ask("Rename to", os.path.basename(full))
        if not n:
            return
        if self._remote():
            dst = os.path.join(self.cwd, n)
            self._start_job("rename " + os.path.basename(full),
                            lambda: self.backend.rename(full, dst),
                            lambda _r: self.reload())
            return
        try: os.rename(full, os.path.join(self.cwd, n))
        except OSError: pass
        self.reload()

    def _bulk_rename(self, b):
        rows = self._selected_rows()
        if not rows:
            return
        pat = self._ask("Bulk rename pattern", "{base}_{n}{ext}")
        if not pat:
            return
        names = [r[2] for r in rows]
        new_names = bulk_rename_names(names, pat)
        if len(set(new_names)) != len(new_names):
            return   # would collide; refuse
        for (full, isd, old_n), new_n in zip(rows, new_names):
            if new_n == old_n:
                continue
            dst = os.path.join(self.cwd, new_n)
            try:
                if self._remote():
                    self.backend.rename(full, dst)
                else:
                    os.rename(full, dst)
            except OSError:
                pass
        self.reload()

    def _delete(self, b):
        if getattr(self, "archive", None):
            self._show_err("archive view is read-only - leave it (up^) to "
                           "extract or change files")
            return
        full, isd = self.selected()
        if not full:
            return
        if self._remote():
            self._start_job("delete " + os.path.basename(full),
                            lambda: self.backend.rm(full, isd),
                            lambda _r: self.reload())
            return
        # 0.9.1: local deletes go to the trash (recoverable); permanent
        # delete only as a fallback when the trash is unusable
        try:
            if Gio.File.new_for_path(full).trash(None):
                self.reload()
                return
        except GLib.Error:
            pass
        try:
            if isd: os.rmdir(full)
            else: os.remove(full)
        except OSError:
            pass
        self.reload()

    def _yank(self, b):
        rows = self._selected_rows()
        if rows and not self._remote():
            self.clip = ("copy", [r[0] for r in rows])

    def _cut(self, b):
        rows = self._selected_rows()
        if rows and not self._remote():
            self.clip = ("cut", [r[0] for r in rows])

    def _paste(self, b):
        if not self.clip:
            return
        mode, paths = self.clip
        if self._remote():
            # paste over SFTP = upload the yanked local files/dirs
            def _paste_all():
                for src in paths:
                    self._put_recursive(src, os.path.join(
                        self.cwd, os.path.basename(src.rstrip("/"))))
            self._prog_reset(sum(self._count_files(s) for s in paths))
            self._start_job("paste (upload)", _paste_all,
                            lambda _r: self.reload(), cancellable=True)
            return
        for src in paths:
            dst = os.path.join(self.cwd, os.path.basename(src.rstrip("/")))
            try:
                if mode == "cut":
                    shutil.move(src, dst)
                elif os.path.isdir(src):
                    shutil.copytree(src, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(src, dst)
            except OSError:
                pass
        if mode == "cut":
            self.clip = None
        self.reload()

    def _chmod(self, b):
        if getattr(self, "archive", None):
            self._show_err("archive view is read-only - leave it (up^) to "
                           "extract or change files")
            return
        rows = self._selected_rows()
        if not rows:
            return
        spec = self._ask_mode()
        if not spec or fm_parse_mode(spec, 0o644, False) is None:
            return
        failed = []
        for full, isd, _nm in rows:
            try:
                if self._remote():
                    cur = self.backend.stat_mode(full)
                    if cur is None:
                        failed.append(full)
                        continue
                    new = fm_parse_mode(spec, cur, isd)
                    out = self.backend.chmod(full, new)
                    if fm_chmod_failed(out):
                        failed.append(full)
                else:
                    cur = os.stat(full).st_mode & 0o7777
                    os.chmod(full, fm_parse_mode(spec, cur, isd))
            except PermissionError:
                failed.append(full)
            except Exception:
                failed.append(full)
        if failed:
            self._chmod_needs_root(spec, failed)
        self.reload()

    def _ask_mode(self):
        """chmod dialog: accepts 755 / 0644 or u+x, go-w, a=r... with an
        inline error instead of silently doing nothing."""
        d = Gtk.Dialog(title="chmod", transient_for=self.app.win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK",
                      Gtk.ResponseType.OK)
        e = Gtk.Entry(margin=8)
        e.set_placeholder_text("755 or u+x, go-w, a=r")
        e.set_size_request(240, -1)
        err = Gtk.Label(label="", xalign=0, margin=8)
        err.get_style_context().add_class("error")
        d.get_content_area().pack_start(e, True, True, 0)
        d.get_content_area().pack_start(err, True, True, 0)
        d.show_all()
        spec = None
        while True:
            if d.run() != Gtk.ResponseType.OK:
                break
            t = e.get_text().strip()
            if t and fm_parse_mode(t, 0o644, False) is not None:
                spec = t
                break
            err.set_text("Invalid mode - try 755 or u+x")
        d.destroy()
        return spec

    def _chmod_needs_root(self, spec, failed):
        remote = self._remote()
        if remote and getattr(self.backend, "kind", "sftp") != "sftp":
            d = Gtk.MessageDialog(transient_for=self.app.win,
                                  flags=Gtk.DialogFlags.MODAL,
                                  message_type=Gtk.MessageType.WARNING,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text="The FTP server refused chmod")
            d.format_secondary_text("%d item(s): FTP servers often disable "
                                    "SITE CHMOD. Use an SFTP/SSH connection "
                                    "for permissions." % len(failed))
            d.run(); d.destroy()
            return
        msg = ("%d item(s) need root on the remote machine."
               if remote else
               "%d item(s) need root permissions.") % len(failed)
        d = Gtk.MessageDialog(transient_for=self.app.win,
                              flags=Gtk.DialogFlags.MODAL,
                              message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text=msg)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Retry with sudo", Gtk.ResponseType.OK)
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if not ok:
            return
        files = " ".join(GLib.shell_quote(f) for f in failed)
        if remote:
            cmdline = "ssh -p %s %s sudo chmod %s %s" % (
                self.backend.port, self.backend.host, spec, files)
        else:
            cmdline = "sudo chmod %s %s" % (spec, files)
        self.app.open_cmd_tab("sudo chmod", cmdline)

    def _extract(self, b):
        full, isd = self.selected()
        if not full or isd or self.backend or not fm_is_archive(full):
            return
        try:
            if full.lower().endswith(".zip"):
                with zipfile.ZipFile(full) as zf:
                    for m in fm_safe_members(zf.namelist()):
                        zf.extract(m, self.cwd)
            else:
                with tarfile.open(full) as tf:
                    for m in fm_safe_members(tf.getnames()):
                        tf.extract(m, self.cwd)
        except Exception:
            pass
        self.reload()

    def _open_with(self, b):
        full, isd = self.selected()
        if not full or isd or self.backend:
            return
        try:
            subprocess.Popen(["xdg-open", full], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass

    def _open_with_menu(self, b):
        """0.9.5: open-with chooser - default app first, then the other
        recommended apps for the type, plus a custom command entry."""
        full, isd = self.selected()
        if not full or isd or self.backend:
            return
        mime, _unc = Gio.content_type_guess(full, None)
        default_ai = None
        apps = []
        if mime:
            try:
                default_ai = Gio.AppInfo.get_default_for_type(mime)
            except Exception:
                default_ai = None
            try:
                apps = list(Gio.AppInfo.get_recommended_for_type(mime))
            except Exception:
                apps = []
        did = default_ai.get_id() if default_ai else ""
        ordered = ([default_ai] if default_ai else []) + \
            [a for a in apps if a.get_id() != did]
        d = Gtk.Dialog(title="Open with", transient_for=self.app.win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Open", Gtk.ResponseType.OK)
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                     margin=10)
        bx.pack_start(Gtk.Label(label=os.path.basename(full), xalign=0),
                      False, False, 0)
        lb = Gtk.ListBox()
        lb.set_selection_mode(Gtk.SelectionMode.SINGLE)
        picks = []
        for ai in ordered:
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=8, margin=4)
            ic = ai.get_icon()
            if ic:
                img = Gtk.Image.new_from_gicon(ic, Gtk.IconSize.MENU)
            else:
                img = Gtk.Image.new_from_icon_name(
                    "application-x-executable-symbolic", Gtk.IconSize.MENU)
            hb.pack_start(img, False, False, 0)
            hb.pack_start(Gtk.Label(label=ai.get_name(), xalign=0),
                          True, True, 0)
            row.add(hb)
            lb.add(row)
            picks.append((row, ai))
        bx.pack_start(lb, True, True, 0)
        cust = Gtk.Entry()
        cust.set_placeholder_text("custom command (file path is appended)")
        bx.pack_start(cust, False, False, 0)
        d.get_content_area().pack_start(bx, True, True, 0)
        chosen = {"ai": None}

        def _row(_lb, row):
            for r, ai in picks:
                if r is row:
                    chosen["ai"] = ai
                    d.response(Gtk.ResponseType.OK)

        lb.connect("row-activated", _row)
        d.show_all()
        rc = d.run()
        cmd = cust.get_text().strip()
        d.destroy()
        try:
            if chosen["ai"] is not None:
                chosen["ai"].launch([Gio.File.new_for_path(full)], None)
            elif rc == Gtk.ResponseType.OK and cmd:
                subprocess.Popen(shlex.split(cmd) + [full],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL,
                                 start_new_session=True)
        except Exception:
            pass

    def _link_dialog(self, b):
        """0.9.5: bulk symlink/hardlink creation (local panel only):
        link every selected item into a chosen folder."""
        rows = self._selected_rows()
        if not rows or self.backend:
            return
        d = Gtk.Dialog(title="Link selection", transient_for=self.app.win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Create", Gtk.ResponseType.OK)
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                     margin=10)
        bx.pack_start(Gtk.Label(label="link %d item(s) into:" % len(rows),
                                xalign=0), False, False, 0)
        tgt = Gtk.Entry()
        tgt.set_text(self.cwd)
        bx.pack_start(tgt, False, False, 0)
        sym = Gtk.RadioButton.new_with_label_from_widget(
            None, "symlink (default)")
        hard = Gtk.RadioButton.new_with_label_from_widget(sym, "hard link")
        bx.pack_start(sym, False, False, 0)
        bx.pack_start(hard, False, False, 0)
        bx.pack_start(Gtk.Label(
            label="hard links skip folders and cross-device files; "
                  "existing names are skipped", xalign=0),
            False, False, 0)
        d.get_content_area().pack_start(bx, True, True, 0)
        d.show_all()
        rc = d.run()
        tdir = os.path.expanduser(tgt.get_text().strip() or self.cwd)
        use_sym = sym.get_active()
        d.destroy()
        if rc != Gtk.ResponseType.OK:
            return
        made = skipped = 0
        for full, isd, name in rows:
            dst = os.path.join(tdir, name)
            try:
                if os.path.lexists(dst):
                    skipped += 1
                    continue
                if use_sym:
                    os.symlink(full, dst)
                elif isd:
                    skipped += 1
                else:
                    os.link(full, dst)
                    made += 1
                    continue
                made += 1
            except OSError:
                skipped += 1
        self.job_status.set_text(
            "links: %d created, %d skipped" % (made, skipped))
        if os.path.abspath(tdir) == os.path.abspath(self.cwd):
            self.reload()


class PluginManager:
    """0.9.11: tiny plugin system. Each plugin is a .py file in the user
    plugin folder (~/.config/zterminal/plugins) or the system folder
    (/usr/share/zterminal/plugins) that defines

        PLUGIN_NAME = "My plugin"        # optional
        PLUGIN_VERSION = "1.0"           # optional
        def register(api): ...           # required

    api.add_command(label, callback) adds a menu entry that calls
    callback(app). api.log(msg) appends to the plugin log. A broken plugin
    is recorded as an error and never stops startup."""

    def __init__(self, app):
        self.app = app
        self.plugins = []      # dicts: file, name, version, status, error
        self.commands = []     # (label, callback, plugin_name)

    def dirs(self):
        return [os.path.join(os.path.expanduser("~"),
                             ".config/zterminal/plugins"),
                "/usr/share/zterminal/plugins"]

    def files(self):
        out = []
        for d in self.dirs():
            try:
                for n in sorted(os.listdir(d)):
                    if n.endswith(".py") and not n.startswith("_"):
                        out.append(os.path.join(d, n))
            except OSError:
                continue
        return out

    def log(self, msg):
        try:
            p = conf_write_path("plugins.log")
            with open(p, "a") as f:
                f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"),
                                      msg))
        except Exception:
            pass

    def load_all(self):
        self.plugins = []
        self.commands = []
        disabled = set(self.app.conf.get("plugins_disabled") or [])
        for path in self.files():
            base = os.path.basename(path)
            rec = {"file": base, "path": path, "name": base[:-3],
                   "version": "", "status": "disabled", "error": ""}
            if base in disabled:
                self.plugins.append(rec)
                continue
            try:
                mod = types.ModuleType("zt_plugin_" + base[:-3])
                mod.__file__ = path
                with open(path) as f:
                    code = f.read()
                exec(compile(code, path, "exec"), mod.__dict__)
                rec["name"] = getattr(mod, "PLUGIN_NAME", rec["name"])
                rec["version"] = str(getattr(mod, "PLUGIN_VERSION", ""))
                api = _PluginApi(self, rec["name"])
                fn = getattr(mod, "register", None)
                if not callable(fn):
                    raise RuntimeError("no register(api) function")
                fn(api)
                rec["status"] = "loaded"
            except Exception as e:
                rec["status"] = "error"
                rec["error"] = "%s: %s" % (type(e).__name__, e)
                self.log("plugin %s failed: %s" % (base, rec["error"]))
            self.plugins.append(rec)
        self.log("loaded %d plugin(s)" % sum(
            1 for p in self.plugins if p["status"] == "loaded"))
        return self.plugins


class _PluginApi:
    """The object handed to a plugin's register(api)."""

    def __init__(self, mgr, name):
        self.mgr = mgr
        self.name = name
        self.app = mgr.app
        self.version = VERSION

    def add_command(self, label, callback):
        if not callable(callback):
            raise TypeError("callback must be callable")
        self.mgr.commands.append((str(label), callback, self.name))

    def log(self, msg):
        self.mgr.log("[%s] %s" % (self.name, msg))


class SecretsVault:
    """0.9.9: passphrase-encrypted secrets container. Fernet (AES-CBC +
    HMAC) with a PBKDF2-SHA256 key; only ciphertext ever touches disk and
    the passphrase is never stored."""

    ITER = 200000

    def __init__(self, path):
        self.path = path
        self._fernet = None
        self._salt = None
        self.entries = []
        self.last_error = ""

    @staticmethod
    def _key(passphrase, salt):
        import base64
        import hashlib
        dk = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt,
                                 SecretsVault.ITER)
        return base64.urlsafe_b64encode(dk)

    def exists(self):
        return os.path.exists(self.path)

    def locked(self):
        return self._fernet is None

    def unlock(self, passphrase, create=False):
        import base64
        import json as _json
        from cryptography.fernet import Fernet, InvalidToken
        if self.exists():
            try:
                with open(self.path) as f:
                    blob = _json.load(f)
                salt = base64.b64decode(blob["salt"])
                self._fernet = Fernet(self._key(passphrase, salt))
                self._salt = salt
                data = _json.loads(self._fernet.decrypt(
                    blob["token"].encode("utf-8")).decode("utf-8"))
                self.entries = list(data.get("entries") or [])
                self.last_error = ""
                return True
            except InvalidToken:
                self._fernet = None
                self.entries = []
                self.last_error = "wrong passphrase"
                return False
            except Exception as e:
                self._fernet = None
                self.entries = []
                self.last_error = "the vault file could not be read (%s)" % e
                return False
        if not create:
            return False
        self._salt = os.urandom(16)
        self._fernet = Fernet(self._key(passphrase, self._salt))
        self.entries = []
        return self.save()

    def save(self):
        import base64
        import json as _json
        if self._fernet is None:
            return False
        salt = self._salt
        if salt is None:
            try:
                with open(self.path) as f:
                    salt = base64.b64decode(_json.load(f)["salt"])
                self._salt = salt
            except Exception:
                return False
        tok = self._fernet.encrypt(_json.dumps(
            {"entries": self.entries}).encode("utf-8")).decode("utf-8")
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = self.path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            _json.dump({"v": 1, "salt": base64.b64encode(salt).decode(),
                        "token": tok}, f)
        os.replace(tmp, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        return True

    def add(self, name, value, note=""):
        if self._fernet is None:
            return False
        self.entries = [e for e in self.entries if e.get("name") != name]
        self.entries.append({"name": name, "value": value, "note": note})
        return self.save()

    def get(self, name):
        for e in self.entries:
            if e.get("name") == name:
                return e
        return None

    def remove(self, name):
        if self._fernet is None:
            return False
        self.entries = [e for e in self.entries if e.get("name") != name]
        return self.save()

    def lock(self):
        self._fernet = None
        self._salt = None
        self.entries = []


ARCHIVE_EXTS = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2",
                ".tar.xz", ".txz")


def fm_is_archive(name):
    n = (name or "").lower()
    return n.endswith(ARCHIVE_EXTS)


def fm_archive_list(path, sub=""):
    """0.9.8: one directory level inside an archive, as panel rows
    (name, isdir, size, mtime). sub is the virtual prefix, '' for the root."""
    out = []
    seen = set()
    infos = []
    if sub and not sub.endswith("/"):
        sub += "/"
    try:
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                infos = [(i.filename, i.file_size, i.date_time, i.is_dir())
                         for i in z.infolist()]
        else:
            with tarfile.open(path, "r:*") as tf:
                infos = [(m.name, m.size, m.mtime, m.isdir())
                         for m in tf.getmembers()]
    except Exception:
        return out
    for name, size, mt, dflag in infos:
        if not name.startswith(sub):
            continue
        rest = name[len(sub):]
        if not rest or rest.startswith("/"):
            continue
        parts = rest.split("/")
        nm = parts[0]
        if not nm or nm in seen:
            continue
        seen.add(nm)
        isdir = bool(dflag) or len(parts) > 1 or name.endswith("/")
        if isinstance(mt, tuple):
            try:
                import calendar
                mt = int(calendar.timegm(tuple(mt) + (0, 0, 0)))
            except Exception:
                mt = 0
        out.append((nm, isdir, 0 if isdir else int(size or 0), int(mt or 0)))
    return out


def fm_hsize(n):
    """0.9.6: compact human-readable byte count for transfer progress."""
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            if unit == "B":
                return "%.0f %s" % (n, unit)
            return "%.1f %s" % (n, unit)
        n /= 1024.0
    return "%.1f GB" % n


class ExtraKeysRow(Gtk.Box):
    """Termux-style extra keys row (F6): Esc/Tab/Ctrl latch/arrows and more."""
    KEYS = [("Esc", b"\x1b"), ("Tab", b"\t"), ("Ctrl", None),
            ("←", b"\x1b[D"), ("↑", b"\x1b[A"),
            ("→", b"\x1b[C"), ("↓", b"\x1b[B"),
            ("Home", b"\x1b[H"), ("End", b"\x1b[F"),
            ("PgUp", b"\x1b[5~"), ("PgDn", b"\x1b[6~"),
            ("|", b"|"), ("~", b"~"), ("-", b"-")]

    def __init__(self, app):
        super().__init__(spacing=2, margin=2)
        self.app = app
        self.ctrl = False
        self.ctrl_btn = None
        for name, seq in self.KEYS:
            b = Gtk.Button(label=name)
            b.connect("clicked", self._press, seq)
            if name == "Ctrl":
                self.ctrl_btn = b
            self.pack_start(b, False, False, 0)

    def _term(self):
        p = self.app.current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            return l.term if l else None
        return None

    def _press(self, btn, seq):
        t = self._term()
        if seq is None:  # Ctrl latch
            self.ctrl = not self.ctrl
            ctx = self.ctrl_btn.get_style_context()
            (ctx.add_class if self.ctrl else ctx.remove_class)("suggested-action")
            return
        if t is None:
            return
        if self.ctrl and len(seq) == 1 and seq.isalpha():
            seq = bytes([seq[0] & 0x1f])
            self.ctrl = False
            self.ctrl_btn.get_style_context().remove_class("suggested-action")
        t.feed_child(seq)
        t.grab_focus()

def normalize_ssh_host(h):
    """Clean what users paste into the host field: spaces, ssh:// prefix,
    trailing slashes, 'user@host:port'. Returns (user_at_host, port|None)."""
    h = (h or "").strip()
    for pre in ("ssh://", "sftp://", "ssh:", "scp://"):
        if h.lower().startswith(pre):
            h = h[len(pre):]
    h = h.strip().rstrip("/").strip()
    port = None
    user, at, rest = h.rpartition("@")
    m = re.match(r"^(\[[0-9a-fA-F:.]+\]|[^:]+):(\d{1,5})$", rest)
    if m:
        rest, port = m.group(1), m.group(2)
    return (user + at + rest), port


def check_ssh_host(h):
    """'' when fine, else a short reason. Catches typos like 192.121.144."""
    host = h.rpartition("@")[2]
    if not host:
        return "host is empty"
    if re.search(r"\s", host):
        return "host has spaces"
    if re.match(r"^[0-9.]+$", host):
        parts = host.split(".")
        if len(parts) != 4 or not all(p.isdigit() and 0 <= int(p) <= 255
                                      for p in parts):
            return ("'%s' is not a valid IPv4 address (needs 4 numbers "
                    "0-255, like 192.168.1.10)" % host)
    return ""


def parse_ssh_config(text):
    """~/.ssh/config text -> {alias: profile}. Wildcard hosts skipped."""
    out, cur, names = {}, {}, []
    def flush():
        for n in names:
            if "*" in n or "?" in n or n.startswith("!"):
                continue
            h = cur.get("hostname", n)
            u = cur.get("user")
            p = {"type": "ssh", "host": (u + "@" + h) if u else h,
                 "port": cur.get("port", "22")}
            if cur.get("identityfile"):
                p["key"] = cur["identityfile"]
            if cur.get("proxyjump"):
                p["jump"] = cur["proxyjump"]
            out[n] = p
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        k, _, v = ln.replace("=", " ", 1).partition(" ")
        k, v = k.lower(), v.strip().strip('"')
        if k == "host":
            flush()
            cur, names = {}, v.split()
        elif k in ("hostname", "user", "port", "identityfile", "proxyjump"):
            cur.setdefault(k, v)
    flush()
    return out


class SSHDialog(Gtk.Dialog):
    """Tabby-style SSH profiles: pick a saved profile (fills the form), edit,
    save, delete, connect, import ~/.ssh/config. Every failure is shown in the
    status line."""
    PATH = property(lambda self: conf_read_path("ssh.json"))

    def __init__(self, win):
        super().__init__(title="SSH profiles", transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.win = win
        self.selected = None
        self.load_error = ""
        self.profiles = self._load()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.connect("row-selected", self._row_selected)
        self.list.connect("row-activated", lambda lb, r: self._connect(None))
        scr = Gtk.ScrolledWindow(); scr.set_size_request(420, 160); scr.add(self.list)
        box.pack_start(scr, True, True, 0)
        grid = Gtk.Grid(column_spacing=6, row_spacing=6, margin=8)
        self.name = Gtk.Entry(); self.name.set_placeholder_text("name")
        self.host = Gtk.Entry(); self.host.set_placeholder_text("user@host (or /dev/ttyUSB0 for serial)")
        self.scan_btn = Gtk.Button(label="Scan serial ports")
        self.scan_btn.set_tooltip_text("list /dev/ttyUSB*, /dev/ttyACM* and "
                                       "/dev/serial/by-id/* for a serial profile")
        self.scan_btn.connect("clicked", self._scan_serial)
        self.port = Gtk.Entry(); self.port.set_placeholder_text("port (22) / baud for serial")
        self.ptype = Gtk.ComboBoxText()
        for t in ("ssh", "telnet", "serial"):
            self.ptype.append(t, t)
        self.ptype.set_active_id("ssh")
        self.key = Gtk.Entry(); self.key.set_placeholder_text("key file (optional, ssh)")
        self.jump = Gtk.Entry(); self.jump.set_placeholder_text("jump host user@jumphost (optional)")
        self.forwards = Gtk.Entry(); self.forwards.set_placeholder_text("forwards: 8080:localhost:80, R 9090:db:90")
        self.startup = Gtk.Entry(); self.startup.set_placeholder_text("startup command (optional)")
        self.key_btn = Gtk.Button(label="Key file...")
        self.key_btn.set_tooltip_text("pick the private key for this profile")
        self.key_btn.connect("clicked", self._pick_key)
        grid.attach(self.name, 0, 0, 1, 1); grid.attach(self.ptype, 1, 0, 1, 1)
        grid.attach(self.host, 0, 1, 2, 1); grid.attach(self.port, 2, 1, 1, 1)
        # 0.9.18: the key entry used to sit in the SAME grid cell as the scan
        # button, so it was invisible and no profile could carry a key.
        grid.attach(self.key, 0, 2, 2, 1); grid.attach(self.key_btn, 2, 2, 1, 1)
        grid.attach(self.scan_btn, 0, 3, 3, 1)
        grid.attach(self.jump, 0, 4, 3, 1)
        grid.attach(self.forwards, 0, 5, 3, 1)
        grid.attach(self.startup, 0, 6, 3, 1)
        box.pack_start(grid, False, False, 0)
        btns = Gtk.Box(spacing=6, margin=6)
        for lbl, fn in (("Save", self._save), ("Connect", self._connect),
                        ("Delete", self._del), ("New", self._new),
                        ("Import ~/.ssh/config", self._import)):
            b = Gtk.Button(label=lbl); b.connect("clicked", fn); btns.pack_start(b, True, True, 0)
        box.pack_start(btns, False, False, 0)
        self.status = Gtk.Label(label="", xalign=0, wrap=True, margin=6, selectable=True)
        box.pack_start(self.status, False, False, 0)
        if self.load_error:
            self._say(self.load_error, True)
        self._fill()
        self.show_all()

    def _say(self, text, bad=False):
        if bad:
            self.status.set_markup('<span foreground="#ff6b6b">%s</span>'
                                   % GLib.markup_escape_text(text))
        else:
            self.status.set_text(text)

    def _load(self):
        p = self.PATH
        if not os.path.exists(p):
            return {}
        try:
            with open(p) as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data
        except Exception as e:
            bak = p + ".bad"
            try:
                shutil.copy(p, bak)
            except OSError:
                bak = "(backup failed)"
            self.load_error = ("Saved profiles file is unreadable (%s). Kept a "
                               "copy at %s; starting empty." % (e, bak))
            return {}

    def _store(self):
        try:
            with open(conf_write_path("ssh.json"), "w") as f:
                json.dump(self.profiles, f, indent=2)
            return True
        except Exception as e:
            self._say("Could not save profiles: %s" % e, True)
            return False

    def _fill(self):
        for row in self.list.get_children():
            self.list.remove(row)
        if not self.profiles:
            self.list.add(Gtk.Label(label="No profiles yet - add one below",
                                    xalign=0, margin=8, sensitive=False))
        logod = os.path.join(os.environ.get("ZTERMINAL_SHARE", "/usr/share/zterminal"), "logos")
        for n, p in self.profiles.items():
            rowb = Gtk.Box(spacing=6)
            rowb.profile_name = n
            icon = {"ssh": "linux.png", "telnet": "linux.png",
                    "serial": "bash.png"}.get(p.get("type", "ssh"), "linux.png")
            ipath = os.path.join(logod, icon)
            if os.path.exists(ipath):
                rowb.pack_start(Gtk.Image.new_from_file(ipath), False, False, 0)
            rowb.pack_start(Gtk.Label(label="%s  [%s] %s:%s" % (n, p.get("type", "ssh"), p.get("host", "?"), p.get("port", "22")), xalign=0), True, True, 0)
            rowb.set_margin_start(4); rowb.set_margin_top(4); rowb.set_margin_bottom(4)
            self.list.add(rowb)
        self.list.show_all()
        if self.selected in self.profiles:
            for r in self.list.get_children():
                ch = r.get_child()
                if getattr(ch, "profile_name", None) == self.selected:
                    self.list.select_row(r)

    def _row_selected(self, lb, row):
        if row is None:
            return
        n = getattr(row.get_child(), "profile_name", None)
        p = self.profiles.get(n)
        if not p:
            return
        self.selected = n
        self.name.set_text(n)
        self.ptype.set_active_id(p.get("type", "ssh"))
        self.host.set_text(p.get("host", ""))
        self.port.set_text(str(p.get("port", "")))
        self.key.set_text(p.get("key", ""))
        self.jump.set_text(p.get("jump", ""))
        self.forwards.set_text(p.get("forwards", ""))
        self.startup.set_text(p.get("startup", ""))

    def _pick_key(self, _b=None):
        """0.9.18: pick the private-key file for this SSH profile."""
        d = Gtk.FileChooserDialog(title="Private key file",
                                  transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Use key", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("private keys")
        d.add_filter(f)
        keys = os.path.expanduser("~/.ssh")
        if os.path.isdir(keys):
            d.set_current_folder(keys)
        if d.run() == Gtk.ResponseType.OK and d.get_filename():
            self.key.set_text(d.get_filename())
            self._say("key file: %s" % d.get_filename())
        d.destroy()

    def _scan_serial(self, _b=None):
        """0.9.12: list serial devices and put the first one in the host box."""
        import glob as _glob
        devs = []
        for pat in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/serial/by-id/*"):
            for d in sorted(_glob.glob(pat)):
                if d not in devs:
                    devs.append(d)
        if not devs:
            self.status.set_text("no serial devices found "
                                 "(/dev/ttyUSB*, /dev/ttyACM*)")
            return
        self.host.set_text(devs[0])
        self.port.set_text("115200")
        self.status.set_text("found: " + ", ".join(devs))

    def _new(self, b):
        self.selected = None
        self.list.unselect_all()
        for e in (self.name, self.host, self.port, self.key, self.jump,
                  self.forwards, self.startup):
            e.set_text("")
        self.ptype.set_active_id("ssh")
        self._say("")

    def _current(self):
        """Profile name the buttons act on: the typed name, else the picked row."""
        n = self.name.get_text().strip()
        if n in self.profiles:
            return n
        if not n and self.selected in self.profiles:
            return self.selected
        return n

    def _save(self, b):
        n, h = self.name.get_text().strip(), self.host.get_text().strip()
        if not n or not h:
            self._say("Fill in a name and a host first.", True)
            return
        t = self.ptype.get_active_id() or "ssh"
        port = self.port.get_text().strip()
        if t != "serial":
            h, hp = normalize_ssh_host(h)
            if hp and not port:
                port = hp
            err = check_ssh_host(h)
            if err:
                self._say("Not saved: " + err, True)
                return
            self.host.set_text(h)
        p = {"type": t, "host": h,
             "port": port or ("115200" if t == "serial" else "22")}
        for k, e in (("key", self.key), ("jump", self.jump),
                     ("forwards", self.forwards), ("startup", self.startup)):
            if e.get_text().strip():
                p[k] = e.get_text().strip()
        renamed = self.selected and self.selected != n and self.selected in self.profiles
        self.profiles[n] = p
        if renamed:
            del self.profiles[self.selected]
        self.selected = n
        if self._store():
            self._say("Saved '%s'%s." % (n, " (renamed)" if renamed else ""))
        self._fill()

    def _del(self, b):
        n = self._current()
        if n in self.profiles:
            del self.profiles[n]
            self.selected = None
            if self._store():
                self._say("Deleted '%s'." % n)
            self._new(None) if False else None
            self._fill()
        else:
            self._say("Pick a profile in the list (or type its exact name) to delete it.", True)

    def _connect(self, b):
        n = self._current()
        p = self.profiles.get(n)
        if not p:
            self._say("Pick a profile in the list first (nothing selected).", True)
            return
        err = check_ssh_host(p.get("host", "")) if p.get("type", "ssh") != "serial" else ""
        if err:
            self._say("Cannot connect: " + err, True)
            return
        app = self.win.get_application() if self.win else None
        if app is None:
            self._say("Internal error: no application window.", True)
            return
        prof = dict(p, name=n)
        # 0.9.18: close this dialog FIRST and open the tab from an idle
        # callback. Opening it here ran a second main loop inside the modal
        # dialog's own run(), which left the window grabbed - the reason the
        # profile dialog opened once and then never again.
        self.response(Gtk.ResponseType.CLOSE)
        GLib.idle_add(lambda: (app.open_profile_tab(prof), False)[1])

    def _import(self, b):
        path = os.path.expanduser("~/.ssh/config")
        try:
            with open(path) as f:
                found = parse_ssh_config(f.read())
        except OSError as e:
            self._say("Cannot read %s: %s" % (path, e), True)
            return
        new = 0
        for n, p in found.items():
            if n not in self.profiles:
                self.profiles[n] = p
                new += 1
        if self._store():
            self._say("Imported %d new host(s) from ~/.ssh/config (%d already existed)." % (new, len(found) - new))
        self._fill()

class VmDialog(Gtk.Dialog):
    """Local VMs (VMware .vmx on disk, virt-manager/libvirt, Vagrant):
    start/stop, open the real console window, SSH in a new tab."""

    def __init__(self, app):
        super().__init__(title="Virtual machines", transient_for=app.win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = app
        self.backend = VMBackend() if VMBackend else None
        if self.backend is not None:
            try:
                self.backend.scan_dirs = list(self.backend.scan_dirs) + self._dirs()
            except Exception:
                pass
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        # 0.9.14: the panel scanned only four hard-coded folders and one
        # missing tool (vmrun/virsh/VBoxManage/vagrant) made the whole scan
        # throw, so it showed up empty with no way to point it anywhere.
        # Now: an explicit folder to scan, remembered between runs, plus the
        # usual auto-scan, plus a status line that says what was checked.
        top = Gtk.Box(spacing=6, margin=6)
        self.scan_entry = Gtk.Entry()
        self.scan_entry.set_placeholder_text(
            "folder with .vmx / .vbox / Vagrantfile (auto-scan also runs)")
        self.scan_entry.set_text("")
        top.pack_start(self.scan_entry, True, True, 0)
        add = Gtk.Button(label="Scan folder")
        add.set_tooltip_text("Add this folder to the scan and list its VMs")
        add.connect("clicked", lambda b: self._add_scan_dir())
        top.pack_start(add, False, False, 0)
        ref = Gtk.Button.new_from_icon_name("view-refresh-symbolic",
                                            Gtk.IconSize.MENU)
        ref.set_tooltip_text("Refresh (auto-scan the usual folders again)")
        ref.connect("clicked", lambda b: self._fill())
        top.pack_start(ref, False, False, 0)
        self.user = Gtk.Entry()
        self.user.set_placeholder_text("ssh user (remembered)")
        self.user.set_text(self._conf().get("vm_ssh_user", ""))
        top.pack_start(self.user, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.list = Gtk.ListBox()
        scr = Gtk.ScrolledWindow()
        # 0.9.14: 560px cut the row buttons off after "Del", so Console and
        # SSH were never reachable - widen enough for the whole row.
        scr.set_size_request(980, 260)
        scr.add(self.list)
        box.pack_start(scr, True, True, 0)
        self.status = Gtk.Label(label="", xalign=0, margin=6)
        box.pack_start(self.status, False, False, 0)
        self._fill()
        self.show_all()

    def _dirs(self):
        """Remembered extra scan folders from the conf."""
        try:
            return list(self._conf().get("vm_scan_dirs") or [])
        except Exception:
            return []

    def _add_scan_dir(self):
        d = self.scan_entry.get_text().strip()
        if not d:
            self.status.set_text("type a folder first")
            return
        d = os.path.abspath(os.path.expanduser(d))
        if not os.path.isdir(d):
            self.status.set_text("not a folder: " + d)
            return
        dirs = self._dirs()
        if d not in dirs:
            dirs.append(d)
            try:
                c = self._conf()
                c["vm_scan_dirs"] = dirs
                save_conf(c)
            except Exception:
                pass
        if self.backend is not None and d not in self.backend.scan_dirs:
            # the scan itself reads backend.scan_dirs, so add it there too
            self.backend.scan_dirs = list(self.backend.scan_dirs) + [d]
        self.scan_entry.set_text("")
        self._fill()

    def _fill(self):
        """Scan in a worker thread (vmrun/virsh/vagrant can each take
        seconds) and render on the main loop."""
        for row in self.list.get_children():
            self.list.remove(row)
        self.list.add(Gtk.Label(label="Scanning...", xalign=0, margin=8,
                                sensitive=False))
        self.list.show_all()
        self.status.set_text("scanning - " + ", ".join(self._scan_dirs()))
        backend = self.backend

        def work():
            try:
                vms = backend.list_vms() if backend else []
            except Exception as e:
                vms = []
                backend.last_errors["list_vms"] = str(e)
            return vms

        def done(vms):
            GLib.idle_add(self._render, vms)
            return False

        if backend is None:
            self._render([])
            return
        threading.Thread(target=lambda: done(work()), daemon=True).start()

    def _scan_dirs(self):
        base = list(getattr(self.backend, "scan_dirs", []) or [])
        return base + self._dirs()

    def _render(self, vms):
        for row in self.list.get_children():
            self.list.remove(row)
        if not vms:
            msg = ("No VMs found. Checked: " + ", ".join(self._scan_dirs())
                   + " - and vmrun / virsh / VBoxManage / vagrant")
            self.list.add(Gtk.Label(label=msg, xalign=0, margin=8,
                                    sensitive=False, line_wrap=True))
            try:
                self.status.set_text(" | ".join(self.backend.report()))
            except Exception:
                pass
            self.list.show_all()
            return
        try:
            self.status.set_text("%d VM(s) - %s" % (
                len(vms), ", ".join(self._scan_dirs())))
        except Exception:
            pass
        for vm in vms:
            rowb = Gtk.Box(spacing=6, margin=4)
            lbl = Gtk.Label(
                label="%s  [%s]  %s" % (vm.name, vm.source, vm.state),
                xalign=0)
            lbl.set_ellipsize(3)          # 3 = Pango.EllipsizeMode.END
            lbl.set_max_width_chars(28)
            rowb.pack_start(lbl, True, True, 0)
            for lbl, tip, fn in (
                    ("Start", "power on", self._start),
                    ("Stop", "graceful stop - needs VMware Tools / guest "
                             "agent / ACPI inside the VM; use Force if it "
                             "ignores this", self._stop),
                    ("Force", "immediate power off (no guest cooperation "
                              "needed)", self._force),
                    ("Susp", "suspend to disk", self._suspend),
                    ("Del", "DELETE the VM (asks first)", self._destroy),
                    ("Console", "open the VM's own window", self._console),
                    ("SSH", "ssh (zssh) tab - IP is auto-detected, user "
                            "remembered; asks only for the password",
                     self._ssh)):
                b = Gtk.Button(label=lbl)
                b.set_tooltip_text(tip)
                b.connect("clicked", fn, vm)
                rowb.pack_start(b, False, False, 0)
            self.list.add(rowb)
        self.list.show_all()

    def _msg(self, rc, out):
        tail = out.strip().splitlines()[-1] if out.strip() else ""
        self.status.set_text(("ok" if rc == 0 else "failed")
                             + (": " + tail if tail else ""))

    def _start(self, b, vm):
        self._msg(*self.backend.start(vm))
        self._fill()

    def _stop(self, b, vm):
        self._msg(*self.backend.stop(vm))
        self._fill()

    def _force(self, b, vm):
        self._msg(*self.backend.force_stop(vm))
        self._fill()

    def _suspend(self, b, vm):
        self._msg(*self.backend.suspend(vm))
        self._fill()

    def _destroy(self, b, vm):
        d = Gtk.MessageDialog(transient_for=self,
                              flags=Gtk.DialogFlags.MODAL,
                              message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE,
                              text="Delete VM %s?" % vm.name)
        d.format_secondary_text(
            "This removes the VM (%s). Vagrant and VirtualBox also delete "
            "its disk; libvirt keeps the disk image. This cannot be undone."
            % vm.source)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Delete", Gtk.ResponseType.YES)
        ok = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if ok:
            self._msg(*self.backend.destroy(vm))
            self._fill()

    def _console(self, b, vm):
        self._msg(*self.backend.console(vm))

    @staticmethod
    def _conf():
        try:
            with open(conf_read_path("ssh.json")) as f:
                return json.load(f)
        except Exception:
            return {}

    @staticmethod
    def _save_conf(d):
        try:
            os.makedirs(os.path.dirname(conf_read_path("ssh.json")),
                        exist_ok=True)
            with open(conf_read_path("ssh.json"), "w") as f:
                json.dump(d, f, indent=1)
        except OSError:
            pass

    def _ssh(self, b, vm):
        # autodetect IP (+ user/port/key for vagrant) BEFORE asking
        info = self.backend.ssh_info(vm)
        if info.get("user") and not self.user.get_text().strip():
            self.user.set_text(info["user"])
        user = self.user.get_text().strip() or None
        if info.get("ip"):
            self.status.set_text("detected %s (%s)" % (info["ip"],
                                                       info.get("note", "")))
        else:
            self.status.set_text(str(info.get("note", "no IP")))
        cmdline, cwd = self.backend.ssh_command(
            vm, user, ssh_bin=self._ssh_bin())
        if cmdline is None:
            self.status.set_text("ssh failed: " + str(cwd))
            return
        if user:
            d = self._conf()
            d["vm_ssh_user"] = user
            self._save_conf(d)
        self.app.open_cmd_tab("vm " + vm.name, cmdline, cwd)
        self.status.set_text("ssh tab opened for %s - only the password "
                             "is asked" % vm.name)

    @staticmethod
    def _ssh_bin():
        import shutil
        return "zssh" if shutil.which("zssh") else "ssh"


class ShellSettingsDialog(Gtk.Dialog):
    """Live zeroshell settings: prompt, colors, options, aliases, history."""
    ZS_CONF = os.path.expanduser("~/.zeroshell/config")
    ZS_RC = os.path.expanduser("~/.zeroshellrc")
    THEMES = ("default", "classic", "fish", "minimal")
    COLOR_ROWS = ("prompt.user", "prompt.path", "syntax.command",
                  "syntax.string", "ls.dir", "error", "autosuggest")
    OPT_ROWS = ("AUTO_CD", "CORRECT", "HIST_IGNORE_DUPS", "EXTENDED_GLOB", "DANGER_CONFIRM", "GHOST_COMPLETION")

    def __init__(self, win):
        super().__init__(title="Shell settings (zeroshell)", transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.win = win
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        nb = Gtk.Notebook(margin=8)
        self.get_content_area().pack_start(nb, True, True, 0)
        conf = self._read_conf()
        # prompt tab
        pg = Gtk.Grid(column_spacing=10, row_spacing=10, margin=12)
        pg.attach(Gtk.Label(label="Prompt theme", xalign=0), 0, 0, 1, 1)
        self.theme_cb = Gtk.ComboBoxText()
        for t in self.THEMES: self.theme_cb.append(t, t)
        self.theme_cb.set_active_id(conf.get("theme", "default"))
        self.theme_cb.connect("changed", self._theme)
        pg.attach(self.theme_cb, 1, 0, 1, 1)
        pg.attach(Gtk.Label(label="Prompt symbol", xalign=0), 0, 1, 1, 1)
        self.sym = Gtk.Entry(); self.sym.set_text(conf.get("symbol", ">"))
        self.sym.set_max_length(4); self.sym.set_width_chars(6)
        self.sym.connect("changed", self._symbol)
        pg.attach(self.sym, 1, 1, 1, 1)
        nb.append_page(pg, Gtk.Label(label="Prompt"))
        # colors tab
        cg = Gtk.Grid(column_spacing=10, row_spacing=8, margin=12)
        self.color_btns = {}
        for row, item in enumerate(self.COLOR_ROWS):
            cg.attach(Gtk.Label(label=item, xalign=0), 0, row, 1, 1)
            b = Gtk.ColorButton()
            cur = self._cur_color(item)
            if cur: b.set_rgba(cur)
            b.connect("color-set", self._color, item)
            cg.attach(b, 1, row, 1, 1)
            self.color_btns[item] = b
        rb = Gtk.Button(label="Reset colors to defaults")
        rb.connect("clicked", self._color_reset)
        cg.attach(rb, 0, len(self.COLOR_ROWS), 2, 1)
        nb.append_page(cg, Gtk.Label(label="Colors"))
        # options tab
        og = Gtk.Grid(column_spacing=10, row_spacing=8, margin=12)
        self.opt_sw = {}
        for row, opt in enumerate(self.OPT_ROWS):
            og.attach(Gtk.Label(label=opt, xalign=0), 0, row, 1, 1)
            sw = Gtk.Switch(active=conf.get("opt_" + opt, "on") == "on")
            sw.connect("notify::active", self._opt, opt)
            og.attach(sw, 1, row, 1, 1)
            self.opt_sw[opt] = sw
        nb.append_page(og, Gtk.Label(label="Options"))
        # aliases tab
        ab = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=12)
        self.alias_view = Gtk.TextView(); self.alias_view.set_monospace(True)
        self.alias_view.get_buffer().set_text(self._read_aliases())
        scr = Gtk.ScrolledWindow(); scr.set_size_request(420, 180); scr.add(self.alias_view)
        ab.pack_start(scr, True, True, 0)
        sv = Gtk.Button(label="Save aliases (applies live)")
        sv.connect("clicked", self._aliases_save)
        ab.pack_start(sv, False, False, 0)
        nb.append_page(ab, Gtk.Label(label="Aliases"))
        # history tab
        hb2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        hb2.pack_start(Gtk.Label(label="History lives in ~/.zeroshell_history", xalign=0), False, False, 0)
        ch = Gtk.Button(label="Clear history (live shell + file)")
        ch.connect("clicked", self._hist_clear)
        hb2.pack_start(ch, False, False, 0)
        nb.append_page(hb2, Gtk.Label(label="History"))
        self.set_size_request(480, 340)
        self.show_all()

    # ----- persistence -----
    def _read_conf(self):
        out = {}
        try:
            with open(self.ZS_CONF) as f:
                for ln in f:
                    k, _, v = ln.strip().partition("=")
                    if k: out[k] = v
        except OSError:
            pass
        return out

    def _write_conf(self, updates):
        conf = self._read_conf()
        conf.update(updates)
        try:
            os.makedirs(os.path.dirname(self.ZS_CONF), exist_ok=True)
            order = ["symbol", "theme"] + sorted(k for k in conf if k.startswith("opt_"))
            with open(self.ZS_CONF, "w") as f:
                f.write("# zeroshell config - Developed by Eng. Zeyad Hossam\n")
                for k in order:
                    if k in conf:
                        f.write("%s=%s\n" % (k, conf[k]))
        except OSError:
            pass

    def _read_aliases(self):
        try:
            with open(self.ZS_RC) as f:
                lines = [l.rstrip() for l in f if l.strip().startswith("alias ")]
        except OSError:
            lines = []
        return "\n".join(lines) + ("\n" if lines else "")

    # ----- live feed to the focused zeroshell pane -----
    def _feed(self, line):
        p = self.win.get_application().current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            if l and "zeroshell" in getattr(l, "shell_cmd", ""):
                l.term.feed_child((line + "\n").encode())

    def _theme(self, cb):
        t = cb.get_active_id()
        if t:
            self._write_conf({"theme": t})
            self._feed("theme " + t)

    def _symbol(self, e):
        v = e.get_text().strip()
        if v:
            self._write_conf({"symbol": v})
            self._feed("theme symbol " + v)

    def _cur_color(self, item):
        return None

    def _color(self, b, item):
        hexv = b.get_rgba().to_string()[:7]
        self._feed("color set %s %s" % (item, hexv))

    def _color_reset(self, b):
        self._feed("color reset")

    def _opt(self, sw, pspec, opt):
        on = sw.get_active()
        self._write_conf({"opt_" + opt: "on" if on else "off"})
        self._feed(("setopt " if on else "unsetopt ") + opt)

    def _aliases_save(self, b):
        buf = self.alias_view.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        new = [l for l in text.splitlines() if l.strip().startswith("alias ")]
        try:
            with open(self.ZS_RC) as f:
                old = f.read().splitlines()
        except OSError:
            old = []
        kept = [l for l in old if not l.strip().startswith("alias ")]
        try:
            with open(self.ZS_RC, "w") as f:
                f.write("\n".join(kept + new) + "\n")
        except OSError:
            return
        for ln in new:
            self._feed(ln)

    def _hist_clear(self, b):
        self._feed("history -c")
        try:
            os.remove(os.path.expanduser("~/.zeroshell_history"))
        except OSError:
            pass

URL_RX = r"(https?://[A-Za-z0-9\-._~:/?#@!$&'()*+,;=%]+)"

def guide_pages(lang):
    base = os.environ.get("ZTERMINAL_GUIDE_DIR", "/usr/share/zterminal")
    d = os.path.join(base, "guide-" + lang)
    try:
        pages = sorted(f for f in os.listdir(d) if f.startswith("page-"))
    except OSError:
        return []
    return [os.path.join(d, f) for f in pages]

class GuideTab(Gtk.Box):
    """In-app guide viewer: page images with scroll, zoom and paging."""
    def __init__(self, app, lang):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app = app
        self.lang = lang
        self.pages = guide_pages(lang)
        self.idx = 0
        self.zoom = 1.0
        tb = Gtk.Box(spacing=6, margin=4)
        prevb = Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.MENU)
        prevb.connect("clicked", lambda b: self.move(-1))
        nextb = Gtk.Button.new_from_icon_name("go-next-symbolic", Gtk.IconSize.MENU)
        nextb.connect("clicked", lambda b: self.move(1))
        self.lbl = Gtk.Label()
        zout = Gtk.Button(label="-"); zout.connect("clicked", lambda b: self.set_zoom(self.zoom - 0.2))
        zin = Gtk.Button(label="+"); zin.connect("clicked", lambda b: self.set_zoom(self.zoom + 0.2))
        z100 = Gtk.Button(label="100%"); z100.connect("clicked", lambda b: self.set_zoom(1.0))
        for w in (prevb, nextb, self.lbl, zout, zin, z100):
            tb.pack_start(w, False, False, 0)
        self.pack_start(tb, False, False, 0)
        self.img = Gtk.Image()
        self.scroller = Gtk.ScrolledWindow()
        self.scroller.add(self.img)
        self.pack_start(self.scroller, True, True, 0)
        self.show_all()
        self.redraw()

    def redraw(self):
        total = len(self.pages)
        self.lbl.set_text("%d / %d" % (self.idx + 1, total) if total else "0 / 0")
        if not total:
            self.img.set_from_icon_name("dialog-error-symbolic", Gtk.IconSize.DIALOG)
            return
        pb = GdkPixbuf.Pixbuf.new_from_file(self.pages[self.idx])
        if self.zoom != 1.0:
            pb = pb.scale_simple(max(1, int(pb.get_width() * self.zoom)),
                                 max(1, int(pb.get_height() * self.zoom)),
                                 GdkPixbuf.InterpType.BILINEAR)
        self.img.set_from_pixbuf(pb)

    def move(self, d):
        if not self.pages:
            return
        self.idx = max(0, min(len(self.pages) - 1, self.idx + d))
        self.set_zoom(1.0)

    def set_zoom(self, z):
        self.zoom = max(0.2, min(4.0, z))
        self.redraw()

class PluginsDialog(Gtk.Dialog):
    """0.9.11: list every discovered plugin, enable/disable it, reload."""

    def __init__(self, win):
        super().__init__(title="Plugins", transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = win.get_application()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                     margin=12)
        self.get_content_area().pack_start(vb, True, True, 0)
        self.info = Gtk.Label(label="", xalign=0)
        vb.pack_start(self.info, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(200)
        self.listbox = Gtk.ListBox()
        sw.add(self.listbox)
        vb.pack_start(sw, True, True, 0)
        hb = Gtk.Box(spacing=6)
        rel = Gtk.Button(label="Reload plugins")
        rel.connect("clicked", self._reload)
        opn = Gtk.Button(label="Open plugins folder")
        opn.connect("clicked", self._open_folder)
        hb.pack_start(rel, False, False, 0)
        hb.pack_start(opn, False, False, 0)
        vb.pack_start(hb, False, False, 0)
        self.show_all()
        self._refresh()

    def _refresh(self):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        recs = self.app.plugins.plugins
        ok = sum(1 for r in recs if r["status"] == "loaded")
        self.info.set_text("%d plugin(s), %d loaded - folder: %s" % (
            len(recs), ok, self.app.plugins.dirs()[0]))
        for r in recs:
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=8, margin=3)
            cb = Gtk.CheckButton()
            cb.set_active(r["status"] != "disabled")
            cb.connect("toggled", self._toggle, r["file"])
            hb.pack_start(cb, False, False, 0)
            lab = r["name"] + (" v" + r["version"] if r["version"] else "")
            hb.pack_start(Gtk.Label(label=lab, xalign=0), True, True, 0)
            st = r["status"]
            if r["status"] == "error":
                st += ": " + r["error"]
            hb.pack_start(Gtk.Label(label=st, xalign=1), False, False, 0)
            row.add(hb)
            self.listbox.add(row)
        self.listbox.show_all()

    def _toggle(self, cb, fname):
        dis = set(self.app.conf.get("plugins_disabled") or [])
        if cb.get_active():
            dis.discard(fname)
        else:
            dis.add(fname)
        self.app.conf["plugins_disabled"] = sorted(dis)
        save_conf(self.app.conf)
        self.app.reload_plugins()
        self._refresh()

    def _reload(self, _b=None):
        self.app.reload_plugins()
        self._refresh()

    def _open_folder(self, _b=None):
        d = self.app.plugins.dirs()[0]
        try:
            os.makedirs(d, exist_ok=True)
            subprocess.Popen(["xdg-open", d], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:
            pass


class SecretsDialog(Gtk.Dialog):
    """0.9.9: create/unlock the encrypted vault, add entries, copy a value
    to the clipboard, delete, lock."""

    def __init__(self, win):
        super().__init__(title="Secrets vault", transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = win.get_application()
        self.vault = self.app.vault()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                     margin=12)
        self.get_content_area().pack_start(vb, True, True, 0)
        self.info = Gtk.Label(label="", xalign=0)
        vb.pack_start(self.info, False, False, 0)
        self.pass_entry = Gtk.Entry()
        self.pass_entry.set_visibility(False)
        self.pass_entry.set_placeholder_text("passphrase")
        self.pass_entry.set_activates_default(False)
        vb.pack_start(self.pass_entry, False, False, 0)
        hb = Gtk.Box(spacing=6)
        self.unlock_btn = Gtk.Button()
        self.unlock_btn.connect("clicked", self._unlock)
        hb.pack_start(self.unlock_btn, False, False, 0)
        lockb = Gtk.Button(label="Lock")
        lockb.connect("clicked", self._lock)
        hb.pack_start(lockb, False, False, 0)
        vb.pack_start(hb, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(180)
        self.listbox = Gtk.ListBox()
        sw.add(self.listbox)
        vb.pack_start(sw, True, True, 0)
        self.name_entry = Gtk.Entry()
        self.name_entry.set_placeholder_text("name")
        self.val_entry = Gtk.Entry()
        self.val_entry.set_visibility(False)
        self.val_entry.set_placeholder_text("secret value (hidden)")
        vb.pack_start(self.name_entry, False, False, 0)
        vb.pack_start(self.val_entry, False, False, 0)
        hb2 = Gtk.Box(spacing=6)
        add = Gtk.Button(label="Save entry")
        add.connect("clicked", self._add)
        cp = Gtk.Button(label="Copy selected")
        cp.connect("clicked", self._copy)
        rm = Gtk.Button(label="Delete selected")
        rm.connect("clicked", self._remove)
        for w in (add, cp, rm):
            hb2.pack_start(w, False, False, 0)
        vb.pack_start(hb2, False, False, 0)
        self.show_all()
        self._refresh()

    def _refresh(self, msg=None):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        unlocked = not self.vault.locked()
        self.unlock_btn.set_label(
            "Unlock" if self.vault.exists() else "Create vault")
        state = ("unlocked - %d entries" % len(self.vault.entries) if unlocked
                 else "locked" if self.vault.exists() else "no vault yet")
        # 0.9.18: the state line and the last action are separate - the
        # action message is never overwritten by a generic "locked".
        self.info.set_text(msg if msg else
                           "vault: %s  (%s)" % (self.vault.path, state))
        for e in self.vault.entries:
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=8, margin=3)
            hb.pack_start(Gtk.Label(label=e.get("name", ""), xalign=0),
                          True, True, 0)
            hb.pack_start(Gtk.Label(label="*" * 6), False, False, 0)
            row.add(hb)
            row.entry = e
            self.listbox.add(row)
        self.listbox.show_all()

    def _unlock(self, _b=None):
        pw = self.pass_entry.get_text()
        if not pw:
            self.info.set_text("type a passphrase first")
            return
        created = not self.vault.exists()
        try:
            ok = self.vault.unlock(pw, create=created)
        except ImportError:
            self.info.set_text("vault needs python3-cryptography - "
                               "install it: sudo apt install python3-cryptography")
            return
        except Exception as e:
            self.info.set_text("vault error: %s" % e)
            return
        self.pass_entry.set_text("")
        if not ok:
            why = getattr(self.vault, "last_error", "") or "wrong passphrase"
            self._refresh("could not open the vault: %s - it stays locked" % why)
            return
        self._refresh(("vault created - %d entries" if created else
                       "vault unlocked - %d entries") % len(self.vault.entries))

    def _lock(self, _b=None):
        self.vault.lock()
        self._refresh("vault locked - entries stay on disk, encrypted")

    def _add(self, _b=None):
        name = self.name_entry.get_text().strip()
        val = self.val_entry.get_text()
        if not name or not val:
            self.info.set_text("name and value are both required")
            return
        if self.vault.locked():
            self.info.set_text("unlock the vault first (the vault is locked "
                               "in this session)")
            return
        if not self.vault.add(name, val):
            self._refresh("could not save '%s' - the vault file is not "
                          "writable: %s" % (name, self.vault.path))
            return
        self.name_entry.set_text("")
        self.val_entry.set_text("")
        self._refresh("saved '%s' - %d entries in the vault"
                      % (name, len(self.vault.entries)))

    def _copy(self, _b=None):
        row = self.listbox.get_selected_row()
        if row is None or not getattr(row, "entry", None):
            self.info.set_text("select an entry first")
            return
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(row.entry.get("value", ""), -1)
        cb.store()
        self.info.set_text("copied %s to the clipboard" %
                           row.entry.get("name", ""))

    def _remove(self, _b=None):
        row = self.listbox.get_selected_row()
        if row is None or not getattr(row, "entry", None):
            self.info.set_text("select an entry first")
            return
        self.vault.remove(row.entry.get("name", ""))
        self._refresh()


class SettingsDialog(Gtk.Dialog):
    def __init__(self, win):
        super().__init__(title="zterminal settings", transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.win = win
        self.app = win.get_application()
        c = self.app.conf
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        grid = Gtk.Grid(column_spacing=12, row_spacing=10, margin=16)
        box.pack_start(grid, True, True, 0)
        ep = effective_palette(c)
        ovr = c.setdefault("overrides", {})
        row = 0
        for key, label, base in (
                ("term_bg", "Terminal background", ep["bg"]),
                ("term_fg", "Terminal text", ep["fg"]),
                ("header_bg", "Header bar background", ep["panel"]),
                ("header_fg", "Header bar text", ep["text"]),
                ("tab_active_bg", "Active tab background", ep["bg"]),
                ("tab_active_fg", "Active tab text", ep["text"]),
                ("tab_fg", "Inactive tab text", ep["text"]),
                ("accent", "Accent / buttons", ep["accent"])):
            grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            hb = Gtk.Box(spacing=6)
            btn = Gtk.ColorButton()
            rgba = Gdk.RGBA(); rgba.parse(ovr.get(key, base)); btn.set_rgba(rgba)
            btn.connect("color-set", self._ovr_set, key)
            rst = Gtk.Button(label="Reset")
            rst.connect("clicked", self._ovr_reset, key, base, btn)
            hb.pack_start(btn, False, False, 0)
            hb.pack_start(rst, False, False, 0)
            grid.attach(hb, 1, row, 1, 1)
            row += 1
        rall = Gtk.Button(label="Reset all colors to the theme defaults")
        rall.connect("clicked", self._ovr_reset_all)
        grid.attach(rall, 0, row, 2, 1)
        grid.attach(Gtk.Label(label="Transparency %", xalign=0), 0, 9, 1, 1)
        op = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        op.set_value(100 - c["opacity"]); op.set_size_request(200, -1)
        op.connect("value-changed", self._opacity)
        grid.attach(op, 1, 9, 1, 1)
        ntf = Gtk.CheckButton(label="Notify when a long command finishes")
        ntf.set_active(c.get("notify_long_cmd", True))
        ntf.connect("toggled", self._notify_tog)
        grid.attach(ntf, 0, 10, 2, 1)
        rz = Gtk.CheckButton(label="Use zeroshell on remote SSH (needs python3 there; falls back to normal shell)")
        rz.set_active(bool(c.get("remote_zeroshell", False)))
        rz.connect("toggled", self._remote_z_tog)
        grid.attach(rz, 0, 40, 2, 1)
        grid.attach(Gtk.Label(label="Tab bar position", xalign=0), 0, 41, 1, 1)
        tpc = Gtk.ComboBoxText()
        for pid, lab in (("top", "Top"), ("bottom", "Bottom"),
                         ("left", "Left"), ("right", "Right")):
            tpc.append(pid, lab)
        tpc.set_active_id(c.get("tab_position", "top"))
        tpc.connect("changed", self._tabpos)
        grid.attach(tpc, 1, 41, 1, 1)
        grid.attach(Gtk.Label(label="Chord prefix (empty = off)", xalign=0),
                    0, 42, 1, 1)
        chb = Gtk.Box(spacing=6)
        self.chord_entry = Gtk.Entry()
        self.chord_entry.set_text(c.get("chord_prefix") or "")
        self.chord_entry.set_placeholder_text("e.g. <Ctrl>b")
        chb.pack_start(self.chord_entry, True, True, 0)
        chset = Gtk.Button(label="Set")
        chset.connect("clicked", self._chord_set)
        chb.pack_start(chset, False, False, 0)
        grid.attach(chb, 1, 42, 1, 1)
        grid.attach(Gtk.Label(label=CHORD_HELP, xalign=0), 0, 43, 2, 1)
        sxb = Gtk.Box(spacing=6)
        exb = Gtk.Button(label="Export settings...")
        exb.connect("clicked", self._export_settings)
        imb = Gtk.Button(label="Import settings...")
        imb.connect("clicked", self._import_settings)
        sxb.pack_start(exb, False, False, 0)
        sxb.pack_start(imb, False, False, 0)
        grid.attach(sxb, 0, 44, 2, 1)
        self.status = Gtk.Label(label="", xalign=0, wrap=True)
        grid.attach(self.status, 0, 45, 2, 1)
        grid.attach(Gtk.Label(label="Background image", xalign=0), 0, 3 + 8, 1, 1)
        imgbox = Gtk.Box(spacing=6)
        imgbtn = Gtk.FileChooserButton(title="pick an image",
                                       action=Gtk.FileChooserAction.OPEN)
        flt = Gtk.FileFilter(); flt.add_pixbuf_formats(); imgbtn.set_filter(flt)
        if c.get("bg_image"): imgbtn.set_filename(c["bg_image"])
        imgbtn.connect("file-set", self._img)
        clr = Gtk.Button(label="Clear"); clr.connect("clicked", self._clear_img)
        imgbox.pack_start(imgbtn, True, True, 0); imgbox.pack_start(clr, False, False, 0)
        grid.attach(imgbox, 1, 3 + 8, 1, 1)
        grid.attach(Gtk.Label(label="Font", xalign=0), 0, 4 + 8, 1, 1)
        fbtn = Gtk.FontButton(font=c["font"])
        fbtn.connect("font-set", self._font)
        grid.attach(fbtn, 1, 4 + 8, 1, 1)
        grid.attach(Gtk.Label(label="Shell", xalign=0), 0, 5 + 8, 1, 1)
        shbox = Gtk.Box(spacing=6)
        self.shell_entry = Gtk.Entry()
        self.shell_entry.set_text(c.get("shell") or pick_shell({}))
        self.shell_entry.set_placeholder_text("empty = zeroshell if installed")
        shbox.pack_start(self.shell_entry, True, True, 0)
        applysh = Gtk.Button(label="Set"); applysh.connect("clicked", self._shell)
        shbox.pack_start(applysh, False, False, 0)
        grid.attach(shbox, 1, 5 + 8, 1, 1)
        mkdef = Gtk.Button(label="Make zterminal the default terminal")
        mkdef.connect("clicked", self._default)
        grid.attach(mkdef, 0, 6 + 8, 2, 1)
        grid.attach(Gtk.Label(label="Language / اللغة", xalign=0), 0, 7 + 8, 1, 1)
        lang = Gtk.ComboBoxText()
        lang.append("en", "English"); lang.append("ar", "العربية")
        lang.set_active_id(c.get("language", "en"))
        lang.connect("changed", self._lang)
        grid.attach(lang, 1, 7 + 8, 1, 1)
        grid.attach(Gtk.Label(label="Shortcuts", xalign=0), 0, 17, 2, 1)
        sacc = merged_shortcuts(c)
        row = 18
        for key in ("new-tab", "split-h", "split-v", "close-tab", "search", "files", "keys",
                    "zoom-in", "zoom-out", "zoom-reset"):
            grid.attach(Gtk.Label(label=SHORTCUT_LABELS[key], xalign=0), 0, row, 1, 1)
            hb2 = Gtk.Box(spacing=6)
            ent = Gtk.Entry(); ent.set_text(sacc[key]); ent.set_width_chars(18)
            ap = Gtk.Button(label="Set")
            ap.connect("clicked", self._sc_set, key, ent)
            rst2 = Gtk.Button(label="Reset")
            rst2.connect("clicked", self._sc_reset, key, ent)
            hb2.pack_start(ent, True, True, 0)
            hb2.pack_start(ap, False, False, 0)
            hb2.pack_start(rst2, False, False, 0)
            grid.attach(hb2, 1, row, 1, 1)
            row += 1
        note = Gtk.Label(label="Transparency needs a compositor (standard on GNOME/KDE).")
        note.set_line_wrap(True)
        grid.attach(note, 0, 8 + 8, 2, 1)
        self.show_all()

    def _remote_z_tog(self, b):
        self.app.conf["remote_zeroshell"] = b.get_active()
        save_conf(self.app.conf)

    def _notify_tog(self, b):
        self.app.conf["notify_long_cmd"] = b.get_active()
        save_conf(self.app.conf)

    def _tabpos(self, b):
        pos = b.get_active_id() or "top"
        self.app.conf["tab_position"] = pos
        save_conf(self.app.conf)
        self.app.nb.set_tab_pos({
            "top": Gtk.PositionType.TOP, "bottom": Gtk.PositionType.BOTTOM,
            "left": Gtk.PositionType.LEFT, "right": Gtk.PositionType.RIGHT,
        }.get(pos, Gtk.PositionType.TOP))

    def _chord_set(self, _b):
        text = (self.chord_entry.get_text() or "").strip()
        if text and "<" not in text and "+" in text:
            mod, key = text.rsplit("+", 1)
            text = "<%s>%s" % (mod.replace("Ctrl", "Ctrl").strip(), key)
        if text and not valid_accel(text):
            text = ""
            self.chord_entry.set_text("")
        self.app.conf["chord_prefix"] = text
        save_conf(self.app.conf)

    def _export_settings(self, _b=None):
        d = Gtk.FileChooserDialog(title="Export settings",
                                  transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Export", Gtk.ResponseType.OK)
        d.set_current_name("zterminal-settings.json")
        rc = d.run()
        path = d.get_filename()
        d.destroy()
        if rc != Gtk.ResponseType.OK or not path:
            return
        ok, msg = self.app.export_settings(path)
        self.status.set_text(msg)

    def _import_settings(self, _b=None):
        d = Gtk.FileChooserDialog(title="Import settings",
                                  transient_for=self,
                                  action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Import", Gtk.ResponseType.OK)
        rc = d.run()
        path = d.get_filename()
        d.destroy()
        if rc != Gtk.ResponseType.OK or not path:
            return
        ok, msg = self.app.import_settings(path)
        self.status.set_text(msg)

    def _apply(self):
        save_conf(self.app.conf)
        self.app.apply_conf_all()
        self.app.refresh_chrome()

    def _sc_set(self, b, key, ent):
        text = ent.get_text().strip()
        if valid_accel(text):
            self.app.conf.setdefault("shortcuts", {})[key] = text
            save_conf(self.app.conf)
            self.app.apply_shortcuts()
        else:
            ent.set_text(merged_shortcuts(self.app.conf)[key])

    def _sc_reset(self, b, key, ent):
        self.app.conf.get("shortcuts", {}).pop(key, None)
        ent.set_text(DEFAULT_SHORTCUTS[key])
        save_conf(self.app.conf)
        self.app.apply_shortcuts()

    def _ovr_set(self, b, key):
        self.app.conf.setdefault("overrides", {})[key] = b.get_rgba().to_string()[:7]
        self._apply()

    def _ovr_reset(self, b, key, base, btn):
        self.app.conf.get("overrides", {}).pop(key, None)
        rgba = Gdk.RGBA(); rgba.parse(base); btn.set_rgba(rgba)
        self._apply()

    def _ovr_reset_all(self, b):
        self.app.conf["overrides"] = {}
        self._apply()
    def _opacity(self, s):
        self.app.conf["opacity"] = 100 - int(s.get_value()); self._apply()
    def _img(self, b):
        self.app.conf["bg_image"] = b.get_filename() or ""; self._apply()
    def _clear_img(self, b):
        self.app.conf["bg_image"] = ""; self._apply()
    def _font(self, b):
        self.app.conf["font"] = b.get_font(); self._apply()
    def _shell(self, b):
        self.app.conf["shell"] = self.shell_entry.get_text().strip(); self._apply()
    def _lang(self, combo):
        self.app.conf["language"] = combo.get_active_id() or "en"
        save_conf(self.app.conf)

    def _default(self, b):
        os.system("pkexec update-alternatives --set x-terminal-emulator /usr/bin/zterminal >/dev/null 2>&1 &")

class RunbookDialog(Gtk.Dialog):
    def __init__(self, win):
        super().__init__(title="Runbooks", transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.win = win
        self.books = load_runbooks()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        h = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, margin=10)
        box.pack_start(h, True, True, 0)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.list = Gtk.ListBox()
        for name in self.books:
            self.list.add(Gtk.Label(label=name, xalign=0, margin=4))
        self.list.connect("row-selected", self._sel)
        scr = Gtk.ScrolledWindow(); scr.set_size_request(190, 110); scr.add(self.list)
        left.pack_start(scr, False, False, 0)
        # recorded sessions (the recorder's own store - this is what used
        # to be invisible, showing "No runbooks yet")
        left.pack_start(Gtk.Label(label="Recorded sessions:", xalign=0),
                        False, False, 0)
        self.slist = Gtk.ListBox()
        self.sessions = []
        try:
            for sid in RB.list_sessions():
                meta_p = os.path.join(RB.SESSIONS, sid + ".meta.json")
                title = sid
                try:
                    with open(meta_p) as mf:
                        title = json.load(mf).get("title") or sid
                except Exception:
                    pass
                rows = []
                try:
                    rows = RB.load(os.path.join(RB.SESSIONS, sid + ".jsonl"))
                except Exception:
                    pass
                self.sessions.append((sid, title, rows))
        except Exception:
            pass
        if not self.sessions:
            self.slist.add(Gtk.Label(label="No recorded sessions yet",
                                     xalign=0, margin=8, sensitive=False))
        for sid, title, rows in self.sessions:
            self.slist.add(Gtk.Label(label="%s (%d steps)" % (title, len(rows)),
                                     xalign=0, margin=4))
        self.slist.connect("row-selected", self._sel_session)
        scr3 = Gtk.ScrolledWindow(); scr3.set_size_request(190, 110)
        scr3.add(self.slist)
        left.pack_start(scr3, True, True, 0)
        ob = Gtk.Button(label="Build + open HTML")
        ob.set_tooltip_text("rebuild the recorded session and open the HTML runbook")
        ob.connect("clicked", self._open_session)
        left.pack_start(ob, False, False, 0)
        if not self.books and not self.sessions:
            self.list.add(Gtk.Label(label="No runbooks yet - record or type commands and Save",
                                    xalign=0, margin=8, sensitive=False))
        h.pack_start(left, False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.name = Gtk.Entry(); self.name.set_placeholder_text("runbook name")
        right.pack_start(self.name, False, False, 0)
        self.cmds = Gtk.TextView(); self.cmds.set_monospace(True)
        scr2 = Gtk.ScrolledWindow(); scr2.set_size_request(320, 180); scr2.add(self.cmds)
        right.pack_start(scr2, True, True, 0)
        btns = Gtk.Box(spacing=6)
        for lbl, fn in (("Save", self._save), ("Run", self._run), ("Delete", self._del)):
            bb = Gtk.Button(label=lbl); bb.connect("clicked", fn); btns.pack_start(bb, True, True, 0)
        right.pack_start(btns, False, False, 0)
        h.pack_start(right, True, True, 0)
        self.show_all()

    def _buf_text(self):
        b = self.cmds.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True)
    def _sel(self, lb, row):
        if not row: return
        n = row.get_child().get_text()
        if n not in self.books: return
        self.name.set_text(n)
        self.cmds.get_buffer().set_text("\n".join(self.books.get(n, [])))

    def _sel_session(self, lb, row):
        if not row: return
        idx = row.get_index()
        if idx >= len(self.sessions): return
        sid, title, rows = self.sessions[idx]
        lines = []
        for r in rows:
            if r.get("type") == "tui":
                lines.append("# [%s session: %s %s, %s]" % (
                    "ssh" if r.get("prog") in ("ssh", "zssh", "mosh",
                                               "telnet", "sftp") else "editor",
                    r.get("prog", ""), " ".join(r.get("argv", [])),
                    RB.fmt_dur(r.get("dur", 0))))
            elif r.get("type") == "edit":
                lines.append("# [edited %s +%s/-%s]" % (
                    r.get("path", ""), r.get("added", 0), r.get("removed", 0)))
            else:
                lines.append(r.get("cmd", ""))
        self.name.set_text(title)
        self.cmds.get_buffer().set_text("\n".join(lines))

    def _open_session(self, b):
        row = self.slist.get_selected_row()
        if not row or row.get_index() >= len(self.sessions):
            return
        sid, title, rows = self.sessions[row.get_index()]
        try:
            md, html_p, sh, bundle = RB.build(
                os.path.join(RB.SESSIONS, sid + ".jsonl"), title=title)
            Gio.AppInfo.launch_default_for_uri("file://" + html_p, None)
        except Exception as e:
            m = Gtk.MessageDialog(transient_for=self.win,
                                  flags=Gtk.DialogFlags.MODAL,
                                  type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text="Build failed: %s" % e)
            m.run(); m.destroy()
    def _save(self, b):
        n = self.name.get_text().strip()
        if n:
            self.books[n] = [l for l in self._buf_text().splitlines() if l.strip()]
            save_runbooks(self.books)
    def _del(self, b):
        n = self.name.get_text().strip()
        if n in self.books:
            del self.books[n]; save_runbooks(self.books)
    def _run(self, b):
        n = self.name.get_text().strip()
        page = self.win.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        if n in self.books and leaf:
            for line in self.books[n]:
                leaf.term.feed_child((line + "\n").encode())

class ZTerminalApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.zeyadhossam.zterminal",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.conf = load_conf()
        self.recorder = RunbookRecorder(app=self)

    def do_activate(self):
        self.win = Gtk.ApplicationWindow(application=self, title="zterminal")
        self.win.set_default_size(980, 640)
        self.win.set_icon_name("utilities-terminal")
        screen = self.win.get_screen()
        visual = screen.get_rgba_visual()
        if visual: self.win.set_visual(visual)
        hb = Gtk.HeaderBar(title="zterminal", subtitle=BRAND, show_close_button=True)
        self.hb = hb
        def hbtn(icon, tip, fn):
            b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
            b.set_tooltip_text(tip); b.connect("clicked", fn); hb.pack_start(b); return b
        hbtn("tab-new-symbolic", tr(self, "newtab"), lambda b: self.new_tab())
        hbtn("view-split-left-right-symbolic", tr(self, "splith"), lambda b: self.split(Gtk.Orientation.HORIZONTAL))
        hbtn("view-split-top-bottom-symbolic", tr(self, "splitv"), lambda b: self.split(Gtk.Orientation.VERTICAL))
        hbtn("window-close-symbolic", "Close pane (Ctrl+Shift+W)", lambda b: self.close_pane())
        self.rec_btn = Gtk.Button(label=tr(self, "record"))
        self.rec_btn.set_tooltip_text("Zeyad Runbook")
        self.rec_btn.connect("clicked", self.toggle_record)
        hb.pack_start(self.rec_btn)
        hbtn("network-server-symbolic", "SSH profiles",
             lambda b: self.lookup_action("ssh").activate(None))
        hbtn("drive-multidisk-symbolic", "VMs",
             lambda b: self.lookup_action("vms").activate(None))
        tb = Gtk.MenuButton()
        tb.add(Gtk.Image.new_from_icon_name(
            "preferences-desktop-theme-symbolic", Gtk.IconSize.MENU))
        tb.set_tooltip_text("Themes")
        tmenu = Gio.Menu()
        for key, pal in PALETTES.items():
            tmenu.append(pal["label"], "app.theme::" + key)
        tb.set_menu_model(tmenu)
        hb.pack_start(tb)
        hbtn("folder-remote-symbolic", "Browse remote (SFTP / FTP / FTPS)",
             lambda b: self._tb_remote())
        hbtn("folder-symbolic", "File manager (F4)",
             lambda b: self.lookup_action("files").activate(None))
        gb = Gtk.MenuButton()
        gb.add(Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.MENU))
        menu = Gio.Menu()
        themes = Gio.Menu()
        for key, pal in PALETTES.items():
            themes.append(pal["label"], "app.theme::" + key)
        menu.append_submenu("Themes", themes)
        menu.append("SSH profiles", "app.ssh")
        menu.append("VMs", "app.vms")
        menu.append("File manager (F4)", "app.files")
        menu.append("Shell settings", "app.shell-settings")
        menu.append("Guide AR", "app.guide-ar")
        menu.append("Guide EN", "app.guide-en")
        menu.append("Secrets vault", "app.secrets")
        menu.append(tr(self, "settings"), "app.settings")
        menu.append(tr(self, "runbooks"), "app.runbooks")
        menu.append(tr(self, "about"), "app.about")
        gb.set_menu_model(menu); hb.pack_end(gb)
        self._menu_button = gb
        self.win.set_titlebar(hb)
        main_v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.searchbar = SearchBar(self)
        main_v.pack_start(self.searchbar, False, False, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.nb = Gtk.Notebook(scrollable=True)
        self.nb.set_tab_pos({
            "top": Gtk.PositionType.TOP, "bottom": Gtk.PositionType.BOTTOM,
            "left": Gtk.PositionType.LEFT, "right": Gtk.PositionType.RIGHT,
        }.get(self.conf.get("tab_position", "top"), Gtk.PositionType.TOP))
        body.pack_start(self.nb, True, True, 0)
        self.filepanel = FilePanel(self)
        self.filepanel2 = None
        self.fmbody = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.fmbody.pack1(self.filepanel, True, False)
        body.pack_start(self.fmbody, False, False, 0)
        main_v.pack_start(body, True, True, 0)
        self.keysrow = ExtraKeysRow(self)
        main_v.pack_start(self.keysrow, False, False, 0)
        self.win.add(main_v)
        ta = Gio.SimpleAction.new("theme", GLib.VariantType.new("s"))
        ta.connect("activate", lambda a, p: self.apply_theme(p.get_string()))
        self.add_action(ta)
        sa = Gio.SimpleAction.new("shell-settings", None)
        sa.connect("activate", lambda a, p: self.open_shell_settings())
        va = Gio.SimpleAction.new("vms", None)
        va.connect("activate", lambda a, p: self._vms())
        self.add_action(va)
        self.add_action(sa)
        for name, cb in (("settings", self._settings), ("runbooks", self._runbooks),
                         ("secrets", self._secrets),
                         ("quake-toggle", lambda *a: self.quake_toggle()),
                         ("plugins-dialog", self._plugins_dialog),
                         ("about", self._about), ("ssh", self._ssh),
                         ("guide-ar", self._guide_ar),
                         ("guide-en", self._guide_en)):
            a = Gio.SimpleAction.new(name, None); a.connect("activate", cb); self.add_action(a)
        for name in DEFAULT_SHORTCUTS:
            a = Gio.SimpleAction.new(name, None); a.connect("activate", self._accel)
            self.add_action(a)
        self.plugins = PluginManager(self)
        self.reload_plugins()
        self.apply_shortcuts()
        self.win.connect("delete-event", lambda *a: self.save_session() or False)
        if _QUAKE:
            self._quake_geometry()
        if _EXEC_CMD:
            # zterminal -e cmd args... : run the command in the first tab
            # instead of restoring a session
            self.new_tab(list(_EXEC_CMD))
        else:
            restored = self.restore_session()
            if not restored:
                self.new_tab()
        self.win.show_all()
        self.searchbar.hide()
        self.fmbody.hide()
        self.keysrow.hide()
        self.win.connect("destroy", lambda *a: self.quit())
        self.connect("shutdown", self._on_shutdown_flush)

    def _on_shutdown_flush(self, *_a):
        """0.9.3: closing the app flushes any open editor session's diff
        (stop() already closes all open TUI sessions)."""
        try:
            if self.recorder.recording:
                self.recorder.stop()
        except Exception:
            pass

    def _fm_dual_toggle(self):
        """dual-pane file manager: second FilePanel side by side."""
        if self.filepanel2 is None:
            self.filepanel2 = FilePanel(self)
            self.filepanel.peer = self.filepanel2
            self.filepanel2.peer = self.filepanel
            self.filepanel2.dual_btn.hide()   # one toggle is enough
            self.fmbody.pack2(self.filepanel2, True, False)
            self.fmbody.show_all()
            self.fmbody.set_position(
                max(200, self.fmbody.get_allocated_width() // 2))
        else:
            self.fmbody.remove(self.filepanel2)
            self.filepanel.peer = None
            self.filepanel2.destroy()
            self.filepanel2 = None

    def _accel(self, a, p):
        n = a.get_name()
        if n == "search":
            self.searchbar.set_visible(not self.searchbar.get_visible())
            if self.searchbar.get_visible(): self.searchbar.entry.grab_focus()
        elif n == "files":
            self.fmbody.set_visible(not self.fmbody.get_visible())
        elif n == "keys":
            self.keysrow.set_visible(not self.keysrow.get_visible())
        elif n == "new-tab": self.new_tab()
        elif n == "split-h": self.split(Gtk.Orientation.HORIZONTAL)
        elif n == "split-v": self.split(Gtk.Orientation.VERTICAL)
        elif n == "close-tab": self.close_pane()
        elif n == "zoom-in": self.zoom(1)
        elif n == "zoom-out": self.zoom(-1)
        elif n == "zoom-reset": self.zoom(0)

    def zoom(self, direction):
        if direction == 0:
            scale = 1.0
        else:
            cur = float(self.conf.get("font_scale", 1.0))
            scale = cur * (ZOOM_STEP if direction > 0 else 1.0 / ZOOM_STEP)
            scale = max(ZOOM_MIN, min(ZOOM_MAX, scale))
        self.conf["font_scale"] = round(scale, 3)
        save_conf(self.conf)
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if isinstance(page, TermPage):
                for leaf in page.leaves():
                    leaf.term.set_font_scale(self.conf["font_scale"])

    # ---------- multi-chord shortcuts (0.9.7) ----------
    def _chord_hint(self, on=True):
        try:
            self.hb.set_subtitle(
                "chord: press the second key (Esc cancels)" if on else BRAND)
        except Exception:
            pass

    def _chord_key(self, _c, keyval, _kc, state):
        """Capture-phase handler: a configured prefix chord arms the next
        key; the second key runs a CHORD_TABLE action. Returns True when
        the event was consumed so the terminal never sees it."""
        pref = (self.conf.get("chord_prefix") or "").strip()
        if not pref:
            self._chord_pending = False
            return False
        if self._chord_pending:
            self._chord_pending = False
            self._chord_hint(False)
            if keyval == Gdk.KEY_Escape:
                return True
            name = CHORD_TABLE.get(Gdk.keyval_name(keyval) or "")
            if name:
                self.activate_action(name, None)
            return True
        pkey, pmods = Gtk.accelerator_parse(pref)
        if pkey and keyval == pkey and \
                (state & Gtk.accelerator_get_default_mod_mask()) == pmods:
            self._chord_pending = True
            self._chord_hint()
            return True
        return False

    def apply_shortcuts(self):
        for name, accstr in merged_shortcuts(self.conf).items():
            if valid_accel(accstr):
                accels = [accstr.strip()]
                if name == "zoom-in" and accstr.strip() == DEFAULT_SHORTCUTS["zoom-in"]:
                    accels.append("<Ctrl>equal")
                self.set_accels_for_action("app." + name, accels)

    def new_tab(self, argv=None):
        page = TermPage(self, argv)
        n = self.nb.get_n_pages() + 1
        lbl = Gtk.Label(label="Terminal %d" % n)
        self.nb.append_page(page, lbl)
        # show BEFORE switching: set_current_page on a not-yet-shown page
        # is a silent no-op in GTK3 (tabs used to stay in the background)
        self.nb.show_all()
        self.nb.set_current_page(self.nb.get_n_pages() - 1)
        page.root_leaf.term.grab_focus()

    def close_tab(self):
        i = self.nb.get_current_page()
        if self.nb.get_n_pages() > 1:
            self.nb.remove_page(i)
        else:
            self.win.destroy()

    def close_pane(self):
        """Close the focused pane; if it is the tab's only pane, close the tab."""
        p = self.current_page()
        if isinstance(p, TermPage):
            leaves = p.leaves()
            if len(leaves) > 1:
                leaf = p.focused_leaf() or leaves[-1]
                p.remove_leaf(leaf)
            else:
                self.close_tab()
        else:
            self.close_tab()

    def current_page(self):
        return self.nb.get_nth_page(self.nb.get_current_page())

    def split(self, orientation):
        p = self.current_page()
        if isinstance(p, TermPage): p.split(orientation)

    def close_leaf(self, leaf):
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if not isinstance(page, TermPage):
                continue
            if leaf in page.leaves():
                if len(page.leaves()) == 1:
                    if self.nb.get_n_pages() == 1: self.win.destroy()
                    else: self.nb.remove_page(i)
                else:
                    page.remove_leaf(leaf)
                return

    def on_focus(self, leaf):
        pass

    def session_path(self):
        p = conf_read_path("session.json")
        return p if os.path.exists(p) else conf_write_path("session.json")

    def save_session(self):
        tabs = []
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if isinstance(page, TermPage):
                try:
                    tabs.append(page.serialize())
                except Exception:
                    pass
        try:
            with open(self.session_path(), "w") as f:
                json.dump({"tabs": tabs}, f)
        except OSError:
            pass
        return False

    def restore_session(self):
        try:
            with open(self.session_path()) as f:
                data = json.load(f)
        except Exception:
            return False
        tabs = data.get("tabs") or []
        if not tabs:
            return False
        def build(page, leaf, node):
            if node[0] != "split":
                return
            page.split(Gtk.Orientation.HORIZONTAL if node[1] == "h" else Gtk.Orientation.VERTICAL, leaf=leaf)
            paned = getattr(leaf, "last_paned", None)
            if paned is None:
                return
            if node[2]:
                GLib.idle_add(lambda p=paned, r=node[2], o=node[1]: (
                    p.set_position(int(r * (p.get_allocated_width() if o == "h" else p.get_allocated_height()))) or False))
            c1, c2 = paned.get_child1(), paned.get_child2()
            if isinstance(c1, TermLeaf): build(page, c1, node[3])
            if isinstance(c2, TermLeaf): build(page, c2, node[4])
        for node in tabs:
            self.new_tab()
            page = self.current_page()
            build(page, page.root_leaf, node)
        return True

    def apply_theme(self, name):
        if name not in PALETTES:
            return
        self.conf["color_scheme"] = name
        save_conf(self.conf)
        self.apply_conf_all()
        self.refresh_chrome()
        # live-recolor zeroshell panes so shell text follows the theme
        pal = effective_palette(self.conf)
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if not isinstance(page, TermPage):
                continue
            for leaf in page.leaves():
                if "zeroshell" in getattr(leaf, "shell_cmd", ""):
                    for item, val in zeroshell_color_map(pal).items():
                        leaf.term.feed_child(("color set %s %s\n" % (item, val)).encode())

    # ---------- quake / drop-down mode (0.9.10) ----------
    def _quake_geometry(self):
        try:
            # a drop-down strip: no extra-keys row, no file panel
            try:
                self.keysrow.set_visible(False)
                self.fmbody.set_visible(False)
            except Exception:
                pass
            scr = self.win.get_screen()
            w = scr.get_width()
            h = max(200, int(scr.get_height() * 0.4))
            self.win.set_decorated(False)
            self.win.set_keep_above(True)
            self.win.set_skip_taskbar_hint(True)
            try:
                self.win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            except Exception:
                pass
            self.win.resize(w, h)
            self.win.move(0, 0)
        except Exception:
            pass

    def quake_toggle(self):
        try:
            if self.win.get_visible():
                self.win.hide()
            else:
                self.win.show_all()
                self.win.present()
        except Exception:
            pass
        try:
            return self.win.get_visible()
        except Exception:
            return False

    def reload_plugins(self):
        """(Re)load every plugin and re-register its menu commands. Never
        raises: a bad plugin lands in the manager's error list."""
        try:
            self.plugins.load_all()
        except Exception:
            pass
        # drop old plugin actions
        for name in list(getattr(self, "_plugin_action_names", [])):
            try:
                self.remove_action(name)
            except Exception:
                pass
        self._plugin_action_names = []
        self._plugin_cbs = {}
        for i, (label, cb, pname) in enumerate(self.plugins.commands):
            aname = "plug-%d" % i
            try:
                act = Gio.SimpleAction.new(aname, None)
                act.connect("activate", lambda a, p, _cb=cb: _cb(self))
                self.add_action(act)
                self._plugin_action_names.append(aname)
                self._plugin_cbs[aname] = label
            except Exception:
                pass
        try:
            self._rebuild_menu()
        except Exception:
            pass
        return self.plugins

    def _rebuild_menu(self):
        gb = getattr(self, "_menu_button", None)
        if gb is None:
            return
        menu = Gio.Menu()
        themes = Gio.Menu()
        for key, pal in PALETTES.items():
            themes.append(pal["label"], "app.theme::" + key)
        menu.append_submenu("Themes", themes)
        menu.append("SSH profiles", "app.ssh")
        menu.append("VMs", "app.vms")
        menu.append("File manager (F4)", "app.files")
        for name in self._plugin_action_names:
            menu.append("Plugin: " + self._plugin_cbs.get(name, name),
                        "app." + name)
        menu.append("Plugins...", "app.plugins-dialog")
        menu.append("Shell settings", "app.shell-settings")
        menu.append("Guide AR", "app.guide-ar")
        menu.append("Guide EN", "app.guide-en")
        menu.append("Secrets vault", "app.secrets")
        menu.append(tr(self, "settings"), "app.settings")
        menu.append(tr(self, "runbooks"), "app.runbooks")
        menu.append(tr(self, "about"), "app.about")
        gb.set_menu_model(menu)

    def _plugins_dialog(self, _a=None, _p=None):
        d = PluginsDialog(self.win)
        d.run()
        d.destroy()

    # ---------- settings export / import (0.9.13) ----------
    EXPORT_SKIP = ("dir_history",)

    def export_settings(self, path):
        """Write a portable bundle: settings + SSH profiles. Machine-local
        history and the encrypted vault are deliberately left out."""
        try:
            bundle = {
                "app": "zterminal",
                "version": VERSION,
                "settings": {k: v for k, v in self.conf.items()
                             if k not in self.EXPORT_SKIP},
                "profiles": {},
            }
            try:
                pp = conf_read_path("ssh.json")
                if os.path.exists(pp):
                    with open(pp) as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        bundle["profiles"] = data
            except Exception:
                pass
            with open(path, "w") as f:
                json.dump(bundle, f, indent=2, sort_keys=True)
            return True, "exported settings to %s" % path
        except Exception as e:
            return False, "export failed: %s" % e

    def import_settings(self, path):
        """Merge a bundle back in. Local dir history is kept; a bad file is
        refused without touching anything."""
        try:
            with open(path) as f:
                bundle = json.load(f)
        except Exception as e:
            return False, "not a settings file: %s" % e
        if not isinstance(bundle, dict) or bundle.get("app") != "zterminal":
            return False, "not a zterminal settings bundle"
        settings = bundle.get("settings")
        if not isinstance(settings, dict):
            return False, "bundle has no settings object"
        keep = {k: self.conf.get(k) for k in self.EXPORT_SKIP
                if k in self.conf}
        self.conf.update(settings)
        self.conf.update(keep)
        save_conf(self.conf)
        prof = bundle.get("profiles")
        n_prof = 0
        if isinstance(prof, dict) and prof:
            try:
                pp = conf_write_path("ssh.json")
                if os.path.exists(pp):
                    try:
                        shutil.copyfile(pp, pp + ".bak")
                    except OSError:
                        pass
                with open(pp, "w") as f:
                    json.dump(prof, f, indent=2)
                n_prof = len(prof)
            except Exception:
                pass
        try:
            self.apply_conf_all()
            self.refresh_chrome()
        except Exception:
            pass
        return True, "imported settings (%d profile(s))" % n_prof

    def vault(self):
        """0.9.18: ONE vault object per app run. Unlocking used to be stored
        in the dialog, so every save from a new dialog asked again."""
        v = getattr(self, "_vault_obj", None)
        if v is None:
            v = SecretsVault(self.vault_path())
            self._vault_obj = v
        return v

    def vault_path(self):
        try:
            return conf_write_path("secrets.enc")
        except Exception:
            return os.path.expanduser("~/.config/zterminal/secrets.enc")

    def _secrets(self, _a=None, _p=None):
        d = SecretsDialog(self.win)
        d.run()
        d.destroy()

    def refresh_chrome(self):
        """Recolor headerbar + tabs from the theme and the user's overrides."""
        pal = effective_palette(self.conf)
        cc = chrome_colors(pal, self.conf.get("overrides"))
        edge = mix_hex(cc["header_bg"], cc["header_fg"], 0.25)
        css = ("headerbar, headerbar button, headerbar label, headerbar image,"
               " .titlebar, .titlebar button { background: %s; color: %s; }"
               " notebook > header { background: %s; border: none;"
               " box-shadow: none; }"
               " notebook > header > tabs > tab { background: %s; color: %s;"
               " border: none; border-bottom: 1px solid %s;"
               " box-shadow: none; outline: none; }"
               " notebook > header > tabs > tab:checked { background: %s; color: %s;"
               " border: none; border-bottom: 2px solid %s; box-shadow: none; }"
               " notebook > header > tabs > tab label { color: %s; }"
               " notebook > header > tabs > tab:checked label { color: %s; }"
               " notebook > header > tabs > tab:hover { background: %s; }"
               " button { background: %s; color: %s; border-color: %s; }"
               " button label { color: %s; }"
               " button.suggested-action { background: %s; color: %s; }"
               " button.suggested-action label { color: %s; }"
               " entry { background: %s; color: %s; border-color: %s; }"
               " dialog, dialog box, dialog grid, dialog scrolledwindow {"
               " background: %s; color: %s; }"
               " dialog label { color: %s; }"
               " dialog treeview { background: %s; color: %s; }"
               " list, list row, list row label { background: %s; color: %s; }"
               " viewport, viewport frame { background: %s; }"
               " spinbutton, combobox button { background: %s; color: %s; }"
               " treeview { background: %s; color: %s; }"
               " treeview:selected { background: %s; }"
               " textview, textview text { background: %s; color: %s; }"
               % (cc["header_bg"], cc["header_fg"], cc["header_bg"],
                  cc["header_bg"], cc["tab_fg"], edge, cc["tab_abg"], cc["tab_afg"],
                  cc["accent"], cc["tab_fg"], cc["tab_afg"],
                  mix_hex(cc["header_bg"], cc["header_fg"], 0.08),
                  mix_hex(cc["header_bg"], cc["header_fg"], 0.08), cc["header_fg"], edge,
                  cc["header_fg"], cc["accent"], cc["accent_fg"], cc["accent_fg"],
                  mix_hex(cc["header_bg"], cc["header_fg"], 0.06), cc["header_fg"], edge,
                  cc["header_bg"], cc["header_fg"], cc["header_fg"],
                  cc["header_bg"], cc["header_fg"], cc["header_bg"], cc["header_fg"],
                  cc["header_bg"],
                  mix_hex(cc["header_bg"], cc["header_fg"], 0.08), cc["header_fg"],
                  cc["header_bg"], cc["header_fg"], cc["accent"],
                  cc["header_bg"], cc["header_fg"]))
        if not hasattr(self, "_chrome_css"):
            self._chrome_css = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(), self._chrome_css,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._chrome_css.load_from_data(css.encode())

    def apply_conf_all(self):
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if not isinstance(page, TermPage):
                continue
            for leaf in page.leaves():
                leaf.apply_conf()
        if getattr(self, "filepanel", None):
            self.filepanel.reload()
        if getattr(self, "filepanel2", None):
            self.filepanel2.reload()

    def toggle_record(self, b=None):
        if not self.recorder.recording:
            self.recorder.start()
            self.rec_btn.set_label(tr(self, "rec_on"))
            self.rec_btn.get_style_context().add_class("destructive-action")
        else:
            n = self.recorder.stop()
            self.rec_btn.set_label(tr(self, "record"))
            self.rec_btn.get_style_context().remove_class("destructive-action")
            if n:
                try:
                    paths = self.recorder.build()
                except Exception:
                    paths = None
                if paths:
                    self._show_runbook_result(paths)

    def _show_runbook_result(self, paths):
        """Full Zeyad Runbook output: md, html, sh and the portable .zrunbook
        bundle, written to ~/.local/share/zeyad-runbook/runbooks - the same
        folder the Zeyad Runbook app and Z Code use."""
        md, html_p, sh, zrb = paths
        d = Gtk.Dialog(title="Zeyad Runbook", transient_for=self.win,
                       flags=Gtk.DialogFlags.MODAL)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        box.pack_start(Gtk.Label(
            label="Runbook saved / تم حفظ الـ Runbook", xalign=0, margin=10), False, False, 0)
        for p in paths:
            lab = Gtk.Label(label=p, xalign=0, margin=6, selectable=True)
            box.pack_start(lab, False, False, 0)
        hb = Gtk.Box(spacing=6, margin=8)
        op = Gtk.Button(label="Open HTML")
        op.connect("clicked", lambda *a: Gio.AppInfo.launch_default_for_uri(
            GLib.filename_to_uri(html_p, None), None))
        of = Gtk.Button(label="Open folder")
        of.connect("clicked", lambda *a: Gio.AppInfo.launch_default_for_uri(
            GLib.filename_to_uri(os.path.dirname(md), None), None))
        hb.pack_start(op, True, True, 0); hb.pack_start(of, True, True, 0)
        box.pack_start(hb, False, False, 0)
        d.show_all()
        d.run()
        d.destroy()

    def export_runbook(self):
        # kept for compatibility: build the full runbook set
        try:
            paths = self.recorder.build()
            if paths:
                self._show_runbook_result(paths)
        except Exception:
            pass

    def open_shell_settings(self):
        d = ShellSettingsDialog(self.win); d.run(); d.destroy()

    def _tb_remote(self):
        """Toolbar SFTP/FTP button: show the file panel, then open its
        remote-browse connect dialog."""
        if not self.fmbody.get_visible():
            self.fmbody.set_visible(True)
        self.filepanel._connect_remote(None)

    def _vms(self):
        d = VmDialog(self); d.run(); d.destroy()

    def next_tab_id(self):
        self._tab_seq = getattr(self, "_tab_seq", 0) + 1
        return "t%d" % self._tab_seq

    def all_leaves(self):
        out = []
        for i in range(self.nb.get_n_pages()):
            pg = self.nb.get_nth_page(i)
            if hasattr(pg, "leaves"):
                out.extend(pg.leaves())
        return out

    def open_cmd_tab(self, title, cmdline, cwd=None):
        page = TermPage(self)
        leaf = page.root_leaf
        if cwd:
            leaf.feed_when_ready(
                ("cd %s\n" % GLib.shell_quote(cwd)).encode())
        leaf.feed_when_ready((cmdline + "\n").encode())
        self.nb.append_page(page, Gtk.Label(label=title))
        # show BEFORE switching: set_current_page on a not-yet-shown page
        # is a silent no-op in GTK3 (tabs used to stay in the background)
        self.nb.show_all()
        self.nb.set_current_page(self.nb.get_n_pages() - 1)

    def _ssh(self, a, p):
        d = SSHDialog(self.win); d.run(); d.destroy()

    def open_ssh_tab(self, host, port):
        self.open_profile_tab({"type": "ssh", "host": host, "port": port})

    def open_profile_tab(self, p):
        cmdline = build_conn_command(p)
        page = TermPage(self)
        leaf = page.root_leaf
        leaf.feed_when_ready((cmdline + "\n").encode())
        if p.get("startup"):
            cmd = (p["startup"] + "\n").encode()
            GLib.timeout_add(700, lambda: leaf.feed_when_ready(cmd) and False or False)
        title = p.get("name") or (p.get("type", "ssh") + " " + p["host"])
        self.nb.append_page(page, Gtk.Label(label=title))
        # show BEFORE switching: set_current_page on a not-yet-shown page
        # is a silent no-op in GTK3 (tabs used to stay in the background)
        self.nb.show_all()
        self.nb.set_current_page(self.nb.get_n_pages() - 1)
        page.root_leaf.term.grab_focus()

    def _guide_ar(self, a, p):
        self.open_guide("ar")
    def _guide_en(self, a, p):
        self.open_guide("en")

    def open_guide(self, lang):
        tab = GuideTab(self, lang)
        title = "Guide EN" if lang == "en" else "الدليل العربي"
        self.nb.append_page(tab, Gtk.Label(label=title))
        # show BEFORE switching: set_current_page on a not-yet-shown page
        # is a silent no-op in GTK3 (tabs used to stay in the background)
        self.nb.show_all()
        self.nb.set_current_page(self.nb.get_n_pages() - 1)

    def _settings(self, a, p):
        d = SettingsDialog(self.win); d.run(); d.destroy()
    def _runbooks(self, a, p):
        d = RunbookDialog(self.win); d.run(); d.destroy()
    def _about(self, a, p):
        d = Gtk.AboutDialog(transient_for=self.win, program_name="zterminal",
                            version=VERSION, comments="Tabs, splits, runbooks, full GUI settings.",
                            copyright=BRAND, logo_icon_name="utilities-terminal")
        d.run(); d.destroy()

_CRASH_LOG = None


def crash_log_path():
    try:
        return conf_write_path("crash.log")
    except Exception:
        return os.path.expanduser("~/.config/zterminal/crash.log")


def log_crash_line(msg):
    """0.9.14: append a plain diagnostic line to crash.log (used for shell
    exits and other things that are not exceptions but still explain a
    window that vanished)."""
    try:
        p = _CRASH_LOG or crash_log_path()
        with open(p, "a", buffering=1) as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def install_crash_log():
    """0.9.14: every uncaught exception, thread crash and hard fault lands
    in crash.log, and stderr is mirrored there - so a repeat is diagnosable
    instead of a window that just disappears."""
    global _CRASH_LOG
    try:
        p = crash_log_path()
        _CRASH_LOG = p
        f = open(p, "a", buffering=1)
        f.write("\n--- zterminal %s start %s ---\n"
                % (VERSION, time.strftime("%Y-%m-%d %H:%M:%S")))
        try:
            import faulthandler
            faulthandler.enable(file=f, all_threads=True)
        except Exception:
            pass

        def _hook(exc_type, exc, tb):
            try:
                f.write("UNCAUGHT %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
                traceback.print_exception(exc_type, exc, tb, file=f)
                f.flush()
            except Exception:
                pass
            try:
                sys.__excepthook__(exc_type, exc, tb)
            except Exception:
                pass

        sys.excepthook = _hook
        try:
            import threading

            def _thook(args):
                try:
                    f.write("THREAD CRASH %s\n"
                            % time.strftime("%Y-%m-%d %H:%M:%S"))
                    traceback.print_exception(args.exc_type, args.exc_value,
                                              args.exc_traceback, file=f)
                    f.flush()
                except Exception:
                    pass
            threading.excepthook = _thook
        except Exception:
            pass

        class _Tee:
            def __init__(self, *streams):
                self.streams = streams

            def write(self, data):
                for s in self.streams:
                    try:
                        s.write(data)
                    except Exception:
                        pass

            def flush(self):
                for s in self.streams:
                    try:
                        s.flush()
                    except Exception:
                        pass

        sys.stderr = _Tee(sys.__stderr__, f)
        return p
    except Exception:
        return None


def main():
    # v0.8.7: an SSH_ASKPASS_REQUIRE=force/prefer (or bare SSH_ASKPASS)
    # inherited from whatever launched zterminal would leak into every tab
    # and make interactive ssh/scp/sftp try a graphical askpass instead of
    # prompting on the tty. zterminal itself never needs them (the SFTP
    # backend sets them per-subprocess), so drop them at the door.
    os.environ.pop("SSH_ASKPASS_REQUIRE", None)
    os.environ.pop("SSH_ASKPASS", None)
    # v0.8.7: xterm-style -e: everything after it is the command to run in
    # the first tab (consumed here so GTK never sees the unknown flags)
    global _EXEC_CMD, _HOLD, _QUAKE
    install_crash_log()
    argv = list(sys.argv)
    if "--quake-toggle" in argv:
        # ask the running instance to drop down / roll up, then exit
        rc = 1
        try:
            conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            conn.call_sync(
                "dev.zeyadhossam.zterminal",
                "/dev/zeyadhossam/zterminal",
                "org.gtk.Actions", "Activate",
                GLib.Variant("(sava{sv})", ("quake-toggle", [], {})),
                None, Gio.DBusCallFlags.NONE, 3000, None)
            rc = 0
        except Exception as e:
            print("zterminal: no running zterminal on this session (%s)" % e)
        sys.exit(rc)
    if "--quake" in argv:
        _QUAKE = True
        argv.remove("--quake")
    if "--hold" in argv:
        # keep panes open after their command exits (used with -e)
        _HOLD = True
        argv.remove("--hold")
    if "-e" in argv:
        i = argv.index("-e")
        _EXEC_CMD = argv[i + 1:] or None
        argv = argv[:i]
    app = ZTerminalApp()
    return app.run(argv)

if __name__ == "__main__":
    sys.exit(main())
