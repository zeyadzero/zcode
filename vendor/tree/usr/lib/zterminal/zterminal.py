#!/usr/bin/env python3
"""zterminal - Developed by Eng. Zeyad Hossam.
A modern terminal: tabs, splits, GUI settings, runbooks, image/transparency."""
import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
import hashlib, json, os, sys, re, glob
import threading
try:
    import pty as _zpty, termios as _ztermios, fcntl as _zfcntl, signal as _zsignal
except Exception:                                  # pragma: no cover
    _zpty = _ztermios = _zfcntl = _zsignal = None

# ---------------------------------------------------------------------------
# The version lives in zversion.py only. --version, the About dialog, the
# settings export, the crash-log header and the runbook engine all read it.
try:
    from zversion import VERSION, BRAND
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    from zversion import VERSION, BRAND

if "--version" in sys.argv:
    print("zterminal " + VERSION + " - " + BRAND); sys.exit(0)
# ---------------------------------------------------------------------------
import shlex
import tempfile
import zviewer as ZV
import zworkspace as ZW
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
# 0.9.287: PangoCairo was imported without a version, so every launch
# printed a PyGIWarning to the terminal the user just opened.
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Vte, GLib, Gdk, Gio, Pango, GdkPixbuf, GObject
from gi.repository import PangoCairo
try:
    import runbook_engine as RB
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import runbook_engine as RB


# set by main() when launched as: zterminal -e cmd args...
_EXEC_CMD = None
_QUAKE = False
_HOLD = False
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
try:
    import zs_colors as ZSC
except Exception:
    ZSC = None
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
ZS_LANG_PATH = os.path.join(os.path.expanduser("~"),
                            ".config/zeroshell/language")


def zs_lang_write(code):
    """0.9.44: zeroshell's own language follows zterminal's.

    zeroshell re-stats ~/.config/zeroshell/language before every popup
    description, so writing it here switches the completion popup in panes
    that are already open, and ZS_LANG in the pane environment covers the
    panes started afterwards. Without this an English zterminal ran an
    Arabic-speaking shell and the suggestion list came out in Arabic.
    """
    code = "ar" if str(code).strip().lower() == "ar" else "en"
    try:
        d = os.path.dirname(ZS_LANG_PATH)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        cur = ""
        try:
            with open(ZS_LANG_PATH, encoding="utf-8") as f:
                cur = f.read().strip()
        except OSError:
            cur = ""
        if cur != code:
            with open(ZS_LANG_PATH, "w", encoding="utf-8") as f:
                f.write(code + "\n")
        return True
    except Exception:
        return False

CONF_DIR = os.path.expanduser("~/.config/zterminal")
FALLBACK_DIR = os.path.expanduser("~/.local/share/zterminal")
CONF_PATH = os.path.join(CONF_DIR, "config.json")
RUNBOOK_PATH = os.path.join(CONF_DIR, "runbooks.json")


def conf_read_path(name):
    """Existing config file. 0.9.23: when BOTH the primary and the fallback
    copy exist, the NEWER one is read. conf_write_path() writes to the
    fallback when the primary dir is not writable (e.g. root-owned after a
    sudo run), so "primary first" kept reading a stale primary file that the
    app itself had stopped writing - the Browse-remote picker saw a profile
    without its newly saved password."""
    p = os.path.join(CONF_DIR, name)
    f = os.path.join(FALLBACK_DIR, name)
    pe, fe = os.path.exists(p), os.path.exists(f)
    if pe and fe:
        try:
            return f if os.path.getmtime(f) > os.path.getmtime(p) else p
        except OSError:
            return p
    if pe:
        return p
    return f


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

DEFAULT_CONF = {"opacity": 100, "bg_image": "", "zmodem": True, "zmodem_dir": "", "shell_profiles": [], "show_tabs": True, "chord_prefix": "<Ctrl><Shift>b",
                "font": "Monospace 11", "shell": "", "language": "en", "color_scheme": "Z Dark",
                "ligatures": False, "progress_osc94": False,
                "close_on_exit": True, "bg_dim": 0, "bookmarks": [],
                "copy_on_select": False}

STRINGS = {
 "en": {"ask_newfolder":"New folder","ask_newfile":"New file",
        "ask_rename":"Rename to","ask_bulk":"Bulk rename pattern",
        "cancel":"Cancel","ok":"OK",
        "chmod_label":"chmod mode: 755 or u+x, go-w, a=r",
        "chmod_hint":"755 or u+x, go-w, a=r",
        "chmod_bad":"Invalid mode - try 755 or u+x",
        "settings":"Settings","runbooks":"Runbooks","about":"About zterminal",
        "newtab":"New tab (Ctrl+Shift+T)","splith":"Split right","splitv":"Split down",
        "record":"Record runbook","stoprec":"Stop recording","rec_on":"REC",
        "export":"Export runbook","bgc":"Background color","fgc":"Text color",
        "transp":"Transparency %","bgimg":"Background image","bgdim":"Dim image %","font":"Font",
        "shell":"Shell","mkdef":"Make zterminal the default terminal",
        "lang":"Language / اللغة","clear":"Clear","close":"Close","set":"Set",
        "note":"Transparency needs a compositor (standard on GNOME/KDE).",
        "rec_started":"Recording started","rec_stopped":"Recording stopped: %d commands",
        "copied":"Copied %d chars","copy_fail":"Copy failed",
        "nothing_copy":"Nothing to copy","clip_empty":"Clipboard is empty",
        "clip_err":"Could not read the clipboard",
        "fmt":"Format","saveas":"Save as"},
 "ar": {"ask_newfolder":"مجلد جديد","ask_newfile":"ملف جديد",
        "ask_rename":"غيّر الاسم إلى","ask_bulk":"نمط إعادة التسمية الجماعية",
        "cancel":"إلغاء","ok":"تمام",
        "chmod_label":"صلاحيات chmod: 755 أو u+x أو go-w أو a=r",
        "chmod_hint":"755 أو u+x أو go-w أو a=r",
        "chmod_bad":"صيغة غير صحيحة - جرّب 755 أو u+x",
        "settings":"الإعدادات","runbooks":"دفاتر التشغيل","about":"عن zterminal",
        "newtab":"تبويب جديد (Ctrl+Shift+T)","splith":"تقسيم يمين","splitv":"تقسيم تحت",
        "record":"سجّل دفتر تشغيل","stoprec":"وقف التسجيل","rec_on":"● تسجيل",
        "export":"تصدير دفتر التشغيل","bgc":"لون الخلفية","fgc":"لون النص",
        "transp":"الشفافية %","bgimg":"صورة الخلفية","bgdim":"تعتيم الصورة %","font":"الخط",
        "shell":"الشل","mkdef":"خلي zterminal الترمينال الافتراضي",
        "lang":"Language / اللغة","clear":"امسح","close":"إغلاق","set":"تعيين",
        "note":"الشفافية محتاجة compositor (موجود عادة في GNOME/KDE).",
        "rec_started":"بدأ التسجيل","rec_stopped":"التسجيل وقف: %d أمر",
        "copied":"اتنسخ %d حرف","copy_fail":"النسخ فشل",
        "nothing_copy":"مفيش حاجة تتنسخ","clip_empty":"الحافظة فاضية",
        "clip_err":"مقدرتش أقرا الحافظة",
        "fmt":"الصيغة","saveas":"احفظ باسم"},
}

def tr(app, key):
    lang = app.conf.get("language", "en")
    return STRINGS.get(lang, STRINGS["en"]).get(key, STRINGS["en"].get(key, key))


# 0.9.39: one lookup for the window chrome (header bar, main menu, shortcut
# labels, command palette). English literal -> Arabic. t() returns the Arabic
# line when the interface language is Arabic and the literal unchanged
# otherwise, so a chrome string is never shown in the other language.
TEXT = {
    "Keep the machine awake": "منع النوم",
    "unavailable": "مش متاح",
    "on": "شغال",
    "off": "واقف",
    # header bar
    "Close pane (Ctrl+Shift+W)": "إغلاق الجزء (Ctrl+Shift+W)",
    "Root tab: runs sudo -i; sudo asks your password in the new tab "
    "(nothing is saved)":
        "تبويب روت: بيشغل sudo -i، وsudo بيطلب كلمة السر جوه التبويب الجديد "
        "(مفيش حاجة بتتخزن)",
    "Zeyad Runbook": "رن بوك زيّاد",
    "SSH profiles": "بروفايلات SSH",
    "VMs": "الأجهزة الوهمية",
    "Themes": "الثيمات",
    "Theme": "الثيم",
    "theme: click to cycle through them": "الثيم: اضغط للتبديل بين الثيمات",
    "Browse remote (SFTP / FTP / FTPS)": "تصفح جهاز بعيد (SFTP / FTP / FTPS)",
    "File manager (F4)": "مدير الملفات (F4)",
    # main menu
    "Shell settings": "إعدادات الشل",
    "Preview:": "معاينة:",
    "Settings sync": "مزامنة الإعدادات",
    "Sync now": "زامن دلوقتي",
    "Hotkey status": "حالة اختصار Quake",
    "Check for updates": "اتأكد من التحديثات",
    "Updates": "التحديثات",
    "Send a file with ZMODEM...": "أرسل ملف بـZMODEM...",
    "Send": "أرسل",
    "Sending %s (%s)": "بيبعت %s (%s)",
    "Sent %s": "اتبعت %s",
    "Waiting for the receiver...": "مستني المستلم...",
    "Guide AR": "الدليل العربي",
    "Guide EN": "الدليل الإنجليزي",
    "Sessions, snippets, output...": "الجلسات والمقتطفات والمخرجات...",
    "Secrets vault": "خزنة الأسرار",
    "Quake hotkey...": "اختصار Quake...",
    "Check for updates...": "اتأكد من التحديثات...",
    "Settings sync...": "مزامنة الإعدادات...",
    "Startup (start with the session)...": "البداية (تشغيل مع الجلسة)...",
    "Plugins...": "الإضافات...",
    "Plugin: ": "إضافة: ",
    "Close": "إغلاق",
    # 0.9.198: fuzzy jump + multi-select
    "Jump to folder": "القفز لمجلد",
    "type to filter...": "اكتب للتصفية...",
    "match: fzf": "المطابقة: fzf",
    "match: built-in fuzzy": "المطابقة: ضبابي داخلي",
    "%d selected": "%d محدد",
    # shortcut labels (settings page and palette)
    "New tab": "تبويب جديد",
    "Split right": "تقسيم يمين",
    "Split down": "تقسيم تحت",
    "Close pane": "إغلاق الجزء",
    "Search scrollback": "دوّر في السجل",
    "File manager": "مدير الملفات",
    "Extra keys row": "صف المفاتيح الإضافية",
    "Zoom in (bigger font)": "تكبير (خط أكبر)",
    "Zoom out (smaller font)": "تصغير (خط أصغر)",
    "Zoom reset": "رجّع حجم الخط",
    "Command palette": "لوحة الأوامر",
    "Find in file list (any pane)": "دوّر في قائمة الملفات (أي جزء)",
    "Focus the pane on the left": "روح للجزء اللي على الشمال",
    "Focus the pane on the right": "روح للجزء اللي على اليمين",
    "Focus the pane above": "روح للجزء اللي فوق",
    "Focus the pane below": "روح للجزء اللي تحت",
    "chord keys: c new tab, x close pane, bar (|) split right, "
    "minus (-) split down, f files, s search, k keys, z zoom reset, "
    "g find files, h l i j move focus left right up down":
        "مفاتيح الاختصار: c تبويب جديد، x إغلاق الجزء، | تقسيم يمين، "
        "- تقسيم تحت، f الملفات، s دوّر، k المفاتيح، z رجّع حجم الخط، "
        "g دوّر في الملفات، h l i j حرّك التركيز شمال يمين فوق تحت",
    # command palette
    "Settings": "الإعدادات",
    "Runbooks": "دفاتر التشغيل",
    "Sessions, snippets, output": "الجلسات والمقتطفات والمخرجات",
    "Vault (secrets)": "الخزنة (الأسرار)",
    "Virtual machines": "الأجهزة الوهمية",
    "Plugins": "الإضافات",
    "Guide (English)": "الدليل (إنجليزي)",
    "Guide (Arabic)": "الدليل (عربي)",
    "Quake drop-down: show/hide": "قائمة Quake المنسدلة: إظهار/إخفاء",
    "About zterminal": "عن zterminal",
    "type a command, a snippet or an SSH profile  (Enter runs it)":
        "اكتب أمر أو مقتطف أو بروفايل SSH  (Enter بينفذ)",
    # settings page chrome (0202)
    "zterminal settings": "إعدادات zterminal",
    "Close": "إغلاق",
    "Set": "تعيين",
    "Reset": "إرجاع",
    "Clear": "مسح",
    "Export settings...": "تصدير الإعدادات...",
    "Import settings...": "استيراد الإعدادات...",
    "Appearance": "المظهر",
    "Advanced": "متقدم",
    "Shortcuts": "الاختصارات",
    "Terminal": "الطرفية",
    "Shell": "الشل",
    "Font": "الخط",
    "Pick a Font": "اختار خط",
    "Pick a Color": "اختار لون",
    "pick an image": "اختار صورة",
    "(None)": "(مفيش)",
    "Background image": "صورة الخلفية",
    "Tab bar position": "مكان شريط التبويبات",
    "Chord prefix (empty = off)": "بادئة الكورد (فاضية = مقفولة)",
    "Make zterminal the default terminal":
        "خلي zterminal هو الطرفية الافتراضية",
    "Use zeroshell on remote SSH (needs python3 there; falls back to normal "
    "shell)":
        "استخدم zeroshell على SSH البعيد (محتاج python3 هناك؛ لو مش موجود "
        "يرجع للشل العادي)",
    "Close the tab when the shell exits (off: keep the pane and show a restart "
    "message)":
        "اقفل التبويب لما الشل يخرج (مقفول: الجزء يفضل مكانه وتظهر رسالة "
        "إعادة تشغيل)",
    "Terminal progress reports (OSC 9;4: a thin bar above the pane) and "
    "light/dark change reports to programs (CSI 2031); applies to new tabs":
        "تقارير تقدم الطرفية (OSC 9;4: شريط رفيع فوق الجزء) وتقارير تغيير "
        "الثيم الفاتح/الغامق للبرامج (CSI 2031)؛ بيطبق على التبويبات الجديدة",
    "Font ligatures (needs a terminal library built with the ligature "
    "patch; the system library does not carry it, so this stays off)":
        "وصلات الحروف في الخط (محتاج مكتبة ترمينال مبنية بباتش الوصلات؛ "
        "مكتبة النظام مفيهاش الباتش، فالخيار بيفضل مقفول)",
    "Notify when a long command finishes": "نبهني لما أمر طويل يخلص",
    'Ctrl+Alt+T and Open in Terminal: set': 'اختصار \u2068Ctrl+Alt+T\u2069 و \u2068Open in Terminal\u2069: اتضبط',
    'Ctrl+Alt+T and Open in Terminal: not set (gsettings missing or not GNOME)': 'اختصار \u2068Ctrl+Alt+T\u2069 و \u2068Open in Terminal\u2069: ماتضبطش (\u2068gsettings\u2069 مش موجود أو مش \u2068GNOME\u2069)',
    # 0.9.147: the GNOME exec/exec-arg keys are deprecated upstream and
    # ignored by current desktops, so the line says legacy instead of
    # promising a Ctrl+Alt+T that the keys no longer control.
    'Legacy keys written (current GNOME ignores them; the alternative above is what counts)': 'المفاتيح القديمة اتكتبت (جنوم الحالي بيتجاهلها؛ اللي بيفرق هو الـ\u2068alternative\u2069 اللي فوق)',
    'Legacy keys not written (gsettings missing or not GNOME)': 'المفاتيح القديمة ماتكتبتش (\u2068gsettings\u2069 مش موجود أو مش \u2068GNOME\u2069)',
    'Current desktops take the terminal from the x-terminal-emulator alternative. This button sets that alternative (it asks for your password) and also writes the legacy GNOME keys below.': 'سطح المكتب الحالي بياخد الطرفية من بديل \u2068x-terminal-emulator\u2069. الزرار ده بيظبط البديل (بيطلب كلمة السر بتاعتك) وبيكتب كمان مفاتيح جنوم القديمة اللي تحت.',
    'Legacy keys (GNOME 3.26 and older; current GNOME marks them deprecated and ignores them):': 'مفاتيح قديمة (جنوم \u20683.26\u2069 وأقدم؛ جنوم الحالي معتبرها مهملة وبيتجاهلها):',
    'x-terminal-emulator: set': 'الأمر \u2068x-terminal-emulator\u2069: اتضبط',
    'x-terminal-emulator: already zterminal': 'الأمر \u2068x-terminal-emulator\u2069: هو \u2068zterminal\u2069 أصلًا',
    'x-terminal-emulator: waiting for your password': 'الأمر \u2068x-terminal-emulator\u2069: مستني كلمة السر بتاعتك',
    'x-terminal-emulator: not set (password prompt cancelled)': 'الأمر \u2068x-terminal-emulator\u2069: ماتضبطش (إنت لغيت طلب كلمة السر)',
    'x-terminal-emulator: not set (the change failed)': 'الأمر \u2068x-terminal-emulator\u2069: ماتضبطش (التغيير فشل)',
    'x-terminal-emulator: not set (pkexec or update-alternatives missing)': 'الأمر \u2068x-terminal-emulator\u2069: ماتضبطش (\u2068pkexec\u2069 أو \u2068update-alternatives\u2069 مش موجود)',
    "Notify after this many seconds (new tabs)": "نبهني بعد كام ثانية (في التابات الجديدة)",
    "Bright picture, hard to read? Raise Dim image: it lays a dark layer over "
    "the picture only, the text stays sharp.":
        "الصورة منورة والقراية صعبة؟ زود تعتيم الصورة: بيحط طبقة غامقة على "
        "الصورة بس، والكلام يفضل واضح.",
    "Transparency needs a compositor (standard on GNOME/KDE).":
        "الشفافية محتاجة كومبوزيتور (موجود افتراضيًا في GNOME/KDE).",
    "Reset all colors to the theme defaults":
        "إرجاع كل الألوان لافتراضي الثيم",
    "Terminal background": "خلفية الطرفية",
    "Terminal text": "كلام الطرفية",
    "Header bar background": "خلفية شريط العنوان",
    "Header bar text": "كلام شريط العنوان",
    "Active tab background": "خلفية التبويب النشط",
    "Active tab text": "كلام التبويب النشط",
    "Inactive tab text": "كلام التبويب غير النشط",
    "Accent / buttons": "اللون المميز / الأزرار",
    # tab bar position values (0203)
    "Top": "فوق",
    "Bottom": "تحت",
    "Left": "شمال",
    "show/hide the tab bar (F9)": "إظهار/إخفاء شريط التبويبات (F9)",
    "can't open": "مش قادر أفتح",
    "not found": "مش موجود",
    "Open path": "افتح المسار",
    "chord: press the second key (Esc cancels)": "كورد: اضغط الزرار التاني (Esc يلغي)",
    "Show/hide the tab bar": "إظهار/إخفاء شريط التبويبات",
    "Right": "يمين",
    # 0204: one language at a time on the row label, like every other row
    "Language": "اللغة",
    "%s failed: %s": "%s فشل: %s",
    "%s %s - press . to show hidden files": "%s %s - دوس . عشان تظهر الملفات المخفية",
    "%d hidden item(s) in": "%d عنصر مخفي في",
    "0 entries in": "مفيش عناصر في",
    "find works on local folders only (the remote side has no shell)": "البحث بيشتغل في المجلدات المحلية بس (الطرف البعيد مالوش شل)",
    "no matches": "مفيش نتائج",
    "find: %d match(es) in": "%d نتائج في",
    "dual view needs the full zterminal window": "العرض المزدوج محتاج نافذة zterminal كاملة",
    "no second pane - press the dual-pane button first": "مفيش لوحة تانية - دوس زرار اللوحتين الأول",
    "both panes show the remote; nothing to copy between": "اللوحتين الاتنين على البعيد؛ مفيش حاجة تتنقل بينهم",
    "copied %d item(s), %d skipped: %s": "اتنقل %d عنصر، %d اتخطى: %s",
    "profile '%s' has NO saved password (read from %s): type it in the password box, or only keys are tried": "البروفايل '%s' مفيهوش كلمة سر محفوظة (اتقرأ من %s): اكتبها في خانة كلمة السر، وإلا هيتجرب المفاتيح بس",
    "profile '%s': password stored (%d characters), filled into the password box. Password login is used, keys are skipped unless a key file is set.": "البروفايل '%s': كلمة السر محفوظة (%d حرف) واتحطت في الخانة. الدخول بكلمة السر شغال، والمفاتيح بتتخطى إلا لو فيه ملف مفتاح.",
    "archive view is read-only - leave it (up^) to extract or change files": "عرض الأرشيف للقراءة بس - اطلع منه (up^) عشان تفك أو تغيّر ملفات",
    "sync needs a connected remote (SFTP/FTP): connect, then Tab flips local/remote": "المزامنة محتاجة اتصال بعيد (SFTP/FTP): اتصل الأول، وبعدين Tab بيقلب محلي/بعيد",
    "sync: %s": "المزامنة: %s",
    "sync: %s and %s already match": "المزامنة: %s و%s متطابقين أصلاً",
    "sync: %s file(s) transferred": "المزامنة: %s ملف اتنقل",
    "archive view (read-only) - up^ to leave": "عرض الأرشيف (قراءة بس) - up^ للخروج",
    "viewer: %s": "العارض: %s",
    "Extracted %d items": "اتفك %d عنصر",
    "Copied %d dropped items here": "اتنقل %d عنصر مسحوب هنا",
    "Compressed %d items into %s": "اتضغط %d عنصر في %s",
    "link %d item(s) into:": "اربط %d عنصر في:",
    "links: %d created, %d skipped": "الروابط: %d اتعمل، %d اتخطى",
    "Scan serial ports": "افحص منافذ السيريال",
    "Key file": "ملف المفتاح",
    "No profiles yet - add one below": "مفيش بروفايلات لسه - ضيف واحد تحت",
    "found: ": "اتلقى: ",
    "Scan folder": "افحص مجلد",
    "not a folder: ": "مش مجلد: ",
    "scanning - ": "بيتفحص - ",
    "%d VM(s) - %s": "%d جهاز وهمي - %s",
    "%s: %s on %s (%s) ...": "%s: %s على %s (%s) ...",
    "detected %s (%s)": "اتلقى %s (%s)",
    "ssh failed: ": "SSH فشل: ",
    "ssh tab opened for %s - only the password is asked": "اتفتح تاب SSH لـ%s - بيسأل على كلمة السر بس",
    "Prompt theme": "ثيم البرومبت",
    "Prompt symbol": "رمز البرومبت",
    "Prompt": "البرومبت",
    "Reset colors to defaults": "إرجاع الألوان للافتراضي",
    "Revert to values when opened": "إرجاع القيم وقت ما اتفتح",
    "Reload from files": "إعادة تحميل من الملفات",
    "Colors": "الألوان",
    "Options": "خيارات",
    "Save aliases (applies live)": "احفظ الأسماء المستعارة (بيتطبق فورًا)",
    "Save aliases": "احفظ الأسماء المستعارة",
    "Quick jump to a folder": "قفزة سريعة لمجلد",
    # row 205: the PDF preview's four tooltips shipped in English only - the
    # dialog_text sweep found them in the main window.
    "previous pages": "الصفحات اللي فاتت",
    "next pages": "الصفحات اللي جاية",
    "zoom in": "تكبير",
    "zoom out": "تصغير",
    "the quick-jump box: type part of a folder name and go there":
        "صندوق القفزة السريعة: اكتب جزء من اسم مجلد وروح له",
    "hides the tab bar when you want the width for the terminal":
        "بيخفي شريط التبويبات لما تحتاج العرض للطرفية",
    "Type them into the live shell": "اكتبهم في الشل الحالي",
    "Saved %d alias line(s) to %s. Nothing was typed into the shell yet - "
    "the button below applies them to this session; other open tabs need "
    "their shell restarted, new tabs read the file.":
        "اتحفظ %d سطر اختصار في %s. مفيش حاجة اتكتبت في الشل لسه - الزر اللي "
        "تحت بيطبقهم على الجلسة دي؛ التبويبات التانية محتاجة الشل يترست، "
        "والتبويبات الجديدة بتقرا الملف.",
    "Typed %d alias line(s) into the live shell.":
        "اتكتب %d سطر اختصار في الشل الحالي.",
    "Nothing saved to apply. Press Save aliases first.":
        "مفيش حاجة محفوظة تتطبق. اضغط حفظ الأسماء المستعارة الأول.",
    "Could not write %s (%s). Nothing changed.":
        "مش قادر أكتب %s (%s). مفيش حاجة اتغيرت.",
    "Aliases": "الأسماء المستعارة",
    "History lives in ~/.zeroshell_history": "السجل في ~/.zeroshell_history",
    "Clear history (live shell + file)": "امسح السجل (الشل + الملف)",
    "History": "السجل",
    "Reload plugins": "إعادة تحميل الإضافات",
    "Open plugins folder": "افتح مجلد الإضافات",
    "Lock": "اقفل",
    "Forgot passphrase / reset vault": "نسيت العبارة / صفّر الخزنة",
    "Backup vault": "نسخة احتياطية من الخزنة",
    "Restore from backup": "استرجاع من نسخة",
    "Save entry": "احفظ المدخل",
    "Copy selected": "انسخ المحدد",
    "Delete selected": "امسح المحدد",
    "Undo delete": "تراجع عن المسح",
    "Font ligatures: ": "وصلات الحروف: ",
    "Terminal progress reports: ": "تقارير تقدم الطرفية: ",
    "ZMODEM: ": "ZMODEM: ",
    "Recorded sessions:": "الجلسات المسجلة:",
    "No recorded sessions yet": "مفيش جلسات مسجلة لسه",
    "%s (%d steps)": "%s (%d خطوة)",
    "Build HTML runbook": "اعمل دفتر HTML",
    "No runbooks yet - record or type commands and Save": "مفيش دفاتر لسه - سجّل أو اكتب أوامر واعمل حفظ",
    "Could not read steps: %s": "مش قادر أقرأ الخطوات: %s",
    "PDF: %s": "PDF: %s",
    "Markdown: %s": "Markdown: %s",
    "Opening a session adds new tabs, your current tabs stay.": "فتح جلسة بيضيف تابات جديدة، وتبويباتك الحالية بتفضل زي ما هي.",
    "Named sessions": "جلسات باسم",
    "Snippets are typed, never run, unless you press Type + Enter.": "المقتطفات بتتكتب، مش بتتنفذ، إلا لو دوست اكتب + Enter.",
    "Snippets": "مقتطفات",
    "Save output to a file...": "احفظ المخرجات في ملف...",
    "Output / broadcast": "المخرجات / البث",
    "Not saved: %s": "متحفظش: %s",
    "Opened %d tab(s).": "اتفتح %d تبويب.",
    "Cannot open: %s": "مش قادر أفتح: %s",
    "Saved %d lines (%d pane(s)) to %s": "اتحفظ %d سطر (%d لوحة) في %s",
    "Typed%s.": "اتكتب%s.",
    " and entered": " واتنفذ",
    " (not run)": " (مش متنفذ)",
    "Could not change it: %s": "مش قادر أغيّره: %s",
    "Saved: %s. File: %s": "اتحفظ: %s. الملف: %s",
    "Hotkey enabled": "الاختصار اتفعّل",
    "Keys": "الاختصارات",
    "Reset to default": "إرجاع للافتراضي",
    "Not a key combination: %r. Press the keys together in the field (for example Ctrl+B), or type <Ctrl>b. Nothing was changed.": "مش تركيبة مفاتيح: %r. دوس المفاتيح مع بعض في الخانة (مثلاً Ctrl+B)، أو اكتب <Ctrl>b. مفيش حاجة اتغيرت.",
    "<b>Keep this file private:</b> it holds your saved SSH passwords in plain text. Do not share it and do not sync it.": "<b>سيب الملف ده خاص:</b> فيه كلمات سر SSH المحفوظة كنص مكشوف. متشاركوش ومتعملوش مزامنة.",
    "no results": "مفيش نتائج",
    "one result": "نتيجة واحدة",
    "two results": "نتيجتين",
    "%d results": "%d نتائج",
    " - restart zterminal to apply.": " - أعد تشغيل zterminal عشان يتطبق.",
    " - applies to new tabs.": " - بيتطبق على التابات الجديدة.",
    "Esc: NORMAL \\u00b7 h l 0 $ w b \\u00b7 x D dd u \\u00b7 i a I A: INSERT": "Esc: عادي · h l 0 $ w b · x D dd u · i a I A: INSERT",
    "compress the selection into a .zip in this folder": "يضغط اللي مختاره في ملف .zip في المجلد ده",
    "restore the selected item from the trash": "يرجّع العنصر المختار من سلة المهملات",
}

# 0.9.41: the strings the seven dialogs build. Same table, same
# lookup, so a label, a button, a placeholder, a tooltip and a combo
# item all resolve through t().
# 0.9.286: strings that reached t()/_tt() without a table entry, so they
# stayed English in the Arabic interface. test/ui_table_test.py now fails the
# build when a new one appears.
TEXT.update({
    "The shell exited. Close zterminal?":
        "الشل قفل. تقفل zterminal؟",
    "This was the last tab. Cancel keeps it open, and Enter starts a new "
    "shell in it.":
        "ده كان آخر تبويب. «إلغاء» يسيبه مفتوح، وEnter يبدأ شل جديد فيه.",
    "Close zterminal": "اقفل zterminal",
    "Select a recorded session first.": "اختار جلسة مسجلة الأول.",
    "Replay failed: %s": "إعادة العرض فشلت: %s",
    "PDF failed: %s": "تصدير PDF فشل: %s",
    "Export failed: %s": "التصدير فشل: %s",
    "serial input: raw sends every byte as typed, line edits the line here "
    "and sends it on Enter, cooked does the same and sends CRLF":
        "إدخال السيريال: raw بيبعت كل بايت زي ما اتكتب، line بيعدّل السطر هنا "
        "وبيبعته على Enter، cooked بيعمل نفس الحاجة وبيبعت CRLF",
    "serial line ending: what Enter sends and what the pane shows. default "
    "follows the input mode":
        "نهاية سطر السيريال: اللي Enter بيبعته واللي الجزء بيعرضه. default "
        "بيتبع طريقة الإدخال",
    "error": "خطأ",
    "working": "شغال",
})

DIALOG_TEXT = {'Save': 'حفظ', 'Delete': 'امسح', 'Rename': 'تسمية', 'Bulk rename': 'تسمية جماعية', 'New folder': 'مجلد جديد', 'New file': 'ملف جديد', 'Undo last bulk rename': 'تراجع عن التسمية الجماعية', 'Compress': 'اضغط', 'Open': 'افتح', 'Run': 'شغّل', 'New': 'جديد', 'Connect': 'اتصل', 'Replay': 'إعادة العرض', 'Lock': 'اقفل', 'Scan folder': 'دوّر على مجلد', 'Shell settings (zeroshell)': 'إعدادات الشل (zeroshell)', 'Prompt': 'البرومبت', 'Colors': 'الألوان', 'Options': 'الخيارات', 'Aliases': 'الاختصارات', 'History': 'السجل', 'Prompt symbol': 'رمز البرومبت', 'Duplicate tab': 'كرر التبويب', 'Prompt theme': 'نمط البرومبت', 'Reset colors to defaults': 'إرجاع الألوان للافتراضي', 'Revert to values when opened': 'إرجاع للقيم وقت الفتح', 'Reload from files': 'إعادة القراءة من الملفات', 'Save aliases (applies live)': 'حفظ الاختصارات (بيطبق فورًا)', 'History lives in ~/.zeroshell_history': 'السجل محفوظ في ~/.zeroshell_history', 'Clear history (live shell + file)': 'امسح السجل (الشل الحالي والملف)', 'item': 'العنصر', 'colour': 'اللون', 'value and where it comes from': 'القيمة ومنين جاية', 'when opened': 'لما اتفتح', 'AUTO_CD': 'AUTO_CD — تغيير المجلد من غير ما تكتب cd', 'CORRECT': 'CORRECT — تصحيح غلطات الكتابة في الأوامر', 'HIST_IGNORE_DUPS': 'HIST_IGNORE_DUPS — ميكررش نفس الأمر في السجل', 'EXTENDED_GLOB': 'EXTENDED_GLOB — أنماط توسيع أوسع في الشل', 'DANGER_CONFIRM': 'DANGER_CONFIRM — يسأل قبل الأمر الخطير', 'GHOST_COMPLETION': 'GHOST_COMPLETION — اقتراح باقي الأمر وانته بتكتب', 'yellow': 'أصفر', 'red': 'أحمر', 'green': 'أخضر', 'magenta': 'ماجنتا', 'cyan': 'سماوي', 'white': 'أبيض', 'blue': 'أزرق', 'brightblack': 'أسود فاتح', 'theme default': 'افتراضي الثيم', 'showing the colours zeroshell uses now. Files read: ~/.zeroshell/colors, /etc/zeroshell/zeroshellrc, ~/.zeroshellrc': 'بيعرض الألوان اللي zeroshell بيستخدمها دلوقتي. الملفات المقروءة: ~/.zeroshell/colors، /etc/zeroshell/zeroshellrc، ~/.zeroshellrc', 'SSH profiles': 'بروفايلات SSH', 'No profiles yet - add one below': 'مفيش بروفايلات لسه، ضيف واحد تحت', 'X11 forwarding (ssh -X)': 'تمرير X11 (ssh -X)', 'Scan serial ports': 'دوّر على منافذ السيريال', 'Key file': 'ملف المفتاح', 'Import ~/.ssh/config': 'استورد ~/.ssh/config', 'name': 'الاسم', 'keepalive seconds (optional, e.g. 30)': 'ثواني الـkeepalive (اختياري، مثلًا 30)', 'startup command (optional)': 'أمر يشتغل عند البداية (اختياري)', 'forwards: 8080:localhost:80, R 9090:db:90': 'التمريرات: 8080:localhost:80، R 9090:db:90', 'jump host user@jumphost (optional)': 'جهاز العبور user@jumphost (اختياري)', 'password (optional, not encrypted)': 'كلمة السر (اختياري، مش مشفرة)', 'key file (optional, ssh)': 'ملف المفتاح (اختياري)', 'port (22) / baud for serial': 'البورت (22) / الباود للسيريال', 'user@host or /dev/ttyUSB0': 'user@host أو /dev/ttyUSB0', 'Runbooks': 'دفاتر التشغيل', 'No runbooks yet - record or type commands and Save': 'مفيش دفاتر تشغيل لسه، سجّل أو اكتب الأوامر واضغط حفظ', 'Recorded sessions:': 'الجلسات المسجلة:', 'No recorded sessions yet': 'مفيش جلسات مسجلة لسه', 'Build HTML runbook': 'اعمل دفتر HTML', 'runbook name': 'اسم الدفتر', 'English explanation': 'الشرح بالإنجليزي', 'Save explanation': 'حفظ الشرح', 'Reset to generated': 'إرجاع للمولّد', 'Export PDF': 'تصدير PDF', 'Export Markdown': 'تصدير Markdown', 'Sessions, snippets, output': 'الجلسات والمقتطفات والمخرجات', 'session name': 'اسم الجلسة', 'Save current tabs': 'احفظ التبويبات الحالية', 'Opening a session adds new tabs, your current tabs stay.': 'فتح جلسة بيضيف تبويبات جديدة، والتبويبات الحالية بتفضل زي ما هي.', 'snippet name': 'اسم المقتطف', 'Save snippet': 'حفظ المقتطف', 'Type into terminal': 'اكتبه في الطرفية', 'Type + Enter': 'اكتب + Enter', 'Snippets are typed, never run, unless you press Type + Enter.': 'المقتطفات بتتكتب بس ومش بتتنفذ، إلا لو ضغطت اكتب + Enter.', 'Save output to a file...': 'احفظ المخرجات في ملف...', 'Broadcast input': 'بث الإدخال', 'Output / broadcast': 'المخرجات / البث', 'This pane': 'الجزء ده', 'Text (no colors)': 'نص (من غير ألوان)', 'HTML + CSS (two files)': 'HTML + CSS (ملفين)', 'to ALL panes and tabs': 'لكل الأجزاء والتبويبات', 'Secrets vault': 'خزنة الأسرار', 'passphrase': 'كلمة السر', 'type the passphrase again (new vault)': 'اكتب كلمة السر تاني (خزنة جديدة)', 'Create vault': 'اعمل خزنة', 'no vault yet - unlocking will create one': 'مفيش خزنة لسه، فتحها هيعمل واحدة جديدة', 'Backup vault': 'خد نسخة من الخزنة', 'Restore from backup': 'رجّع من نسخة', 'Forgot passphrase / reset vault': 'نسيت كلمة السر / إعادة ضبط الخزنة', 'secret value (hidden)': 'قيمة السر (مخفية)', 'Save entry': 'حفظ المدخل', 'Copy selected': 'انسخ المحدد', 'Delete selected': 'امسح المحدد', 'Undo delete': 'تراجع عن المسح', 'Virtual machines': 'الأجهزة الوهمية', 'folder with .vmx / .vbox / Vagrantfile (auto-scan also runs)': 'مجلد فيه .vmx / .vbox / Vagrantfile (البحث التلقائي بيشتغل كمان)', 'ssh user (remembered)': 'مستخدم SSH (بيتفتكر)', 'Plugins': 'الإضافات', 'Reload plugins': 'إعادة تحميل الإضافات', 'Open plugins folder': 'افتح مجلد الإضافات'}
DIALOG_TEXT.update({'default': 'افتراضي', 'grey': 'رمادي',
                    'orange': 'برتقالي', 'purple': 'بنفسجي'})
TEXT.update(DIALOG_TEXT)
# 0.9.119: strings that only show up inside dialogs. Buttons added after a
# dialog is built are reached at show time, which is why zt_skin localizes
# there; anything not in TEXT is left exactly as written.
TEXT.update({
    "Cancel": "إلغاء", "Close": "إغلاق", "OK": "موافق", "Apply": "طبّق",
    "Yes": "أيوه", "No": "لأ", "Reset to default": "إرجاع للافتراضي",
    "Hotkey enabled": "الاختصار شغال", "Quake hotkey": "اختصار Quake",
    "Keys": "المفاتيح",
    "Press the hotkey from any application to drop zterminal down, and again to roll it up.":
        "دوس الاختصار من أي برنامج فـzterminal ينزل، ودوسه تاني يطلع.",
    "It is held by the running zterminal process (X11 only). While zterminal is closed the key does nothing. To keep it available after login, choose a startup option in Startup.":
        "الاختصار مربوط بعملية zterminal الشغالة (X11 بس). ولما zterminal مقفول المفتاح مش بيعمل حاجة. عشان يفضل شغال بعد الدخول، اختار تشغيل تلقائي من «البداية».",
})

# 0.9.95: workspaces (saved tab groups) and the Termux-style text input bar
TEXT.update({
    "Workspaces": "مساحات العمل",
    "Save current tabs as workspace...": "احفظ التبويبات الحالية كمساحة عمل...",
    "Manage workspaces...": "إدارة مساحات العمل...",
    "Rename tab...": "إعادة تسمية التبويب...",
    "Rename tab": "إعادة تسمية التبويب",
    "Copy on select": "انسخ بمجرد التحديد",
    "Tab color...": "لون التبويب...",
    "Record this tab...": "سجّل التبويب ده...",
    "Freeze log": "سجل التجمد",
    "Tab color": "لون التبويب",
    "on": "مفتوح",
    "off": "مقفول",
    "Open workspace: ": "افتح مساحة عمل: ",
    "Workspace name": "اسم مساحة العمل",
    "Text input bar": "شريط كتابة النص",
    "Text input bar (F7)": "شريط كتابة النص (F7)",
    "Type here, Enter sends it to the focused pane": "اكتب هنا، وEnter يبعته للجزء النشط",
    "Send": "إرسال",
    "Type only": "اكتب بس",
    "Workspace saved": "مساحة العمل اتحفظت",
    "Workspace opened": "مساحة العمل اتفتحت",
    "Could not save the workspace: ": "مقدرتش أحفظ مساحة العمل: ",
    "Could not open the workspace: ": "مقدرتش أفتح مساحة العمل: ",
    "Clear": "امسح",
    "a box to type a long line in peace, then send it to the pane you are in": "صندوق تكتب فيه سطر طويل براحتك وبعدين تبعته للجزء اللي انت فيه",
})

# 0.9.41: the zeroshell live-tab warning was never in the table, and the prompt
# theme names are config values whose id stays while the label it shows changes.
TEXT.update({
    "The focused tab is not running zeroshell: changes are saved only and "
    "apply to the next zeroshell tab you open.":
        "التبويب المفتوح مش شغال zeroshell: التغييرات بتتحفظ بس، وبتطبق على "
        "أول تبويب zeroshell تفتحه.",
    "default": "افتراضي",
    "classic": "كلاسيك",
    "fish": "فيش",
    "minimal": "مينيمال",
    "Named sessions": "الجلسات المحفوظة",
    "Snippets": "المقتطفات",
    "Steps of the selected session": "خطوات الجلسة المحددة",
    "Unlock": "افتحها",
    "no vault yet": "مفيش خزنة لسه",
    "locked": "مقفولة",
    "Home (~)": "الرئيسي (~)",
    "Root (/)": "الجذر (/)",
    "Remote home": "مجلد البعيد",
    "Local home": "مجلد المحلي",
    "Bookmark this folder...": "أضف المجلد ده للعلامات...",
    "Remove a bookmark": "احذف علامة",
    "Bookmark this folder": "أضف المجلد ده للعلامات",
    "Bookmarks are local folders only": "العلامات للمجلدات المحلية بس",
    "Already bookmarked: %s": "محفوظ بالفعل: %s",
    "Bookmarked: %s": "اتحفظت: %s",
    "Removed bookmark: %s": "اتشالت العلامة: %s",
})


AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def ar_num(app, n):
    """0.9.199: a UI count in Arabic-Indic digits when the app is in Arabic,
    latin digits otherwise. Paths, commands and terminal output never go
    through here - they keep their own digits."""
    s = str(n)
    try:
        if app is not None and app.conf.get("language", "en") == "ar":
            return s.translate(AR_DIGITS)
    except Exception:
        pass
    return s


def t(app, text):
    """The chrome string in the interface language: Arabic when the app is in
    Arabic mode and the line is in TEXT, the literal itself otherwise."""
    if app is None or not isinstance(text, str):
        return text
    try:
        if app.conf.get("language", "en") == "ar":
            # 0.9.42/0218: not isolated here. t() is also handed a template
            # with %s in it, and an isolate on the "s" broke the caller's %
            # formatting. The widget setters isolate the finished line.
            return TEXT.get(text, text)
    except Exception:
        pass
    return text


# 0.9.39: tooltip lines, same store as the chrome
TEXT.update({
 'a second shell without losing the one you are in': 'تبويب جديد لما تحتاج شيل تاني من غير ما تسيب اللي شغال',
 'back to the normal size when you overdid the zoom': 'يرجع الحجم الطبيعي لما تكون كبّرت أو صغّرت زيادة',
 'bigger font when the text is too small to read from a distance': 'خط أكبر لما النص يبقى صغير ومش مقروء من بعيد',
 'close the pane you are in': 'يقفل الجزء اللي انت فيه',
 'closes the pane you are in; the shell inside it ends with it': 'يقفل الجزء اللي انت فيه، والشل اللي جواه بيقفل معاه',
 'extra keys row': 'صف المفاتيح الزيادة',
 'file manager on this folder': 'مدير الملفات على نفس المجلد',
 'find a file by name or content': 'تدوير على ملف بالاسم أو المحتوى',
 'finds a file by name or content in the pane you are in': 'بيدور على ملف بالاسم أو باللي جواه في اللوحة اللي انت فيها',
 'focus the pane above': 'التركيز على اللوحة اللي فوق',
 'focus the pane below': 'التركيز على اللوحة اللي تحت',
 'focus the pane on the left': 'التركيز على اللوحة الشمال',
 'focus the pane on the right': 'التركيز على اللوحة اليمين',
 'looks through what already scrolled past when the answer went by': 'بيدور في اللي عدى على الشاشة لما تكون الإجابة فاتت عليك',
 'moves the keyboard to the pane above, no mouse': 'ينقل الكيبورد للوحة اللي فوق من غير ما تسيب إيدك',
 'moves the keyboard to the pane below, no mouse': 'ينقل الكيبورد للوحة اللي تحت من غير ما تسيب إيدك',
 'moves the keyboard to the pane on the left, no mouse': 'ينقل الكيبورد للوحة الشمال من غير ما تسيب إيدك',
 'moves the keyboard to the pane on the right, no mouse': 'ينقل الكيبورد للوحة اليمين من غير ما تسيب إيدك',
 'new tab': 'تبويب جديد لما تحتاج شيل تاني',
 'one pane above the other when you follow a log under the command': 'تقسيم الشباك فوق وتحت لما تتابع لوج تحت الأمر اللي بتشغله',
 'one search box over sessions, snippets and commands': 'مربع بحث واحد على الجلسات والمقتطفات والأوامر',
 'search what scrolled past': 'تدوير في اللي عدى على الشاشة',
 'smaller font to fit more columns on the screen': 'خط أصغر عشان تشوف أعمدة أكتر على الشاشة',
 'split down, one above the other': 'تقسيم فوق وتحت',
 'split right, side by side': 'تقسيم ناحيتين للمقارنة',
 'the extra keys row, for keys your keyboard does not have': 'صف المفاتيح الزيادة للمفاتيح اللي مش موجودة في كيبوردك',
 'the file manager opens on the folder you are working in': 'بيفتح مدير الملفات على المجلد اللي بتشتغل فيه',
 'two panes side by side when you compare two things at once': 'تقسيم الشباك ناحيتين لما تقارن حاجتين جنب بعض',
 'your saved SSH connections, so you do not retype host and user': 'اتصالات SSH المحفوظة عشان متكتبش السيرفر والمستخدم كل مرة',
 'zoom back to the normal size': 'يرجع حجم الخط الطبيعي',
 'Add this folder to the scan and list its VMs': 'تضيف المجلد ده للبحث وتتعرض الأجهزة الوهمية اللي جواه',
 'DELETE the VM (asks first)': 'يحذف الجهاز الوهمي بالكامل، وبيسأل الأول',
 'Refresh (auto-scan the usual folders again)': 'تحديث: يعيد البحث في المجلدات المعتادة',
 'bookmarks': 'العلامات المرجعية: مجلدات بترجعلها بسرعة',
 'browse a remote machine over SFTP': 'تتصفح جهاز بعيد عبر SFTP',
 'cancel the running transfer': 'توقف النقل اللي شغّال دلوقتي',
 'cd the focused terminal here': 'ينقّل الترمينال اللي شغّال على نفس مجلد اللوحة',
 'change permissions (755 or u+x)': 'تغيير الصلاحيات (755 أو u+x)',
 'click or Ctrl+L to type a path': 'اضغط هنا أو اضغط Ctrl+L عشان تكتب المسار بنفسك',
 'close find and back to the folder': 'تقفل البحث وترجع للمجلد',
 'close this folder tab': 'تقفل تبويب المجلد ده',
 'copy selected': 'ينسخ اللي مختاره',
 'copy the selection to the other pane (dual view)': 'تنقل اللي مختاره للوحة التانية (في وضع اللوحتين)',
 'cut selected': 'يقص اللي مختاره',
 'download the selected remote file': 'ينزّل الملف البعيد اللي مختاره',
 'dual pane: side-by-side local|remote': 'لوحتين جنب بعض: المحلي | البعيد',
 'extract archive here': 'يفك ضغط الأرشيف هنا',
 'file operations: one row each, progress and cancel': 'عمليات الملفات: كل عملية في سطر، بنسبة الإنجاز وإمكانية الإلغاء',
 'find by name or content (fd/rg)': 'تدور على ملف بالاسم أو باللي جواه (fd/rg)',
 'graceful stop - needs VMware Tools / guest agent / ACPI inside the VM; use Force if it ignores this': 'إيقاف مؤدب: محتاج أدوات الضيف جوه الجهاز الوهمي، ولو مبستجابش استخدم Force',
 'immediate power off (no guest cooperation needed)': 'قطع كهرباء فوري: مبمحتاجش أي تعاون من جوه الجهاز',
 'link the selection into a folder (symlink/hardlink)': 'يعمل لينك للمختار جوه مجلد، رمزي أو صلب',
 'list /dev/ttyUSB*, /dev/ttyACM* and /dev/serial/by-id/* for a serial profile': 'بتعرض منافذ السيريال /dev/ttyUSB* و/dev/ttyACM* و/dev/serial/by-id/* عشان تختار منها',
 'miller columns: parent | here | selection - click to toggle': 'أعمدة ميلر: المجلد الأب | المجلد الحالي | الملف المختار، واضغط للتبديل',
 'new folder tab': 'تبويب مجلد جديد',
 "open the VM's own window": 'يفتح شاشة الجهاز الوهمي',
 'open with default app': 'يفتح الملف بالبرنامج الافتراضي',
 'open with: pick the app': 'يفتح بـ: تختار البرنامج بنفسك',
 'paste here (uploads over SFTP)': 'يلزق هنا، وبيرفع الملفات عبر SFTP',
 'pick the private key for this profile': 'تختار المفتاح الخاص للبروفايل ده',
 'power on': 'يشغّل الجهاز الوهمي',
 'quick jump (Ctrl+Shift+J)': 'انتقال سريع بين المجلدات (Ctrl+Shift+J)',
 'reboot (vagrant reload / provider reset)': 'يعيد تشغيل الجهاز الوهمي (vagrant reload أو reset من المزوّد)',
 'rebuild the recorded session as HTML and show where it went': 'يبني الجلسة المسجلة بصيغة HTML ويقول الملف فين',
 'show/hide hidden files': 'تخفي أو تظهر الملفات المخفية اللي بتبدأ بنقطة',
 'sort: name -> size -> mtime -> type': 'ترتيب الملفات: بالاسم، بعدين الحجم، بعدين تاريخ التعديل، بعدين النوع',
 'ssh (zssh) tab - IP is auto-detected, user remembered; asks only for the password': 'تبويب SSH: بيكشف الـIP لوحده ويفتكر المستخدم، ومبيطلبش غير كلمة السر',
 'suspend to disk': 'يوقف الجهاز ويحفظ حالته على القرص',
 'upload a local file to the remote': 'يرفع ملف من جهازك للجهاز البعيد',
 'upload new/changed files of the local folder to the remote folder (never deletes)': 'يرفع الملفات الجديدة أو اللي اتعدلت من المجلد المحلي للبعيد، ومبيمسحش حاجة',
})

# 0.9.128: a message dialog keeps its words in a property, not in a child
# label, so the widget walk never reached them and every message dialog spoke
# English inside an Arabic window. These are the whole lines the reachable
# message dialogs show; the composed sentences are localized at their call
# site with loc().
TEXT.update({
    'Updates': 'التحديثات',
    'Checking the update source...': 'بيتحقق من مصدر التحديث...',
    'Cannot check for updates.': 'مش قادر يتحقق من التحديثات.',
    'A new version is ready to install.': 'فيه نسخة جديدة جاهزة للتركيب.',
    'This is the latest version. Nothing is downloaded.':
        'دي آخر نسخة، ومفيش حاجة اتحمّلت.',
    'Update now': 'حدّث دلوقتي',
    'Settings imported': 'الإعدادات اتنسخت',
    'Import failed': 'نسخ الإعدادات فشل',
    'Previous settings kept at:': 'الإعدادات القديمة محفوظة في:',
    'Close': 'إغلاق',
})

# A line that carries a value after a fixed lead. The value itself is a
# version or a path, so only the lead is translated.
MSG_PREFIX = [
    ('Installed: ', 'المثبّت: '),
    ('Available: ', 'المتاح: '),
    ('Previous settings kept at: ', 'الإعدادات القديمة محفوظة في: '),
]


_CURRENT_APP = [None]


def _tt(widget, text):
    """The tooltip line in the interface language. The widget's own app wins,
    then the running app, so a tooltip can never fall back to English just
    because the widget is not a child of the window yet."""
    if not isinstance(text, str):
        return text
    app = getattr(widget, "app", None) or _CURRENT_APP[0]
    return t(app, text)


def ar_counted(app, n, en, one, two, few, many):
    """A counted noun in the interface language. Arabic needs the plural the
    count asks for: n=1 تغيير واحد، n=2 تغييرين، 3-10 تغييرات، 11+ تغيير."""
    try:
        arabic = app is not None and app.conf.get("language", "en") == "ar"
    except Exception:
        arabic = False
    if not arabic:
        return en % n
    if n == 1:
        return one
    if n == 2:
        return two
    if 3 <= n <= 10:
        return "%s %s" % (ar_num(app, n), few)
    return "%s %s" % (ar_num(app, n), many)


def loc(app, en, ar):
    """The English or the Arabic line for this app's interface language.

    t() can only answer for a fixed string in TEXT; a sentence built at run
    time (a count, a path, a warning with a value in it) has to be chosen at
    the call site. English mode returns the English line unchanged."""
    try:
        if app is not None and app.conf.get("language", "en") == "ar":
            # 0.9.42/0218: same reason as t(): this is often a template.
            return ar
    except Exception:
        pass
    return en



# 0.9.42: bidi isolation. Arabic and Latin on one line reorder under the
# Unicode bidi algorithm, so a path, an option name or a number can land on the
# wrong side of the punctuation next to it and a bracket can close in the wrong
# place. An isolate (FSI ... PDI) around each Latin/digit run makes the run one
# token: the punctuation stays attached to it and the brackets close where the
# sentence puts them.
_BI_AR = re.compile(r"[؀-\u06FF]")
_BI_ALNUM = re.compile(r"[A-Za-z0-9]")
# 0.9.43: a run carries its internal single spaces, so a path
# with a space in it ("~/Virtual Machines") stays one token.
_BI_RUN = re.compile(r"[~/.A-Za-z0-9#][A-Za-z0-9:./@_+\-~*?%$=#,]*"
                     r"(?:[ ][A-Za-z0-9:./@_+\-~*?%$=#][A-Za-z0-9:./@_+\-~*?%$=#,]*)*")
# 0.9.43: punctuation that belongs to the sentence, not to the
# token, is never taken inside the isolate.
_BI_TAIL = "[:,;.!?،؛"
_BI_MARKS = "\u2066\u2067\u2068\u2069"


def bi(text):
    """Every Latin/digit run in an Arabic line, wrapped in an isolate.

    An Arabic-only or English-only string comes back unchanged, and any isolate
    marks already in the string are stripped first, so running this on its own
    output changes nothing."""
    if not isinstance(text, str):
        return text
    if not _BI_AR.search(text) or not _BI_ALNUM.search(text):
        return text
    for ch in _BI_MARKS:
        if ch in text:
            text = text.replace(ch, "")
    out, pos = [], 0
    for m in _BI_RUN.finditer(text):
        run = m.group(0)
        body = run.rstrip(_BI_TAIL)
        tail = run[len(body):]
        if not _BI_ALNUM.search(body):
            continue
        # 0.9.232: a Latin run that ends the line with " ." is a quoted
        # command, not a sentence. Measured defect: the paste dialog showed
        # ".git add" for a clipboard line of "git add .", because the period
        # was left outside the isolate and took the paragraph's RTL direction.
        if (tail.strip() in _BI_TAIL and len(tail.strip()) == 1
                and tail.startswith(" ") and m.end() == len(text)):
            body, tail = body + tail, ""
        out.append(text[pos:m.start()])
        out.append("\u2068" + body + "\u2069")
        out.append(tail)
        pos = m.end()
    out.append(text[pos:])
    res = "".join(out)
    # 0.9.232: a literal that ends the line keeps its own last punctuation
    # inside the isolate. "ls!" is a command, not a sentence, and a mark left
    # outside the isolate takes the paragraph's direction and moves to the
    # wrong end of the run.
    if res and res[-1] in _BI_TAIL and len(res) > 1 and res[-2] == "\u2069":
        res = res[:-2] + res[-1] + "\u2069"
    return res


def bi_markup(text):
    """bi() for a markup string: only the text between the tags is touched, and
    an entity such as &amp; is left whole."""
    if not isinstance(text, str) or "<" not in text:
        return bi(text)
    parts = re.split(r"(<[^>]*>|&[A-Za-z#0-9]+;)", text)
    out = []
    for p in parts:
        if not p:
            continue
        if p.startswith("<") or (p.startswith("&") and p.endswith(";")):
            out.append(p)
        else:
            out.append(bi(p))
    return "".join(out)


def _tr(en, ar):
    """A status line or placeholder in the interface language.

    0.9.267: these strings were English literals, so they stayed English in the
    Arabic interface. One helper, usable from any widget code."""
    try:
        return loc(_CURRENT_APP[0], en, ar)
    except Exception:
        return en


def _bi_lead(w):
    """0.9.264: an Arabic caption leads from the right.

    GTK mirrors xalign inside an RTL widget, so 0.0 is the right edge there and
    1.0 is the LEFT one. 0.9.43 used 1.0 for every label holding Arabic, which
    pushed every such caption to the left edge and dragged a centred dialog
    title off centre with it (measured: settings dialog title, xalign 1.0 in an
    RTL dialog, rendered at x=10 of a 773px label).
    """
    try:
        if w.get_direction() == Gtk.TextDirection.RTL:
            w.set_xalign(0.0)
        else:
            w.set_xalign(1.0)
    except Exception:
        pass


def _bi_align(w):
    """0.9.43: the right-leading rule for a label built with its text in the
    constructor. It runs on first map, the first moment the parent is known."""
    try:
        cur = w.get_text()
    except Exception:
        return
    if not isinstance(cur, str) or not _BI_AR.search(cur):
        return
    if isinstance(w.get_parent(), Gtk.Button):
        return
    _bi_lead(w)


_BI_INSTALLED = [False]


def bi_hooks(app):
    """Send every later widget text through bi() while the app is in Arabic.

    A dialog writes its labels, placeholders, tooltips and status lines from
    dozens of call sites, most of them after the dialog was built, so the setter
    on the widget class is the one place that sees them all. English mode
    installs nothing, and the install happens once per process."""
    if _BI_INSTALLED[0]:
        return
    try:
        if app is None or app.conf.get("language", "en") != "ar":
            return
    except Exception:
        return
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    for cls, name, fn in ((Gtk.Label, "set_text", bi),
                          (Gtk.Label, "set_label", bi),
                          (Gtk.Label, "set_markup", bi_markup),
                          (Gtk.Entry, "set_placeholder_text", bi),
                          (Gtk.Widget, "set_tooltip_text", bi),
                          (Gtk.Window, "set_title", bi),
                          (Gtk.Button, "set_label", bi)):
        old = getattr(cls, name, None)
        if old is None or getattr(old, "_zt_bi", False):
            continue

        def wrapped(self, text, _old=old, _fn=fn):
            out = _old(self, _fn(text))
            # 0.9.43: in an Arabic dialog a label leads from the right, also
            # when the label is written after the dialog was built.
            if isinstance(self, Gtk.Label):
                try:
                    cur = self.get_text()
                    if (isinstance(cur, str) and _BI_AR.search(cur)
                            and not isinstance(self.get_parent(), Gtk.Button)):
                        _bi_lead(self)
                except Exception:
                    pass
            return out

        wrapped._zt_bi = True
        setattr(cls, name, wrapped)
    # 0.9.42: Gtk.Label(label=...) writes its text in the constructor, through
    # C, so no setter runs and the isolate above never saw it.
    for cls in (Gtk.Label, Gtk.Button, Gtk.CheckButton, Gtk.MenuItem):
        old_init = getattr(cls, "__init__", None)
        if old_init is None or getattr(old_init, "_zt_bi", False):
            continue

        def init(self, *a, _old=old_init, _cls=cls, **kw):
            # 0.9.42/0218: a markup label keeps its tags whole.
            _f = bi_markup if kw.get("use_markup") else bi
            if isinstance(kw.get("label"), str):
                kw["label"] = _f(kw["label"])
            if a:
                a = tuple(_f(x) if isinstance(x, str) else x for x in a)
            _old(self, *a, **kw)
            if _cls is Gtk.Label:
                # 0.9.43: the parent is unknown here, so the alignment waits
                # for the first map.
                try:
                    self.connect("map", _bi_align)
                except Exception:
                    pass

        init._zt_bi = True
        cls.__init__ = init
    _BI_INSTALLED[0] = True


# 0.9.41: the status lines. A dialog's message is built at run time, so it is
# chosen here rather than looked up in TEXT.
STATUS_TEXT = {
    "no serial devices found (/dev/ttyUSB*, /dev/ttyACM*)":
        "مفيش منافذ سيريال (/dev/ttyUSB*، /dev/ttyACM*)",
    "Fill in a name and a host first.": "اكتب الاسم والجهاز الأول.",
    "Pick a profile in the list (or type its exact name) to delete it.":
        "اختار بروفايل من القائمة (أو اكتب اسمه بالظبط) عشان تمسحه.",
    "Pick a profile in the list first (nothing selected).":
        "اختار بروفايل من القائمة الأول (مفيش حاجة محددة).",
    "Internal error: no application window.": "خطأ داخلي: مفيش نافذة للتطبيق.",
    "type a folder first": "اكتب مسار مجلد الأول",
    "Scanning...": "بيدور...",
    "ok": "تمام",
    "failed": "فشل",
    "type a passphrase first": "اكتب كلمة السر الأول",
    "the two passphrases are not the same - type the new passphrase twice, "
    "exactly alike":
        "كلمتين السر مش زي بعض - اكتب كلمة السر الجديدة مرتين بالظبط زي بعض",
    "name and value are both required": "الاسم والقيمة مطلوبين",
    "unlock the vault first (the vault is locked in this session)":
        "افتح الخزنة الأول (الخزنة مقفولة في الجلسة دي)",
    "select an entry first": "اختار مدخل الأول",
    "vault needs python3-cryptography - install it: sudo apt install "
    "python3-cryptography":
        "الخزنة محتاجة python3-cryptography - ثبته: "
        "sudo apt install python3-cryptography",
    "Saved with the session.": "اتحفظ مع الجلسة.",
    "Back to the generated explanation.": "رجعت للشرح المولّد.",
    "Select a step first.": "اختار خطوة الأول.",
    "Select a recorded session first.": "اختار جلسة مسجلة الأول.",
    "Saved.": "اتحفظ.",
    "Deleted.": "اتمسح.",
    "No terminal to type into.": "مفيش طرفية أكتب فيها.",
    "No terminal.": "مفيش طرفية.",
    "Cancelled.": "اتلغى.",
}

# The status lines that carry a value. Same order of arguments as the English.
_STATUS_RULES = (
    (re.compile(r"^(\d+) VM\(s\) - (.*)$"), "%s جهاز وهمي - %s"),
    (re.compile(r"^scanning - (.*)$"), "بيدور - %s"),
    (re.compile(r"^not a folder: (.*)$"), "ده مش مجلد: %s"),
    (re.compile(r"^vault error: (.*)$"), "خطأ في الخزنة: %s"),
)


def say_t(app, text):
    """A status line in the interface language: an exact match first, then the
    patterns for the ones with a value in them, then the line as it is."""
    if not isinstance(text, str):
        return text
    try:
        if app is None or app.conf.get("language", "en") != "ar":
            return text
    except Exception:
        return text
    if text in STATUS_TEXT:
        return STATUS_TEXT[text]
    for rx, ar in _STATUS_RULES:
        m = rx.match(text)
        if m:
            return ar % m.groups()
    return text


def route_status(app, *labels):
    """Send every later set_text() on these labels through say_t().

    A dialog writes its status from a dozen call sites, all of them after the
    dialog was built, so the label itself is the one place that sees them all.
    Nothing is patched in English mode."""
    try:
        if app is None or app.conf.get("language", "en") != "ar":
            return
    except Exception:
        return
    for lab in labels:
        if lab is None or getattr(lab, "_zt_routed", False):
            continue
        orig = lab.set_text

        def routed(text, _orig=orig):
            return _orig(say_t(app, text))

        lab.set_text = routed
        lab._zt_routed = True


def localize(app, root):
    """Rewrite every visible string under root from TEXT.

    Called after a dialog is built, because its labels are made inside nested
    helpers (section headers, row_pair labels, hints) and a walk covers all of
    them. Only strings that TEXT knows are touched, so user data on the page
    (a shell path, a font name, an accelerator) is left exactly as it is.
    English mode is a no-op: t() returns the literal."""
    if app is None or app.conf.get("language", "en") != "ar":
        return
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    bi_hooks(app)

    def one(w):
        for getter, setter in (("get_text", "set_text"),
                               ("get_label", "set_label")):
            try:
                cur = getattr(w, getter)()
            except Exception:
                continue
            if not isinstance(cur, str) or cur not in TEXT:
                continue
            new = TEXT[cur]
            try:
                if setter == "set_text" and w.get_use_markup():
                    w.set_markup("<b>" + new + "</b>")
                else:
                    getattr(w, setter)(new)
            except Exception:
                pass
            return
        try:
            cur = w.get_title()
        except Exception:
            cur = None
        if isinstance(cur, str) and cur in TEXT:
            w.set_title(TEXT[cur])
            return
        try:
            cur = w.get_placeholder_text()
        except Exception:
            cur = None
        if isinstance(cur, str) and cur in TEXT:
            w.set_placeholder_text(TEXT[cur])
            return
        try:
            cur = w.get_tooltip_text()
        except Exception:
            cur = None
        if isinstance(cur, str) and cur in TEXT:
            w.set_tooltip_text(TEXT[cur])
        # 0.9.42: a label whose text was assembled at the call site never
        # reaches TEXT; isolate it here so no mixed line is left behind.
        if isinstance(w, Gtk.Label):
            try:
                cur = w.get_text()
            except Exception:
                cur = None
            if isinstance(cur, str) and not w.get_use_markup() and bi(cur) != cur:
                try:
                    w.set_text(bi(cur))
                except Exception:
                    pass

    stack = [root]
    while stack:
        w = stack.pop()
        one(w)
        if isinstance(w, Gtk.CheckButton):
            # 0.9.238: three different constructors built check rows and only one
            # of them put the indicator on the right, so a row could be built the
            # wrong way by accident. The indicator follows the widget direction,
            # so in Arabic the button itself takes the RTL direction here and
            # every row is right whatever built it.
            try:
                if _CURRENT_APP[0] is not None and \
                        _CURRENT_APP[0].conf.get("language", "en") == "ar":
                    w.set_direction(Gtk.TextDirection.RTL)
                    # 0.9.239: the indicator follows the direction, but the
                    # caption only comes with it if the button's own label is
                    # right-aligned. Without this the box sat at the panel edge
                    # with the caption stranded 69-269px away, while ordinary
                    # rows on that page keep 22px from their controls.
                    ch = w.get_child()
                    if isinstance(ch, Gtk.Label):
                        _bi_lead(ch)
            except Exception:
                pass
        if isinstance(w, Gtk.Label):
            # 0.9.43: one() returns as soon as it has localized a string, so
            # the right-leading rule is applied here instead.
            try:
                cur = w.get_text()
            except Exception:
                cur = None
            if (isinstance(cur, str) and _BI_AR.search(cur)
                    and not isinstance(w.get_parent(), Gtk.Button)):
                _bi_lead(w)
        if isinstance(w, Gtk.Notebook):
            # 0.9.41: a notebook's tab labels are set as "tab label" widgets,
            # not as children, so the walk never reached them and every tab
            # stayed English while its page was Arabic.
            for child in w.get_children():
                lbl = w.get_tab_label(child)
                if lbl is not None:
                    one(lbl)
        if isinstance(w, Gtk.ComboBoxText):
            # 0.9.41: a combo's items are model rows, not widget text, so the
            # walk above can never reach them. Rewrite the text column in
            # place: rebuilding the list would fire the "changed" handlers.
            model = w.get_model()
            if model is not None:
                for row in model:
                    for col in (0, 1):
                        try:
                            cur = row[col]
                        except Exception:
                            continue
                        if isinstance(cur, str) and cur in TEXT:
                            row[col] = bi(TEXT[cur])
        if isinstance(w, Gtk.Container):
            stack.extend(w.get_children())


def localize_dialog(d):
    """Localize a dialog's widgets and its title. A window title is not a
    child widget, so the walk alone never localized it. The app is found from
    the dialog itself: whichever of .app or .win it stores, or the running
    app."""
    app = getattr(d, "app", None)
    if app is None:
        w = getattr(d, "win", None)
        if w is not None:
            try:
                app = w.get_application()
            except Exception:
                app = None
    if app is None:
        app = _CURRENT_APP[0]
    if app is None or app.conf.get("language", "en") != "ar":
        return
    try:
        ttl = d.get_title()
    except Exception:
        ttl = None
    if isinstance(ttl, str) and ttl in TEXT:
        d.set_title(TEXT[ttl])
    try:
        hl = getattr(d, "_zt_hdr_label", None)
        if hl is not None:
            hl.set_text(TEXT.get(d.get_title(), d.get_title() or ""))
    except Exception:
        pass
    try:
        msg_localize(d)
    except Exception:
        pass
    localize(app, d)


# 0.9.128: the updater reports failure by raising with a fixed English
# sentence, which used to land in the middle of an Arabic dialog. These are
# the shapes zt_update raises; anything not listed is passed through as it is
# rather than half translated.
_UPDATE_ERR_AR = [
    ("no update source is configured (set update_manifest_url in config.json)",
     "مفيش مصدر تحديث متظبّط (ظبّط update_manifest_url في config.json)"),
    ("downloaded deb has no zterminal launcher",
     "الـdeb اللي اتحمّل مفيهوش مشغّل zterminal"),
    ("cannot read the update source: ", "مش قادر يقرا مصدر التحديث: "),
    ("update source is not valid JSON: ", "مصدر التحديث مش JSON سليم: "),
    ("update source is missing ", "مصدر التحديث ناقصه "),
    ("download failed: ", "التحميل فشل: "),
    ("sha256 mismatch: got ", "بصمة sha256 مختلفة، اللي جه "),
    ("cannot read the downloaded deb: ", "مش قادر يقرا الـdeb اللي اتحمّل: "),
    ("downloaded deb says version ", "الـdeb اللي اتحمّل بيقول نسخة "),
]


def upd_err(app, err):
    """The updater's error line in the interface language."""
    s = err
    try:
        if app is None or app.conf.get("language", "en") != "ar":
            return s
        for en, ar in _UPDATE_ERR_AR:
            if s == en:
                return ar
            if s.startswith(en):
                return ar + s[len(en):]
    except Exception:
        pass
    return s


def msg_localize(d):
    """0.9.128: translate a Gtk.MessageDialog's own text.

    Gtk.MessageDialog stores its words as the "text" and "secondary-text"
    properties, not as child labels, so localize()'s widget walk could never
    reach them. A dialog that fills its text after show_all() (the update
    check, which answers from a thread) is missed by the show-time pass too,
    so a call site that sets text later calls this again."""
    if not isinstance(d, Gtk.MessageDialog):
        return
    app = getattr(d, "app", None)
    if app is None:
        w = getattr(d, "win", None)
        if w is not None:
            try:
                app = w.get_application()
            except Exception:
                app = None
    if app is None:
        app = _CURRENT_APP[0]
    if app is None or app.conf.get("language", "en") != "ar":
        return

    def one_line(line):
        if line in TEXT:
            return TEXT[line]
        for pre, ar in MSG_PREFIX:
            if line.startswith(pre):
                return ar + line[len(pre):]
        return line

    for prop in ("text", "secondary-text"):
        try:
            cur = d.get_property(prop)
        except Exception:
            continue
        if isinstance(cur, str) and cur:
            new = "\n".join(one_line(x) for x in cur.split("\n"))
            if new != cur:
                try:
                    d.set_property(prop, new)
                except Exception:
                    pass


def _msg_labels(d):
    """The labels inside a message dialog's own area, header bar excluded."""
    out = []

    def walk(x):
        if (isinstance(x, Gtk.Label)
                and x is not getattr(d, "_zt_hdr_label", None)):
            out.append(x)
        if isinstance(x, Gtk.Container):
            for c in x.get_children():
                walk(c)
    try:
        walk(d.get_message_area())
    except Exception:
        pass
    return out


def apply_process_locale(lang):
    """0.9.254: GTK's own strings (the file chooser's Name/Size/Type columns,
    its Save/Open buttons) come from the process locale, not from the app's
    language setting, so a stock chooser spoke English inside an Arabic app.
    The process locale is set here whenever the app language is chosen or
    switched. The translations themselves are system data (gtk30.mo from the
    language pack), so this only takes effect where that pack is installed.
    """
    try:
        import locale as _loc
        if lang == "ar":
            os.environ["LANGUAGE"] = "ar"
            # 0.9.255: a machine without ar_EG generated must still switch, so
            # the first name setlocale accepts wins and LANGUAGE stays "ar"
            # whatever happens.
            for name in ("ar_EG.UTF-8", "ar_SA.UTF-8", "ar.UTF-8", "ar",
                         "ar_EG.utf8", "ar_SA.utf8"):
                try:
                    _loc.setlocale(_loc.LC_MESSAGES, name)
                    return name
                except Exception:
                    continue
            return None
        os.environ["LANGUAGE"] = "en"
        for name in ("en_US.UTF-8", "C.UTF-8", "C"):
            try:
                _loc.setlocale(_loc.LC_MESSAGES, name)
                return name
            except Exception:
                continue
    except Exception:
        return None
    return None


def guard_modal(d, win=None):
    """0.9.252: take the main window out of the input path while a modal
    dialog is up, and put it back on every way out.

    Every dialog in the app goes through zt_skin, so the guard is applied
    there and no dialog can be added without it. A non-modal dialog (the
    settings window) is left alone: the window behind it must stay usable.
    """
    try:
        if not d.get_modal():
            return None
    except Exception:
        return None
    w = win
    if w is None:
        try:
            w = d.get_transient_for()
        except Exception:
            w = None
    if w is None:
        try:
            w = _CURRENT_APP[0].win
        except Exception:
            w = None
    if w is None:
        return None
    try:
        w.set_sensitive(False)
    except Exception:
        return None
    state = {"done": False}

    def _restore(*_a):
        if state["done"]:
            return
        state["done"] = True
        try:
            w.set_sensitive(True)
        except Exception:
            pass

    def _maybe(*_a):
        # a dialog that is hidden rather than answered must not leave the
        # window dead, so the restore is decided on the next idle turn
        try:
            if not d.get_visible():
                _restore()
        except Exception:
            _restore()
        return False

    for sig in ("response", "destroy"):
        try:
            d.connect(sig, _restore)
        except Exception:
            pass
    try:
        d.connect("hide", lambda *_a: GLib.idle_add(_maybe))
    except Exception:
        pass
    return w


def zt_skin(d, title=None):
    """0.9.118: give any dialog the app's own shell.

    0.9.116 did this for the file manager's own dialogs. Every other dialog in
    the app still opened in the window manager's frame, which carries the
    desktop's light theme into a dark window. The title is drawn here in the
    same bar colour the main window uses."""
    try:
        ttl = title
        if ttl is None:
            try:
                ttl = d.get_title() or ""
            except Exception:
                ttl = ""
        try:
            d.set_decorated(False)
            d.set_position(Gtk.WindowPosition.CENTER)
        except Exception:
            pass
        d.get_style_context().add_class("zt-dlg")
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hdr.get_style_context().add_class("zt-brandbar")
        hdr.set_size_request(-1, 30)
        tl = Gtk.Label(label=ttl)
        tl.set_xalign(0.5)
        # 0.9.268: a long title was clipped at the window edge in an RTL
        # layout ("نقل ملف ZMODEM" showed as "ZMODEM ملف نز"): the label asked
        # for its full width and the bar could not give it. Wrapping plus a
        # character cap lets the title fit instead of running off the edge.
        tl.set_line_wrap(True)
        tl.set_max_width_chars(40)
        tl.set_margin_start(8)
        tl.set_margin_end(8)
        hdr.pack_start(tl, True, True, 8)
        # 0.9.131: a dialog that sets margins on its own content area padded
        # the header bar with them too, so the bar floated 16px inside the
        # frame instead of running edge to edge. Pack it into the dialog's
        # own box, above the content area, where no content margin reaches.
        target = None
        try:
            kids = d.get_children()
            if kids and isinstance(kids[0], Gtk.Box):
                target = kids[0]
        except Exception:
            target = None
        if target is not None:
            target.pack_start(hdr, False, False, 0)
            try:
                target.reorder_child(hdr, 0)
            except Exception:
                pass
        else:
            d.get_content_area().pack_start(hdr, False, False, 0)
        if isinstance(d, Gtk.MessageDialog):
            # 0.9.128: a message dialog already has its message area inside
            # the content box, so a header packed afterwards landed below the
            # text as an empty dark band just above the buttons, and its
            # label was empty because a message dialog keeps its words in the
            # text property, not in the window title. Its own centred message
            # text is the title here, so the header comes off.
            try:
                par = hdr.get_parent()
                if par is not None:
                    par.remove(hdr)
                hdr = None
            except Exception:
                pass
        try:
            d._zt_hdr_label = tl if hdr is not None else None
        except Exception:
            pass
        # 0.9.252: one guard for every modal dialog in the app
        try:
            d.connect("show", lambda *_a: guard_modal(d))
        except Exception:
            pass
        # buttons and rows are usually added after the dialog is built, so the
        # language pass has to happen when it is shown. The same moment keeps a
        # dialog inside the app window: with the window frame gone nothing
        # shrinks a dialog built taller than the app, so it covered the app's
        # own title bar and footer. The natural height is measured before the
        # dialog is drawn and only the tallest list is capped, which leaves
        # buttons at their real height.
        def _prefit(w):
            try:
                localize_dialog(w)
                if isinstance(w, Gtk.MessageDialog):
                    # 0.9.299: 64 characters was a flat cap that measured
                    # wider than the window on a 544 px dialog. Fit the body
                    # to 78% of the window it belongs to instead.
                    _par = w.get_transient_for()
                    _pw = 0
                    try:
                        if _par is not None:
                            _pw = _par.get_allocated_width()
                    except Exception:
                        _pw = 0
                    _labs = _msg_labels(w)
                    for lab in _labs:
                        try:
                            lab.set_line_wrap(True)
                        except Exception:
                            pass
                    if _pw > 240 and _labs:
                        # the icon and the button row take their own width,
                        # so measure the finished dialog and tighten until it
                        # fits inside the window instead of guessing
                        _room = int(_pw * 0.78)
                        for _ in range(6):
                            for lab in _labs:
                                try:
                                    lab.set_max_width_chars(min(
                                        64, _chars_that_fit(lab, _room)))
                                except Exception:
                                    pass
                            try:
                                _nat = w.get_preferred_width()[1]
                            except Exception:
                                break
                            if _nat <= _pw - 12:
                                break
                            _room = max(120, int(_room * 0.85))
                par = w.get_transient_for()
                # 0.9.134: centring on the screen left a dialog hanging over
                # the window edge (the paste confirmation ran off the right
                # side). centre_on_parent puts it inside its own window once
                # it has its final size.
                if par is not None:
                    centre_on_parent(w, par)
                ph = par.get_allocated_height() if par is not None else 0
                if ph <= 0 and par is not None:
                    ph = par.get_preferred_height()[1]
                nat = w.get_preferred_height()[1]
                cap = int(ph * 0.72)
                if ph <= 0 or nat <= 0 or nat <= cap:
                    return
                over = nat - cap
                best = [None, 0]

                def walk(x):
                    if isinstance(x, Gtk.ScrolledWindow):
                        h = x.get_preferred_height()[1]
                        if h > best[1]:
                            best[0], best[1] = x, h
                    if isinstance(x, Gtk.Container):
                        for c in x.get_children():
                            walk(c)
                walk(w.get_content_area())
                if best[0] is not None:
                    best[0].set_size_request(-1, max(80, best[1] - over))
                    w.set_position(Gtk.WindowPosition.CENTER)
            except Exception:
                pass

        d.connect("show", _prefit)

        # 0.9.133: the tall dialogs (secrets vault, SSH profiles) were taller
        # than the app window, so they covered the tab strip and reached the
        # footer. Measuring the preferred height before the first draw did
        # nothing, so this clamps the height once the dialog is mapped and
        # lets the expandable list inside take the difference.
        def _fit_h(w):
            try:
                par = w.get_transient_for()
                # 0.9.134: centring on the screen left a dialog hanging over
                # the window edge (the paste confirmation ran off the right
                # side). centre_on_parent puts it inside its own window once
                # it has its final size.
                if par is not None:
                    centre_on_parent(w, par)
                ph = par.get_allocated_height() if par is not None else 0
                if ph <= 0:
                    return False
                dh = w.get_allocated_height()
                cap = int(ph * 0.80)
                if dh > cap:
                    w.resize(max(w.get_allocated_width(), 320), cap)
            except Exception:
                pass
            return False

        d.connect("map", lambda w: GLib.idle_add(_fit_h, w))
    except Exception:
        pass
    return d


# 0.9.268: the second ar_num definition here shadowed the one above and
# did the same thing; removed.


def _runbook_sessions_dir():
    """0.9.241: where the runbook engine keeps recorded sessions.

    Same base the engine uses: $XDG_DATA_HOME/zeyad-runbook/sessions, falling
    back to ~/.local/share. The built runbooks live in a sibling "runbooks"
    folder, which is a different place and used to be the only one reachable."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "zeyad-runbook", "sessions")


def _sync_summary(app, lroot, rroot, n_up, up_kb, n_dn, dn_kb, n_con):
    """0.9.207: the sync line in one place, so it can be checked on its own
    without a live remote. Counts follow the interface language, the two
    folder paths keep their own digits."""
    return loc(
        app,
        "Sync %s <-> %s: upload %s (%s KB), download %s (%s KB), "
        "%s conflict(s)",
        "مزامنة %s <-> %s: رفع %s (%s كيلو)، تنزيل %s (%s كيلو)، %s تعارض") % (
        lroot, rroot, ar_num(app, n_up), ar_num(app, up_kb),
        ar_num(app, n_dn), ar_num(app, dn_kb), ar_num(app, n_con))


_TASK_STATE_AR = {"running": "شغالة", "done": "خلصت",
                  "cancelled": "اتلغت", "failed": "فشلت"}


def _prog_label(app, i, total, extra=""):
    """0.9.202: a transfer counter in the interface language, while the file
    name or size next to it keeps its own digits."""
    head = ar_num(app, "%d / %d" % (i, total))
    return (head + "  " + extra) if extra else head


def tab_title(app, n):
    """The tab label in the interface language."""
    try:
        if app is not None and app.conf.get("language", "en") == "ar":
            return "ترمينال " + ar_num(app, n)
    except Exception:
        pass
    return "Terminal " + ar_num(app, n)


def entries_note(app, shown, total):
    """The palette's count line in the interface language."""
    try:
        if app is not None and app.conf.get("language", "en") == "ar":
            return "%s من %s مدخل" % (
                ar_num(app, shown), ar_num(app, total))
    except Exception:
        pass
    # ar_num always answers a string, so the line has to be formatted with
    # %s: "%d" here crashed the palette on open (0.9.290)
    line = loc(app, "%d of %d entries", "%s من %s مدخل").replace("%d", "%s")
    return line % (ar_num(app, shown), ar_num(app, total))


_LRI, _RLI, _PDI = "\u2066", "\u2067", "\u2069"


def bidi_iso(seg):
    """0.9.136: keep a mixed Arabic/Latin line in reading order by isolating
    each side instead of splitting it into lines. A segment like
    "libvirt: not installed" becomes an RTL isolate holding an LTR isolate for
    the program name, so the Arabic sentence around it keeps its order."""
    if not isinstance(seg, str) or not seg:
        return seg
    k = seg.find(":")
    if 0 < k and seg[:k].strip().isascii():
        head = _LRI + seg[:k + 1] + _PDI
        rest = seg[k + 1:]
        if rest.strip().isascii():
            rest = " " + _LRI + rest.strip() + _PDI
        return _RLI + head + rest + _PDI
    if seg.isascii():
        return _LRI + seg + _PDI
    return _RLI + seg + _PDI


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
    # 0.9.35: prompt.user/prompt.host are FIXED (Zeyad: "they stay the
    # same colour"); a theme switch must not recolour them, so they are not
    # in this map. They default to #00aaaa in zeroshell and are changeable
    # in Shell settings -> Colors.
    return {"prompt.path": c[3], "prompt.git": c[5], "prompt.symbol": c[2],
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

# 0.9.226: the Linux equivalent of a phone wake lock. Android kills a
# backgrounded app, so Termux needs a WakeLock; on Linux nothing gets killed,
# but the machine still SUSPENDS in the middle of a long build, copy or ssh
# session. systemd-inhibit is the equivalent, and it holds the lock only while
# its own process lives.
def inhibit_argv(why="zterminal: keeping the machine awake for a long job"):
    return ["systemd-inhibit", "--what=idle:sleep", "--who=zterminal",
            "--why=" + why, "--mode=block", "sleep", "infinity"]


class SleepInhibitor:
    """Holds one systemd-inhibit process. start/stop are idempotent and never
    raise: a machine without systemd reports why instead."""

    def __init__(self, spawn=None):
        self.proc = None
        self.spawn = spawn or self._spawn

    def _spawn(self, argv):
        return subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)

    def is_active(self):
        p = self.proc
        try:
            return p is not None and p.poll() is None
        except Exception:
            return False

    def start(self):
        """(ok, error). A second start while active does nothing."""
        if self.is_active():
            return True, ""
        try:
            self.proc = self.spawn(inhibit_argv())
        except Exception as e:
            self.proc = None
            return False, "%s: %s" % (type(e).__name__, e)
        return True, ""

    def stop(self):
        p = self.proc
        self.proc = None
        if p is None:
            return
        try:
            p.terminate()
        except Exception:
            pass


# 0.9.224: CSI 2031 - tell the running programs that the terminal's light or
# dark scheme changed, the way kitty, foot and wezterm do it: CSI ? 997 ; 1 n
# for dark, CSI ? 997 ; 2 n for light. A program that did not opt in ignores
# the sequence; nothing on screen changes for it.
def scheme_is_dark(conf):
    """Whether the palette the app is showing is a dark one."""
    try:
        return _lum(effective_palette(conf)["bg"]) < 0.5
    except Exception:
        return True


def scheme_notify_bytes(conf):
    """The sequence a program expects after a light/dark change."""
    return b"\x1b[?997;1n" if scheme_is_dark(conf) else b"\x1b[?997;2n"


def notify_scheme(app, leaves=None):
    """Send the scheme report to every running program. Returns how many
    terminals took it. Never raises: a dead pane is skipped."""
    if app is None:
        return 0
    try:
        seq = scheme_notify_bytes(app.conf)
    except Exception:
        return 0
    n = 0
    try:
        targets = app.all_leaves() if leaves is None else leaves
    except Exception:
        return 0
    for leaf in targets:
        # row 100: mode 2031 is a subscription. Sending ?997;n to a program
        # that never asked corrupts its output (0.9.224 shipped that by
        # mistake and it was pulled), so the report goes only to a pane whose
        # program asked for it, and the tap is the only place that request can
        # be read. No tap (the option is off, so the app does not own the pty)
        # means nobody can be asked, and nobody is told.
        tap = getattr(leaf, "_tap", None)
        if tap is None:
            continue
        if not getattr(tap, "subscribed", False):
            continue
        try:
            if tap.send_scheme():
                n += 1
        except Exception:
            continue
    return n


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
                     # 0.9.178: Tabby's duplicate-tab chord, and it keeps
                     # Ctrl+Shift+D away from the shell: it used to arrive as
                     # Ctrl+D (EOF), the shell exited, and the app quit.
                     "duplicate-tab": "<Ctrl><Shift>d",
                     "search": "<Ctrl><Shift>f", "files": "F4", "keys": "F6",
                     # CTRL-J-FOCUS-1: Ctrl+J is line feed inside the
                     # terminal, so the quick-jump box gets its own window
                     # chord and Ctrl+J stays exactly as it was in the panel.
                     "jump": "<Ctrl><Shift>j",
                     "text-input": "F7",
                     "zoom-in": "<Ctrl>plus", "zoom-out": "<Ctrl>minus",
                     "zoom-reset": "<Ctrl>0",
                     "ssh-profiles": "<Ctrl><Shift>h",
                     "palette": "<Ctrl><Shift>p",
                     "find-files": "<Ctrl><Shift>g",
                     "focus-left": "<Ctrl><Alt>Left",
                     "focus-right": "<Ctrl><Alt>Right",
                     "focus-up": "<Ctrl><Alt>Up",
                     "focus-down": "<Ctrl><Alt>Down", "toggle-tabs": "F9"}
ZOOM_STEP = 1.1
ZOOM_MIN, ZOOM_MAX = 0.5, 3.0
SHORTCUT_LABELS = {"new-tab": "New tab", "split-h": "Split right",
                   "split-v": "Split down", "close-tab": "Close pane",
                   "duplicate-tab": "Duplicate tab",
                   "search": "Search scrollback", "files": "File manager",
                   "keys": "Extra keys row",
                   "text-input": "Text input bar",
                   "zoom-in": "Zoom in (bigger font)",
                   "zoom-out": "Zoom out (smaller font)", "zoom-reset": "Zoom reset",
                   "ssh-profiles": "SSH profiles",
                   "palette": "Command palette",
                   "find-files": "Find in file list (any pane)",
                   "focus-left": "Focus the pane on the left",
                   "focus-right": "Focus the pane on the right",
                   "focus-up": "Focus the pane above",
                   "focus-down": "Focus the pane below",
                   # row 204 added the chord; the settings dialog reads every
                   # key in DEFAULT_SHORTCUTS out of this table, so a missing
                   # row was a KeyError that stopped the whole dialog opening.
                   "jump": "Quick jump to a folder",
                   "toggle-tabs": "Show/hide the tab bar"}
# 0.9.7: multi-chord shortcuts - prefix chord, then one of these keys
CHORD_TABLE = {"c": "new-tab", "x": "close-tab", "bar": "split-h",
               "minus": "split-v", "f": "files", "s": "search",
               "k": "keys", "z": "zoom-reset", "g": "find-files",
               "h": "focus-left", "l": "focus-right",
               "j": "focus-down", "i": "focus-up"}
# 0.9.190: a chord key that needs Shift (bar is Shift+backslash on a US
# layout) never fired: the Shift press arrives as its own key-press event, the
# chord handler ate it as the second key, and the bar was then typed into the
# shell. Modifier presses keep the chord armed and go through untouched.
MOD_KEYVALS = {Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
               Gdk.KEY_Control_L, Gdk.KEY_Control_R,
               Gdk.KEY_Alt_L, Gdk.KEY_Alt_R,
               Gdk.KEY_Super_L, Gdk.KEY_Super_R,
               Gdk.KEY_Meta_L, Gdk.KEY_Meta_R,
               Gdk.KEY_Hyper_L, Gdk.KEY_Hyper_R,
               Gdk.KEY_Caps_Lock, Gdk.KEY_Num_Lock,
               Gdk.KEY_ISO_Level3_Shift, Gdk.KEY_ISO_Level5_Shift}

CHORD_HELP = ("chord keys: c new tab, x close pane, bar (|) split right, "
              "minus (-) split down, f files, s search, k keys, z zoom reset, "
              "g find files, h l i j move focus left right up down")


# 0.9.39: what each shortcut is for, separate from its label.
SHORTCUT_DESC = {
    'new-tab': 'a second shell without losing the one you are in',
    'split-h': 'two panes side by side when you compare two things at once',
    'split-v': 'one pane above the other when you follow a log under the command',
    'close-tab': 'closes the pane you are in; the shell inside it ends with it',
    'duplicate-tab': 'the tab you are in again, same command and same folder, without retyping it',
    'search': 'looks through what already scrolled past when the answer went by',
    'files': 'the file manager opens on the folder you are working in',
    'keys': 'the extra keys row, for keys your keyboard does not have',
    'text-input': 'a box to type a long line in peace, then send it to the pane you are in',
    'zoom-in': 'bigger font when the text is too small to read from a distance',
    'zoom-out': 'smaller font to fit more columns on the screen',
    'zoom-reset': 'back to the normal size when you overdid the zoom',
    'ssh-profiles': 'your saved SSH connections, so you do not retype host and user',
    'palette': 'one search box over sessions, snippets and commands',
    'find-files': 'finds a file by name or content in the pane you are in',
    'focus-left': 'moves the keyboard to the pane on the left, no mouse',
    'focus-right': 'moves the keyboard to the pane on the right, no mouse',
    'focus-up': 'moves the keyboard to the pane above, no mouse',
    'focus-down': 'moves the keyboard to the pane below, no mouse',
    'jump': 'the quick-jump box: type part of a folder name and go there',
    'toggle-tabs': 'hides the tab bar when you want the width for the terminal',
}

CHORD_DESC = {
    'c': 'new tab',
    'x': 'close the pane you are in',
    '|': 'split right, side by side',
    '-': 'split down, one above the other',
    'f': 'file manager on this folder',
    's': 'search what scrolled past',
    'k': 'extra keys row',
    'z': 'zoom back to the normal size',
    'g': 'find a file by name or content',
    'h': 'focus the pane on the left',
    'l': 'focus the pane on the right',
    'i': 'focus the pane above',
    'j': 'focus the pane below',
}


def chord_desc_lines(app):
    """The chord keys, each with what it is for, in the interface language."""
    return "\n".join("%s: %s" % (k, t(app, en)) for k, en in CHORD_DESC.items())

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

def missing_ssh_tools(names=("ssh",)):
    """0.9.209: which of these are not on this machine. The SSH profile and
    the SFTP file manager both run the openssh programs, and a missing one
    used to fail with nothing the user could act on."""
    return [n for n in names if shutil.which(n) is None]


_TOOL_NOTES = {
    "ssh": ("{exe} is not installed on this machine - install openssh-client "
            "to open SSH profiles",
            "{exe} مش متسطّب على الجهاز ده — سطّب openssh-client لو عايز تفتح "
            "بروفايلات SSH"),
    "mosh": ("mosh is not installed on this machine - install it with "
             "\"sudo apt install mosh\", or use an SSH profile",
             "mosh مش متسطّب على الجهاز ده — سطّبه بـ\"sudo apt install mosh\" "
             "أو استخدم بروفايل SSH"),
    "telnet": ("telnet is not installed on this machine - install it with "
               "\"sudo apt install telnet\", or use an SSH profile",
               "telnet مش متسطّب على الجهاز ده — سطّبه بـ\"sudo apt install "
               "telnet\" أو استخدم بروفايل SSH"),
    "serial": ("a serial connection needs zt-serial or picocom, and neither is "
               "installed - install picocom with \"sudo apt install picocom\"",
               "الاتصال بالسيريال محتاج zt-serial أو picocom، ومفيش واحد منهم "
               "متسطّب — سطّب picocom بـ\"sudo apt install picocom\""),
}


def profile_tool_missing(p):
    """0.9.210: the note to show when the program this profile needs is not
    installed, or None when it is.

    A tab used to run a missing program as a shell command line: the user saw
    the internal command echoed first, then "command not found". Now the tab
    gets a plain note instead (see note_argv)."""
    t = str(p.get("type", "ssh"))
    if t == "telnet":
        return None if shutil.which("telnet") else _TOOL_NOTES["telnet"]
    if t == "mosh":
        return None if shutil.which("mosh") else _TOOL_NOTES["mosh"]
    if t == "serial":
        if shutil.which("zt-serial") or shutil.which("picocom"):
            return None
        return _TOOL_NOTES["serial"]
    use_z = p.get("zeroshell")
    if use_z is None:
        try:
            use_z = bool(load_conf().get("remote_zeroshell"))
        except Exception:
            use_z = False
    exe = "zssh" if (use_z and shutil.which("zssh")) else "ssh"
    if shutil.which(exe) is None:
        en, ar = _TOOL_NOTES["ssh"]
        return (en.format(exe=exe), ar.format(exe=exe))
    return None


_SHELL_ONLY_TOKENS = {";", "|", "||", "&&", "&", ">", ">>", "<", "2>&1"}


def profile_argv(cmdline):
    """0.9.211: the same profile command as a plain argument list, so the tab
    can start the program directly. Typed into a shell the line was echoed
    into the user's terminal first, which is our command, not their work.

    Returns None when the command really needs a shell."""
    try:
        argv = shlex.split(cmdline)
    except ValueError:
        return None
    if not argv or any(t in _SHELL_ONLY_TOKENS for t in argv):
        return None
    return ["env"] + argv


def note_argv(message, hint=""):
    """A tab whose whole content is one note. The program is spawned directly
    (no shell), so nothing internal is echoed into the user's terminal."""
    argv = [sys.executable or "/usr/bin/python3",
            os.path.join(os.path.dirname(os.path.realpath(__file__)),
                         "zt-msg"), message]
    if hint:
        argv.append(hint)
    return argv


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
        # 0.9.182: the profile carries the input mode and the hex view.
        extra = ""
        smode = p.get("serial_mode") or "raw"
        if smode not in ("raw", "line", "cooked"):
            smode = "raw"
        if smode != "raw":
            extra += " --mode " + q(smode)
        if p.get("serial_hex"):
            extra += " --hex"
        # 0.9.217: the device's line ending, both directions in one control
        seol = p.get("serial_eol") or ""
        if seol in ("lf", "cr", "crlf"):
            extra += " --eol %s --in-eol %s" % (q(seol), q(seol))
        if shutil.which("zt-serial"):
            return "zt-serial %s %s%s" % (dev, baud, extra)
        if shutil.which("picocom"):
            return "picocom -b %s %s" % (baud, dev)
        return ("echo 'serial needs zt-serial or picocom: sudo apt install "
                "picocom' ; read -r")
    if t == "mosh":
        # 0.9.29: mosh keeps the session alive across a dropped link. It
        # starts through ssh, so the port and the jump host go to --ssh.
        if not shutil.which("mosh"):
            return ("echo 'mosh is not installed: sudo apt install mosh' ; "
                    "read -r")
        host = normalize_ssh_host(p["host"])[0]
        inner = "ssh -p %s" % q(str(p.get("port") or "22"))
        if p.get("jump"):
            inner += " -J " + p["jump"]
        if p.get("key"):
            inner += " -i " + p["key"]
        parts = ["mosh", "--ssh=" + q(inner)]
        if p.get("startup"):
            parts += ["--", q(p["startup"])]
        parts += [q(host)]
        return " ".join(parts)
    use_z = p.get("zeroshell")
    if use_z is None:
        try:
            use_z = bool(load_conf().get("remote_zeroshell"))
        except Exception:
            use_z = False
    exe = "zssh" if (use_z and shutil.which("zssh")) else "ssh"
    # 0.9.209: no ssh on this machine means the tab opens and dies with
    # "command not found". Say it in the tab instead.
    if shutil.which(exe) is None:
        return ("printf '%%s\\n' %s; sleep 3"
                % q(loc(None, "ssh is not installed on this machine - "
                        "install openssh-client to open SSH profiles",
                        "ssh مش متسطّب على الجهاز ده — سطّب openssh-client "
                        "لو عايز تفتح بروفايلات SSH")))
    parts = [exe, "-p", q(str(p.get("port") or "22"))]
    if p.get("password") and p.get("name"):
        # 0.9.22: a profile with a saved password must really offer it.
        # SSH_ASKPASS_REQUIRE=force feeds ssh's password prompt from
        # zt-askpass (reads the profile by name; the secret is not on this
        # line, in history or in the process list). Key first, then password.
        ap = os.path.join(os.path.dirname(os.path.realpath(__file__)), "zt-askpass")
        parts = (["SSH_ASKPASS=" + q(ap), "SSH_ASKPASS_REQUIRE=force",
                  "ZT_PROFILE=" + q(p["name"]), "DISPLAY=${DISPLAY:-:0}"]
                 + parts
                 + ["-o", "StrictHostKeyChecking=accept-new",
                    "-o", "PreferredAuthentications=publickey,password,keyboard-interactive",
                    "-o", "NumberOfPasswordPrompts=1"])
    if p.get("key"):
        parts += ["-i", q(p["key"])]
    if p.get("jump"):
        # 0.9.30: -J does not give the jump hop the profile's identity, so a
        # key-only profile failed on the far side with "Permission denied
        # (publickey)". Build the hop explicitly and hand it the key and the
        # jump port. A password profile passes the same askpass environment
        # to the hop, because ProxyCommand's ssh inherits ours.
        jh = str(p["jump"]).strip()
        jport = ""
        if jh.count(":") == 1 and not jh.startswith("["):
            jh, jport = jh.rsplit(":", 1)
        hop = ["ssh", "-W", "%h:%p"]
        if p.get("key"):
            hop += ["-i", str(p["key"])]
        if jport:
            hop += ["-p", str(jport)]
        hop += [jh]
        parts += ["-o", q("ProxyCommand=" + " ".join(hop))]
    try:
        ka = int(str(p.get("keepalive") or "0").strip() or 0)
    except ValueError:
        ka = 0
    if ka > 0:
        # 0.9.25: keep an idle connection from being dropped by NAT/firewalls
        parts += ["-o", "ServerAliveInterval=%d" % ka, "-o", "ServerAliveCountMax=3"]
    if p.get("x11"):
        parts += ["-X"]      # 0.9.25: X11 forwarding
    if p.get("agent_forward"):
        # 0.9.225: agent forwarding (ssh -A). Off unless the profile asks for
        # it: a forwarded agent lets the far side use his keys.
        # 0.9.314: -Y (trusted) instead of -A when the profile asks for it; -Y
        # lets the far side also *load* keys into the agent, which -A refuses.
        parts += ["-Y" if p.get("agent_forward_trusted") else "-A"]
    for fw in (p.get("forwards") or "").split(","):
        fw = fw.strip()
        if not fw:
            continue
        if fw[:1] in ("R", "r") and fw[1:2] == " ":
            parts += ["-R", q(fw[2:].strip())]
        else:
            parts += ["-L", q(fw)]
    # 0.9.50: the language travels WITHOUT a remote command. 0.9.48/0.9.49
    # put an `export ZS_LANG=..; exec ...` on the remote and that changed how
    # sshd opened the session - the login looked refused on a real machine.
    # A plain `ssh host` (the 0.9.47 shape) is back, and the variable is
    # offered through SendEnv, which sshd applies only when its AcceptEnv
    # allows ZS_LANG. A server that does not allow it behaves exactly like
    # 0.9.47: nothing about the session changes.
    # 0.9.52: LC_MESSAGES is forwarded by every stock sshd (AcceptEnv LANG
    # LC_*), so it carries the language even where ZS_LANG is refused.
    parts += ["-o", "SendEnv=ZS_LANG", "-o", "SendEnv=LC_MESSAGES"]
    parts.append(q(normalize_ssh_host(p["host"])[0]))
    return " ".join(parts)

_LANG_SYNCED = set()
_LANG_PROFILES = {}          # what we synced, so a language switch can redo it


def _lang_sync_key(p):
    return (str(p.get("type", "ssh")), str(p.get("name") or ""),
            str(p.get("host") or ""), str(p.get("port") or "22"),
            str(p.get("user") or ""), str(p.get("jump") or ""))


def resync_remote_languages(lang):
    """0.9.52: a language switch re-runs the setup for every synced profile.

    zeroshell re-stats ~/.config/zeroshell/language before every popup, so an
    ssh tab that is already open follows as soon as the file lands - no
    restart, no reopen."""
    try:
        profiles = list(_LANG_PROFILES.values())
        _LANG_SYNCED.clear()
        for p in profiles:
            sync_remote_language(p, lang)
        return len(profiles)
    except Exception:
        return 0


# 0.9.212: options that belong to an interactive session only. The one-shot
# language write must not take them: -L/-R/-D bound the profile's forwarding
# ports on a connection that has no session, so the real tab then failed with
# "Address already in use", and a killed timeout left ssh holding the port.
_SESSION_ONLY = {"-L", "-R", "-D", "-X", "-Y", "-A", "-x", "-a"}


def build_lang_sync_command(p, lang):
    """The one-shot setup line: no TTY, nothing to answer, write and exit."""
    q = GLib.shell_quote
    parts = shlex.split(build_conn_command(p))
    host = parts[-1]
    keep = []
    skip = False
    for tok in parts[:-1]:
        if skip:
            skip = False
            continue
        if tok in _SESSION_ONLY:
            skip = True
            continue
        if tok.startswith("-oForwardX11") or tok.startswith("-oForwardAgent"):
            continue
        keep.append(tok)
    opts = ["-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", "ClearAllForwardings=yes"]
    remote = ("mkdir -p ~/.config/zeroshell && printf %%s %s > "
              "~/.config/zeroshell/language" % lang)
    # exec, so the caller's timeout kills ssh itself and never leaves a
    # connection running behind a dead /bin/sh
    return "exec " + " ".join(keep + opts + [host, q(remote)])


def sync_remote_language(p, lang):
    """0.9.51: write the remote user's own language file, once per profile.

    Runs a separate short connection in the background. Every failure is
    silent on purpose: the interactive session must open exactly as before,
    and the remote simply keeps its own default."""
    try:
        if str(p.get("type", "ssh")) != "ssh":
            return False
        key = _lang_sync_key(p)
        if key in _LANG_SYNCED:
            return False
        _LANG_SYNCED.add(key)
        _LANG_PROFILES[key] = dict(p)
        cmd = build_lang_sync_command(p, lang)

        def _run():
            try:
                subprocess.run(["/bin/sh", "-c", cmd],
                               stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               timeout=20, start_new_session=True)
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()
        return True
    except Exception:
        return False


_COLOR_RX = re.compile(r"^#?(?:([0-9a-fA-F]{6})|([0-9a-fA-F]{3}))$")


def hex_color(value):
    """A config colour as "#rrggbb", or None when the value is not a colour.

    Accepts "#rrggbb", "rrggbb" and "#rgb". Everything else is refused,
    including the truncated "rgb(246" that 0.9.70 wrote, so a bad value can
    never reach the theme code."""
    if not isinstance(value, str):
        return None
    m = _COLOR_RX.match(value.strip())
    if not m:
        return None
    six = m.group(1)
    if six:
        return "#" + six.lower()
    three = m.group(2)
    return "#" + "".join(ch * 2 for ch in three.lower())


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
    # 0.9.71: a colour override is "#rrggbb" or it is not a colour.
    # Anything else (0.9.70 stored "rgb(246") is dropped here, on every
    # load, so a config written by an older build heals itself instead of
    # feeding a broken value to the theme.
    for _k in list(ovr):
        _v = hex_color(ovr.get(_k))
        if _v is None:
            del ovr[_k]
        else:
            ovr[_k] = _v
    c["overrides"] = ovr
    return c

def _zt_rgb(value):
    """#rrggbb -> (r, g, b) floats 0..1, tolerant of short or bad values."""
    try:
        v = str(value).strip().lstrip("#")
        if len(v) == 3:
            v = "".join(ch * 2 for ch in v)
        if len(v) != 6:
            raise ValueError(v)
        return tuple(int(v[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return (0.5, 0.5, 0.5)


def _zt_lum(rgb):
    """Relative luminance with sRGB gamma removed, so contrast ratios mean
    what they mean on a screen and not a straight-line guess."""
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _zt_contrast(a, b):
    la, lb = _zt_lum(a), _zt_lum(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def selection_colors(pal):
    """(background, foreground) for a selected run, unmistakable on this palette.

    The block is taken from the theme's own selection colour and pushed toward
    the opposite of the terminal background until it stands 12:1 away from it,
    never settling below 4.5:1. The text inside then takes whichever of white
    or black reads best on the block, so it stays at full contrast. On a dark
    terminal that means a light block with dark text, the shape people already
    know; on a light terminal it means a dark block with light text."""
    bg = _zt_rgb(pal.get("bg") or "#000000")
    base = _zt_rgb(pal.get("sel") or pal.get("accent") or "#4a6fa5")
    dark_bg = _zt_lum(bg) < 0.5
    pole = (1.0, 1.0, 1.0) if dark_bg else (0.0, 0.0, 0.0)
    white, black = (1.0, 1.0, 1.0), (0.0, 0.0, 0.0)

    def readable(block):
        fg = white if _zt_contrast(block, white) >= _zt_contrast(block, black) else black
        return block, fg

    best = None
    for step in range(0, 21):
        f = step / 20.0
        cand = tuple(b + (t - b) * f for b, t in zip(base, pole))
        if _zt_contrast(bg, cand) >= 4.5:
            best = readable(cand)
            if _zt_contrast(bg, cand) >= 12.0:
                break
    if best is None:
        best = readable(pole)
    return best


def _set_selection_colors(term, pal):
    """Apply selection_colors to a Vte terminal. Silent on any failure."""
    try:
        import ctypes

        class _RGBA(ctypes.Structure):
            _fields_ = [("red", ctypes.c_double), ("green", ctypes.c_double),
                        ("blue", ctypes.c_double), ("alpha", ctypes.c_double)]

        sel, fg = selection_colors(pal)
        lib = ctypes.CDLL("libvte-2.91.so.0")
        lib.vte_terminal_set_color_highlight.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(_RGBA)]
        lib.vte_terminal_set_color_highlight_foreground.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(_RGBA)]
        handle = ctypes.c_void_p(hash(term))
        lib.vte_terminal_set_color_highlight(
            handle, ctypes.byref(_RGBA(sel[0], sel[1], sel[2], 1.0)))
        lib.vte_terminal_set_color_highlight_foreground(
            handle, ctypes.byref(_RGBA(fg[0], fg[1], fg[2], 1.0)))
        term._zt_sel = (sel, fg)
    except Exception:
        pass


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
        # 0.9.23: write the flag to EVERY config location we can. The shell
        # hooks used to read the primary copy first, so a stale primary that
        # could not be rewritten (root-owned dir after a sudo run) sent every
        # recorded command to an old log: Record looked like it did nothing.
        # 0.9.294: realpath, not abspath. The installed launcher is a symlink
        # (/usr/bin/zterminal -> ../lib/zterminal/zterminal.py), so abspath
        # gave /usr/bin/runbook_engine.py, a file that does not exist. The
        # shell hook then ran `python3 <missing> ... 2>/dev/null` and every
        # command was dropped without a word: Record said REC and captured
        # nothing (RUNBOOK-REC-1).
        _flag = "ZR_LOG=%s\nZR_PY=%s\n" % (
            self.log, os.path.join(os.path.dirname(os.path.realpath(__file__)),
                                   "runbook_engine.py"))
        self.flag_paths = []
        for _d in (CONF_DIR, FALLBACK_DIR):
            try:
                os.makedirs(_d, exist_ok=True)
                _fp = os.path.join(_d, "recording.env")
                with open(_fp, "w") as f:
                    f.write(_flag)
                self.flag_paths.append(_fp)
            except OSError:
                pass
        if not self.flag_paths:
            with open(conf_write_path("recording.env"), "w") as f:
                f.write(_flag)
        self._tui = {}
        self._ssh_cap = {}
        self._tui_timer = GLib.timeout_add(1000, self._poll_tui)

    def hook_problem(self):
        """Read the flag the way the shell hooks do (the NEWER copy wins) and
        return a plain reason when it does not point at this recording."""
        try:
            fl = [os.path.join(d, "recording.env") for d in (CONF_DIR, FALLBACK_DIR)]
            fl = [x for x in fl if os.path.exists(x)]
            if not fl:
                return "no recording.env could be written in %s or %s" % (CONF_DIR, FALLBACK_DIR)
            pick = max(fl, key=os.path.getmtime)
            if ("ZR_LOG=" + self.log) not in open(pick).read().split("\n"):
                return "the shell hook would read a stale %s" % pick
        except OSError as e:
            return str(e)
        return ""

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
        for _l, _cap in list(self._ssh_cap.items()):
            self._ssh_flush(_l, _cap)
        self._ssh_cap = {}
        for _d in (CONF_DIR, FALLBACK_DIR):
            try:
                os.unlink(os.path.join(_d, "recording.env"))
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
            return os.tcgetpgrp(leaf.ctl_fd())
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
        prog = os.path.basename(parts[0])
        # 0.9.37: a profile tab is "/bin/sh -c 'ssh ...'" and dash does not
        # exec the command, so the whole remote command sits in ONE argument
        # and the scan below never saw "ssh": a session opened from an SSH
        # profile recorded nothing (a typed ssh command was fine). Unwrap a
        # shell -c command string first.
        if prog in ("bash", "sh", "dash", "zsh"):
            for _i, _a in enumerate(parts[1:], 1):
                if _a == "-c" and _i + 1 < len(parts):
                    try:
                        _sub = shlex.split(parts[_i + 1])
                    except ValueError:
                        _sub = []
                    # a password profile prefixes VAR=val assignments
                    # (SSH_ASKPASS=... ssh ...); skip them like the scan
                    # below does
                    while _sub and "=" in _sub[0].split("/")[0]:
                        _sub = _sub[1:]
                    if _sub:
                        parts = _sub
                        prog = os.path.basename(parts[0])
                    break
                if _a.startswith("-") or "=" in _a.split("/")[0]:
                    continue
                break
        # 0.9.23: zssh is a bash SCRIPT that runs ssh as a child, so the
        # foreground process group leader is "/bin/bash /usr/lib/zeroshell/zssh
        # ..." and the recorder saw "bash": the zssh tab (remote zeroshell)
        # was never captured. Look through interpreters at the script name.
        if prog in ("bash", "sh", "dash", "zsh", "python3", "python", "env") \
                or prog.startswith("python3."):
            for a_ in parts[1:]:
                if a_.startswith("-") or "=" in a_.split("/")[0]:
                    continue
                scr = os.path.basename(a_)
                if scr.endswith(".py") and scr[:-3] in RB.TUI_PROGS:
                    scr = scr[:-3]  # 0.9.24: python3 zero.py (the zero launcher)
                if scr in ("zssh", "ssh", "mosh", "telnet", "sftp") \
                        or scr in RB.TUI_PROGS:
                    prog = scr
                    parts = parts[parts.index(a_):]
                break
        return prog, parts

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
        _cap = self._ssh_cap.pop(leaf, None)
        if _cap:
            self._ssh_flush(leaf, _cap, t_end)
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
        if name in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L",
                    "Alt_R", "Meta_L", "Meta_R", "Super_L", "Super_R",
                    "Caps_Lock", "ISO_Level3_Shift"):
            return  # 0.9.24: a bare modifier press is not a key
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
        _pend = cap.get("pending")
        if _pend and _pend["row"].get("type") == "tui" and name not in (
                "Shift_L", "Shift_R", "Control_L", "Control_R"):
            # keys typed inside a remote full-screen program are not a
            # command line: read the real line from the screen at Enter
            cap["uncertain"] = True
            cap["buf"], cap["pos"] = [], 0
            if name not in ("Return", "KP_Enter"):
                return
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
        self._ssh_flush(leaf, cap)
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
        now_t = _t.time()
        first = (cmd.split() or [""])[0]
        first = os.path.basename(first)
        row = {"t": now_t, "src": "keys", "cmd": RB.mask(cmd),
               "via": "ssh-screen", "tab": getattr(leaf, "tab_id", ""),
               "type": "remote", "host": RB.mask(cap.get("host", "")),
               "exit": "unknown"}
        if first in RB.TUI_PROGS and first not in ("less", "more", "man"):
            # a full-screen program inside ssh: a tui row, flagged remote
            row = {"type": "tui", "remote": True, "t": now_t, "end": now_t,
                   "dur": 0, "prog": first,
                   "argv": [RB.mask(a) for a in cmd.split()[1:] if not a.startswith("-")][:8],
                   "cwd": "", "tab": getattr(leaf, "tab_id", ""),
                   "host": RB.mask(cap.get("host", "")), "src": "keys",
                   "via": "ssh-screen"}
        cap["pending"] = {"row": row, "mark": getattr(leaf, "out_total", 0)}
        self.count += 1

    def _ssh_flush(self, leaf, cap, now_t=None):
        """Write the pending remote step with the output it produced. The
        output is the committed text since the command line was sent,
        minus the echoed command and the trailing prompt; no-echo
        (password) lines are dropped, everything else is masked."""
        import time as _t
        pend = cap.pop("pending", None) if cap else None
        if not pend:
            return
        row = pend["row"]
        now_t = now_t or _t.time()
        try:
            if row.get("type") == "tui":
                row["end"] = now_t
                row["dur"] = max(0, int(now_t - row["t"]))
            else:
                lines = self._remote_lines(leaf, row.get("cmd", ""))
                lines = [l for l in lines
                         if not self._SSH_SECRET_RX.search(l)]
                out = "\n".join(lines).strip("\n")
                if out:
                    row["output"] = RB.mask(out)[-3000:]
            with RB._private_open(self.log, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def _remote_lines(self, leaf, cmd):
        """Output lines of the command just run, read from the visible
        screen: everything between the line that echoes the command and
        the current (last) prompt line. [] when it cannot be located
        (scrolled off, screen unreadable): never guessed."""
        try:
            got = leaf.term.get_text()
            txt = got[0] if isinstance(got, tuple) else got
        except Exception:
            return []
        if not txt:
            return []
        lines = [l.rstrip() for l in txt.split("\n")]
        while lines and not lines[-1].strip():
            lines.pop()
        if len(lines) < 2:
            return []
        cmd = (cmd or "").strip()
        last = lines[:-1]
        for i in range(len(last) - 1, -1, -1):
            if last[i].strip().endswith(cmd):
                body = last[i + 1:]
                return body
        return []

    def _snap_text(self, raw):
        import re as _re
        rx = RunbookRecorder._ANSI_STRIP or _re.compile(
            r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-Z]|[\x00-\x08\x0b-\x1f]")
        return rx.sub("", raw.replace("\r\n", "\n").replace("\r", "\n"))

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
                # 0.9.37: ssh-like progs are NOT the shell either - a
                # profile tab's first foreground process IS the connection
                if not info or (info[0] not in RB.TUI_PROGS
                                and info[0] not in ("ssh", "zssh", "mosh",
                                                    "telnet", "sftp")):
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
                                       "uncertain": False, "echo": False,
                                       "host": RB._host_of(sess["argv"])}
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

CONF_RANGES = {"opacity": (0, 100), "bg_dim": (0, 100)}


def _conf_value_ok(key, value, default):
    """True when a saved config value is usable for its key.

    The type must match the default exactly (a bool is not an int here) and a
    numeric key must sit inside its range.
    """
    if type(value) is not type(default):
        return False
    rng = CONF_RANGES.get(key)
    if rng is not None and not (rng[0] <= value <= rng[1]):
        return False
    return True


def system_language():
    """0.9.241: the language the system is set to.

    A fresh profile used to open in English whatever the machine's locale was,
    which is the wrong first impression for an Arabic product. LC_ALL wins over
    LC_MESSAGES over LANG, and anything starting with "ar" is Arabic; every
    other value, including C and POSIX, is English.
    """
    v = ""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        try:
            val = os.environ.get(var)
        except Exception:
            val = None
        if val:
            v = val
            break
    if not v:
        try:
            import locale as _loc
            v = _loc.getlocale()[0] or ""
        except Exception:
            v = ""
    return "ar" if str(v).lower().startswith("ar") else "en"


def load_conf():
    try:
        with open(conf_read_path("config.json")) as f:
            c = json.load(f)
        # 0.9.241: no saved language means the profile is new, so follow the
        # system locale. A saved one is the user's own choice and stands.
        _saved_lang = c.get("language")
        for k, v in DEFAULT_CONF.items():
            # 0.9.170: a saved null is not a choice. A config written by a
            # build that did not have the key yet, or one the settings dialog
            # wrote empty, used to switch a feature off for good - zmodem was
            # off for anyone whose config.json said "zmodem": null.
            # 0.9.171: neither is a saved value of the wrong type or outside
            # its range. "opacity": "abc" used to reach set_opacity() and take
            # the window down; "zmodem": "no" stayed truthy and hid the bug.
            # Anything unusable falls back to the default for that key only.
            if k not in c or c[k] is None or not _conf_value_ok(k, c[k], v):
                c[k] = v
        if not _saved_lang:
            c["language"] = system_language()
        return migrate_conf(c)
    except Exception:
        c = dict(DEFAULT_CONF)
        c["language"] = system_language()
        return migrate_conf(c)

GNOME_TERM_SCHEMA = "org.gnome.desktop.default-applications.terminal"


def gnome_default_terminal_cmds():
    """argv lists that make zterminal the GNOME default terminal."""
    return [["gsettings", "set", GNOME_TERM_SCHEMA, "exec", "zterminal"],
            ["gsettings", "set", GNOME_TERM_SCHEMA, "exec-arg", "-e"]]


def x_terminal_emulator_is_zterminal():
    """True when the x-terminal-emulator alternative already resolves to zterminal."""
    try:
        return "zterminal" in os.path.realpath("/etc/alternatives/x-terminal-emulator")
    except Exception:
        return False


def set_gnome_default_terminal():
    import shutil as _sh, subprocess as _sp
    if not _sh.which("gsettings"):
        return False
    try:
        for a in gnome_default_terminal_cmds():
            if _sp.run(a, stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, timeout=10).returncode != 0:
                return False
        return True
    except Exception:
        return False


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
ZSH_ZDOT = os.environ.get("ZTERMINAL_ZSH_ZDOT", "/usr/share/zterminal/zsh-zdot")

# 0.9.165: the ZMODEM engine ships next to this file. A broken install must
# not stop the terminal from starting, so a failed import only disables it.
try:
    import zmodem as _zmodem
except Exception:                                     # noqa: BLE001
    _zmodem = None

# strings this feature adds to the chrome store (t() reads TEXT)
TEXT.update({
    'Receive ZMODEM files inside the terminal (applies to new tabs)':
        'استقبل ملفات ZMODEM جوه التيرمنال (بيطبق على التبويبات الجديدة)',
    'ZMODEM transfer': 'نقل ملف ZMODEM',
    'Waiting for the sender...': 'مستني الطرف التاني...',
    'Receiving %s (%s)': 'بيستقبل %s (%s)',
    'Saved to %s': 'اتحفظ في %s',
    'ZMODEM failed: %s': 'زموديم فشل: %s',
    'ZMODEM cancelled': 'زموديم اتلغى',
    # 0.9.192: where received ZMODEM files land is a setting now, not a
    # hardcoded ~/Downloads.
    'Folder for received ZMODEM files (empty: ~/Downloads)':
        'مجلد ملفات ZMODEM المستلمة (فاضي: ‎~/Downloads)',
    'Folder for received ZMODEM files': 'مجلد ملفات ZMODEM المستلمة',
    'Choose folder': 'اختار مجلد',
    'Key (after the prefix)': 'المفتاح (بعد البادئة)',
    'What it does': 'بيعمل إيه',
    # 0.9.195: named shell profiles (Tabby parity)
    'Shell profiles': 'بروفايلات الشل',
    'New profile': 'بروفايل جديد',
    'Name': 'الاسم',
    'Command (e.g. bash --norc)': 'الأمر (مثال: bash --norc)',
    'Add profile': 'أضف بروفايل',
    'Delete': 'امسح',
    'No profiles yet': 'مفيش بروفايلات لسه',
    'A profile needs a name and a command': 'البروفايل محتاج اسم وأمر',
    'There is already a profile with this name': 'فيه بروفايل بالاسم ده بالفعل',
    'Profile added: %s': 'البروفايل اتضاف: %s',
    'Profile deleted: %s': 'البروفايل اتمسح: %s',
    'New tab with profile': 'تبويب جديد ببروفايل',
    'Choose': 'اختار',
    'ZMODEM files go to ~/Downloads': 'ملفات ZMODEM بتروح على ‎~/Downloads',
    'ZMODEM files go to %s': 'ملفات ZMODEM بتروح على %s',
    'No such folder: %s - transfers fall back to ~/Downloads':
        'المجلد ده مش موجود: %s — النقل هيرجع لـ‎~/Downloads',
    'Cancel': 'إلغاء',
    'Close': 'إغلاق',
})

def pick_shell(conf):
    if conf.get("shell") and os.path.exists(conf["shell"]):
        return conf["shell"]
    # 0.9.316: zeroshell 1.21.x ships both names: /usr/lib/zeroshell/zeroshell
    # is a launcher that puts the bundled prompt_toolkit (ptk/) on PYTHONPATH,
    # and zeroshell.py is the script itself. Only the .py name was asked for
    # here, so the tab ran the script straight and zeroshell came up in
    # emergency basic mode: "the line editor (prompt_toolkit) is not
    # installed", no colours, no arrow keys. Ask for the launcher first, then
    # the older names, then $SHELL.
    for cand in ("/usr/lib/zeroshell/zeroshell",
                 "/usr/lib/zeroshell/zeroshell.py",
                 "/usr/bin/zeroshell"):
        if os.path.exists(cand):
            return cand
    return os.environ.get("SHELL") or "/bin/bash"


# ---------------------------------------------------------------------------
# 0.9.27 (opt-in): OSC 9;4 progress reports.
#
# VTE 0.68 neither understands OSC 9;4 nor lets an application see the byte
# stream it parses. When "Terminal progress reports" is on, the pane is
# spawned on a pty of our own and VTE is handed a second, private pty
# (Vte.Pty.new_foreign_sync). Bytes travel child -> us -> VTE and keystrokes
# VTE -> us -> child, so the parser still sees every byte in order; the only
# thing we take out is the OSC 9;4 report itself, which becomes a thin bar
# above the terminal. With the setting off nothing in this block runs.
class _ZPreReader(object):
    """Feeds the zmodem engine the bytes already read from the pty, then the
    fd itself. No fileno() on purpose: the engine then uses read() instead of
    os.read(), which is what lets the pre-buffer come first."""

    def __init__(self, fd, pre=b""):
        self.fd = fd
        self.pre = pre

    def fileno(self):
        return self.fd

    def pending(self):
        return bool(self.pre)

    def read(self, n=4096):
        if self.pre:
            out, self.pre = self.pre[:n], self.pre[n:]
            return out
        out = os.read(self.fd, min(n or 4096, 65536))
        return out


class _ZWriter(object):
    """Writes the engine's answers straight to the child's pty."""

    def __init__(self, fd):
        self.fd = fd

    def write(self, data):
        while data:
            data = data[os.write(self.fd, data):]

    def flush(self):
        pass


class Osc94Tap:
    MARK = b"\x1b]9;4;"
    RX = re.compile(rb"\x1b\]9;4;(\d+)(?:;(\d*))?(?:\x07|\x1b\\)")
    # row 100: CSI ? 2031 h / l - a program subscribing to light/dark reports
    SUB_RX = re.compile(rb"\x1b\[\?2031([hl])")
    MAXBUF = 4096

    def __init__(self, leaf):
        self.leaf = leaf
        self.mb = self.sb = self.ma = None
        self.pid = None
        self.buf = b""
        self.watches = []
        self.closed = False
        self.bidi = None
        self._bidi_timer = 0
        self.zmodem_active = False
        self.zmodem_done = False
        self.subscribed = False      # row 100: the program asked for 2031
        self.sub_tail = b""

    # -- setup ------------------------------------------------------------
    def start(self, cmd, env):
        leaf = self.leaf
        self.mb, self.sb = _zpty.openpty()
        _zpty_raw(self.sb)
        leaf.term.set_pty(Vte.Pty.new_foreign_sync(self.mb))
        pid, ma = _zpty.fork()
        if pid == 0:                                # child
            # The child's pty keeps the kernel defaults, exactly like a
            # VTE-spawned pane: the shell and readline set their own modes,
            # and OPOST/ONLCR must stay on or every LF would lose its CR.
            try:
                os.chdir(os.path.expanduser("~"))
            except Exception:
                pass
            for item in (env or []):
                k, _, v = str(item).partition("=")
                if k:
                    os.environ[k] = v
            try:
                os.execvp(cmd[0], cmd)
            except Exception:
                os._exit(127)
        self.pid = pid
        self.ma = ma
        self.watches = [
            GLib.io_add_watch(ma, GLib.PRIORITY_DEFAULT,
                              GLib.IO_IN | GLib.IO_HUP, self._out),
            GLib.io_add_watch(self.sb, GLib.PRIORITY_DEFAULT,
                              GLib.IO_IN | GLib.IO_HUP, self._in),
        ]
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, self._dead)
        leaf.term.connect("size-allocate", lambda *a: self.sync_size())
        try:
            leaf.term.connect("char-size-changed", lambda *a: self.sync_size())
        except Exception:
            pass
        self.sync_size()

    def stop(self):
        self.closed = True
        for w in self.watches:
            try:
                GLib.source_remove(w)
            except Exception:
                pass
        self.watches = []
        for fd in (self.ma, self.sb, self.mb):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        self.ma = self.sb = self.mb = None

    # -- geometry ---------------------------------------------------------
    def sync_size(self):
        if self.ma is None or self.sb is None or self.pid is None:
            return False
        try:
            ws = _zfcntl.ioctl(self.sb, _ztermios.TIOCGWINSZ, b"\0" * 8)
            if ws and ws != b"\0" * 8:
                _zfcntl.ioctl(self.ma, _ztermios.TIOCSWINSZ, ws)
                os.kill(self.pid, _zsignal.SIGWINCH)
        except Exception:
            pass
        return False

    # -- stream -----------------------------------------------------------
    def _out(self, fd, cond):
        try:
            data = os.read(fd, 65536)
        except OSError:
            return False
        if not data:
            return False
        keep = self._scan(data)
        if keep:
            if self._zmodem_take(keep):
                return True
        if keep and self.bidi is not None:
            try:
                keep = self.bidi.feed(keep)
                if self.bidi.tail and not self._bidi_timer:
                    self._bidi_timer = GLib.timeout_add(60, self._bidi_flush)
            except Exception:
                log_crash_line("bidi shim failed on this chunk")
        if keep:
            try:
                os.write(self.sb, keep)
            except OSError:
                return False
        return True

    def _scan_2031(self, data):
        """Row 100: notice a program asking for light/dark reports.

        The request is CSI ? 2031 h in the child's own output, so this tap is
        the only part of the app that can see it. On subscribe the program
        gets the current scheme at once (that is what makes the report useful
        to a program that starts late), and every later change goes through
        notify_scheme. The request is 9 bytes and can straddle two reads, so a
        short tail is carried."""
        b = self.sub_tail + data
        for m in self.SUB_RX.finditer(b):
            if m.group(1) == b"h":
                self.subscribed = True
                self.send_scheme()
            else:
                self.subscribed = False
        self.sub_tail = b[-8:]

    def send_scheme(self):
        """Row 100: report the current light/dark scheme to the child.

        It goes to the master side (self.ma), the same fd _in uses for what
        the user types: a write on the slave reaches the terminal, not the
        program, which is why the first run of this test read nothing."""
        if self.ma is None:
            return False
        app = getattr(self.leaf, "app", None)
        conf = getattr(app, "conf", None)
        if conf is None:
            return False
        try:
            os.write(self.ma, scheme_notify_bytes(conf))
            return True
        except OSError:
            return False

    def _scan(self, data):
        """Strip OSC 9;4 reports, hand the state to the leaf, return the rest."""
        self._scan_2031(data)
        self.buf += data
        out = bytearray()
        b = self.buf
        i = 0
        while True:
            j = b.find(self.MARK, i)
            if j < 0:
                out += b[i:]
                i = len(b)
                break
            out += b[i:j]
            m = self.RX.match(b, j)
            if m:
                try:
                    st = int(m.group(1))
                    val = int(m.group(2)) if m.group(2) else 0
                    self.leaf._osc94(st, val)
                except Exception:
                    pass
                i = m.end()
                continue
            tail = b[j:]
            if len(tail) < 32 and b"\x07" not in tail and b"\x1b\\" not in tail:
                i = j
                break
            out += b[j:j + 1]
            i = j + 1
        if len(b) - i > self.MAXBUF:                # never grow without bound
            out += b[i:]
            i = len(b)
        self.buf = b[i:]
        return bytes(out)

    # -- zmodem ----------------------------------------------------------
    ZMARK = b"**\x18"

    def _zmodem_take(self, keep):
        """Start a transfer if this chunk opens one. Returns True when the
        bytes were consumed by the engine instead of the screen."""
        if self.zmodem_active or self.zmodem_done or _zmodem is None:
            return False
        try:
            if not self.leaf.app.conf.get("zmodem", True):
                return False
        except Exception:
            return False
        i = keep.find(self.ZMARK)
        if i < 0:
            return False
        # 0.9.169: a chunk can end in the middle of the "**\x18" marker, so the
        # stray "*" was reaching the screen. Anything from the last "*" before
        # the marker is part of the header and is dropped with it.
        if i and keep[i - 1:i] == b"*":
            i -= 1
        if i:
            try:
                os.write(self.sb, keep[:i])
            except OSError:
                return False
        self._zmodem_start(keep[i:], sending=False)
        return True

    def _zmodem_send_file(self, path):
        """Start an outgoing transfer from the app menu (0.9.169).

        The engine speaks first (ZRQINIT) and the program in the tab answers
        with ZRINIT - that is how rz on the far side behaves.
        """
        if self.zmodem_active or _zmodem is None:
            return False
        self._zmodem_start(b"", sending=True, path=path)
        return False

    def _zmodem_start(self, pre, sending=False, path=None):
        """Hand the child's stream to the engine in a worker thread.

        The ma watch is removed for the duration so exactly one reader owns
        the fd; keystrokes keep flowing through _in untouched.
        """
        self.zmodem_active = True
        self._zmodem_mode = "send" if sending else "recv"
        try:
            self.leaf._zmodem_mode = self._zmodem_mode
        except Exception:
            pass
        for w in self.watches:
            try:
                GLib.source_remove(w)
            except Exception:
                pass
        self.watches = []
        self._zmodem_pre = pre
        # 0.9.167: the tty must stop echoing for the transfer. With ECHO on,
        # every answer we write is echoed straight back and the engine reads
        # its own frames inside the incoming blocks - the transfer died at
        # block 24 with a CRC error until this was set. The modes are put back
        # exactly as they were when the transfer ends.
        self._zmodem_tios = None
        try:
            self._zmodem_tios = _ztermios.tcgetattr(self.ma)
            raw = list(self._zmodem_tios)
            raw[3] = raw[3] & ~(_ztermios.ECHO | _ztermios.ECHOE |
                                _ztermios.ECHOK | _ztermios.ICANON)
            raw[1] = raw[1] & ~_ztermios.OPOST
            raw[0] = raw[0] & ~(_ztermios.ICRNL | _ztermios.IXON |
                                _ztermios.ISTRIP | _ztermios.INLCR)
            _ztermios.tcsetattr(self.ma, _ztermios.TCSANOW, raw)
        except Exception:
            self._zmodem_tios = None
        if sending:
            # the dialog and its first line are set from the main thread, so a
            # worker never has to touch GTK before the transfer starts
            _n = os.path.basename(path or "")
            try:
                _sz = os.path.getsize(path or "")
            except OSError:
                _sz = 0

            def _open_then_show(n=_n, sz=_sz):
                self.leaf._zmodem_dialog_open()
                self.leaf._zmodem_started(n, sz)
                return False
            GLib.idle_add(_open_then_show)
        else:
            GLib.idle_add(self.leaf._zmodem_dialog_open)

        import threading

        def prog(done, total):
            if getattr(self.leaf, "_zcancel", False):
                raise _zmodem.ZmodemError("cancelled")
            GLib.idle_add(self.leaf._zmodem_progress, done, total)

        def work():
            if sending:
                src = path
                try:
                    _zmodem.send(_ZPreReader(self.ma, self._zmodem_pre),
                                 _ZWriter(self.ma), src, timeout=180,
                                 progress=prog)
                    GLib.idle_add(self.leaf._zmodem_done,
                                  os.path.basename(src or ""), None)
                except Exception as exc:              # noqa: BLE001
                    GLib.idle_add(self.leaf._zmodem_done, None, str(exc))
                finally:
                    self.zmodem_active = False
                    GLib.idle_add(self._zmodem_resume)
                return
            save_dir = self.leaf._zmodem_save_dir()
            try:
                got_path = _zmodem.receive(
                    _ZPreReader(self.ma, self._zmodem_pre), _ZWriter(self.ma),
                    save_dir, timeout=180, progress=prog,
                    on_start=lambda n, sz: GLib.idle_add(
                        self.leaf._zmodem_started, n, sz))
                GLib.idle_add(self.leaf._zmodem_done, got_path, None)
            except Exception as exc:                  # noqa: BLE001
                GLib.idle_add(self.leaf._zmodem_done, None, str(exc))
            finally:
                self.zmodem_active = False
                GLib.idle_add(self._zmodem_resume)

        threading.Thread(target=work, daemon=True).start()

    def _zmodem_resume(self):
        """Give the fd back to the normal relay after a transfer."""
        if getattr(self, "_zmodem_tios", None) is not None:
            try:
                # 0.9.171: TCSAFLUSH, not TCSANOW. Anything still queued for
                # the shell - our own ZRQINIT when the far side never answered
                # - is discarded instead of being read back and echoed as
                # "**0000" on the prompt.
                _ztermios.tcsetattr(self.ma, _ztermios.TCSAFLUSH,
                                    self._zmodem_tios)
            except Exception:
                pass
            self._zmodem_tios = None
        if self.closed or self.ma is None or self.sb is None:
            return False
        self.watches = [
            GLib.io_add_watch(self.ma, GLib.PRIORITY_DEFAULT,
                              GLib.IO_IN | GLib.IO_HUP, self._out),
            GLib.io_add_watch(self.sb, GLib.PRIORITY_DEFAULT,
                              GLib.IO_IN | GLib.IO_HUP, self._in),
        ]
        self.zmodem_done = True      # one transfer per pane run; a new tab
        return False                 # starts clean, and it keeps the shell's
                                     # own prompt output from re-triggering

    def _in(self, fd, cond):
        try:
            data = os.read(fd, 65536)
        except OSError:
            return False
        # 0.9.171: a keystroke means the user is driving the shell again, so a
        # new transfer may start. The latch stays on for the shell's own
        # output (which is what used to re-trigger a finished transfer), but a
        # failed or cancelled attempt no longer needs a brand new tab.
        if data:
            self.zmodem_done = False
        if not data:
            return False
        try:
            os.write(self.ma, data)
        except OSError:
            return False
        return True

    def _bidi_flush(self):
        self._bidi_timer = 0
        if self.bidi is None or self.closed:
            return False
        try:
            tail = self.bidi.flush()
            if tail:
                os.write(self.sb, tail)
        except Exception:
            pass
        return False

    def _dead(self, pid, status):
        if not self.closed:
            try:
                self.leaf._dead(self.leaf.term, status)
            except Exception:
                pass
        self.stop()
        return False


def _zpty_raw(fd):
    """Same raw settings a terminal pty needs (VTE does this in child_setup)."""
    attrs = _ztermios.tcgetattr(fd)
    attrs[0] = 0
    attrs[1] = 0
    attrs[2] = _ztermios.CS8 | _ztermios.CREAD | _ztermios.CLOCAL
    attrs[3] = 0
    attrs[6][_ztermios.VMIN] = 1
    attrs[6][_ztermios.VTIME] = 0
    _ztermios.tcsetattr(fd, _ztermios.TCSANOW, attrs)


class TermLeaf(Gtk.Box):
    """One VTE terminal; optional background image drawn via CSS underneath."""

    # 0.9.61: a restore sets this while it builds the split tree, so no pane
    # starts a shell until the dividers are where they were saved.
    DEFER_SPAWN = False
    def __init__(self, app, argv=None, term_type=None):
        super().__init__()
        self.app = app
        self.argv = argv
        # 0.9.214: the terminal type this pane reports to its child. It has to
        # be set before the spawn below, or the child starts with the default.
        self.term_type = term_type
        self.tab_id = app.next_tab_id() if hasattr(app, "next_tab_id") else ""
        self._clip_path = os.path.join(
            tempfile.gettempdir(),
            "zterm-clip-%d-%s" % (os.getuid(),
                                  self.tab_id or ("%x" % id(self))))
        self._clip_seen = None
        self._clip_mon = None
        try:
            open(self._clip_path, "w").close()
            self._clip_mon = Gio.File.new_for_path(
                self._clip_path).monitor_file(Gio.FileMonitorFlags.NONE, None)
            self._clip_mon.connect("changed", self._clip_file_changed)
        except Exception as e:
            log_crash_line("clip monitor setup: %r" % (e,))
        self.shell_pgid = None
        self.css = Gtk.CssProvider()
        self.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.term = Vte.Terminal()
        try:
            _vis = self.get_screen().get_rgba_visual()
            if _vis is not None:
                self.term.set_visual(_vis)
        except Exception:
            pass
        self._bg_pb = None
        self.term.connect("draw", self._draw_bg)
        self.term.set_scrollback_lines(10000)
        self.term.set_mouse_autohide(True)
        # 0.9.96: Tabby-style copy on select (off unless switched on)
        self.term.connect("button-release-event", self._copy_on_select)
        # 0.9.101: a bell in a tab you are not looking at marks that tab
        self.term.connect("bell", self._on_bell)
        # 0.9.39: bidi in the grid. VTE shapes and reorders the display line
        # itself; the buffer keeps the bytes as typed, so copy still returns
        # the original text and the cursor stays in logical position.
        # 0.9.39: bidi in the grid. VTE shapes and reorders the display line
        # itself; the buffer keeps the bytes as typed, so copy returns the
        # original text and the cursor stays in logical position. The method
        # and the property are both tried, and the state is read back so a
        # silent failure cannot look like a fix.
        self.bidi_active = None
        try:
            if hasattr(self.term, "set_enable_bidi"):
                self.term.set_enable_bidi(True)
                self.bidi_active = bool(self.term.get_enable_bidi())
            else:
                self.term.set_property("enable-bidi", True)
                self.bidi_active = bool(self.term.get_property("enable-bidi"))
        except Exception as _e:
            self.bidi_active = "error: %r" % (_e,)
        self.pack_start(self.term, True, True, 0)
        self.dead = False
        self.dead_status = None
        self._tap = None
        self.pbar = None
        self.term.connect("child-exited", self._dead)
        self.out_buf = ""
        self.out_total = 0     # 0.9.24: chars ever committed (remote output offsets)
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
        # 0.9.173: paths and bare IPs get the same pointer + Ctrl+click
        for attr, pat in (("path_tag", PATH_RX), ("ip_tag", IP_RX)):
            try:
                _r = Vte.Regex.new_for_match(pat, len(pat.encode()),
                                             0x00080000 | 0x40000000 | 0x00000400)
                _t = self.term.match_add_regex(_r, 0)
                self.term.match_set_cursor_name(_t, "pointer")
                setattr(self, attr, _t)
            except Exception:
                setattr(self, attr, None)
        self.term.connect("button-press-event", self._click)
        self.term.connect("key-press-event", self._key_press)
        self.term.show()
        if TermLeaf.DEFER_SPAWN:
            self._spawn_deferred = True
        else:
            self.spawn()
        self.apply_conf()
        self.term.connect("notify::has-focus", lambda *a: app.on_focus(self))
        self._sel_all = False      # 0.9.38: last select-all was ours

    def spawn(self):
        self._spawn_t = time.time()
        if self.argv:
            cmd = self.argv
        else:
            sh = pick_shell(self.app.conf)
            if sh.endswith("bash") and os.path.exists(BASHRC):
                cmd = [sh, "--rcfile", BASHRC]
            else:
                cmd = [sh]
            # 0.9.231: Debian ships no drop-in folder for zsh, so the only way
            # to add a hook without editing a file the zsh package owns is our
            # own ZDOTDIR. It sources the user's real zshenv/zshrc first.
            if os.path.basename(sh) == "zsh" and os.path.isdir(ZSH_ZDOT):
                self._zsh_env = ["ZDOTDIR=" + ZSH_ZDOT,
                                 "ZT_REAL_ZDOTDIR=" +
                                 (os.environ.get("ZDOTDIR")
                                  or os.path.expanduser("~"))]
        self.shell_cmd = " ".join(cmd)
        self.via_hook = bool(
            self.shell_cmd.endswith("--rcfile " + BASHRC)
            or (" bash --rcfile " in " " + self.shell_cmd + " ")
            or ("zeroshell" in self.shell_cmd))   # zeroshell >= 1.20.6 hook
        env = ["TERM=" + (self.term_type or "xterm-256color"),
               "COLORTERM=truecolor",
               "ZTERM_CLIP_FILE=" + self._clip_path,
               # 0.9.44: the shell's completion descriptions follow the
               # interface language, not zeroshell's own default
               "ZS_LANG=" + ("ar" if self.app.conf.get("language", "en") == "ar" else "en"),
               # 0.9.52: the locale travels over ssh by default; zeroshell
               # 1.21.48 reads it as its language hint
               "LC_MESSAGES=" + ("ar_EG.UTF-8" if self.app.conf.get("language", "en") == "ar"
                                 else "en_US.UTF-8")]
        if self.tab_id:
            env += ["ZTERM_TAB_ID=" + self.tab_id]
        if self.app.conf.get("notify_long_cmd", True):
            env += ["ZTERM_NOTIFY=1",
                    "ZTERM_NOTIFY_AFTER=%d" % int(self.app.conf.get("notify_after", 10))]
        if getattr(self, "_zsh_env", None):
            env += self._zsh_env
        self._spawned = False
        self._pending_feed = []
        if self._tap is not None:
            self._tap.stop()
            self._tap = None
        # 0.9.165: the zmodem engine needs the same byte tap, so it turns the
        # relay on as well. Turning the setting off restores the plain VTE
        # spawn path exactly as it was.
        _want_tap = (bool(self.app.conf.get("progress_osc94"))
                     or bool(self.app.conf.get("zmodem", True)))
        if not _want_tap:
            try:
                _want_tap = self.app.conf.get("language", "en") == "ar"
            except Exception:
                _want_tap = False
        if (_want_tap
                and _zpty is not None and not self.dead):
            try:
                self._start_tap(cmd, env)
                self._spawned = True
                if self.shell_pgid is None:
                    GLib.timeout_add(600, self._grab_shell_pgid)
                return
            except Exception:
                log_crash_line("progress tap failed; using the normal spawn path")
                self._tap = None
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, os.path.expanduser("~"),
                              cmd, env, GLib.SpawnFlags.DEFAULT, None, None, -1,
                              None, self._on_spawn, None)

    def _start_tap(self, cmd, env):
        self._tap = Osc94Tap(self)
        # 0.9.89: the display shim is gone. VTE shapes Arabic on its own, the
        # shim only right-aligned the row and left screen != clipboard.
        self._tap.bidi = None
        if self.pbar is None:
            self.set_orientation(Gtk.Orientation.VERTICAL)
            # The bar keeps its 4px of height for the whole life of the
            # pane (opacity 0 while idle): showing it must never resize the
            # terminal, or the shell's redraw lands in the wrong place.
            self.pbar = Gtk.ProgressBar()
            self.pbar.set_size_request(-1, 4)
            self.pbar.set_valign(Gtk.Align.START)
            self.pbar.set_opacity(0.0)
            self.pack_start(self.pbar, False, False, 0)
            self.reorder_child(self.pbar, 0)
            self.pbar.show()
        self._tap.start(cmd, env)

    # -- zmodem dialog ----------------------------------------------------
    def _zmodem_dialog_open(self):
        if getattr(self, "_zdlg", None) is not None:
            return False
        self._zcancel = False
        d = Gtk.Dialog(title=t(self.app, "ZMODEM transfer"),
                       transient_for=self.get_toplevel())
        # 0.9.191: this was the only dialog in the app that skipped zt_skin, so
        # it kept the GTK default (light) frame and body inside a dark theme.
        # Every other dialog subclasses ZtDialog or calls zt_skin itself.
        zt_skin(d)
        d.set_default_size(440, -1)
        d.add_button(t(self.app, "Cancel"), Gtk.ResponseType.CANCEL)
        box = d.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)
        wait_key = ("Waiting for the receiver..."
                    if getattr(self, "_zmodem_mode", "recv") == "send"
                    else "Waiting for the sender...")
        lab = Gtk.Label(label=t(self.app, wait_key), xalign=0)
        lab.set_line_wrap(True)
        lab.set_max_width_chars(52)
        pb = Gtk.ProgressBar()
        pb.set_show_text(True)
        box.add(lab)
        box.add(pb)
        self._zdlg, self._zlab, self._zpb = d, lab, pb
        self._zclose_added = False
        d.connect("response", self._zmodem_cancel)
        d.show_all()
        return False

    def _zmodem_cancel(self, dlg, resp):
        if resp == Gtk.ResponseType.CANCEL:
            self._zcancel = True
        dlg.hide()
        return False

    def _zmodem_started(self, name, size):
        if getattr(self, "_zlab", None) is None:
            return False
        key = ("Sending %s (%s)"
               if getattr(self, "_zmodem_mode", "recv") == "send"
               else "Receiving %s (%s)")
        self._zlab.set_text(t(self.app, key)
                            % (name, "%d bytes" % size if size else ""))
        return False

    def _zmodem_progress(self, done, total):
        if getattr(self, "_zpb", None) is None:
            return False
        self._zpb.set_fraction(min(1.0, (done / float(total)) if total else 0.0))
        self._zpb.set_text("%d / %d" % (done, total) if total else str(done))
        return False

    def _zmodem_save_dir(self):
        # 0.9.192: the receive folder used to be ~/Downloads with a silent
        # fallback to ~, so a user who wanted transfers somewhere else had no
        # say. conf["zmodem_dir"] wins when it names a folder that exists;
        # anything else falls back to the old behaviour instead of failing a
        # transfer.
        try:
            want = str(self.app.conf.get("zmodem_dir") or "").strip()
        except Exception:
            want = ""
        if want:
            p = os.path.expanduser(os.path.expandvars(want))
            if os.path.isdir(p):
                return p
        d = os.path.expanduser("~/Downloads")
        return d if os.path.isdir(d) else os.path.expanduser("~")

    def _zmodem_done(self, path, err):
        if getattr(self, "_zlab", None) is None:
            return False
        if err:
            if err == "cancelled":
                self._zlab.set_text(t(self.app, "ZMODEM cancelled"))
            else:
                self._zlab.set_text(t(self.app, "ZMODEM failed: %s") % err)
        else:
            key = ("Sent %s" if getattr(self, "_zmodem_mode", "recv") == "send"
                   else "Saved to %s")
            self._zlab.set_text(t(self.app, key) % path)
            self._zpb.set_fraction(1.0)
        # 0.9.171: the dialog is reused for every transfer in a pane, so a
        # Close button added on each completion piled up (Cancel/Close/Close).
        # Add it once per dialog, and let _zmodem_dialog_open reset the flag
        # when the dialog is rebuilt.
        if not getattr(self, "_zclose_added", False):
            try:
                self._zdlg.add_button(t(self.app, "Close"),
                                      Gtk.ResponseType.CLOSE)
                self._zclose_added = True
            except Exception:
                pass
        return False

    def _osc94(self, state, val):
        if self.pbar is None:
            return
        try:
            if state == 0:
                self.pbar.set_fraction(0.0)
                self.pbar.set_opacity(0.0)
            elif state == 1:
                self.pbar.set_fraction(max(0, min(100, val)) / 100.0)
                self.pbar.set_tooltip_text(_tt(self.pbar, "%d%%" % val))
                self.pbar.set_opacity(1.0)
            elif state == 2:
                self.pbar.set_fraction(1.0)
                self.pbar.set_tooltip_text(_tt(self.pbar, "error"))
                self.pbar.set_opacity(1.0)
            elif state == 3:
                self.pbar.pulse()
                self.pbar.set_tooltip_text(_tt(self.pbar, "working"))
                self.pbar.set_opacity(1.0)
        except Exception:
            pass

    def ctl_fd(self):
        """The fd whose terminal session belongs to the shell in this pane."""
        if self._tap is not None and self._tap.ma is not None:
            return self._tap.ma
        return self.term.get_pty().get_fd()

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
        except Exception as e:
            log_crash_line("clipboard read failed: %r" % (e,))
            self.app.flash(tr(self.app, "clip_err"))
            return
        if not txt:
            self.app.flash(tr(self.app, "clip_empty"))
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
            text=ar_num(self.app, loc(
                self.app, "Paste %d lines?", "تلزق %d سطر؟") % len(lines)))
        zt_skin(d)
        d.format_secondary_text(loc(
            self.app,
            "The clipboard holds more than one line - every line runs as "
            "its own command in the shell. First line: ",
            "الحافظة فيها أكتر من سطر، وكل سطر بيتنفّذ لوحده في الشل. "
            "أول سطر: ") + (lines[0][:80] if lines else ""))
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"),
                      Gtk.ResponseType.CANCEL,
                      loc(self.app, "Paste", "الزق"), Gtk.ResponseType.OK)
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
        try:
            sb = getattr(self.app, "searchbar", None)
            if (sb is not None and sb.get_visible()
                    and event.keyval == Gdk.KEY_Escape):
                sb.close()
                return True
        except Exception:
            pass
        if self.dead and event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter,
                                          Gdk.KEY_ISO_Enter):
            self.restart()
            return True
        try:
            # Gdk.EventKey has no .keycode in this PyGObject; reading it
            # raised AttributeError on every key press, and the bare except
            # below turned that into "the chord never fires"
            if self.app._chord_key(term, event.keyval,
                                   getattr(event, "hardware_keycode", 0),
                                   event.state):
                return True
        except Exception:
            # a bare pass here hid a total chord failure for two releases
            try:
                log_crash_line("chord key handler failed")
            except Exception:
                pass
        if ((_QUAKE or getattr(self.app, "_quake", False))
                and event.keyval == Gdk.KEY_Escape):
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
        """0.9.38: Ctrl+Shift+A selects the WHOLE terminal (viewport +
        scrollback) app-side. Ctrl+Shift+C with a terminal selection makes
        the APP write the clipboard (no OSC52 dependency, read-back
        verified); with no selection it forwards CSI-u 99;6u and pulls the
        line editor's text over the ZTERM_CLIP_FILE channel. Ctrl+Shift+V
        pastes (bracketed paste when the app enabled it - works over ssh,
        it is just pty bytes). A copy with nothing to copy says so."""
        st = event.state
        if (st & Gdk.ModifierType.CONTROL_MASK) and \
                (st & Gdk.ModifierType.SHIFT_MASK):
            kv = event.keyval
            if kv in (Gdk.KEY_C, Gdk.KEY_c):
                # 0.9.320: our own Ctrl+Shift+A is a selection too. libvte can
                # report get_has_selection() False right after it, and a line of
                # output clears both the widget selection and _sel_all - so the
                # intent flag is consulted before falling back to the line
                # editor, which is what said "Nothing to copy".
                if term.get_has_selection() or getattr(self, "_sel_all", False):
                    self._copy_term_selection()
                else:
                    self._copy_from_shell()
                return True
            if kv in (Gdk.KEY_V, Gdk.KEY_v):
                self._paste_guard()
                return True
            if kv in (Gdk.KEY_A, Gdk.KEY_a):
                # VTE select_all() only marks the visible viewport on older
                # libvte (proven: VTE 0.68 marks ~1 screen, PRIMARY holds
                # just that slice). We still show it, but remember the
                # intent: Ctrl+Shift+C after OUR select-all copies the WHOLE
                # buffer (scrollback included) app-side via get_text.
                term.select_all()
                self._sel_all = True
                return True
        # 0.9.178: every other Ctrl+Shift+<key> stops here instead of falling
        # through to VTE, which handed it to the shell as Ctrl+<key>.
        # Ctrl+Shift+D arrived as Ctrl+D (EOF), the shell exited, and with the
        # last tab gone the whole app quit. The app's own Ctrl+Shift shortcuts
        # are window accelerators and fire before this handler, so they still
        # work; nothing that gets this far has an action of its own.
        if ((event.state & Gdk.ModifierType.CONTROL_MASK)
                and (event.state & Gdk.ModifierType.SHIFT_MASK)):
            _ch = chr(event.keyval) if 0 < event.keyval < 0x110000 else ""
            if len(_ch) == 1 and _ch.isprintable():
                return True
        return False

    def _whole_buffer_text(self):
        # Whole terminal, scrollback included. VTE 0.68 empirics from the
        # Xvfb rig: get_text() returns only the visible screen, and
        # get_text_range rows are ABSOLUTE ring rows (row 0 = oldest); a
        # huge end_row is clamped safely and blank rows pad both ends.
        # Newer VTE documents get_text() as the whole buffer. So read BOTH
        # and keep the longer after normalizing; version-independent.
        term = self.term
        cands = []
        # 0.9.320: on libvte 0.76 (measured on the shipped package) get_text()
        # and get_text_range() are deprecated and BOTH return None - they assert
        # with a NULL attributes array. _whole_buffer_text() therefore came back
        # empty and Ctrl+Shift+A then Ctrl+Shift+C said "Nothing to copy" with a
        # full screen in front of the user (COPY-AFTER-SELECTALL-1). The format
        # API is the supported read; the old pair stays as the fallback for
        # older libvte that has no *_format at all.
        for _name, _call in (
                ("get_text_format",
                 lambda: term.get_text_format(Vte.Format.TEXT)),
                ("get_text_range_format",
                 lambda: term.get_text_range_format(
                     Vte.Format.TEXT, 0, 0, -1, -1)),
                ("get_text_range",
                 lambda: term.get_text_range(0, 0, 100000, -1, None)),
                ("get_text", lambda: term.get_text())):
            try:
                got = _call()
            except Exception as e:
                log_crash_line("%s failed: %r" % (_name, e))
                continue
            _txt = got[0] if isinstance(got, tuple) else got
            if isinstance(_txt, str) and _txt:
                cands.append(_txt)
        best = ""
        for txt in cands:
            txt = (txt or "").replace("\r\n", "\n").replace("\r", "\n")
            lines = [l.rstrip() for l in txt.split("\n")]
            while lines and not lines[0]:
                lines.pop(0)
            while lines and not lines[-1]:
                lines.pop()
            txt = "\n".join(lines)
            if len(txt) > len(best):
                best = txt
        return best

    def _copy_term_selection(self):
        """0.9.38: the app drives the copy itself - no OSC52 anywhere in
        the path. VTE's own copy_clipboard_format writes the clipboard from
        the live selection (works for mouse selection AND select_all on
        every libvte since 0.50; get_text_selected does not exist on older
        VTE, which is how copies died silently). Then the app reads the
        clipboard back and says out loud what happened: copied N chars,
        failed, or nothing to copy. A copy that fails never leaves stale
        clipboard pretending to be new."""
        if not (self.term.get_has_selection()
                or getattr(self, "_sel_all", False)):
            self.app.flash(tr(self.app, "nothing_copy"))
            return
        if getattr(self, "_sel_all", False):
            # Our select-all: copy the ENTIRE buffer, not VTE's viewport
            # slice. App writes the clipboard, then reads it back.
            txt = (self._whole_buffer_text() or "").rstrip()
            if not txt:
                self.app.flash(tr(self.app, "nothing_copy"))
                return
            try:
                cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
                cb.set_text(txt, -1)
                cb.store()
                ok = cb.wait_for_text() == txt
            except Exception as e:
                log_crash_line("clipboard write failed: %r" % (e,))
                ok = False
            self.app.flash(tr(self.app, "copied") % len(txt) if ok
                           else tr(self.app, "copy_fail"))
            return
        try:
            self.term.copy_clipboard_format(Vte.Format.TEXT)
        except Exception as e:
            log_crash_line("clipboard write failed: %r" % (e,))
            self.app.flash(tr(self.app, "copy_fail"))
            return
        try:
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            txt = cb.wait_for_text()
        except Exception as e:
            log_crash_line("clipboard read-back failed: %r" % (e,))
            txt = None
        if txt:
            self.app.flash(tr(self.app, "copied") % len(txt))
        else:
            self.app.flash(tr(self.app, "copy_fail"))

    def _clip_file_changed(self, *a):
        GLib.timeout_add(150, self._pull_clip_file)

    def _pull_clip_file(self):
        """A child-side copy (zeroshell line editor, zero yank, zt-clip)
        landed on the verified channel: the app writes the X clipboard
        itself. Works on every libvte - no OSC52 anywhere."""
        try:
            with open(self._clip_path, encoding="utf-8") as f:
                txt = f.read()
        except (OSError, UnicodeDecodeError):
            return False
        if not txt or txt == self._clip_seen:
            return False
        self._clip_seen = txt
        try:
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_text(txt, -1)
            cb.store()
            ok = cb.wait_for_text() == txt
        except Exception as e:
            log_crash_line("clipboard write failed: %r" % (e,))
            ok = False
        self.app.flash(tr(self.app, "copied") % len(txt) if ok
                       else tr(self.app, "copy_fail"))
        return False

    def _copy_from_shell(self):
        """No terminal selection: the line editor may hold one. Forward its
        copy chord and pull the text back over the clip-file channel.
        ONLY when the child is zeroshell: it is the one shell that speaks
        this protocol. Forwarding CSI-u to a foreign shell (proven in the
        rig with plain bash) echoes '9;6u' garbage into the user's input
        line - say there is nothing to copy instead."""
        if "zeroshell" not in (self.shell_cmd or ""):
            self.app.flash(tr(self.app, "nothing_copy"))
            return
        try:
            os.unlink(self._clip_path)
        except OSError:
            pass
        self.term.feed_child(b"\x1b[99;6u")
        GLib.timeout_add(250, self._pull_shell_clip)

    def _pull_shell_clip(self):
        try:
            with open(self._clip_path, encoding="utf-8") as f:
                txt = f.read()
        except (OSError, UnicodeDecodeError):
            txt = ""
        if not txt:
            self.app.flash(tr(self.app, "nothing_copy"))
            return False
        self._clip_seen = txt
        try:
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_text(txt, -1)
            cb.store()
            ok = cb.wait_for_text() == txt
        except Exception as e:
            log_crash_line("clipboard write failed: %r" % (e,))
            ok = False
        self.app.flash(tr(self.app, "copied") % len(txt) if ok
                       else tr(self.app, "copy_fail"))
        return False

    def _click(self, term, event):
        self._sel_all = False      # user takes over the selection
        if event.button == 3:
            self._popup_menu(event)
            return True
        if event.button != 1 or not (event.state & Gdk.ModifierType.CONTROL_MASK):
            return False
        kind, text = self._hovered(event)
        if not kind:
            return False
        self._open_clickable(kind, text)
        return True

    def _hovered(self, event):
        """(kind, text) under the pointer, or (None, None).

        0.9.173: VTE's match_check_event answers for a left press but not for
        a right press, which left the context menu's link item always grey,
        so fall back to the same match by widget coordinates.
        """
        text = tag = None
        try:
            text, tag = self.term.match_check_event(event)
        except Exception:
            text = tag = None
        if not text:
            try:
                text, tag = self.term.match_check(int(event.x), int(event.y))
            except Exception:
                return (None, None)
        if not text:
            return (None, None)
        if self.url_tag is not None and tag == self.url_tag:
            return ("url", text)
        if getattr(self, "path_tag", None) is not None and tag == self.path_tag:
            return ("path", text)
        if getattr(self, "ip_tag", None) is not None and tag == self.ip_tag:
            return ("ip", text)
        return (None, None)

    def _open_clickable(self, kind, text):
        """0.9.173: open what the pointer is on. A URL or a bare IP goes to
        the default handler; a path that exists opens its directory in the F4
        panel (a directory) or its default app (a file). A path that does not
        exist does nothing, so a Ctrl+click there is still a selection."""
        if kind in ("url", "ip"):
            uri = text if kind == "url" else "http://" + text
            # 0.9.299: this used to answer True whenever the call did not
            # raise, which it never does - so a machine with no browser got
            # "opened" for a link nothing opened.
            return _launch_uri_and_say(self, uri, text)
        path = os.path.expanduser(text)
        if not os.path.isabs(path):
            base = getattr(self, "cwd", "") or os.getcwd()
            path = os.path.normpath(os.path.join(base, path))
        if not os.path.exists(path):
            self.app.flash(t(self, "not found"), detail=path)
            return False
        if os.path.isdir(path):
            self.app.show_file_panel_at(path)
            return True
        if _open_and_say(self, path, os.path.basename(path)):
            return True
        # the dialog already said nothing opened the file; the panel at least
        # puts the user next to it
        self.app.show_file_panel_at(os.path.dirname(path))
        return False

    def _ctx_menu(self, has_sel, url):
        m = Gtk.Menu()
        def item(label, cb, sensitive=True):
            it = Gtk.MenuItem(label=label)
            it.connect("activate", cb)
            it.set_sensitive(sensitive)
            m.append(it)
            return it
        # 0.9.229: this menu was the last English-only surface in an Arabic
        # window. loc() resolves the language per item, like the dialogs do.
        item(loc(self.app, "Copy", "انسخ"),
             lambda *a: self.term.copy_clipboard_format(Vte.Format.TEXT), has_sel)
        item(loc(self.app, "Paste", "الزق"), lambda *a: self._paste_guard())
        item(loc(self.app, "Select all", "حدد الكل"), lambda *a: self.term.select_all())
        m.append(Gtk.SeparatorMenuItem())
        item(loc(self.app, "Open link", "افتح اللينك"),
             lambda *a: _launch_uri_and_say(self, url, url), bool(url))
        _ctxp = getattr(self, "_ctx_path", None)
        if _ctxp:
            item(loc(self.app, "Open path", "افتح المسار"),
                 lambda *a: self._open_clickable("path", _ctxp), True)
        m.append(Gtk.SeparatorMenuItem())
        item(loc(self.app, "Split right", "قسم يمين"),
             lambda *a: self.app.split(Gtk.Orientation.HORIZONTAL))
        item(loc(self.app, "Split down", "قسم تحت"),
             lambda *a: self.app.split(Gtk.Orientation.VERTICAL))
        item(loc(self.app, "New tab", "تبويب جديد"), lambda *a: self.app.new_tab())
        m.append(Gtk.SeparatorMenuItem())
        item(loc(self.app, "Zoom in", "كبّر"), lambda *a: self.app.zoom(1))
        item(loc(self.app, "Zoom out", "صغّر"), lambda *a: self.app.zoom(-1))
        item(loc(self.app, "Zoom reset", "إرجاع التكبير"), lambda *a: self.app.zoom(0))
        m.show_all()
        return m

    def _popup_menu(self, event):
        url = None
        self._ctx_path = None
        kind, text = self._hovered(event)
        if kind == "url":
            url = text
        elif kind == "ip":
            url = "http://" + text
        elif kind == "path":
            self._ctx_path = text
        try:
            has_sel = self.term.get_has_selection()
        except Exception:
            has_sel = False
        self._ctx_menu(has_sel, url).popup_at_pointer(event)

    def _on_bell(self, term):
        try:
            self.app._leaf_bell(self)
        except Exception:
            pass
        return False

    def _copy_on_select(self, term, ev):
        """0.9.96: copy the selection as soon as the left button comes up.
        Off by default: a terminal that copies behind your back surprises
        people, so it is a switch in the app menu."""
        try:
            if not self.app.conf.get("copy_on_select"):
                return False
            if ev.button == 1 and term.get_has_selection():
                term.copy_clipboard_format(Vte.Format.TEXT)
        except Exception:
            pass
        return False

    def _draw_bg(self, w, cr):
        """Paint the background picture behind this pane.

        The picture is cover-scaled to the pane and centered. A split
        therefore shows one copy per pane: one window-wide picture is still
        open (see the note in apply_conf).
        """
        pb = self._bg_pb
        a = w.get_allocation()
        try:
            dim = int(self.app.conf.get("bg_dim", 0))
        except Exception:
            dim = 0
        if pb is not None and a.width > 1 and a.height > 1:
            iw, ih = pb.get_width(), pb.get_height()
            if iw and ih:
                sc = max(a.width / float(iw), a.height / float(ih))
                cr.save()
                cr.translate((a.width - iw * sc) / 2.0,
                             (a.height - ih * sc) / 2.0)
                cr.scale(sc, sc)
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.paint()
                cr.restore()
        if dim > 0 and a.width > 1 and a.height > 1:
            cr.save()
            cr.set_source_rgba(0, 0, 0, min(dim, 90) / 100.0)
            cr.rectangle(0, 0, a.width, a.height)
            cr.fill()
            cr.restore()
        return False

    def apply_conf(self):
        c = self.app.conf
        pal = effective_palette(c)
        bg = Gdk.RGBA(); bg.parse(pal["bg"])
        _img = c.get("bg_image") or ""
        _img = _img if (_img and os.path.exists(_img)) else ""
        # 0.9.176: alpha 0 paints nothing, so the theme's own window colour
        # (#242424) showed through at "Transparency 100" instead of the
        # desktop. Keeping 2% of the colour keeps the pane painted, and the
        # pixel then lands within 2 units of the desktop colour.
        _alpha = c["opacity"] / 100.0
        if _alpha < 0.02:
            _alpha = 0.02
        bg.alpha = 0.0 if _img else _alpha
        fg = Gdk.RGBA(); fg.parse(pal["fg"])
        self.term.set_colors(fg, bg, rgba_list(pal["colors"]))
        _set_selection_colors(self.term, pal)
        self.term.set_bold_is_bright(True)
        self.term.set_font(Pango.FontDescription(c["font"]))
        self.term.set_font_scale(float(c.get("font_scale", 1.0)))
        img = c.get("bg_image") or ""
        if img and os.path.exists(img):
            try:
                self.term.set_clear_background(False)
            except Exception:
                pass
            # 0.9.149: no per-pane pixbuf any more - the window paints it.
            self._bg_pb = None
            self.term.queue_draw()
            # KNOWN LIMITATION (0.9.159, recorded instead of hidden): the
            # picture is drawn by each pane at its own size, so a split shows
            # one copy per pane. Making it one window-wide picture was tried
            # four ways and did not land: a window-level CSS background is
            # cancelled by the chrome sheet's `.zt-glass
            # { background-image: none }` and never became visible, and
            # slicing the picture per pane left a repeated block plus an
            # unpainted band. The working behaviour is kept here; the open
            # item is tracked in the guide, not pretended away.
            try:
                self._bg_pb = GdkPixbuf.Pixbuf.new_from_file(img)
            except Exception:
                self._bg_pb = None
            ctx = self.get_style_context()
            for cls in list(ctx.list_classes()):
                if cls.startswith("zterm-bg-"):
                    ctx.remove_class(cls)
        else:
            # 0.9.35: Clear left the old picture on screen. The terminal
            # kept "do not paint my background", the loaded pixbuf kept being
            # drawn and the CSS class stayed. Undo all three.
            self._bg_pb = None
            try:
                self.term.set_clear_background(True)
            except Exception:
                pass
            self.css.load_from_data(b"")
            ctx = self.get_style_context()
            for cls in list(ctx.list_classes()):
                if cls.startswith("zterm-bg-"):
                    ctx.remove_class(cls)
            self.term.queue_draw()

    def _cwd_changed(self, *a):
        try:
            uri = self.term.get_current_directory_uri()
            if uri:
                from urllib.parse import urlparse, unquote
                self.cwd = unquote(urlparse(uri).path)
        except Exception:
            pass

    def _commit(self, t, txt, size):
        self._sel_all = False      # new output: select-all intent is stale
        # rolling plain-output buffer: runbook screen snapshots read this
        # (VTE 0.68 get_text returns NULL through the deprecated
        # attributes path, so the widget's text cannot be read back)
        try:
            self.out_buf = (self.out_buf + (txt or ""))[-65536:]
            self.out_total += len(txt or "")
        except Exception:
            pass
        try:
            # 0.9.24: broadcast input - what is typed here also goes to
            # every other pane (guarded so it can never loop)
            app_ = self.app
            if getattr(app_, "broadcast", False) and txt and \
                    not getattr(app_, "_bcast_busy", False):
                app_._bcast_busy = True
                try:
                    for other in app_.broadcast_targets(self):
                        other.term.feed_child(txt.encode("utf-8", "replace"))
                finally:
                    app_._bcast_busy = False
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
            fg = os.tcgetpgrp(self.ctl_fd())
            # 0.9.37: a connection tab's first foreground IS the ssh-like
            # process; adopting it as the shell made the recorder read the
            # tab as "at the shell" for its whole life
            info = RunbookRecorder._proc_info(fg) if fg else None
            if info and (info[0] in RB.TUI_PROGS or
                         info[0] in ("ssh", "zssh", "mosh", "telnet", "sftp")):
                return False
            self.shell_pgid = fg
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
        # 0.9.28: a normal exit closes this pane/tab like every other
        # terminal. Kept open (with the message) when the setting is off, when
        # the shell died within 3 s of starting (broken ~/.bashrc) or was
        # killed by a signal.
        try:
            _lived = time.time() - getattr(self, "_spawn_t", 0)
            _sig = bool(code is not None and (code & 0x7f))
            if (self.app.conf.get("close_on_exit", True) and _lived >= 3
                    and not _sig):
                # 0.9.178: the LAST tab asks first. Closing a tab yourself
                # still closes the window with no question; a shell that ends
                # on its own (exit, logout, a dead login shell) must not take
                # the whole window with it.
                if self.app.nb.get_n_pages() <= 1:
                    GLib.idle_add(self.app._ask_close_last_tab, self)
                    return
                GLib.idle_add(self.app.close_leaf, self)
                return
        except Exception:
            pass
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

def _paned_ratio(paned, ratio, horizontal=True):
    """Store a divider ratio on a paned and make it take effect (0.9.57).

    Gtk.Paned keeps a position set during an allocation pass without
    re-laying out its children, so a split used to leave the first pane at the
    handle width until someone dragged the divider. Storing the same value
    again does not help; queue_resize() does."""
    try:
        size = (paned.get_allocated_width() if horizontal
                else paned.get_allocated_height())
        if size > 40:
            paned.set_position(int(size * ratio))
        GLib.idle_add(lambda: paned.queue_resize() or False)
    except Exception:
        pass


def _paned_apply_later(entries, app=None, passes=8):
    """Apply saved split ratios once the panes really have a size (0.9.60).

    A restored session builds every split in one go, so a nested paned is
    still unallocated when its ratio is stored: _paned_ratio skips a size of 0
    and Gtk.Paned keeps its own default. Applying the ratios on a short timer,
    one pass per tick while anything is still off, lands parents first and
    then the children inside them."""
    def tick(left):
        pending = False
        for paned, ratio, horiz in entries:
            try:
                size = (paned.get_allocated_width() if horiz
                        else paned.get_allocated_height())
                if size <= 40:
                    pending = True
                    continue
                target = int(size * ratio)
                if abs(paned.get_position() - target) > 2:
                    _paned_ratio(paned, ratio, horiz)
                    pending = True
            except Exception:
                pass
        if pending and left > 1:
            GLib.timeout_add(60, lambda: (tick(left - 1), False)[1])
        else:
            start_deferred()
        return False

    def start_deferred():
        if app is None:
            return
        try:
            for i in range(app.nb.get_n_pages()):
                page = app.nb.get_nth_page(i)
                if not isinstance(page, TermPage):
                    continue
                for leaf in page.leaves():
                    if getattr(leaf, "_spawn_deferred", False):
                        leaf._spawn_deferred = False
                        leaf.spawn()
        except Exception:
            pass

    if entries:
        GLib.timeout_add(60, lambda: (tick(passes), False)[1])
    else:
        start_deferred()


class TermPage(Gtk.Box):
    """A tab page: a binary tree of Gtk.Paned splits with TermLeaf leaves."""
    def __init__(self, app, argv=None, term_type=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app = app
        self.root_leaf = TermLeaf(app, argv, term_type)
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
        # 0.9.63: remember the pane's current size, so the divider can be put
        # in place before the first allocation. Without it the paned allocates
        # the pane at its 20 px minimum first, the pty is resized to 2 columns,
        # the shell redraws its prompt there and again at the real width, and
        # the two redraws pile up in one line.
        try:
            _old_w = leaf.get_allocated_width()
            _old_h = leaf.get_allocated_height()
        except Exception:
            _old_w = _old_h = 0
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
        nl = TermLeaf(self.app, None, getattr(leaf, "term_type", None))
        paned.add2(nl)
        try:
            if orientation == Gtk.Orientation.HORIZONTAL and _old_w > 40:
                paned.set_position(_old_w // 2)
            elif orientation == Gtk.Orientation.VERTICAL and _old_h > 40:
                paned.set_position(_old_h // 2)
        except Exception:
            pass
        paned.show_all()
        leaf.last_paned = paned
        # Centre the divider on the first real allocation. The old code ran
        # this once from an idle callback and did nothing if the paned had not
        # been allocated yet, which left the position at 0 and collapsed the
        # original pane to a sliver ("Window too small"). Keep retrying while
        # the size is still unknown, and also hook size-allocate, so both
        # orientations and a late/detached window get centred. Once centred it
        # is left alone, so a later drag of the handle is not fought.
        state = {'centred': False}

        def _centre_now(p, size, o):
            if state['centred'] or size <= 40:
                return False
            # 0.9.57: store the ratio AND ask for the re-layout. Without the
            # queue_resize the paned keeps the position but allocates the
            # first child at its minimum (20 px), which is the "new pane is a
            # sliver" report.
            p.set_position(size // 2)
            # the re-layout has to be asked for from a fresh main-loop pass:
            # called inside this allocation pass it is coalesced away and the
            # first child stays at its minimum
            GLib.idle_add(lambda q=p: q.queue_resize() or False)
            state['centred'] = True
            return True

        def _center(p=paned, o=orientation):
            a = p.get_allocation()
            size = a.width if o == Gtk.Orientation.HORIZONTAL else a.height
            if _centre_now(p, size, o):
                return False
            return not state['centred']

        def _on_size(p, alloc, o=orientation):
            size = alloc.width if o == Gtk.Orientation.HORIZONTAL else alloc.height
            _centre_now(p, size, o)

        GLib.idle_add(_center)
        paned.connect('size-allocate', _on_size)
        nl.term.grab_focus()

    def focus_direction(self, direction):
        """Focus the nearest pane in that direction (left, right, up, down).
        Works for two, three and four panes: the candidate must sit entirely
        past the focused pane's edge in that direction, and the nearest one
        that shares an edge with it wins."""
        leaves = self.leaves()
        cur = self.focused_leaf()
        if cur is None or len(leaves) < 2:
            return False
        _t = cur.translate_coordinates(self, 0, 0)
        cx, cy = (_t[1], _t[2]) if len(_t) == 3 else (_t[0], _t[1])
        cw, ch = cur.get_allocated_width(), cur.get_allocated_height()
        best = None
        for l in leaves:
            if l is cur:
                continue
            _t2 = l.translate_coordinates(self, 0, 0)
            x, y = (_t2[1], _t2[2]) if len(_t2) == 3 else (_t2[0], _t2[1])
            w, h = l.get_allocated_width(), l.get_allocated_height()
            if direction == "left":
                if x + w > cx + 2:
                    continue
                gap = cx - (x + w)
                overlap = min(cy + ch, y + h) - max(cy, y)
            elif direction == "right":
                if x < cx + cw - 2:
                    continue
                gap = x - (cx + cw)
                overlap = min(cy + ch, y + h) - max(cy, y)
            elif direction == "up":
                if y + h > cy + 2:
                    continue
                gap = cy - (y + h)
                overlap = min(cx + cw, x + w) - max(cx, x)
            else:  # down
                if y < cy + ch - 2:
                    continue
                gap = y - (cy + ch)
                overlap = min(cx + cw, x + w) - max(cx, x)
            score = (overlap > 0, -gap, overlap)
            if best is None or score > best[0]:
                best = (score, l)
        if best is None:
            return False
        target = best[1]
        target.term.grab_focus()
        try:
            self.app.on_focus(target)
        except Exception:
            pass
        return True

    def serialize(self):
        def walk(w):
            if isinstance(w, TermLeaf):
                uri = w.term.get_current_directory_uri()
                cwd = GLib.filename_from_uri(uri)[0] if uri else ""
                if not cwd:
                    # 0.9.24: no OSC 7 from this shell: ask the kernel
                    try:
                        cwd = os.readlink("/proc/%d/cwd" % w.shell_pgid) if w.shell_pgid else ""
                    except OSError:
                        cwd = ""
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
        self.entry.connect("stop-search", lambda e: self.close())
        self.connect("key-press-event", self._on_key)
        self.pack_start(self.entry, False, False, 0)
        nb = glyph_button("down")
        nb.connect("clicked", lambda b: self.search(1))
        pb = glyph_button("up")
        pb.connect("clicked", lambda b: self.search(-1))
        xb = glyph_button("close")
        # 0.9.310: this was self.hide() only, so closing with X left the text in
        # the field and the keyboard focus in the hidden bar: typing then went
        # nowhere until the user clicked the terminal. close() is what Esc does -
        # clear the field, hide the bar, hand the keys back.
        xb.connect("clicked", lambda b: self.close())
        for w in (nb, pb, xb):
            self.pack_start(w, False, False, 0)

    def close(self):
        """Escape: clear the field, hide the bar, give the terminal the keys
        back. Called from the entry, from the bar itself and from the terminal,
        so it works whichever widget has the focus."""
        try:
            self.entry.set_text("")
        except Exception:
            pass
        self.hide()
        t = self.term()
        if t is not None:
            try:
                t.grab_focus()
            except Exception:
                pass

    def _on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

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
    FM_LOGO_DIR = os.path.join(os.path.dirname(os.path.realpath(__file__)),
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


def git_status_summary(path):
    """0.9.222: (branch, changed_count) when the folder sits inside a git work
    tree, else None. Bounded: a 3s rev-parse and a 5s status, so a huge repo
    or a missing git never freezes the panel."""
    try:
        r = subprocess.run(["git", "-C", path, "rev-parse", "--abbrev-ref",
                            "HEAD"], capture_output=True, text=True, timeout=3)
        if r.returncode != 0:
            return None
        branch = (r.stdout or "").strip() or "?"
        s2 = subprocess.run(["git", "-C", path, "status", "--porcelain"],
                            capture_output=True, text=True, timeout=5)
        if s2.returncode != 0:
            return None
        n = len([ln for ln in (s2.stdout or "").splitlines() if ln.strip()])
        return (branch, n)
    except Exception:
        return None


def git_file_marks(path):
    """0.9.314: {filename: mark} for the entries directly inside `path` when it
    sits inside a git work tree, else {}.

    The folder line already said "⎇ branch · N changed"; the row itself never
    said which file. Marks are the short letters git prints: M modified,
    A added, D deleted, R renamed, ? untracked, U conflict. Bounded like
    git_status_summary so a huge repo cannot freeze the panel."""
    try:
        pre = subprocess.run(["git", "-C", path, "rev-parse", "--show-prefix"],
                             capture_output=True, text=True, timeout=3)
        if pre.returncode != 0:
            return {}
        prefix = (pre.stdout or "").strip()
        st = subprocess.run(["git", "-C", path, "status", "--porcelain"],
                            capture_output=True, text=True, timeout=5)
        if st.returncode != 0:
            return {}
        marks = {}
        for line in (st.stdout or "").splitlines():
            if len(line) < 4:
                continue
            code, rest = line[:2], line[3:]
            if " -> " in rest:          # a rename prints "old -> new"
                rest = rest.split(" -> ", 1)[1]
            if prefix:
                if not rest.startswith(prefix):
                    continue
                rest = rest[len(prefix):]
            if not rest or "/" in rest:  # a file deeper down, not this row
                continue
            if code.strip() == "??":
                marks[rest] = "?"
            else:
                marks[rest] = (code.strip() or "?")[0]
        return marks
    except Exception:
        return {}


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


class TaskCancelled(Exception):
    pass


# 0.9.33: the hint colour every HintEntry draws with, refreshed per theme
HINT_RGBA = (0.35, 0.36, 0.37, 1.0)


def set_hint_rgba(hex_color):
    global HINT_RGBA
    h = (hex_color or "#666666").lstrip("#")
    if len(h) != 6:
        h = "666666"
    HINT_RGBA = (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0,
                 int(h[4:6], 16) / 255.0, 1.0)


class HintEntry(Gtk.Entry):
    """An entry whose hint is painted by us, because GTK3 draws its own
    placeholder at a fixed grey that is unreadable on a light field."""

    def __init__(self, hint="", show_focused=False, **kw):
        super().__init__(**kw)
        self._hint = hint
        self._show_focused = show_focused
        self.connect("changed", lambda *a: self.queue_draw())
        self.connect("focus-in-event", lambda *a: self.queue_draw())
        self.connect("focus-out-event", lambda *a: self.queue_draw())

    def set_hint(self, hint):
        self._hint = hint
        self.queue_draw()

    def do_draw(self, cr):
        Gtk.Entry.do_draw(self, cr)
        if not self._hint or self.get_text() or (
                self.has_focus() and not self._show_focused):
            return False
        layout = self.create_pango_layout(self._hint)
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        w = self.get_allocated_width() - 12
        if w > 0:
            layout.set_width(int(w * Pango.SCALE))
        _lw, lh = layout.get_pixel_size()
        cr.save()
        cr.set_source_rgba(*HINT_RGBA)
        cr.move_to(7, max(0, (self.get_allocated_height() - lh) / 2))
        PangoCairo.show_layout(cr, layout)
        cr.restore()
        return False


def _entry_dialog_keys(d, e):
    """Keyboard for the small entry dialogs: Enter = OK, Escape = Cancel,
    and take the X input focus when no WM handed it to us (without a WM the
    focus stays on the main window and Escape types into the terminal)."""
    def _key(_d, ev):
        if ev.keyval == Gdk.KEY_Escape:
            _d.response(Gtk.ResponseType.CANCEL)
            return True
        return False
    d.connect("key-press-event", _key)
    d.set_default_response(Gtk.ResponseType.OK)
    e.set_activates_default(True)
    def _focus():
        e.grab_focus()
        try:
            w = d.get_window()
            if w is not None:
                w.focus(Gdk.CURRENT_TIME)
        except Exception:
            pass
        return False
    GLib.timeout_add(150, _focus)


def _relink(src, dst):
    """0.9.56: recreate a symlink at dst with the same target, even when the
    target does not exist (a dangling link is still a link)."""
    target = os.readlink(src)
    try:
        os.unlink(dst)
    except OSError:
        pass
    os.symlink(target, dst)


# 0.9.91: the file manager's own button row and placeholder. Short codes on
# purpose (they sit in a FlowBox six to a line), but Arabic ones: one language
# at a time is the rule the whole interface follows.
FM_AR = {
    "+dir": "+مجلد", "+file": "+ملف", "ren": "تسمية", "ren*": "تسمية جماعية",
    "del": "امسح", "yank": "انسخ", "cut": "قص", "paste": "لصق",
    "chmod": "صلاحيات", "xtr": "فك", "rstr": "رجّع", "open": "افتح", "with": "افتح بـ",
    "link": "رابط", "up^": "رفع", "sync": "مزامنة", "dnv": "تنزيل",
    "undo": "تراجع", "zip": "اضغط",
}
FM_TIP = {
    "+dir": "New folder", "+file": "New file", "ren": "Rename",
    "ren*": "Bulk rename", "del": "Delete", "undo": "Undo last bulk rename",
    "zip": "Compress",
}



# vim's default keyword characters: letters, digits and the underscore. A dot
# is a separator, so w stops between "report" and "txt".
_VIM_WORD = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "0123456789_")


def _vim_word_fwd(txt, pos):
    n = len(txt)
    i = pos
    while i < n and txt[i] in _VIM_WORD:
        i += 1
    while i < n and txt[i] not in _VIM_WORD:
        i += 1
    return min(i, n)


def _vim_word_back(txt, pos):
    i = pos
    while i > 0 and txt[i - 1] not in _VIM_WORD:
        i -= 1
    while i > 0 and txt[i - 1] in _VIM_WORD:
        i -= 1
    return max(i, 0)


class VimEntry(HintEntry):
    """0.9.212: yazi's vim-style input line for a filename.

    INSERT is plain typing. Esc drops to NORMAL, where nothing is typed into
    the name and these keys work:
      h l      one character left / right      0 $   start / end
      w b      next / previous word            x     delete under the cursor
      D        delete to the end               dd    clear the whole name
      u        undo the last change
      i a I A  insert here / after / at start / at end
    Enter accepts in either mode; Esc in NORMAL cancels the dialog."""

    def __init__(self, hint="", **kw):
        super().__init__(hint, show_focused=True, **kw)
        self.mode = "INSERT"
        self.badge = None
        self._undo = []
        self._dd = False
        self.connect("key-press-event", self._on_key)

    def to_normal(self):
        """0.9.214: leave INSERT from the dialog's own key handler too, so
        Escape behaves the same whichever widget holds the focus."""
        self._set_mode("NORMAL")
        self.set_position(max(0, self.get_position() - 1))

    def set_badge(self, lbl):
        self.badge = lbl
        self._set_mode(self.mode)

    def _set_mode(self, m):
        self.mode = m
        if self.badge is not None:
            self.badge.set_text(m)

    def _remember(self):
        self._undo.append(self.get_text())
        del self._undo[:-50]

    def _on_key(self, w, ev):
        k = Gdk.keyval_name(ev.keyval) or ""
        if k in ("Return", "KP_Enter"):
            return False
        if self.mode == "INSERT":
            if k != "Escape":
                return False
            self.to_normal()
            return True
        txt = self.get_text()
        pos = self.get_position()
        _dd, self._dd = self._dd, False
        if k == "Escape":
            return False                  # NORMAL + Esc closes the dialog
        if k == "d":
            if _dd:
                self._remember()
                self.set_text("")
                self.set_position(0)
            else:
                self._dd = True
            return True
        if k == "i":
            self._set_mode("INSERT")
            return True
        if k == "a":
            self.set_position(min(len(txt), pos + 1))
            self._set_mode("INSERT")
            return True
        if k == "I":
            self.set_position(0)
            self._set_mode("INSERT")
            return True
        if k == "A":
            self.set_position(len(txt))
            self._set_mode("INSERT")
            return True
        if k == "h":
            self.set_position(max(0, pos - 1))
            return True
        if k == "l":
            self.set_position(min(len(txt), pos + 1))
            return True
        if k == "0":
            self.set_position(0)
            return True
        if k == "dollar":
            self.set_position(len(txt))
            return True
        if k == "w":
            self.set_position(_vim_word_fwd(txt, pos))
            return True
        if k == "b":
            self.set_position(_vim_word_back(txt, pos))
            return True
        if k == "x":
            if pos < len(txt):
                self._remember()
                self.set_text(txt[:pos] + txt[pos + 1:])
                self.set_position(pos)
            return True
        if k == "D":
            if pos < len(txt):
                self._remember()
                self.set_text(txt[:pos])
                self.set_position(pos)
            return True
        if k == "u":
            if self._undo:
                prev = self._undo.pop()
                self.set_text(prev)
                self.set_position(min(pos, len(prev)))
            return True
        return True                        # NORMAL types nothing into the name

class FilePanel(Gtk.Box):
    """yazi-style file manager sidebar (F4): browse, image/text preview,
    hidden toggle, filter, sort, yank/cut/paste, chmod, archive extract,
    bulk rename, open-with, SFTP remote, cd-to-terminal."""
    SORT_MODES = ("name", "size", "mtime", "type")

    def __init__(self, app):
        # 0.9.36: no margin (GTK never paints a margin, so the 4px ring
        # around the panel showed the window behind it: the empty gap
        # between terminal and panel). The same 4px is CSS padding now,
        # which is painted with the panel background.
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.app = app
        self._i18n = []       # 0.9.92: (widget, kind, en, ar) for live switching
        self.get_style_context().add_class("zt-fp")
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
        self._vis_anchor = None   # 0.9.199: visual-mode anchor row path
        self.peer = None      # dual-pane: the other FilePanel
        # 0.9.1: FM tabs - each tab keeps cwd + view side + filter + sort
        self.tabbar = Gtk.Box(spacing=2)
        self.tabbar.set_no_show_all(True)
        self.pack_start(self.tabbar, False, False, 0)
        top = Gtk.Box(spacing=4)
        up = glyph_button("up")
        up.connect("clicked", lambda b: self.chdir(os.path.dirname(self.cwd)))
        ref = glyph_button("refresh")
        ref.connect("clicked", lambda b: self.reload())
        cdb = Gtk.Button(label="cd")
        cdb.set_tooltip_text(_tt(cdb, "cd the focused terminal here"))
        cdb.connect("clicked", self._cd_here)
        self.net_btn = Gtk.Button(label="SSH")
        self.net_btn.set_tooltip_text(_tt(self.net_btn, "browse a remote machine over SFTP"))
        self.net_btn.connect("clicked", self._connect_remote)
        self.hid_btn = Gtk.Button(label=".")
        self.hid_btn.set_tooltip_text(_tt(self.hid_btn, "show/hide hidden files"))
        self.hid_btn.connect("clicked", self._toggle_hidden)
        self.sort_btn = Gtk.Button(label="A-z")
        self.sort_btn.set_tooltip_text(_tt(self.sort_btn, "sort: name -> size -> mtime -> type"))
        self.sort_btn.connect("clicked", self._cycle_sort)
        self.miller_btn = Gtk.Button(label="|||")
        self.miller_btn.set_tooltip_text(_tt(self.miller_btn, 
            "miller columns: parent | here | selection - click to toggle"))
        self.miller_btn.connect("clicked", self._toggle_miller)
        for w in (up, ref, cdb, self.net_btn, self.hid_btn, self.sort_btn,
                  self.miller_btn):
            top.pack_start(w, False, False, 0)
        # middle ellipsize keeps the scheme (ftp://ftps://sftp://) AND the
        # tail of the path visible instead of clipping the protocol off.
        # Ctrl+L or a click turns it into an editable entry (~ works).
        self.path = Gtk.Label(xalign=0, ellipsize=2)
        # 0.9.222: the git state of the folder, next to its path
        self.git_label = Gtk.Label(xalign=0)
        self.git_label.set_no_show_all(True)
        self.git_label.set_tooltip_text(loc(self.app,
            "git branch and files changed in this folder",
            "فرع git وعدد الملفات المتغيّرة في هذا المجلد"))
        self.path.get_style_context().add_class("zt-fp-path")
        self.path_entry = Gtk.Entry()
        self.path_entry.connect("activate", self._path_done)
        self.path_entry.connect("key-press-event", self._path_entry_key)
        self.path_stack = Gtk.Stack()
        pl = Gtk.EventBox(); pl.add(self.path)
        pl.set_tooltip_text(_tt(pl, "click or Ctrl+L to type a path"))
        pl.connect("button-press-event", lambda w, e: self._edit_path())
        self.path_stack.add_named(pl, "label")
        self.path_stack.add_named(self.path_entry, "entry")
        self.path_stack.show_all()
        self.path_stack.set_visible_child_name("label")
        top.pack_start(self.path_stack, True, True, 0)
        top.pack_start(self.git_label, False, False, 0)
        self.bmk = Gtk.MenuButton()
        self.bmk.set_image(Glyph("bookmark"))
        self.bmk.set_tooltip_text(_tt(self.bmk, "bookmarks"))
        # 0.9.90: the menu is rebuilt on every press. Built once at
        # construction it froze: a bookmark added later never showed up in it,
        # and its labels kept whatever language the app had at startup.
        self.bmk.set_popup(self._bookmarks_menu())
        self.bmk.connect("button-press-event", self._bm_menu_refresh)
        top.pack_end(self.bmk, False, False, 0)
        self.jump_btn = glyph_button("jump")
        self.jump_btn.set_tooltip_text(_tt(self.jump_btn, "quick jump (Ctrl+Shift+J)"))
        self.jump_btn.connect("clicked", lambda _b: self._jump_dialog())
        top.pack_end(self.jump_btn, False, False, 0)
        self.find_btn = glyph_button("find")
        self.find_btn.set_tooltip_text(_tt(self.find_btn, "find by name or content (fd/rg)"))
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
        # 0.9.35: never leave an empty bar in the toolbar: if anything shows
        # it while no transfer is running, hide it again
        self.prog.connect("map", lambda w: None if getattr(
            self, "_prog_visible", False) else GLib.idle_add(w.hide))
        self._prog_total = 1
        self._prog_i = 0
        self._prog_frac = 0.0
        self._prog_visible = False
        self.cancel_btn = glyph_button("stop")
        self.cancel_btn.set_tooltip_text(_tt(self.cancel_btn, "cancel the running transfer"))
        self.cancel_btn.set_no_show_all(True)
        self.cancel_btn.connect(
            "clicked", lambda b: setattr(self, "_job_cancelled", True))
        top.pack_end(self.cancel_btn, False, False, 0)
        self.job_status = Gtk.Label(xalign=1, ellipsize=2)
        self.job_status.set_no_show_all(True)
        top.pack_end(self.job_status, False, False, 0)
        # 0.9.31: parallel local operations, one row per task
        self.tasks = []
        self._task_seq = 0
        self.tasks_btn = Gtk.Button(
            label=loc(self.app, "Tasks", "مهام"))
        self._i18n.append((self.tasks_btn, "label", "Tasks", "مهام"))
        self.tasks_btn.set_tooltip_text(_tt(self.tasks_btn, 
            "file operations: one row each, progress and cancel"))
        self.tasks_btn.connect("clicked", lambda _b: self._tasks_dialog())
        top.pack_end(self.tasks_btn, False, False, 0)
        self.pack_start(top, False, False, 0)
        self.err_label = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.err_label.set_no_show_all(True)
        self.pack_start(self.err_label, False, False, 0)
        self.filter_entry = Gtk.SearchEntry()
        self.filter_entry.set_placeholder_text(
            loc(self.app, "filter...", "فلتر..."))
        self._i18n.append((self.filter_entry, "placeholder",
                           "filter...", "فلتر..."))
        self.filter_entry.connect("search-changed", self._filter_changed)
        self.pack_start(self.filter_entry, False, False, 0)
        # 0.9.1: find bar - name pattern (fd) and/or content text (rg)
        self.find_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                spacing=4)
        self.find_name = HintEntry("name pattern (fd)")
        self.find_name.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_name, True, True, 0)
        self.find_text = HintEntry("content text (rg)")
        self.find_text.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_text, True, True, 0)
        go = Gtk.Button(label=loc(self.app, "Find", "دوّر"))
        self._i18n.append((go, "label", "Find", "دوّر"))
        go.connect("clicked", self._find_run)
        self.find_bar.pack_start(go, False, False, 0)
        x = Gtk.Button(label="x")
        x.set_tooltip_text(_tt(x, "close find and back to the folder"))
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
        _ncol = Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=1, foreground=3)
        # 0.9.283: a selected row's name is drawn with the cell renderer's own
        # foreground, which beats the CSS :selected colour, so a marked file
        # kept its file-type colour. The colour is now decided when the row is
        # drawn, from the selection as it stands then: no model edit, so no
        # stale row cache and nothing to undo when the selection moves.
        _ncol.set_cell_data_func(_ncol.get_cells()[0], self._name_color)
        self.view.append_column(_ncol)
        self.view.set_headers_visible(False)
        self.view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        # 0.9.220: drop files from another file manager into this folder.
        # Yazi calls this drag-and-drop; on GTK it is a uri-list destination
        # on the list, and the drop copies into the folder shown right now.
        try:
            self.view.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
            self.view.drag_dest_add_uri_targets()
            self.view.connect("drag-data-received", self._on_drop)
        except Exception:
            pass
        self.view.connect("row-activated", self._open_row)
        self.view.connect("key-press-event", self._panel_key)
        self.view.get_selection().connect("changed", self._preview_sel)
        self.view.get_selection().connect("changed", self._sel_count)
        self.view.connect("cursor-changed", self._vis_extend)
        scr = Gtk.ScrolledWindow()
        scr.set_size_request(220, -1)
        # 0.9.206: the button block at the bottom took the height, so the list
        # was left with about two rows out of thirty and the rest looked like
        # missing files. The list now asks for room for ~9 rows first.
        try:
            scr.set_min_content_height(200)
        except Exception:
            pass
        # 0.9.207: the list takes every spare pixel; the preview only takes
        # room when it actually has something to show.
        scr.set_vexpand(True)
        scr.add(self.view)
        self.scr_list = scr
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        # 0.9.208: a real vertical splitter inside the panel - the file list
        # on top, the preview under it. It collapses when nothing is selected
        # and the user can drag it. The panel keeps its height: the preview
        # takes room from the list, never from the terminal.
        self.body_pane = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        self.body_pane.set_wide_handle(True)
        self.body_pane.pack1(scr, True, False)
        self.body.pack_start(self.body_pane, True, True, 0)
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
        self.preview_stack.add_named(self._pdf_view(), "pdf")
        self.preview_stack.set_visible_child_name("text")
        self.preview_stack.set_size_request(-1, 140)
        self.body_pane.pack2(self.preview_stack, False, True)
        GLib.idle_add(self._preview_collapse)
        # 0.9.82: FlowBoxes, so a narrow panel wraps the buttons onto another
        # line instead of running them past the right edge (he saw "c>" cut off).
        ops = Gtk.FlowBox()
        ops.set_selection_mode(Gtk.SelectionMode.NONE)
        ops.set_column_spacing(4)
        ops.set_row_spacing(4)
        ops.set_max_children_per_line(5)
        # 0.9.91: these labels were hard-coded English, so the whole button
        # row stayed English in Arabic mode. FM_AR holds the Arabic form.
        for lbl, fn in (("+dir", self._mkdir), ("+file", self._touch),
                        ("ren", self._rename), ("ren*", self._bulk_rename),
                        ("del", self._delete), ("undo", self._bulk_undo_run)):
            b = Gtk.Button(label=loc(self.app, lbl, FM_AR.get(lbl, lbl)))
            b.set_tooltip_text(_tt(b, FM_TIP.get(lbl, lbl)))
            self._i18n.append((b, "label", lbl, FM_AR.get(lbl, lbl)))
            b.connect("clicked", fn); ops.add(b)
        self.pack_start(ops, False, False, 0)
        ops2 = Gtk.FlowBox()
        ops2.set_selection_mode(Gtk.SelectionMode.NONE)
        ops2.set_column_spacing(4)
        ops2.set_row_spacing(4)
        ops2.set_max_children_per_line(6)
        for lbl, tip, fn in (("yank", "copy selected", self._yank),
                             ("cut", "cut selected", self._cut),
                             ("paste", "paste here (uploads over SFTP)", self._paste),
                             ("chmod", "change permissions (755 or u+x)", self._chmod),
                             ("xtr", "extract archive here", self._extract),
                             ("zip", "compress the selection into a .zip in this folder", self._compress),
                             ("rstr", "restore the selected item from the trash", self._restore_from_trash),
                             ("open", "open with default app", self._open_with),
                             ("with", "open with: pick the app", self._open_with_menu),
                             ("link", "link the selection into a folder (symlink/hardlink)", self._link_dialog),
                             ("up^", "upload a local file to the remote", self._upload),
                             ("sync", "upload new/changed files of the local folder to the remote folder (never deletes)", self._sync_up),
                             ("dnv", "download the selected remote file", self._download)):
            b = Gtk.Button(label=loc(self.app, lbl, FM_AR.get(lbl, lbl)))
            b.set_tooltip_text(_tt(b, tip))
            self._i18n.append((b, "label", lbl, FM_AR.get(lbl, lbl)))
            b.connect("clicked", fn)
            ops2.add(b)
        b = Gtk.Button(label="c>")
        b.set_tooltip_text(_tt(b, "copy the selection to the other pane (dual view)"))
        b.connect("clicked", self._copy_to_other)
        ops2.add(b)
        self.pack_start(ops2, False, False, 0)
        # dual-pane toggle in the top bar
        self.dual_btn = glyph_button("dual")
        self.dual_btn.set_tooltip_text(_tt(self.dual_btn, "dual pane: side-by-side local|remote"))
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
            self.body_pane.remove(self.scr_list)
            self.body_pane.remove(self.preview_stack)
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
            self.body_pane.pack1(self.scr_list, True, False)
            self.body_pane.pack2(self.preview_stack, False, True)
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
        """0.9.90: the menu now carries the user's own bookmarks. Until now it
        was the same four fixed entries for everyone, so a folder you work in
        every day could not be reached from it at all."""
        menu = Gtk.Menu()

        def item(label, fn):
            it = Gtk.MenuItem(label=label)
            it.connect("activate", lambda *_a: fn())
            menu.append(it)
            return it

        saved = self._bm_list()
        if saved:
            for bm in saved:
                it = item(bm_label(bm["label"], bm["path"]),
                          lambda p=bm["path"]: self.chdir(p))
                it.set_tooltip_text(bm["path"])
            menu.append(Gtk.SeparatorMenuItem())
        item(t(self.app, "Home (~)"), lambda: self.chdir(os.path.expanduser("~")))
        item(t(self.app, "Root (/)"), lambda: self.chdir("/"))
        item(t(self.app, "Remote home"), self._go_remote_home)
        item(t(self.app, "Local home"), self._go_local_home)
        menu.append(Gtk.SeparatorMenuItem())
        item(t(self.app, "Bookmark this folder..."), self._bm_add)
        if saved:
            sub = Gtk.Menu()
            for bm in saved:
                mi = Gtk.MenuItem(label=bm_label(bm["label"], bm["path"]))
                mi.connect("activate", lambda *_a, b=bm: self._bm_remove(b))
                sub.append(mi)
            sub.show_all()
            rm = Gtk.MenuItem(label=t(self.app, "Remove a bookmark"))
            rm.set_submenu(sub)
            menu.append(rm)
        menu.show_all()
        return menu

    # ---------- 0.9.90: user bookmarks ----------
    def retranslate(self):
        """0.9.92: re-label the panel in the current interface language.

        The buttons are built once, so a live language switch used to leave
        the whole panel in the language it was opened in."""
        for w, kind, en, ar in getattr(self, "_i18n", []):
            val = ar if self.app.conf.get("language", "en") == "ar" else en
            try:
                if kind == "label":
                    w.set_label(val)
                else:
                    w.set_placeholder_text(val)
            except Exception:      # noqa: BLE001
                pass
        # the bookmark menu is rebuilt on every press, so it follows already

    def _bm_menu_refresh(self, btn, _ev):
        btn.set_popup(self._bookmarks_menu())
        return False

    def _bm_list(self):
        out = []
        for bm in (self.app.conf.get("bookmarks") or []):
            try:
                label = str(bm.get("label") or "").strip()
                path = str(bm.get("path") or "").strip()
            except AttributeError:
                continue
            if label and path:
                out.append({"label": label, "path": path})
        return out

    def _bm_note(self, text):
        for name in ("flash", "status", "toast", "show_status"):
            fn = getattr(self.app, name, None)
            if callable(fn):
                try:
                    fn(text)
                    return
                except Exception:      # noqa: BLE001
                    pass

    def _bm_add(self, *_a):
        if self._remote():
            self._bm_note(loc(self.app,
                              "Bookmarks are local folders only",
                              "العلامات للمجلدات المحلية بس"))
            return
        path = self.cwd
        name = os.path.basename(path.rstrip("/")) or path
        label = self._ask(loc(self.app, "Bookmark this folder",
                              "أضف المجلد ده للعلامات"), name)
        if not label:
            return
        label = label.strip() or name
        bms = self.app.conf.setdefault("bookmarks", [])
        if any(b.get("path") == path for b in bms):
            self._bm_note(loc(self.app, "Already bookmarked: %s",
                              "محفوظ بالفعل: %s") % path)
            return
        bms.append({"label": label, "path": path})
        save_conf(self.app.conf)
        self._bm_note(loc(self.app, "Bookmarked: %s", "اتحفظت: %s") % path)

    def _bm_remove(self, bm):
        bms = self.app.conf.get("bookmarks") or []
        keep = [b for b in bms if b.get("path") != bm.get("path")]
        self.app.conf["bookmarks"] = keep
        save_conf(self.app.conf)
        self._bm_note(loc(self.app, "Removed bookmark: %s",
                          "اتشالت العلامة: %s") % bm.get("path", ""))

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
        if ctrl and key in ("f", "F"):
            self._find_toggle()
            return True
        if ctrl and key in ("d", "D"):
            self._bm_add()
            return True
        if key == "Tab" and self.backend is not None:
            self._flip_view()
            return True
        if key == "space":
            # 0.9.198: Space marks the row under the cursor without opening it,
            # the way a file manager's visual mode does. Every action (yank,
            # cut, delete, bulk rename) already works on the whole selection.
            sel = self.view.get_selection()
            cur = self.view.get_cursor()[0]
            if cur is not None:
                _m, marked = sel.get_selected_rows()
                if cur in marked:
                    sel.unselect_path(cur)
                else:
                    sel.select_path(cur)
            return True
        if key == "v":
            # 0.9.199: visual mode. v anchors at the cursor row and moving the
            # cursor extends the marked range; v again (or Escape) ends it.
            if self._vis_anchor is not None:
                self._vis_anchor = None
                return True
            cur = self.view.get_cursor()[0]
            if cur is not None:
                self._vis_anchor = cur
                self.view.get_selection().select_path(cur)
            return True
        if key == "Escape" and self._vis_anchor is not None:
            self._vis_anchor = None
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
    # ---------- 0.9.31: parallel tasks ----------
    def _task_by_id(self, tid):
        for t in self.tasks:
            if t["id"] == tid:
                return t
        return None

    def _tasks_label(self):
        live = [t for t in self.tasks if t["state"] == "running"]
        # 0.9.200: a counter the user reads is a UI number, so Arabic-Indic
        # digits in Arabic mode.
        n = ar_num(self.app, len(live))
        self.tasks_btn.set_label(
            loc(self.app, "Tasks (%s)" % n if live else "Tasks",
                "مهام (%s)" % n if live else "مهام"))

    def _start_task(self, label, work, on_done=None):
        """Run work(task) on its own thread. Local filesystem only, so
        several tasks really run at the same time (no connection lock)."""
        self._task_seq += 1
        task = {"id": self._task_seq, "label": label, "state": "running",
                "done": 0, "total": 0, "error": "", "cancel": False,
                "started": time.time(), "on_done": on_done}
        self.tasks.append(task)
        self._tasks_label()

        def runner():
            err = ""
            try:
                work(task)
            except TaskCancelled:
                pass
            except Exception as e:          # noqa: BLE001 - shown to the user
                err = str(e) or e.__class__.__name__
            GLib.idle_add(self._finish_task, task["id"], err)

        threading.Thread(target=runner, daemon=True).start()
        return task

    def _finish_task(self, tid, err):
        t = self._task_by_id(tid)
        if t is None:
            return False
        if t.get("cancel"):
            t["state"] = "cancelled"
        elif err:
            t["state"] = "failed"
            t["error"] = err
        else:
            t["state"] = "done"
        t["ended"] = time.time()
        self._tasks_label()
        cb = t.get("on_done")
        if cb is not None and t["state"] == "done":
            try:
                cb(t)
            except Exception:
                pass
        return False

    def _task_cancel(self, tid):
        """Cancel one task. The others keep running."""
        t = self._task_by_id(tid)
        if t is not None and t["state"] == "running":
            if t.get("phase") == "delete":
                return          # 0.9.201: too late, the source is going
            t["cancel"] = True

    def _task_size(self, src):
        if os.path.isdir(src) and not os.path.islink(src):
            n = 0
            for root, _d, files in os.walk(src):
                for f in files:
                    try:
                        n += os.path.getsize(os.path.join(root, f))
                    except OSError:
                        pass
            return n
        try:
            return os.path.getsize(src)
        except OSError:
            return 0

    def _task_copy_file(self, src, dst, task):
        # 0.9.199: a cancelled copy must not leave a half-written file in the
        # target folder, so the partial destination goes away before the task
        # reports cancelled.
        try:
            with open(src, "rb") as fi, open(dst, "wb") as fo:
                while True:
                    if task.get("cancel"):
                        raise TaskCancelled()
                    chunk = fi.read(1024 * 1024)
                    if not chunk:
                        break
                    fo.write(chunk)
                    task["done"] += len(chunk)
            try:
                shutil.copystat(src, dst)
            except OSError:
                pass
        except BaseException:
            try:
                if os.path.exists(dst):
                    os.remove(dst)
            except OSError:
                pass
            raise

    def _task_copy_any(self, src, dst, task):
        if os.path.isdir(src) and not os.path.islink(src):
            # 0.9.199: a cancelled folder copy takes its own half-written tree
            # with it. A destination that was already there is left alone -
            # deleting it could throw away files this copy never touched.
            _made = not os.path.exists(dst)
            try:
                os.makedirs(dst, exist_ok=True)
                for root, _dirs, files in os.walk(src):
                    if task.get("cancel"):
                        raise TaskCancelled()
                    rel = os.path.relpath(root, src)
                    target = dst if rel == "." else os.path.join(dst, rel)
                    os.makedirs(target, exist_ok=True)
                    for f in files:
                        self._task_copy_file(os.path.join(root, f),
                                             os.path.join(target, f), task)
            except BaseException:
                if _made:
                    try:
                        shutil.rmtree(dst, ignore_errors=True)
                    except Exception:
                        pass
                raise
        else:
            self._task_copy_file(src, dst, task)

    def _confirm(self, title, message, ok_label=None, danger=True):
        """0.9.242: the app's own question box, the same one the secrets vault
        uses. The stock Gtk.MessageDialog was a light grey box with a question
        mark in a dark app, its buttons ignored the interface language, and
        Enter answered OK, which is the destructive answer."""
        return zt_confirm(
            getattr(self.app, "win", None), title, message,
            ok_label or loc(self.app, "OK", "موافق"), danger=danger)

    def _tasks_dialog(self):
        d = Gtk.Dialog(title=loc(self.app, "Tasks", "مهام"),
                       transient_for=getattr(self.app, "win", None),
                       modal=False)
        zt_skin(d)
        d.set_default_size(640, 340)
        d.move(470, 120)
        d.add_button(loc(self.app, "Close", "إغلاق"), Gtk.ResponseType.CLOSE)
        # 0.9.202: this button only closes the window - it must not read
        # like the per-task cancel that sits on the same screen.
        try:
            _cb = d.get_widget_for_response(Gtk.ResponseType.CLOSE)
            if _cb is not None:
                _cb.set_label(loc(self.app, "Close", "إغلاق"))
        except Exception:
            pass
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin=6)
        d.get_content_area().pack_start(box, True, True, 0)
        rows = {}

        def build():
            for ch in list(box.get_children()):
                box.remove(ch)
            rows.clear()
            if not self.tasks:
                box.pack_start(Gtk.Label(label=loc(
                    self.app, "No file operations yet.",
                    "مفيش عمليات ملفات لسه."), xalign=0), False, False, 0)
            for t in self.tasks:
                holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                 spacing=2)
                r = Gtk.Box(spacing=6)
                lab = Gtk.Label(xalign=0)
                lab.set_ellipsize(3)
                lab.set_size_request(230, -1)
                r.pack_start(lab, True, True, 0)
                pb = Gtk.ProgressBar()
                pb.set_size_request(150, -1)
                r.pack_start(pb, False, False, 0)
                st = Gtk.Label(xalign=1)
                st.get_style_context().add_class("zt-task-state")
                st.set_size_request(110, -1)
                r.pack_start(st, False, False, 0)
                cb = Gtk.Button(label=loc(self.app, "Cancel", "إلغاء"))
                cb.connect("clicked",
                           lambda _b, tid=t["id"]: self._task_cancel(tid))
                r.pack_start(cb, False, False, 0)
                holder.pack_start(r, False, False, 0)
                erl = Gtk.Label(xalign=0, wrap=True)
                erl.get_style_context().add_class("zt-task-error")
                erl.set_no_show_all(True)
                holder.pack_start(erl, False, False, 0)
                box.pack_start(holder, False, False, 0)
                rows[t["id"]] = (lab, pb, st, cb, erl)
            box.show_all()

        def refresh():
            if len(rows) != len(self.tasks):
                build()
            for t in self.tasks:
                w = rows.get(t["id"])
                if not w:
                    continue
                lab, pb, st, cb, erl = w
                lab.set_text(t["label"])
                if t["total"]:
                    pb.set_fraction(min(1.0, t["done"] / float(t["total"])))
                elif t["state"] == "running":
                    pb.pulse()
                if t["state"] == "running":
                    _el = int(time.time() - t["started"])
                    if _el < 1:
                        st.set_text(loc(self.app, "running now",
                                        "شغالة الآن"))
                    else:
                        # 0.9.281: "شغالة من %s ث" was clipped to "شغالة من ٢ ت"
                        # - the label had no room for the last letter.
                        st.set_text(ar_num(self.app, loc(
                            self.app, "running %ds", "شغالة %s ث") % _el))
                    erl.hide()
                elif t["state"] == "failed":
                    st.set_text(loc(self.app, "failed", "فشلت"))
                    erl.set_text(t["error"])
                    erl.show()
                else:
                    st.set_text(_TASK_STATE_AR.get(
                        t["state"], t["state"]) if self.app.conf.get(
                            "language", "en") == "ar" else t["state"])
                    erl.hide()
                # 0.9.201: no cancel once the source is being deleted -
                # the button says what is happening instead of pretending.
                if t["state"] == "running" and t.get("phase") == "delete":
                    cb.set_label(loc(
                        self.app, "deleting source - not cancellable",
                        "بيحذف المصدر — مش قابل للإلغاء"))
                    cb.set_tooltip_text(_tt(cb, loc(
                        self.app,
                        "the copy is complete, the source is being removed",
                        "النسخة كاملة والمصدر بيتمسح")))
                    cb.set_sensitive(False)
                else:
                    cb.set_label(loc(self.app, "Cancel", "إلغاء"))
                    cb.set_sensitive(t["state"] == "running")
            return True

        build()
        refresh()
        GLib.timeout_add(300, refresh)
        d.connect("response", lambda dl, _r: dl.destroy())
        d.show_all()
        return d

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
                self._show_err(t(self.app, '%s failed: %s')% (label, err))
        elif on_done:
            on_done(res)
        return False

    # ---------- per-file transfer progress (0.9.6) ----------
    def _prog_reset(self, total):
        self._prog_total = max(1, int(total))
        self._prog_i = 0
        self._prog_frac = 0.0
        self._prog_visible = True
        GLib.idle_add(self._prog_show, 0.0,
                          _prog_label(self.app, 0, self._prog_total))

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
                      _prog_label(self.app, self._prog_i, self._prog_total,
                                  name))

    def _prog_bytes(self, done, size):
        if not size:
            # server did not report a size: show bytes moved, no fraction
            if done - getattr(self, "_prog_done", 0) < 256 * 1024:
                return
            self._prog_done = done
            GLib.idle_add(self._prog_show, self._prog_frac,
                          _prog_label(self.app, self._prog_i,
                                      self._prog_total, fm_hsize(done)))
            return
        f = min(1.0, done / float(size))
        if f < 1.0 and f <= self._prog_frac + 0.02:
            return
        self._prog_frac = f
        GLib.idle_add(
            self._prog_show,
            (self._prog_i - 1 + f) / float(self._prog_total),
            "%s  %s / %s" % (_prog_label(self.app, self._prog_i,
                                         self._prog_total),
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
        self._git_line()

    def _git_line(self):
        """0.9.222: show "⎇ branch · N changed" when this folder is in a git
        work tree, hide the label otherwise. A remote pane has no local git."""
        try:
            info = None if self._remote() else git_status_summary(self.cwd)
        except Exception:
            info = None
        if not info:
            self.git_label.hide()
            return
        branch, n = info
        if not n:
            txt = "\u2387 %s" % branch
        else:
            txt = "\u2387 %s \u00b7 %s" % (branch, ar_counted(
                self.app, n, "%d changed", "تغيير واحد", "تغييرين",
                "تغييرات", "تغيير"))
        self.git_label.set_text(txt)
        self.git_label.show()

    def _fetch_rows(self):
        """worker-thread listing; raises so the job machinery reports it"""
        return self.backend.ls(self.cwd)

    def _populate(self, raw_rows):
        self._show_err("")   # a good listing clears any prior error line
        # row 210: the model below is only ever appended to, so without this a
        # failed or empty listing left the previous folder's rows on screen
        # under a small error line - the user reads them as this folder's
        # contents and can act on them.
        self.store.clear()
        rows = fm_sort_rows(fm_filter_rows(raw_rows, self.show_hidden,
                                           self.filter_text), self.sort_mode)
        if not rows and not self._err_active:
            if raw_rows:
                self._show_note(t(self.app, '%s %s - press . to show hidden files')% (
                    ar_num(self.app, t(self.app, '%d hidden item(s) in')% len(raw_rows)),
                    self.cwd))
            else:
                self._show_note("%s %s" % (
                    ar_num(self.app, t(self.app, '0 entries in')), self.cwd))
        elif rows and self._note_active:
            self._hide_note()
        pal = effective_palette(self.app.conf)
        # 0.9.314: one git status per listing, so every row can say its own
        # state instead of only the folder line saying "N changed".
        marks = {} if self._remote() else git_file_marks(self.cwd)
        for n, isd, size, mt in rows[:500]:
            full = os.path.join(self.cwd, n)
            exe = (not isd) and not self._remote() and os.access(full, os.X_OK)
            label = n
            mk = marks.get(n) if not isd else None
            if mk:
                label = "%s %s" % (mk, n)
            self.store.append([fm_icon_pixbuf(n, isd, exe), label, isd,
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
            self._show_err(t(self.app, 'find works on local folders only (the remote side has no shell)'))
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
            self._show_note(t(self.app, 'no matches'))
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
        # 0.9.268: the count used to be an English string pushed into the path
        # bar ("find: 1 match(es) in /home/..."), so an Arabic window showed an
        # English line and the Latin path reordered the sentence. The path bar
        # keeps the path; the count goes on the note line, in Arabic, with the
        # right plural.
        self.path.set_text(self.cwd)
        if shown == 1:
            note = t(self.app, "one result")
        elif shown == 2:
            note = t(self.app, "two results")
        else:
            # same trap as entries_note: ar_num answers a string
            note = ar_num(self.app, t(self.app, "%d results") % shown)
        self._show_note(note)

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

    @staticmethod
    def _fuzzy_score(q, s):
        """0.9.198: subsequence match with a bonus for adjacent hits and for a
        hit at the start of a path segment. Returns None when q is not in s."""
        if not q:
            return 0
        ql, sl = q.lower(), s.lower()
        pos, score, last = 0, 0, -2
        for i, ch in enumerate(sl):
            if pos < len(ql) and ch == ql[pos]:
                score += 1
                if i == last + 1:
                    score += 3
                if i == 0 or sl[i - 1] in "/_-.":
                    score += 4
                last = i
                pos += 1
        return score if pos == len(ql) else None

    def _fzf_filter(self, q, cands):
        """0.9.198: fzf as the matcher when it is installed (--filter is the
        non-interactive mode, so no tty is needed), else the built-in fuzzy
        match. Returns (matches, engine_name)."""
        if not q:
            return list(cands), ("fzf" if self._have_fzf() else "built-in")
        if self._have_fzf():
            import subprocess
            try:
                r = subprocess.run(["fzf", "--filter", q],
                                   input="\n".join(cands).encode(),
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, timeout=5)
                if r.returncode == 0:
                    out = r.stdout.decode("utf-8", "replace").splitlines()
                    return [c for c in cands if c in set(out)], "fzf"
                # 0.9.199: a broken or unhappy fzf must never leave the jump
                # dialog empty - say so in the log and match in-process.
                log_crash_line("fzf --filter rc=%s, using built-in matcher"
                               % r.returncode)
            except (OSError, subprocess.TimeoutExpired) as e:
                log_crash_line("fzf --filter failed (%r), using built-in "
                               "matcher" % (e,))
        scored = [(self._fuzzy_score(q, c), c) for c in cands]
        hits = [(sc, c) for sc, c in scored if sc is not None]
        hits.sort(key=lambda t: -t[0])
        return [c for _sc, c in hits], "built-in"

    def _have_fzf(self):
        if not hasattr(self, "_fzf_path"):
            self._fzf_path = None
            for d in os.environ.get("PATH", "").split(os.pathsep):
                exe = os.path.join(d, "fzf")
                if os.access(exe, os.X_OK):
                    self._fzf_path = exe
                    break
        return self._fzf_path is not None

    def _jump_dialog(self):
        win = getattr(self.app, "win", None)
        d = Gtk.Dialog(title=t(self.app, "Jump to folder"), transient_for=win,
                       flags=Gtk.DialogFlags.MODAL)
        zt_skin(d)
        d.add_button(t(self.app, "Close"), Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        entry = Gtk.SearchEntry()
        entry.set_placeholder_text(t(self.app, "type to filter..."))
        box.pack_start(entry, False, False, 0)
        engine = Gtk.Label(xalign=0, margin=2)
        engine.get_style_context().add_class("dim-label")
        box.pack_start(engine, False, False, 0)
        lb = Gtk.ListBox()
        scr = Gtk.ScrolledWindow()
        scr.set_size_request(380, 260)
        scr.add(lb)
        box.pack_start(scr, True, True, 0)
        cands = self._jump_candidates()
        # 0.9.198: the folder you are standing in is a candidate too, so the
        # jump reaches subfolders without leaving the panel.
        try:
            for nm in sorted(os.listdir(self.cwd)):
                full = os.path.join(self.cwd, nm)
                if os.path.isdir(full) and full not in cands:
                    cands.append(full)
        except OSError:
            pass
        if self.cwd not in cands:
            cands.insert(0, self.cwd)

        def refill(*_a):
            q = entry.get_text().strip()
            for ch in list(lb.get_children()):
                lb.remove(ch)
            hits, eng = self._fzf_filter(q, cands)
            engine.set_text(t(self.app, "match: fzf") if eng == "fzf"
                            else t(self.app, "match: built-in fuzzy"))
            for p in hits[:200]:
                row = Gtk.ListBoxRow()
                row.path = p
                row.add(Gtk.Label(label=p, xalign=0, margin=4))
                lb.add(row)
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
            self._show_err(t(self.app, 'dual view needs the full zterminal window'))

    def _copy_to_other(self, _b=None):
        peer = getattr(self, "peer", None)
        if peer is None:
            self._show_err(t(self.app, 'no second pane - press the dual-pane button first'))
            return
        rows = self._selected_rows()
        if not rows:
            return
        src_remote = self._remote()
        dst_remote = peer._remote()
        if src_remote and dst_remote:
            self._show_err(t(self.app, 'both panes show the remote; nothing to copy between'))
            return

        def work():
            import shutil
            self._prog_reset(len(rows))
            done, failed = 0, []
            for full, isd, _name in rows:
                self._prog_file(os.path.basename(full))
                dst = os.path.join(peer.cwd, os.path.basename(full))
                try:
                    if src_remote:
                        self.backend.get(full, dst, callback=self._xfer_cb())
                    elif dst_remote:
                        peer.backend.put(full, dst, callback=self._xfer_cb())
                    elif isd:
                        # 0.9.56: symlinks=True copies links as links, so a
                        # dangling one inside the folder is preserved instead
                        # of being opened and aborting the whole copy.
                        shutil.copytree(full, dst, symlinks=True,
                                        dirs_exist_ok=True)
                    elif os.path.islink(full):
                        _relink(full, dst)
                    else:
                        shutil.copy2(full, dst)
                    done += 1
                except Exception as e:
                    failed.append("%s: %s" % (_name, e))
            self._copy_report = (done, failed)

        def _fin(_r):
            peer.reload()
            done, failed = getattr(self, "_copy_report", (0, []))
            if failed:
                self._show_err(t(self.app, 'copied %d item(s), %d skipped: %s')% (
                    done, len(failed), "; ".join(failed[:3])))
            return False

        self._start_job("copy to other pane", work, _fin)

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
                x.set_tooltip_text(_tt(x, "close this folder tab"))
                x.connect("clicked", lambda _b, j=i: self._fm_tab_close(j))
                self.tabbar.pack_start(x, False, False, 0)
        plus = Gtk.Button(label="+")
        plus.set_tooltip_text(_tt(plus, "new folder tab"))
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

    def _ask_continue(self, title, text):
        m = Gtk.MessageDialog(transient_for=self.app.win, modal=True,
                              message_type=Gtk.MessageType.WARNING, text=title)
        zt_skin(m)
        m.format_secondary_text(text)
        m.add_button(loc(self.app, "Cancel", "إلغاء"),
                     Gtk.ResponseType.CANCEL)
        m.add_button(loc(self.app, "Connect anyway", "اتصل برضه"),
                     Gtk.ResponseType.OK)
        r = m.run()
        m.destroy()
        return r == Gtk.ResponseType.OK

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
            show_error_dialog(self.app.win, "Remote browsing is unavailable",
                              "The SFTP support module (sftp_backend.py) is "
                              "missing or failed to load, so the SSH button "
                              "cannot browse a remote machine. Reinstall the "
                              "zterminal package (sudo apt install --reinstall "
                              "zterminal).")
            return
        d = Gtk.Dialog(title="Browse remote (SFTP / FTP / FTPS)", transient_for=self.app.win,
                       flags=Gtk.DialogFlags.MODAL)
        zt_skin(d)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=10)
        # 0.9.312: 420px is what the longest Arabic placeholder needs at the
        # smallest window the app runs in; narrower and GTK cuts the text.
        bx.set_size_request(420, -1)
        proto = Gtk.ComboBoxText()
        for pid, lab in (("sftp", "SFTP (over SSH, port 22)"),
                         ("ftp", "FTP (plain, port 21)"),
                         ("ftps", "FTPS (FTP over TLS, port 21)"),
                         ("ftpsi", "FTPS implicit (port 990)")):
            proto.append(pid, lab)
        proto.set_active_id("sftp")
        # 0.9.310: these four were _tr(...) and _proto wrote raw English, so an
        # Arabic dialog carried "user@host", "port (22)" and a truncated
        # "password (optional - empty us...". loc() takes the app explicitly
        # (no global to be missing) and every string is short enough to fit.
        host = Gtk.Entry()
        host.set_placeholder_text(loc(self.app, "user@host",
                                      "المستخدم@الخادم"))
        port = Gtk.Entry()
        port.set_placeholder_text(loc(self.app, "port (22)",
                                      "البورت (22)"))
        pw = Gtk.Entry(); pw.set_visibility(False)
        pw.set_placeholder_text(loc(self.app, "password (optional)",
                                    "كلمة السر (اختياري)"))
        keyf = Gtk.Entry()
        keyf.set_placeholder_text(loc(self.app, "key file (optional)",
                                      "ملف المفتاح (اختياري)"))
        def _proto(c):
            p = c.get_active_id()
            # 0.9.309: a key file is an SFTP thing; on plain FTP and FTPS the
            # row is hidden instead of asking for something the protocol
            # cannot use. (The frame for this one is still owed.)
            keyf.set_visible(p == "sftp")
            _pt = "22" if p == "sftp" else "990" if p == "ftpsi" else "21"
            port.set_placeholder_text(loc(self.app, "port (%s)" % _pt,
                                          "البورت (%s)" % _pt))
            if p == "sftp":
                pw.set_placeholder_text(loc(self.app, "password (optional)",
                                            "كلمة السر (اختياري)"))
            else:
                pw.set_placeholder_text(loc(
                    self.app, "password (empty = anonymous)",
                    "كلمة السر (فاضية = مجهول)"))
        proto.connect("changed", _proto)
        _proto(proto)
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
        # 0.9.312: with no saved profiles this picker had no title and no
        # items - a blank dropdown the user could only stare at. It is only
        # built when there is something to pick.
        combo = Gtk.ComboBoxText()
        for n in profs:
            combo.append(n, n)
        if not profs:
            combo = None
        pwnote = Gtk.Label(label="", xalign=0, wrap=True)
        bx.pack_start(pwnote, False, False, 0)
        def _pick(c):
            pid = c.get_active_id()
            pwnote.set_text("")
            if pid:
                if not profs[pid].get("password"):
                    pwnote.set_text(t(self.app, "profile '%s' has NO saved password (read from %s): type it in the password box, or only keys are tried")% (pid, conf_read_path("ssh.json")))
                else:
                    pwnote.set_text(t(self.app, "profile '%s': password stored (%d characters), filled into the password box. Password login is used, keys are skipped unless a key file is set.")% (pid, len(profs[pid]["password"])))
                host.set_text(profs[pid]["host"])
                port.set_text(profs[pid].get("port", "22"))
                if profs[pid].get("key"):
                    keyf.set_text(profs[pid]["key"])
                if profs[pid].get("password"):
                    pw.set_text(profs[pid]["password"])
        if combo is not None:
            combo.connect("changed", _pick)
            bx.pack_start(combo, False, False, 0)
        d.get_content_area().pack_start(bx, True, True, 0)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK and host.get_text().strip():
            pid = proto.get_active_id()
            htxt = host.get_text().strip()
            if pid == "sftp" and not pw.get_text() and not keyf.get_text().strip():
                import glob as _g
                if not _g.glob(os.path.expanduser("~/.ssh/id_*")):
                    if not self._ask_continue(
                            "No password and no key file",
                            "The password box is empty and there is no key "
                            "file, and no default key in ~/.ssh. The server "
                            "will almost certainly refuse. Connect anyway?"):
                        d.destroy()
                        return
                else:
                    self.app.win.set_tooltip_text(None)

            # 0.9.23: read every widget NOW, on the GTK thread, while the
            # dialog is alive. _mk runs in a worker thread later; reading
            # Gtk.Entry there (after the dialog is closed) lost the port and
            # the password.
            v_port = port.get_text().strip()
            v_pw = pw.get_text()
            v_key = keyf.get_text().strip()
            d.hide()

            def _mk():
                if pid == "sftp":
                    _gone = missing_ssh_tools(("ssh", "sftp"))
                    if _gone:
                        raise BackendError(loc(
                            self.app,
                            "missing on this machine: %s - the SFTP file "
                            "manager runs the openssh client",
                            "مش موجود على الجهاز: %s — مدير الملفات بيعتمد "
                            "على عميل openssh") % ", ".join(_gone))
                    nb = SFTPBackend(htxt, v_port or "22",
                                     password=v_pw or None,
                                     key=v_key or None)
                    nb.ls(".")   # fail NOW with a readable error
                    nb.probe_auth()
                else:
                    if FTPBackend is None:
                        raise BackendError("FTP support is missing from this install")
                    user, _, hh = htxt.rpartition("@")
                    nb = FTPBackend(
                        hh,
                        v_port
                        or ("990" if pid == "ftpsi" else "21"),
                        user, v_pw, tls=pid.startswith("ftps"),
                        implicit=(pid == "ftpsi"))
                    nb.check()
                return nb

            def _connected(nb):
                self.backend = SafeBackend(nb, self._show_err)
                self.view_remote = True
                am = getattr(nb, "auth_method", "")
                if am:
                    self.net_btn.set_tooltip_text(_tt(self.net_btn, "connected, authenticated by: " + am))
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
                zt_skin(m)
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
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
            return
        if not self._remote():
            return
        d = Gtk.FileChooserDialog(title="Upload to remote", transient_for=self.app.win,
                                  action=Gtk.FileChooserAction.OPEN)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Upload", "ارفع"), Gtk.ResponseType.OK)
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

    def _sync_roots(self):
        """0.9.56: which two folders sync compares - the folders on screen.

        The local side used to come from this panel's own saved local cwd,
        which is only written when Tab flips THIS panel between local and
        remote. In dual pane the second folder is a separate FilePanel, so
        that variable was empty and sync compared the remote folder with the
        home directory instead of the folder shown beside it. The folder
        shown in the other pane now wins for the side it is showing, and the
        connection used is the panel that actually holds it.
        Returns (local_root, remote_root, backend_or_None)."""
        p = getattr(self, "peer", None)
        rem = self if self.backend is not None else (
            p if (p is not None and p.backend is not None) else None)
        if rem is None:
            lroot = (self.cwd if not self.view_remote
                     else (self._saved_local_cwd or os.path.expanduser("~")))
            return (lroot, "", None)
        loc = p if (p is not None and p is not rem and not p.view_remote) else None
        if loc is not None:
            lroot = loc.cwd
        else:
            lroot = (self.cwd if not self.view_remote
                     else (self._saved_local_cwd or os.path.expanduser("~")))
        rroot = (rem.cwd if rem.view_remote
                 else (rem._saved_remote_cwd or getattr(rem.backend, "home", "") or "."))
        return (lroot, rroot, rem.backend)

    def _sync_up(self, b):
        """0.9.25: two-way, conflict-detecting folder sync. Shows the plan
        first. A file changed on BOTH sides is a conflict: it is never
        overwritten; you choose to skip it or keep both. NOTHING is deleted."""
        lroot, rroot, _sbe = self._sync_roots()
        if _sbe is None:
            self._show_err(t(self.app, 'sync needs a connected remote (SFTP/FTP): connect, then Tab flips local/remote'))
            return
        self._sync_backend = _sbe
        try:
            plan = ZW.plan_sync2(lroot, rroot, _sbe.ls,
                                 manifest=ZW.load_manifest(self.app.conf_base(), _sbe.host))
        except Exception as e:
            self._show_err(t(self.app, 'sync: %s')% e)
            return
        ups, dns, cons = plan["uploads"], plan["downloads"], plan["conflicts"]
        self._sync_plan = plan
        if not ups and not dns and not cons and not plan["mkdirs"] and not plan["lmkdirs"]:
            self._show_note(t(self.app, 'sync: %s and %s already match')% (lroot, rroot))
            return
        tot = sum(u[2] for u in ups)
        dtot = sum(u[2] for u in dns)
        lines = ["up: " + os.path.relpath(u[0], lroot) for u in ups[:6]]
        lines += ["down: " + os.path.relpath(u[1], lroot) for u in dns[:6]]
        lines += ["CONFLICT: " + os.path.relpath(u[0], lroot) for u in cons[:8]]
        d = Gtk.MessageDialog(transient_for=self.app.win, flags=Gtk.DialogFlags.MODAL,
                              type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                              text=_sync_summary(
                                  self.app, lroot, rroot, len(ups),
                                  tot // 1024, len(dns), dtot // 1024,
                                  len(cons)))
        zt_skin(d)
        d.format_secondary_text(loc(
            self.app,
            "Nothing is deleted and nothing is overwritten. A conflict means "
            "the file changed on both sides since the last sync: 'Skip "
            "conflicts' leaves both copies as they are, 'Keep both' also "
            "uploads your local copy next to the remote one as "
            "NAME.local-DATE.%s\n\n%s",
            "مفيش حاجة بتتمسح ومفيش حاجة بتتكتب فوق التانية. التعارض معناه إن "
            "الملف اتغيّر من الناحيتين من آخر مزامنة: 'Skip conflicts' بيسيب "
            "النسختين زي ما هما، و'Keep both' بيرفع نسختك المحلية جنب نسخة "
            "الريموت باسم NAME.local-DATE.%s\n\n%s") % (
                ar_num(self.app,
                       " %d حاجة اتخطت (لينكات أو ملفات خاصة)."
                       % plan["skipped"])
                if plan["skipped"] else "",
                "\n".join(lines) + ("\n..." if len(ups) + len(dns) + len(cons) > len(lines) else "")))
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"),
                      Gtk.ResponseType.CANCEL,
                      loc(self.app, "Skip conflicts", "اتخطى التعارضات"),
                      Gtk.ResponseType.OK,
                      loc(self.app, "Keep both", "احتفظ بالاتنين"),
                      Gtk.ResponseType.YES)
        r = d.run()
        d.destroy()
        if r in (Gtk.ResponseType.OK, Gtk.ResponseType.YES):
            self._sync_do(ups, plan["mkdirs"], downloads=dns, lmkdirs=plan["lmkdirs"],
                          keep_both=cons if r == Gtk.ResponseType.YES else ())

    def _sync_do(self, ups, mks, on_done=None, downloads=(), lmkdirs=(), keep_both=()):
        # 0.9.56: the connection may live in the other pane of a dual pane
        be = getattr(self, "_sync_backend", None) or self.backend

        def work():
            for m in mks:
                try:
                    be.mkdir(m)
                except Exception:
                    pass
            for m in lmkdirs:
                os.makedirs(m, exist_ok=True)
            n = 0
            base = self.app.conf_base()
            man = ZW.load_manifest(base, be.host)
            for lf, rf, _sz in ups:
                be.put(lf, rf)
                ZW.record_uploads(man, [(lf, rf, _sz)])
                n += 1
            for rf, lf, _sz in downloads:
                os.makedirs(os.path.dirname(lf), exist_ok=True)
                be.get(rf, lf)
                try:
                    st = os.stat(lf)
                    man[rf] = [st.st_size, int(st.st_mtime), _sz, int(time.time())]
                except OSError:
                    pass
                n += 1
            for lf, rf, _sz in keep_both:
                be.put(lf, ZW.keep_both_name(rf))
                n += 1
            try:
                ZW.save_manifest(base, be.host, man)
            except Exception:
                pass
            return n

        total = len(ups) + len(downloads) + len(keep_both)
        self._start_job("sync (%d)" % total, work,
                        lambda r: (self.reload(), self._show_note(t(self.app, 'sync: %s file(s) transferred')% r),
                                   on_done(r) if on_done else None), None)

    def _download(self, b):
        if getattr(self, "archive", None):
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
            return
        if not self._remote():
            return
        full, isd = self.selected()
        if not full or isd:
            return
        d = Gtk.FileChooserDialog(title="Download to", transient_for=self.app.win,
                                  action=Gtk.FileChooserAction.SAVE)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.set_current_name(os.path.basename(full))
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Save", "احفظ"), Gtk.ResponseType.OK)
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
                self._show_note(t(self.app, 'archive view (read-only) - up^ to leave'))
            elif ZV.is_viewable(os.path.basename(full)):
                self._view_files(full)
            else:
                self._open_with(None)
        elif self._remote() and ZV.is_viewable(os.path.basename(full)):
            self._view_remote(full)

    def _view_files(self, full):
        """0.9.24: images / PDFs open in the built-in viewer; next and
        previous walk the viewable files of the same folder."""
        try:
            d = os.path.dirname(full)
            sib = sorted(os.path.join(d, n) for n in os.listdir(d)
                         if ZV.is_viewable(n) and os.path.isfile(os.path.join(d, n)))
            idx = sib.index(full) if full in sib else 0
            if full not in sib:
                sib = [full]
            ZV.Viewer(self.app.win, sib, idx)
        except Exception as e:
            self._show_err(t(self.app, 'viewer: %s')% e)

    def _view_remote(self, full):
        """SFTP/FTP: download to a private temp file, then view it."""
        name = os.path.basename(full)
        tdir = tempfile.mkdtemp(prefix="zt-rview-")
        os.chmod(tdir, 0o700)
        dst = os.path.join(tdir, name)

        def done(_res):
            try:
                ZV.Viewer(self.app.win, [dst], 0, cleanup=[dst],
                          title_names=["%s (remote)" % name])
            except Exception as e:
                self._show_err(t(self.app, 'viewer: %s')% e)

        self._start_job("view " + name,
                        lambda: self.backend.get(full, dst), done, None,
                        cancellable=False)

    def _vis_extend(self, *_a):
        """0.9.199: with visual mode on, the marked range follows the cursor."""
        if self._vis_anchor is None:
            return
        cur = self.view.get_cursor()[0]
        if cur is None:
            return
        try:
            self.view.get_selection().select_range(self._vis_anchor, cur)
        except Exception:
            pass

    def _name_color(self, _col, cell, model, it, _data):
        """0.9.283: name colour for one row, decided at draw time."""
        try:
            path = model.get_path(it)
            if self.view.get_selection().path_is_selected(path):
                acc = effective_palette(self.app.conf)["accent"]
                cell.set_property("foreground",
                                  "#000000" if _lum(acc) > 0.35 else "#ffffff")
            else:
                cell.set_property("foreground", model.get_value(it, 3) or "")
        except Exception:
            pass

    def _sel_count(self, *_a):
        """0.9.198: how many rows are marked, so a multi-select is visible."""
        try:
            model, paths = self.view.get_selection().get_selected_rows()
            n = len(paths)
        except Exception:
            return
        if n > 1:
            # 0.9.199: format first, then swap the digits - %d needs the
            # number, and ar_num returns the Arabic-Indic string.
            self._show_note(ar_num(self.app,
                                   t(self.app, "%d selected") % n))
        elif getattr(self, "_note_active", False):
            self._hide_note()

    def _preview_collapse(self):
        """0.9.208: nothing selected - the splitter sits at the bottom so the
        list has the whole panel."""
        try:
            h = self.body_pane.get_allocated_height()
            if h > 0:
                self.body_pane.set_position(h)
        except Exception:
            pass
        return False

    def _preview_expand(self, height=150):
        """0.9.208: a file is selected - open 150 px at the bottom.

        row 205: the PDF viewer asks for more (240 px) because two pages plus
        the counter need the room; the guard scales with the request so a short
        panel still opens what it can."""
        try:
            h = self.body_pane.get_allocated_height()
            # a short panel still opens a usable band: take the request, but
            # never more than 60% of the panel, and leave the list 40 px
            want = min(height, max(60, int(h * 0.6)))
            if h > want + 40:
                self.body_pane.set_position(h - want)
        except Exception:
            pass
        return False

    def _preview_sel(self, sel):
        if getattr(self, "view_mode", "list") == "miller":
            GLib.idle_add(self._miller_update_third)
        full, isd = self.selected()
        buf = self.preview.get_buffer()
        if not full or isd:
            buf.set_text("")
            self.preview_stack.set_visible_child_name("text")
            # 0.9.208: no selection - the splitter goes all the way down, so
            # the list owns the panel and there is no empty band under it.
            GLib.idle_add(self._preview_collapse)
            return
        # 0.9.208: a file is picked - the splitter opens 150 px from the
        # bottom, taken out of the list. The panel does not change height.
        GLib.idle_add(self._preview_expand)
        if not self.backend and full.lower().endswith(IMG_EXTS):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(full, 220, 140, True)
                self.image.set_from_pixbuf(pb)
                self.preview_stack.set_visible_child_name("image")
                return
            except Exception:
                pass
        if not self.backend and full.lower().endswith(".pdf"):
            if self._pdf_load(full):
                self.preview_stack.set_size_request(-1, 170)
                self.preview_stack.set_visible_child_name("pdf")
                self._pdf_band(True)
                GLib.idle_add(self._preview_expand, 150)
                return
            self.preview_stack.set_visible_child_name("text")
            # row 205: no silent dead button - say what is missing and where
            buf.set_text(loc(
                self.app,
                "PDF preview needs poppler-utils (pdftoppm and pdfinfo), "
                "which is not installed on this machine. The file is %s",
                "معاينة PDF محتاجة poppler-utils (pdftoppm) وهو مش مثبّت على "
                "الجهاز ده. الملف: %s") % full)
            return
        self.preview_stack.set_size_request(-1, 140)
        self._pdf_band(False)
        self.preview_stack.set_visible_child_name("text")
        _name = os.path.basename(full)
        _no = loc(self.app, "no preview for %s (binary or unreadable)",
                  "مفيش معاينة لـ%s (ملف ثنائي أو مش مقروء)") % _name
        if self._remote():
            try:
                buf.set_text(self.backend.read_head(full).decode("utf-8"))
            except (UnicodeDecodeError, OSError, Exception):
                buf.set_text(_no)
            return
        # 0.9.208: a file we cannot show says so - a blank preview looked
        # like a broken window instead of an unsupported file.
        try:
            if os.path.getsize(full) < 100000:
                with open(full, "rb") as f:
                    data = f.read(8000)
                buf.set_text(data.decode("utf-8"))
            else:
                buf.set_text(loc(self.app, "(file too large to preview)",
                                 "(الملف كبير على المعاينة)"))
        except (OSError, UnicodeDecodeError):
            buf.set_text(_no)

    # ---------- PDF preview (row 205) ----------
    PDF_DPI = 70

    def _pdf_view(self):
        """Two pages at a time, prev/next, a page counter and a zoom.

        Rendering is pdftoppm (poppler-utils) run as a child process, so
        nothing is vendored into the package: when the tool is missing the
        preview says so in one line instead of showing a dead button."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        row = Gtk.Box(spacing=4)
        self.pdf_prev = Gtk.Button(label="<")
        self.pdf_next = Gtk.Button(label=">")
        self.pdf_label = Gtk.Label(label="")
        self.pdf_zoom_out = Gtk.Button(label="-")
        self.pdf_zoom_in = Gtk.Button(label="+")
        self.pdf_prev.set_tooltip_text(t(self.app, "previous pages"))
        self.pdf_next.set_tooltip_text(t(self.app, "next pages"))
        self.pdf_zoom_in.set_tooltip_text(t(self.app, "zoom in"))
        self.pdf_zoom_out.set_tooltip_text(t(self.app, "zoom out"))
        self.pdf_prev.connect("clicked", lambda _b: self._pdf_step(-2))
        self.pdf_next.connect("clicked", lambda _b: self._pdf_step(2))
        self.pdf_zoom_in.connect("clicked", lambda _b: self._pdf_zoom_by(1))
        self.pdf_zoom_out.connect("clicked", lambda _b: self._pdf_zoom_by(-1))
        row.pack_start(self.pdf_prev, False, False, 0)
        row.pack_start(self.pdf_label, False, False, 0)
        row.pack_start(self.pdf_next, False, False, 0)
        row.pack_end(self.pdf_zoom_in, False, False, 0)
        row.pack_end(self.pdf_zoom_out, False, False, 0)
        box.pack_start(row, False, False, 0)
        imgs = Gtk.Box(spacing=6)
        imgs.set_size_request(-1, 70)       # the pages take the room they get
        self.pdf_imgs = [Gtk.Image(), Gtk.Image()]
        for im in self.pdf_imgs:
            imgs.pack_start(im, True, True, 0)
        box.pack_start(imgs, True, True, 0)
        self._pdf_path = None
        self._pdf_first = 1
        self._pdf_pages = 0
        self._pdf_dpi = self.PDF_DPI
        box.show_all()
        return box

    def _pdf_count(self, path):
        info = shutil.which("pdfinfo")
        if not info:
            return 0
        try:
            out = subprocess.run([info, path], stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL,
                                 timeout=10).stdout.decode("utf-8", "replace")
        except Exception:
            return 0
        for line in out.splitlines():
            if line.lower().startswith("pages:"):
                try:
                    return int(line.split(":", 1)[1].strip())
                except ValueError:
                    return 0
        return 0

    def _pdf_band(self, open_band):
        """Give the pages real room: the file list keeps a 200 px minimum, so
        the preview band could never open past ~40 px in the default window.
        While a PDF is shown the list minimum drops to 60 px and comes back
        for every other preview."""
        sw = self.view.get_parent()
        while sw is not None and not isinstance(sw, Gtk.ScrolledWindow):
            sw = sw.get_parent()
        if sw is None:
            return
        try:
            sw.set_min_content_height(60 if open_band else 200)
        except Exception:
            pass

    def _pdf_tools(self):
        """Both tools come from poppler-utils: pdftoppm renders, pdfinfo counts.
        A machine with only one of them would render pages and then show a wrong
        counter, so the viewer asks for both and says so once."""
        return (shutil.which("pdftoppm"), shutil.which("pdfinfo"))

    def _pdf_load(self, path):
        if not all(self._pdf_tools()):
            return False
        self._pdf_path = path
        self._pdf_pages = self._pdf_count(path)
        self._pdf_first = 1
        self._pdf_dpi = self.PDF_DPI
        return self._pdf_render()

    def _pdf_render(self):
        tool, info = self._pdf_tools()
        path = self._pdf_path
        if not tool or not info or not path or not os.path.isfile(path):
            return False
        tmp = tempfile.mkdtemp(prefix="zt-pdf-")
        shown = 0
        try:
            for slot in range(2):
                page = self._pdf_first + slot
                if self._pdf_pages and page > self._pdf_pages:
                    self.pdf_imgs[slot].clear()
                    continue
                out = os.path.join(tmp, "p%d" % page)
                try:
                    subprocess.run(
                        [tool, "-f", str(page), "-l", str(page),
                         "-r", str(self._pdf_dpi), "-png", "-singlefile",
                         path, out],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=30)
                except Exception:
                    continue
                png = out + ".png"
                if not os.path.exists(png):
                    continue
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file(png)
                    # the zoom has to show: the rendered height follows
                    # the dpi, otherwise every zoom looked identical
                    avail = self.preview_stack.get_allocated_height() or 140
                    base = max(40, min(200, int(avail) - 40))
                    h = max(30, int(base * (self._pdf_dpi / float(self.PDF_DPI))))
                    w = max(1, int(pb.get_width() * (h / float(pb.get_height()))))
                    self.pdf_imgs[slot].set_from_pixbuf(
                        pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR))
                    shown += 1
                except Exception:
                    pass
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        total = self._pdf_pages or (self._pdf_first + shown - 1)
        self.pdf_label.set_text(loc(
            self.app, "page %d / %d", "صفحة %d / %d")
            % (self._pdf_first, max(total, self._pdf_first)))
        self.pdf_prev.set_sensitive(self._pdf_first > 1)
        self.pdf_next.set_sensitive(bool(total) and self._pdf_first + 2 <= total)
        return shown > 0

    def _pdf_step(self, delta):
        if not self._pdf_path:
            return False
        total = self._pdf_pages or 1
        first = self._pdf_first + delta
        if first < 1:
            first = 1
        if total > 1 and first > total - 1:
            first = max(1, total - 1)
        if first != self._pdf_first:
            self._pdf_first = first
            self._pdf_render()
        return False

    def _pdf_zoom_by(self, step):
        if not self._pdf_path:
            return False
        # 40 dpi draws an A4 page about 330 px wide: the page is there and the
        # text is not readable. 60 dpi is the smallest size that still reads.
        self._pdf_dpi = max(60, min(180, self._pdf_dpi + step * 20))
        self._pdf_render()
        return False

    def _cd_here(self, b):
        p = self.app.current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            if l:
                l.term.feed_child(("cd %s\n" % GLib.shell_quote(self.cwd)).encode())

    def _dlg(self, title):
        """0.9.116/118: a dialog that looks like the app. The window manager's
        own titlebar carried the desktop's light theme into a dark window, so
        the title is drawn here in the same bar colour the main window uses."""
        return zt_skin(Gtk.Dialog(title=title, transient_for=self.app.win,
                                  modal=True), title)

    def _ask(self, title, placeholder="", vim=False):
        # The prompt text lives INSIDE the dialog: the window title only
        # shows in a WM-drawn titlebar (absent on undecorated/no-WM
        # sessions) and GTK's placeholder is invisible while the entry has
        # focus, so this dialog used to appear nameless.
        _k = {"New folder": "ask_newfolder", "New file": "ask_newfile",
              "Rename to": "ask_rename",
              "Bulk rename pattern": "ask_bulk"}.get(title)
        if _k:
            title = tr(self.app, _k)
        d = self._dlg(title)
        d.add_buttons(tr(self.app, "cancel"), Gtk.ResponseType.CANCEL,
                      tr(self.app, "ok"), Gtk.ResponseType.OK)
        if vim:
            e = VimEntry(placeholder)
            e.set_size_request(220, -1)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6,
                          margin=8)
            row.pack_start(e, True, True, 0)
            badge = Gtk.Label(label="INSERT")
            badge.set_width_chars(7)
            badge.set_xalign(0.5)
            row.pack_start(badge, False, False, 0)
            d.get_content_area().pack_start(row, False, False, 0)
            e.set_badge(badge)
            # 0.9.213: plain text, no markup. "&middot;" is not a Pango
            # entity, so set_markup failed and the line rendered empty - the
            # hint was in the dialog and invisible.
            # 0.9.269: the hint line is read by the user, so its words go
            # through the table. The vim mode names stay English (NORMAL /
            # INSERT name the modes); "Esc:" is interface text.
            keys = Gtk.Label(label=t(self.app, "Esc: NORMAL \u00b7 h l 0 $ w b \u00b7 "
                                         "x D dd u \u00b7 i a I A: INSERT"))
            keys.set_line_wrap(True)
            keys.set_max_width_chars(48)
            keys.set_xalign(0)
            keys.set_margin_start(10)
            keys.set_margin_end(10)
            keys.set_margin_bottom(8)
            d.get_content_area().pack_start(keys, False, False, 0)
        else:
            e = HintEntry(placeholder, show_focused=True, margin=8)
            e.set_size_request(220, -1)
            d.get_content_area().pack_start(e, True, True, 0)
        if vim:
            # 0.9.214: measured - when the dialog itself holds the focus the
            # entry's handler never saw Escape and the dialog closed at once.
            # The dialog decides instead: first Esc = NORMAL, second = cancel.
            def _vim_keys(_d, ev):
                if ev.keyval != Gdk.KEY_Escape:
                    return False
                if e.mode == "INSERT":
                    e.to_normal()
                    return True
                _d.response(Gtk.ResponseType.CANCEL)
                return True
            d.connect("key-press-event", _vim_keys)
            d.set_default_response(Gtk.ResponseType.OK)
            e.set_activates_default(True)

            def _vim_focus():
                e.grab_focus()
                try:
                    w = d.get_window()
                    if w is not None:
                        w.focus(Gdk.CURRENT_TIME)
                except Exception:
                    pass
                return False
            GLib.timeout_add(150, _vim_focus)
        else:
            _entry_dialog_keys(d, e)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        val = e.get_text().strip()
        d.destroy()
        return val if ok else None

    # ---------- file ops ----------
    def _mkdir(self, b):
        n = self._ask("New folder", vim=True)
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
        n = self._ask("New file", vim=True)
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
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
            return
        full, _ = self.selected()
        if not full:
            return
        n = self._ask("Rename to", os.path.basename(full), vim=True)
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
        """0.9.114: the plan is shown before anything moves, and the finished
        rename is kept so one button takes it back."""
        rows = self._selected_rows()
        if not rows:
            return
        pat = self._ask("Bulk rename pattern", "{base}_{n}{ext}")
        if pat is None:
            return          # cancelled
        # the hint in the entry is only a placeholder, so an empty answer
        # means the default pattern the hint shows
        pat = pat.strip() or "{base}_{n}{ext}"
        names = [r[2] for r in rows]
        new_names = bulk_rename_names(names, pat)
        if len(set(new_names)) != len(new_names):
            self._say(loc(self.app,
                          "Bulk rename refused: two files would get the same name",
                          "التسمية الجماعية اترفضت: ملفين هياخدوا نفس الاسم"), True)
            return
        plan = [(full, isd, old_n, new_n)
                for (full, isd, old_n), new_n in zip(rows, new_names)
                if new_n != old_n]
        if not plan:
            self._say(loc(self.app, "Bulk rename: the pattern changes nothing",
                          "التسمية الجماعية: النمط مش بيغيّر حاجة"))
            return
        shown = ["%s  ->  %s" % (old, new) for _f, _i, old, new in plan[:40]]
        if len(plan) > 40:
            shown.append("... +%d" % (len(plan) - 40))
        d = self._dlg(loc(self.app, "Bulk rename preview",
                          "معاينة التسمية الجماعية"))
        _xa = 1 if self.app.conf.get("language", "en") == "ar" else 0
        d.add_button(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL)
        d.add_button(loc(self.app, "Apply", "طبّق"), Gtk.ResponseType.OK)
        head = Gtk.Label()
        head.set_markup("<b>%s</b>" % GLib.markup_escape_text(
            loc(self.app, "%s files", "%s ملف") % ar_num(self.app, len(plan))))
        head.set_xalign(_xa)
        d.get_content_area().pack_start(head, False, False, 6)
        lbl = Gtk.Label(label="\n".join(shown))
        lbl.set_xalign(_xa)
        lbl.set_selectable(True)
        # 0.9.118: no scroll area here. The plan is capped at 40 lines, so it
        # never needed one, and the empty scrollbar trough drew a faint pale
        # strip inside the text block.
        d.get_content_area().pack_start(lbl, True, True, 6)
        d.show_all()
        d.set_default_response(Gtk.ResponseType.OK)
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.OK:
            self._say(loc(self.app, "Bulk rename cancelled - nothing changed",
                          "اتلغت التسمية الجماعية - مفيش حاجة اتغيرت"))
            return
        done = []
        err = None
        for full, isd, old_n, new_n in plan:
            dst = os.path.join(self.cwd, new_n)
            try:
                if self._remote():
                    self.backend.rename(full, dst)
                else:
                    if os.path.exists(dst):
                        raise OSError(loc(self.app, "%s already exists",
                                          "%s موجود بالفعل") % new_n)
                    os.rename(full, dst)
                done.append((dst, full))
            except Exception as e:
                err = e
                break
        self._bulk_undo = done
        self.reload()
        if err is not None:
            self._say(ar_num(self.app, loc(
                self.app, "Bulk rename stopped after %d of %d: %s",
                "التسمية الجماعية وقفت بعد %d من %d: %s")
                % (len(done), len(plan), err)), True)
        else:
            self._say(ar_num(self.app, loc(
                self.app, "Renamed %d files - Undo takes it back",
                "اتسمّى %d ملف - زرار «تراجع» بيرجّعهم") % len(done)))

    def _bulk_undo_run(self, b):
        """0.9.111: reverse the last bulk rename, newest name first."""
        plan = getattr(self, "_bulk_undo", None)
        if not plan:
            self._say(loc(self.app, "Nothing to undo", "مفيش حاجة تترجع"))
            return
        back = 0
        err = None
        for dst, src in reversed(plan):
            try:
                if os.path.exists(src):
                    raise OSError(loc(self.app, "%s is back in the way",
                                      "%s رجع مكانه")
                                  % os.path.basename(src))
                if self._remote():
                    self.backend.rename(dst, src)
                else:
                    os.rename(dst, src)
                back += 1
            except Exception as e:
                err = e
                break
        self._bulk_undo = None
        self.reload()
        if err is not None:
            self._say(ar_num(self.app, loc(
                self.app, "Undo stopped after %d of %d: %s",
                "التراجع وقف بعد %d من %d: %s")
                % (back, len(plan), err)), True)
        else:
            self._say(ar_num(self.app, loc(
                self.app, "Undid %d renames", "اترجّع %d اسم") % back))

    def _delete(self, b):
        if getattr(self, "archive", None):
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
            return
        rows = self._selected_rows()
        if not rows:
            full, isd = self.selected()
            if full:
                rows = [(full, isd, os.path.basename(full))]
        if not rows:
            return
        if self._remote():
            for full, isd, nm in rows:
                self._start_job(
                    "delete " + nm,
                    lambda f=full, i=isd: self.backend.rm(f, i),
                    lambda _r: self.reload())
            return
        # 0.9.31: destructive, so it asks before anything is queued
        # 0.9.242: a Latin file name inside an Arabic question flipped the
        # question mark to the wrong end, so the name gets an LTR isolate.
        what = (rows[0][2] if len(rows) == 1
                else loc(self.app, "%d items", "%d عناصر") % len(rows))
        if not self._confirm(
                loc(self.app, "Delete %s?", "تمسح %s؟")
                % ("\u2066%s\u2069" % what),
                loc(self.app,
                    "It goes to the trash. If the trash is not available it "
                    "is deleted for good.",
                    "هيروح السلة. لو السلة مش متاحة، بيتمسح خالص."),
                loc(self.app, "Delete", "امسح")):
            return
        left = [len(rows)]

        def one_done(_t):
            left[0] -= 1
            if left[0] <= 0:
                self.reload()

        for full, isd, nm in rows:
            def work(task, full=full, isd=isd):
                # 0.9.1: trash first (recoverable), plain remove as fallback
                try:
                    if Gio.File.new_for_path(full).trash(None):
                        return
                except GLib.Error:
                    pass
                if task.get("cancel"):
                    raise TaskCancelled()
                if isd:
                    os.rmdir(full)
                else:
                    os.remove(full)

            self._start_task("delete " + nm, work, one_done)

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
        # 0.9.31: one task per source, all running at the same time
        jobs = []
        for src in paths:
            dst = os.path.join(self.cwd, os.path.basename(src.rstrip("/")))
            if os.path.exists(dst) and not self._confirm(
                    loc(self.app, "Overwrite %s?", "تستبدل %s؟")
                    % os.path.basename(dst),
                    loc(self.app, "%s already exists here. Replace it?",
                        "%s موجود هنا بالفعل. تستبدله؟")
                    % ("\u2066%s\u2069" % dst),
                    loc(self.app, "Replace", "استبدل")):
                continue
            jobs.append((src, dst))
        if not jobs:
            return
        left = [len(jobs)]
        verb = (loc(self.app, "move ", "نقل ") if mode == "cut"
                else loc(self.app, "copy ", "نسخ "))

        def one_done(_t):
            left[0] -= 1
            if left[0] <= 0:
                if mode == "cut":
                    self.clip = None
                self.reload()

        for src, dst in jobs:
            name = os.path.basename(src.rstrip("/"))

            def work(task, src=src, dst=dst, name=name):
                if mode == "cut":
                    task["total"] += self._task_size(src)
                    if task.get("cancel"):
                        raise TaskCancelled()
                    # 0.9.200: shutil.move copies and then deletes, and a
                    # cancel in the middle of that could leave the user with
                    # neither the source nor a whole copy. So: rename when the
                    # two paths are on one filesystem (instant, atomic), else
                    # copy with cancel support and delete the source only
                    # after the copy finished and the task was not cancelled.
                    moved = False
                    try:
                        os.rename(src, dst)
                        moved = True
                    except OSError:
                        moved = False
                    if not moved:
                        self._task_copy_any(src, dst, task)
                        if task.get("cancel"):
                            raise TaskCancelled()
                        # 0.9.200: the copy is whole and the destination is
                        # complete, so the source may go. A cancel that lands
                        # during this delete phase is too late to stop it -
                        # clearing the flag keeps the task reporting "done",
                        # which is what actually happened.
                        # 0.9.201: the delete phase cannot be stopped any
                        # more, so it says so: the cancel button goes
                        # insensitive and reads "deleting source" instead of
                        # staying a button that does nothing.
                        task["cancel"] = False
                        task["phase"] = "delete"
                        if os.path.isdir(src) and not os.path.islink(src):
                            shutil.rmtree(src)
                        else:
                            os.remove(src)
                    task["done"] = task["total"]
                else:
                    task["total"] += self._task_size(src)
                    self._task_copy_any(src, dst, task)

            self._start_task(verb + name, work, one_done)

    def _chmod(self, b):
        if getattr(self, "archive", None):
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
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
        zt_skin(d)
        d.add_buttons(tr(self.app, "cancel"), Gtk.ResponseType.CANCEL,
                      tr(self.app, "ok"), Gtk.ResponseType.OK)
        lab = Gtk.Label(label=tr(self.app, "chmod_label"), xalign=0,
                        margin=8)
        d.get_content_area().pack_start(lab, False, False, 0)
        e = HintEntry(tr(self.app, "chmod_hint"), show_focused=True, margin=8)
        e.set_size_request(240, -1)
        err = Gtk.Label(label="", xalign=0, margin=8)
        err.get_style_context().add_class("error")
        d.get_content_area().pack_start(e, True, True, 0)
        d.get_content_area().pack_start(err, True, True, 0)
        _entry_dialog_keys(d, e)
        d.show_all()
        spec = None
        while True:
            if d.run() != Gtk.ResponseType.OK:
                break
            t = e.get_text().strip()
            if t and fm_parse_mode(t, 0o644, False) is not None:
                spec = t
                break
            err.set_text(tr(self.app, "chmod_bad"))
        d.destroy()
        return spec

    def _chmod_needs_root(self, spec, failed):
        remote = self._remote()
        if remote and getattr(self.backend, "kind", "sftp") != "sftp":
            d = Gtk.MessageDialog(transient_for=self.app.win,
                                  flags=Gtk.DialogFlags.MODAL,
                                  message_type=Gtk.MessageType.WARNING,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text=loc(self.app,
                                           "The FTP server refused chmod",
                                           "سيرفر FTP رفض chmod"))
            zt_skin(d)
            d.format_secondary_text(loc(
                self.app,
                "%s item(s): FTP servers often disable SITE CHMOD. Use an "
                "SFTP/SSH connection for permissions.",
                "%s حاجة: سيرفرات FTP كتير بتقفل SITE CHMOD. استخدم اتصال "
                "SFTP/SSH لو عايز تظبط الصلاحيات.")
                % ar_num(self.app, len(failed)))
            d.run(); d.destroy()
            return
        msg = ("%s item(s) need root on the remote machine."
               if remote else
               "%s item(s) need root permissions."
               ) % ar_num(self.app, len(failed))
        d = Gtk.MessageDialog(transient_for=self.app.win,
                              flags=Gtk.DialogFlags.MODAL,
                              message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text=msg)
        zt_skin(d)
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

    def _say(self, text, bad=False):
        """0.9.106: the panel needed its own status line - 0.9.105 called a
        _say that only the SSH dialog has, so the error went nowhere."""
        try:
            if bad:
                self.err_label.set_markup('<span foreground="#ff6b6b">%s</span>'
                                          % GLib.markup_escape_text(text))
            else:
                self.err_label.set_text(text)
            # the label is no-show-all until it has something to say
            self.err_label.show()
        except Exception:
            pass

    def _extract(self, b):
        full, isd = self.selected()
        if not full or isd or self.backend or not fm_is_archive(full):
            return
        n = 0
        err = ""
        try:
            if full.lower().endswith(".zip"):
                with zipfile.ZipFile(full) as zf:
                    for m in fm_safe_members(zf.namelist()):
                        zf.extract(m, self.cwd)
                        n += 1
            else:
                with tarfile.open(full) as tf:
                    for m in fm_safe_members(tf.getnames()):
                        tf.extract(m, self.cwd)
                        n += 1
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, e)
        self.reload()
        if err:
            self._say(loc(self.app, "Extract failed: %s", "فك الضغط فشل: %s") % err, True)
        else:
            self._say(ar_num(self.app, t(self.app, 'Extracted %d items')% n))

    def _on_drop(self, widget, ctx, x, y, data, info, when):
        """0.9.220: files dropped on the list are copied into this folder.
        A folder keeps its name; a name that is already here is copied
        beside it rather than overwriting what is there."""
        copied, err = 0, ""
        try:
            uris = data.get_uris() or []
        except Exception:
            uris = []
        for u in uris:
            try:
                p = GLib.filename_from_uri(u)[0]
            except Exception:
                continue
            if not p or not os.path.exists(p):
                continue
            if self.backend:
                err = loc(self.app, "drop works on local folders only",
                          "الإفلات بيشتغل على المجلدات المحلية بس")
                continue
            base = os.path.basename(p.rstrip("/")) or "dropped"
            dst = os.path.join(self.cwd, base)
            k = 1
            while os.path.exists(dst):
                stem, ext = os.path.splitext(base)
                dst = os.path.join(self.cwd, "%s (%d)%s" % (stem, k, ext))
                k += 1
            try:
                if os.path.isdir(p):
                    shutil.copytree(p, dst)
                else:
                    shutil.copy2(p, dst)
                copied += 1
            except Exception as e:
                err = "%s: %s" % (type(e).__name__, e)
        self.reload()
        if err:
            self._say(loc(self.app, "Drop failed: %s", "الإفلات فشل: %s") % err, True)
        elif copied:
            self._say(ar_num(self.app, t(self.app, 'Copied %d dropped items here')% copied))
        try:
            ctx.finish(True)
        except Exception:
            pass

    def _compress(self, b):
        """0.9.215: the reverse of _extract - pack the whole selection into one
        .zip in this folder. Multi-select aware, so Space/v visual mode work
        the same way they do for delete and bulk rename."""
        if getattr(self, "archive", None):
            self._show_err(t(self.app, 'archive view is read-only - leave it (up^) to extract or change files'))
            return
        if self._remote():
            self._show_err(loc(self.app, "Compress works on local files - "
                               "use dnv to download first",
                               "الضغط بيشتغل على الملفات المحلية - "
                               "استخدم تنزيل الأول"))
            return
        rows = self._selected_rows()
        if not rows:
            full, isd = self.selected()
            if full:
                rows = [(full, isd, os.path.basename(full))]
        if not rows:
            return
        base = (rows[0][2] if len(rows) == 1
                else (os.path.basename(self.cwd.rstrip("/")) or "archive"))
        name = self._ask(loc(self.app, "Compress to (.zip)", "اضغط إلى (.zip)"),
                         base + ".zip", vim=True)
        if not name:
            return
        if not name.lower().endswith(".zip"):
            name += ".zip"
        dest = os.path.join(self.cwd, name)
        n = 0
        err = ""
        try:
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
                for full, isd, nm in rows:
                    if os.path.abspath(full) == os.path.abspath(dest):
                        continue        # never put the archive inside itself
                    if isd:
                        for root, _dirs, files in os.walk(full):
                            for f in files:
                                p = os.path.join(root, f)
                                zf.write(p, os.path.relpath(p, self.cwd))
                                n += 1
                    else:
                        zf.write(full, os.path.relpath(full, self.cwd))
                        n += 1
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, e)
        self.reload()
        if err:
            self._say(loc(self.app, "Compress failed: %s", "الضغط فشل: %s") % err, True)
        else:
            self._say(ar_num(self.app, t(self.app, 'Compressed %d items into %s')% (n, name)))

    def _restore_from_trash(self, b):
        """0.9.108: put a trashed file back where it came from, using the
        Path= line of its .trashinfo, then drop the info file."""
        full, isd = self.selected()
        if not full or isd:
            return
        # resolve symlinks first: a trash reached through a link has its
        # .trashinfo beside the real files dir, not beside the link
        full = os.path.realpath(full)
        base = os.path.basename(full)
        info = os.path.join(os.path.dirname(os.path.dirname(full)),
                            "info", base + ".trashinfo")
        orig = ""
        try:
            with open(info, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("Path="):
                        orig = line[5:].strip()
                        break
        except Exception as e:
            self._say(loc(self.app, "Restore failed: no trash info (%s)", "الاسترجاع فشل: مفيش معلومات سلة مهملات (%s)") % e, True)
            return
        if not orig:
            self._say(loc(self.app, "Restore failed: no Path= in %s", "الاسترجاع فشل: مفيش Path= في %s") % info, True)
            return
        dest = orig if os.path.isabs(orig) else os.path.join(
            os.path.expanduser("~"), orig)
        try:
            d = os.path.dirname(dest)
            if d and not os.path.isdir(d):
                os.makedirs(d)
            if os.path.exists(dest):
                self._say(loc(self.app, "Restore failed: %s already exists", "الاسترجاع فشل: %s موجود بالفعل") % dest, True)
                return
            shutil.move(full, dest)
            try:
                os.unlink(info)
            except Exception:
                pass
        except Exception as e:
            self._say(loc(self.app, "Restore failed: %s", "الاسترجاع فشل: %s") % e, True)
            return
        self.reload()
        self._say(loc(self.app, "Restored to %s", "اترجع إلى %s") % dest)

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
        zt_skin(d)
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
        cust.set_placeholder_text(_tr("custom command (file path is appended)",
                                       "أمر مخصص (مسار الملف بيتضاف في الآخر)"))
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
        zt_skin(d)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Create", Gtk.ResponseType.OK)
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                     margin=10)
        bx.pack_start(Gtk.Label(label=t(self.app, 'link %d item(s) into:')% len(rows),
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
            label=_tr("hard links skip folders and cross-device files; "
                      "existing names are skipped",
                      "الروابط الصلبة بتتخطى المجلدات والملفات على جهاز تاني، "
                      "والأسماء الموجودة بتتخطى"), xalign=0),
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
            ar_num(self.app, t(self.app, 'links: %d created, %d skipped')% (made, skipped)))
        if os.path.abspath(tdir) == os.path.abspath(self.cwd):
            self.reload()


# 0.9.223: a pack manager, the yazi `ya pack` equivalent. The index is a JSON
# file (http(s) URL, file:// URL or a plain path) that lists plugins and where
# each one is fetched from; installing writes the .py into the user plugin
# folder and records what went in, in packs.json beside it.
def pack_read(src, timeout=10):
    """Raw bytes of a pack index or a plugin file."""
    if src.startswith("http://") or src.startswith("https://"):
        import urllib.request
        with urllib.request.urlopen(src, timeout=timeout) as r:
            return r.read()
    if src.startswith("file://"):
        import urllib.parse
        src = urllib.parse.unquote(src[len("file://"):])
    with open(os.path.expanduser(src), "rb") as f:
        return f.read()


def pack_index_entries(raw):
    """Turn a pack index into entries, or raise ValueError with a line the
    dialog can show."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        raise ValueError("the index is not a JSON object")
    items = data.get("plugins")
    if not isinstance(items, list):
        raise ValueError("the index has no plugins list")
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("name") or "").strip()
        url = str(it.get("url") or "").strip()
        if not name or not url:
            continue
        fname = str(it.get("file") or "").strip()
        if not fname:
            fname = re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".py"
        if not fname.endswith(".py"):
            fname += ".py"
        # row 99: the index may carry a checksum for the file it points at.
        # A pack manager downloads code and runs it, so a file that does not
        # match what the index published must never be installed.
        sha = str(it.get("sha256") or it.get("sha") or "").strip().lower()
        if sha and not re.match(r"^[0-9a-f]{64}$", sha):
            sha = ""                      # a malformed checksum is no checksum
        out.append({"name": name, "url": url, "file": fname,
                    "version": str(it.get("version") or ""),
                    "sha256": sha,
                    "description": str(it.get("description") or "")})
    # row 99: two entries with one name would install over each other, and the
    # second would silently replace the first. The first wins; the rest are
    # marked and refused at install time with a line that says why.
    seen = {}
    for e in out:
        key = e["name"].lower()
        if key in seen:
            e["duplicate"] = True
            e["dup_of"] = seen[key]["url"]
        else:
            seen[key] = e
            e["duplicate"] = False
    return out


def pack_filter_entries(entries, text):
    """row 99: the search box over the pack list. Case-insensitive, and it
    looks at the name and the description, because that is what a person
    remembers about a plugin."""
    text = (text or "").strip().lower()
    if not text:
        return list(entries)
    out = []
    for e in entries:
        hay = ("%s %s" % (e.get("name") or "", e.get("description") or "")).lower()
        if text in hay:
            out.append(e)
    return out


def pack_load_index(src, timeout=10):
    """(entries, error line). Never raises."""
    try:
        return pack_index_entries(pack_read(src, timeout)), ""
    except Exception as e:
        return [], "%s: %s" % (type(e).__name__, e)


def pack_installed(dest):
    """name -> {version, file, url, installed_at} for what this manager put in
    place. A folder that was never used returns {}."""
    try:
        with open(os.path.join(dest, "packs.json")) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def pack_status(entries, dest):
    """Each entry plus its state: missing, update or installed."""
    have = pack_installed(dest)
    out = []
    for e in entries:
        rec = have.get(e["name"]) or {}
        on_disk = os.path.exists(os.path.join(dest, e.get("file") or ""))
        if not on_disk:
            state = "missing"
        elif (rec.get("version") and e.get("version")
              and rec["version"] != e["version"]):
            state = "update"
        else:
            state = "installed"
        row = dict(e)
        row["state"] = "duplicate" if e.get("duplicate") else state
        row["installed_version"] = rec.get("version", "")
        row["verified"] = bool(rec.get("verified"))
        out.append(row)
    return out


def pack_remove(name, dest):
    """Uninstall a pack this manager installed: delete the .py and drop its
    record. Returns (ok, error). A file already deleted by hand still clears
    the record, so the list stops claiming it is installed."""
    try:
        rec = pack_installed(dest)
        got = rec.get(name)
        if not got:
            return False, "not installed by this pack manager"
        fname = got.get("file") or ""
        path = os.path.join(dest, fname) if fname else ""
        if path and os.path.exists(path):
            os.unlink(path)
        rec.pop(name, None)
        with open(os.path.join(dest, "packs.json"), "w") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
        return True, ""
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)


def pack_install(entry, dest, timeout=15):
    """Fetch one entry into dest. Returns (path, error). The download lands in
    a .part file first, so a failure never leaves half a plugin behind."""
    part = os.path.join(dest, str(entry.get("file") or "") + ".part")
    try:
        if entry.get("duplicate"):
            raise ValueError(
                "another entry in this index is already called %r; only the "
                "first one can be installed" % (entry.get("name"),))
        os.makedirs(dest, exist_ok=True)
        body = pack_read(entry["url"], timeout)
        if not body.strip():
            raise ValueError("the file is empty")
        want = (entry.get("sha256") or "").lower()
        got = hashlib.sha256(body).hexdigest()
        if want and want != got:
            raise ValueError(
                "checksum mismatch: the index says %s and the downloaded file "
                "is %s - nothing was installed" % (want, got))
        if b"def register" not in body:
            raise ValueError("no register(api) in the file - not a zterminal plugin")
        final = os.path.join(dest, entry["file"])
        with open(part, "wb") as f:
            f.write(body)
        os.replace(part, final)
        try:
            os.chmod(final, 0o644)
        except OSError:
            pass
        rec = pack_installed(dest)
        rec[entry["name"]] = {"version": entry.get("version", ""),
                              "file": entry["file"], "url": entry["url"],
                              # row 99: what was checked, kept with the record
                              # so the list can say "verified" or "no checksum"
                              "sha256": got,
                              "verified": bool(want),
                              "installed_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        with open(os.path.join(dest, "packs.json"), "w") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
        return final, ""
    except Exception as e:
        try:
            os.unlink(part)
        except OSError:
            pass
        return None, "%s: %s" % (type(e).__name__, e)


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
        _plugins_userdir = conf_write_path("plugins")
        try:
            os.makedirs(_plugins_userdir, mode=0o755, exist_ok=True)
        except OSError:
            pass
        return [_plugins_userdir, "/usr/share/zterminal/plugins"]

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
        # 0.9.320 (PLUGIN-NO-SHADOW-1): dirs() lists the user folder first, so a
        # file the user copied out of /usr/share/zterminal/plugins shadows the
        # shipped copy instead of loading beside it. Before this, following
        # demo.py's own instruction ("copy this file into your own plugins
        # folder and change it") gave 4 plugins, 4 loaded and "Plugin: say
        # hello" twice in the menu. Disabling stays by basename, and now names
        # the one copy that is actually loaded.
        seen = set()
        for path in self.files():
            base = os.path.basename(path)
            if base in seen:
                self.log("plugin %s shadowed by the copy in %s"
                         % (base, os.path.dirname(path)))
                continue
            seen.add(base)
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

    FORMAT = 1

    def inspect(self):
        """0.9.22: what can be said about the file WITHOUT the passphrase.
        The entries themselves (and so their count) are inside the encrypted
        token and cannot be read; the header and the token's own timestamp
        can. Returns a dict; "problem" is set when the file is not a usable
        vault, with a plain-language reason."""
        import base64
        import json as _json
        import struct
        import time as _time
        info = {"path": self.path, "exists": os.path.exists(self.path),
                "problem": "", "format": None, "salt_len": None,
                "kdf": "PBKDF2-SHA256, %d iterations" % self.ITER,
                "cipher": "Fernet (AES-128-CBC + HMAC-SHA256)",
                "size": None, "file_mtime": None, "saved_at": None,
                "entries_readable": False}
        if not info["exists"]:
            return info
        try:
            st = os.stat(self.path)
            info["size"] = st.st_size
            info["file_mtime"] = _time.strftime("%Y-%m-%d %H:%M:%S",
                                                _time.localtime(st.st_mtime))
        except OSError as e:
            info["problem"] = "the vault file cannot be read (%s)" % e
            return info
        if info["size"] == 0:
            info["problem"] = "the vault file is empty (0 bytes): damaged or interrupted save"
            return info
        try:
            with open(self.path, encoding="utf-8") as f:
                blob = _json.load(f)
        except Exception as e:
            info["problem"] = ("the file is damaged or is not a zterminal vault "
                               "(it is not valid JSON: %s)" % e)
            return info
        if not isinstance(blob, dict) or "salt" not in blob or "token" not in blob:
            info["problem"] = ("the file is damaged or is not a zterminal vault "
                               "(the salt or the encrypted token is missing)")
            return info
        info["format"] = blob.get("v")
        if info["format"] != self.FORMAT:
            info["problem"] = ("this vault file uses format version %r; this "
                               "build reads format version %d (it was written "
                               "by a different format)" % (info["format"], self.FORMAT))
            return info
        try:
            salt = base64.b64decode(blob["salt"], validate=True)
            info["salt_len"] = len(salt)
            raw = base64.urlsafe_b64decode(blob["token"].encode("utf-8"))
        except Exception as e:
            info["problem"] = ("the file is damaged (salt or token is not valid "
                               "base64: %s)" % e)
            return info
        if len(salt) < 8 or len(raw) < 73 or raw[0] != 0x80:
            info["problem"] = ("the file is damaged or is not a zterminal vault "
                               "(the encrypted token has the wrong shape)")
            return info
        try:
            ts = struct.unpack(">Q", raw[1:9])[0]
            info["saved_at"] = _time.strftime("%Y-%m-%d %H:%M:%S", _time.localtime(ts))
        except Exception:
            pass
        return info

    def describe(self, info=None, ar=False):
        """One readable paragraph about the file, safe to show locked."""
        i = info or self.inspect()
        if not i["exists"]:
            return ("مفيش خزنة لسه - أول فتح هو اللي هيعمل واحدة" if ar else
                    "no vault yet - unlocking will create one")
        if i["problem"]:
            return ("ملف الخزنة: " if ar else "vault file: ") + i["problem"]
        # 0.9.139: the same paragraph in Arabic. The vault dialog used to put
        # an English block inside an Arabic window.
        if ar:
            # 0.9.265: one fact per line. As a single Arabic sentence the four
            # Latin values sat between Arabic words and the bidi algorithm
            # reordered them on screen. A line each keeps every value at the
            # end of its own line, where nothing can move it.
            return ("\n".join((
                "ملف الخزنة: %d بايت" % i["size"],
                "آخر كتابة: %s" % (i["saved_at"] or i["file_mtime"]),
                "الصيغة: v%s" % i["format"],
                "المفتاح: %s" % i["kdf"],
                "الملح: %d بايت" % i["salt_len"],
                "عدد المدخلات جوه البيانات المشفّرة ومش بيبان غير لما تفتحها.")))
        return ("vault file: %d bytes, last written %s, format v%s, %s, salt %d "
                "bytes. The number of entries is inside the encrypted data "
                "and cannot be shown until you unlock it."
                % (i["size"], i["saved_at"] or i["file_mtime"], i["format"],
                   i["kdf"], i["salt_len"]))

    def diagnose_rejection(self, passphrase=""):
        """Why unlock() said no, in terms the user can act on."""
        i = self.inspect()
        if i["problem"]:
            return i["problem"]
        hint = ""
        if passphrase and passphrase != passphrase.strip():
            hint = " (the passphrase you typed starts or ends with a space)"
        return ("this vault file was created with a different passphrase than "
                "the one typed%s. The file itself looks intact: format v%s, "
                "%s, salt %d bytes, last written %s. A passphrase cannot be "
                "recovered; check the keyboard layout and caps lock. If the "
                "encrypted data itself had been damaged the result would look "
                "the same, which cannot be told apart without the right "
                "passphrase."
                % (hint, i["format"], i["kdf"], i["salt_len"],
                   i["saved_at"] or i["file_mtime"]))

    def move_aside(self):
        """Reset path: the old file is renamed, never deleted. Returns the
        new name, or "" when there was no file."""
        import time as _time
        if not os.path.exists(self.path):
            return ""
        stamp = _time.strftime("%Y%m%d-%H%M%S")
        dest = "%s.old-%s" % (self.path, stamp)
        n = 1
        while os.path.exists(dest):
            n += 1
            dest = "%s.old-%s-%d" % (self.path, stamp, n)
        os.replace(self.path, dest)
        self.lock()
        return dest

    def backup(self, dest):
        """Copy the encrypted file as is (it stays encrypted)."""
        import shutil
        if not os.path.exists(self.path):
            raise FileNotFoundError("there is no vault file to back up")
        d = os.path.dirname(dest)
        if d:
            os.makedirs(d, exist_ok=True)
        shutil.copy2(self.path, dest)
        try:
            os.chmod(dest, 0o600)
        except OSError:
            pass
        return dest

    def restore(self, src):
        """Put a backup in place. The current file is first moved aside
        (.old-<timestamp>), never overwritten. Returns (aside_path_or_empty)."""
        probe = SecretsVault(src).inspect()
        if not probe["exists"] or probe["problem"]:
            raise ValueError(probe["problem"] or "that file does not exist")
        import shutil
        aside = self.move_aside()
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
        shutil.copy2(src, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        self.lock()
        return aside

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
                self.last_error = self.diagnose_rejection(passphrase)
                return False
            except Exception as e:
                self._fernet = None
                self.entries = []
                insp = self.inspect()
                self.last_error = insp["problem"] or (
                    "the vault file could not be read (%s)" % e)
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


class SplitGlyph(Gtk.DrawingArea):
    """Theme-independent split icon: a framed box cut in two, drawn in the
    parent button's foreground colour."""
    def __init__(self, horizontal):
        super().__init__()
        self.horizontal = horizontal
        self.set_size_request(16, 16)

    def do_draw(self, cr):
        ctx = self.get_style_context()
        col = ctx.get_color(Gtk.StateFlags.NORMAL)
        try:
            pctx = self.get_parent().get_style_context()
            col = pctx.get_color(self.get_parent().get_state_flags())
        except Exception:
            pass
        w, h = self.get_allocated_width(), self.get_allocated_height()
        cr.set_source_rgba(col.red, col.green, col.blue, 1.0)
        cr.set_line_width(1.5)
        cr.rectangle(2.5, 2.5, w - 5, h - 5)
        if self.horizontal:
            cr.move_to(w / 2.0, 2.5); cr.line_to(w / 2.0, h - 2.5)
        else:
            cr.move_to(2.5, h / 2.0); cr.line_to(w - 2.5, h / 2.0)
        cr.stroke()
        return False



class ScrollMenuButton(Gtk.ToggleButton):
    """0.9.185: the hamburger menu, in a popover that scrolls.

    A Gtk.MenuButton builds a popover from a Gio.Menu model and that popover
    has no scroll: on a short window the list is taller than the toplevel and
    everything below the window edge is unreachable, with no keyboard path.
    This keeps the same Gio.Menu model (so set_menu_model still works) but
    renders it as ModelButtons inside a ScrolledWindow whose height is capped
    to the space left under the button. Items are never dropped and the font
    is never shrunk; the list scrolls instead.
    """

    def __init__(self):
        super().__init__()
        self._model = Gio.Menu()
        self._buttons = []
        self._pop = Gtk.Popover(relative_to=self)
        self._pop.set_position(Gtk.PositionType.BOTTOM)
        self._sw = Gtk.ScrolledWindow()
        self._sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._sw.set_propagate_natural_height(True)
        self._sw.set_max_content_height(320)
        self._sw.set_overlay_scrolling(False)
        self._box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._box.get_style_context().add_class("menu")
        self._sw.add(self._box)
        self._pop.add(self._sw)
        self.connect("toggled", self._on_toggled)
        self._pop.connect("closed", lambda *_: self.set_active(False))
        # 0.9.186: the rows handle the keys themselves. A handler here too
        # meant every Down was counted twice (row +1, then reset to row 1).

    # -- API kept from Gtk.MenuButton so the three callers do not change ----
    def set_menu_model(self, menu):
        self._model = menu
        if self._pop.get_visible():
            self._build()

    def get_popover(self):
        return self._pop

    def popup(self):
        self.set_active(True)

    def popdown(self):
        self._pop.popdown()

    # -- internals ---------------------------------------------------------
    def _on_toggled(self, btn):
        if btn.get_active():
            self._build()
            self._fit()
            self._sw.queue_resize()
            self._box.queue_resize()
            self._pop.show_all()
            # 0.9.187: measure the widest row and give the list that width.
            # Without this the popover kept the width it measured for the
            # English menu and Arabic rows lost their first letters, which in
            # RTL turns "الإعدادات" into a different valid-looking word.
            try:
                lay = Pango.Layout(self.get_pango_context())
                widest = 0
                for t in getattr(self, "_texts", []):
                    lay.set_text(t, -1)
                    widest = max(widest, lay.get_pixel_size()[0])
                top = self.get_toplevel()
                room = max(240, top.get_allocated_width() - 40)
                self._sw.set_size_request(min(widest + 40, room), -1)
            except Exception:
                pass
            self._pop.popup()
            if self._buttons:
                self._buttons[0].grab_focus()
        else:
            self._pop.popdown()

    def _fit(self):
        """Cap the list to the room actually left under the button."""
        try:
            top = self.get_toplevel()
            avail = top.get_allocated_height() - self.get_allocated_height() - 40
        except Exception:
            avail = 320
        self._sw.set_max_content_height(max(120, avail))

    def _build(self):
        for ch in self._box.get_children():
            self._box.remove(ch)
        self._buttons = []
        self._texts = []
        self._add(self._model, 0)
        self._box.show_all()

    def _mk_button(self, text, detailed=None):
        """One row of the menu: a flat left-aligned button (the stock
        ModelButton has no xalign here, so its label sat centered)."""
        b = Gtk.Button()
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.get_style_context().add_class("flat")
        lbl = Gtk.Label(label=text, xalign=0.0)
        lbl.set_margin_start(6)
        # 0.9.187: Arabic rows were cut on the left because the popover kept the
        # width it measured for the English menu. No ellipsize, and the popover
        # is told to measure itself again on every build.
        lbl.set_ellipsize(Pango.EllipsizeMode.NONE)
        lbl.set_max_width_chars(-1)
        b.add(lbl)
        if detailed:
            b.connect("clicked", lambda *_a, _d=detailed: self._activate(_d))
        b.connect("focus-in-event", self._scroll_to_focus)
        # the focused row gets the key first, so the arrows are handled here
        # and not only on the popover (0.9.186: they did nothing before)
        b.connect("key-press-event", self._on_key)
        return b

    def _activate(self, detailed):
        """Activate an app action from the menu, with or without a parameter."""
        name, _, param = detailed.partition("::")
        if name.startswith("app."):
            name = name[4:]          # the "app" group is the GtkApplication
        top = self.get_toplevel()
        act = None
        for holder in (top, getattr(top, "get_application", lambda: None)()):
            if holder is None:
                continue
            try:
                act = holder.lookup_action(name)
            except Exception:
                act = None
            if act is not None:
                break
        if act is None:
            return
        # 0.9.293: close the menu BEFORE the action runs. When the action
        # opens a modal dialog, a popdown afterwards never took effect: the
        # popover stayed on top of the dialog and covered its right side,
        # and the dialog could not be clicked. (MENU-POPOVER-1)
        self._pop.popdown()
        self.set_active(False)
        try:
            act.activate(GLib.Variant("s", param) if param else None)
        except Exception:
            pass

    def _add(self, menu, depth):
        for i in range(menu.get_n_items()):
            sub = menu.get_item_link(i, Gio.MENU_LINK_SUBMENU)
            lab = menu.get_item_attribute_value(i, Gio.MENU_ATTRIBUTE_LABEL,
                                                None)
            act = menu.get_item_attribute_value(i, Gio.MENU_ATTRIBUTE_ACTION,
                                                None)
            # 0.9.310: Gio keeps the parameter in MENU_ATTRIBUTE_TARGET, and
            # reading only ACTION lost it: "app.theme::tokyo" came back as
            # "app.theme", _activate called activate(None) on a string action,
            # GLib refused it silently, and every Themes row in every menu did
            # nothing. The parameter is put back on the end, the same "::" form
            # _activate already splits on.
            tgt = menu.get_item_attribute_value(i, Gio.MENU_ATTRIBUTE_TARGET,
                                                None)
            text = lab.get_string() if lab is not None else ""
            if sub is not None:
                # a real submenu, one level down in the same scrolling list,
                # with a Back row - not 11 theme names poured into the menu
                b = self._mk_button(text + "  \u203a")
                self._texts.append(text + "  \u203a")
                b.connect("clicked", lambda *_a, _m=sub, _t=text:
                          self._show_sub(_m, _t))
                self._box.pack_start(b, False, False, 0)
                self._buttons.append(b)
                continue
            detailed = act.get_string() if act is not None else None
            if detailed and tgt is not None:
                try:
                    if tgt.get_type_string() == "s" and tgt.get_string():
                        detailed = detailed + "::" + tgt.get_string()
                except Exception:
                    pass
            b = self._mk_button(text, detailed)
            self._texts.append(text)
            self._box.pack_start(b, False, False, 0)
            self._buttons.append(b)

    def _show_sub(self, sub, title):
        """Drill into a submenu inside the same popover, with a way back."""
        for ch in self._box.get_children():
            self._box.remove(ch)
        self._buttons = []
        self._texts = ["\u2039  " + title]
        back = self._mk_button("\u2039  " + title)
        back.connect("clicked", lambda *_a: self._back())
        self._box.pack_start(back, False, False, 0)
        self._buttons.append(back)
        self._add(sub, 1)
        self._box.show_all()
        self._sw.get_vadjustment().set_value(0)
        back.grab_focus()

    def _focus_index(self, j):
        """Scroll the row into view, then give it the focus.

        A row below the fold is not mapped, and grab_focus() does nothing on an
        unmapped widget, so the focus used to stick on the first visible row
        and the arrows could never reach the bottom of the list."""
        if not self._buttons:
            return
        j = max(0, min(len(self._buttons) - 1, j))
        b = self._buttons[j]
        v = self._sw.get_vadjustment()
        a = b.get_allocation()
        if a.height > 0:
            if a.y < v.get_value():
                v.set_value(a.y)
            elif a.y + a.height > v.get_value() + v.get_page_size():
                v.set_value(a.y + a.height - v.get_page_size())
        GLib.idle_add(lambda: (b.grab_focus(), False)[1])

    def _back(self):
        self._build()
        self._sw.get_vadjustment().set_value(0)
        if self._buttons:
            self._buttons[0].grab_focus()

    def _scroll_to_focus(self, w, _ev):
        def _adj():
            try:
                a = w.get_allocation()
                v = self._sw.get_vadjustment()
                top = v.get_value()
                if a.y < top:
                    v.set_value(a.y)
                elif a.y + a.height > top + v.get_page_size():
                    v.set_value(a.y + a.height - v.get_page_size())
            except Exception:
                pass
            return False
        GLib.idle_add(_adj)
        return False

    def _on_key(self, w, ev):
        """Arrows move row to row by index.

        child_focus() walks the focus chain and stops at the last row that is
        currently mapped inside the scroll view, so rows below the fold could
        not be reached at all (found in 0.9.186). Stepping by index and
        calling grab_focus() scrolls the row into view instead."""
        if ev.keyval in (Gdk.KEY_Down, Gdk.KEY_Up, Gdk.KEY_Home, Gdk.KEY_End):
            try:
                i = self._buttons.index(w)
            except ValueError:
                i = 0
            if ev.keyval == Gdk.KEY_Down:
                i = min(len(self._buttons) - 1, i + 1)
            elif ev.keyval == Gdk.KEY_Up:
                i = max(0, i - 1)
            elif ev.keyval == Gdk.KEY_Home:
                i = 0
            else:
                i = len(self._buttons) - 1
            self._focus_index(i)
            return True
        if ev.keyval == Gdk.KEY_Escape:
            self._pop.popdown()
            return True
        return False


class Glyph(Gtk.DrawingArea):
    """Theme-independent toolbar icon drawn in the parent button's own text
    colour, so it shows in every theme and icon set (named icons could be
    missing or come out in the button's background colour)."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.set_size_request(16, 16)

    def do_draw(self, cr):
        import math
        col = self.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        try:
            p = self.get_parent()
            col = p.get_style_context().get_color(p.get_state_flags())
        except Exception:
            pass
        w, h = self.get_allocated_width(), self.get_allocated_height()
        sx, sy = w / 16.0, h / 16.0
        def X(x):
            return x * sx
        def Y(y):
            return y * sy
        cr.set_source_rgba(col.red, col.green, col.blue, 1.0)
        cr.set_line_width(1.5)
        k = self.kind

        def seg(x1, y1, x2, y2):
            cr.move_to(X(x1), Y(y1))
            cr.line_to(X(x2), Y(y2))

        def arrow(x1, y1, x2, y2):
            seg(x1, y1, x2, y2)
            cr.stroke()
            a = math.atan2(y2 - y1, x2 - x1)
            for s in (0.55, -0.55):
                seg(x2, y2, x2 - 3.6 * math.cos(a + s), y2 - 3.6 * math.sin(a + s))
            cr.stroke()

        if k == "up":
            arrow(8, 12.5, 8, 3.5)
        elif k == "down":
            arrow(8, 3.5, 8, 12.5)
        elif k == "left":
            arrow(12.5, 8, 3.5, 8)
        elif k == "right":
            arrow(3.5, 8, 12.5, 8)
        elif k == "close":
            seg(4, 4, 12, 12); seg(12, 4, 4, 12); cr.stroke()
        elif k == "root":
            # the root prompt '#': two vertical + two horizontal strokes
            seg(6, 3, 5, 13); seg(11, 3, 10, 13)
            seg(3.5, 6.5, 12.5, 6.5); seg(3, 10, 12, 10)
            cr.stroke()
        elif k == "plus":
            seg(8, 3, 8, 13); seg(3, 8, 13, 8); cr.stroke()
        elif k == "refresh":
            a0, a1, r = 0.6, 5.5, 4.8
            cr.arc(X(8), Y(8), r * (sx + sy) / 2.0, a0, a1)
            cr.stroke()
            ex, ey = 8 + r * math.cos(a1), 8 + r * math.sin(a1)
            ta = a1 + math.pi / 2.0
            for s in (0.55, -0.55):
                seg(ex, ey, ex - 3.4 * math.cos(ta + s), ey - 3.4 * math.sin(ta + s))
            cr.stroke()
        elif k == "server":
            cr.rectangle(X(2.5), Y(2.5), 11 * sx, 4.5 * sy)
            cr.rectangle(X(2.5), Y(9), 11 * sx, 4.5 * sy)
            cr.stroke()
            cr.arc(X(5), Y(4.75), 1.0, 0, 6.3)
            cr.arc(X(5), Y(11.25), 1.0, 0, 6.3)
            cr.fill()
        elif k == "disks":
            rx, ry = 5.0, 2.0
            cr.save()
            cr.translate(X(8), Y(5)); cr.scale(rx * sx, ry * sy)
            cr.arc(0, 0, 1, 0, 6.3)
            cr.restore(); cr.stroke()
            seg(3, 5, 3, 11); seg(13, 5, 13, 11); cr.stroke()
            cr.save()
            cr.translate(X(8), Y(11)); cr.scale(rx * sx, ry * sy)
            cr.arc(0, 0, 1, 0, math.pi)
            cr.restore(); cr.stroke()
        elif k == "palette":
            r = 5.5 * (sx + sy) / 2.0
            cr.arc(X(8), Y(8), r, 0, 6.3)
            cr.stroke()
            cr.arc(X(8), Y(8), r, -math.pi / 2.0, math.pi / 2.0)
            cr.fill()
        elif k == "folder" or k == "folder-remote":
            seg(2.5, 4.5, 6.5, 4.5); seg(6.5, 4.5, 8, 6.5)
            seg(8, 6.5, 13.5, 6.5); seg(13.5, 6.5, 13.5, 13.5)
            seg(13.5, 13.5, 2.5, 13.5); seg(2.5, 13.5, 2.5, 4.5)
            cr.stroke()
            if k == "folder-remote":
                arrow(6, 10, 11, 10)
        elif k == "menu":
            for yy in (4, 8, 12):
                seg(3, yy, 13, yy)
            cr.stroke()
        elif k == "bookmark":
            seg(4, 2.5, 12, 2.5); seg(12, 2.5, 12, 13.5)
            seg(12, 13.5, 8, 10.5); seg(8, 10.5, 4, 13.5)
            seg(4, 13.5, 4, 2.5)
            cr.stroke()
        elif k == "jump":
            seg(3.5, 12.5, 3.5, 6); seg(3.5, 6, 9.5, 6); cr.stroke()
            seg(9.5, 6, 6.5, 3.5); seg(9.5, 6, 6.5, 8.5); cr.stroke()
        elif k == "find":
            cr.arc(X(6.5), Y(6.5), 3.6 * (sx + sy) / 2.0, 0, 6.3)
            cr.stroke()
            seg(9.4, 9.4, 13, 13); cr.stroke()
        elif k == "stop":
            cr.rectangle(X(4), Y(4), 8 * sx, 8 * sy)
            cr.fill()
        elif k == "dual":
            cr.rectangle(X(2), Y(4), 5 * sx, 8 * sy)
            cr.rectangle(X(9), Y(4), 5 * sx, 8 * sy)
            cr.stroke()
        else:
            cr.rectangle(X(3), Y(3), 10 * sx, 10 * sy)
            cr.stroke()
        return False


def glyph_button(kind):
    """A button whose icon is a drawn Glyph (no named-icon lookup)."""
    b = Gtk.Button()
    b.add(Glyph(kind))
    return b


class TextInputBar(Gtk.Box):
    """Termux-style text input (F7): a box you type a whole line into, then
    send it to the pane you are in. Long commands, Arabic text and anything
    where the terminal's own line editing fights you go here instead."""

    def __init__(self, app):
        super().__init__(spacing=6, margin=2)
        self.app = app
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text(
            t(app, "Type here, Enter sends it to the focused pane"))
        self.entry.set_hexpand(True)
        self.entry.connect("activate", lambda w: self.send(True))
        self.entry.connect("key-press-event", self._key)
        self.btn_send = Gtk.Button(label=t(app, "Send"))
        self.btn_send.set_can_focus(False)
        self.btn_send.set_tooltip_text(_tt(self.btn_send, t(app, "Send")))
        self.btn_send.connect("clicked", lambda b: self.send(True))
        self.btn_type = Gtk.Button(label=t(app, "Type only"))
        self.btn_type.set_can_focus(False)
        self.btn_type.connect("clicked", lambda b: self.send(False))
        self.btn_clear = Gtk.Button(label=t(app, "Clear"))
        self.btn_clear.set_can_focus(False)
        self.btn_clear.connect("clicked", lambda b: self.entry.set_text(""))
        self.pack_start(self.entry, True, True, 0)
        self.pack_start(self.btn_send, False, False, 0)
        self.pack_start(self.btn_type, False, False, 0)
        self.pack_start(self.btn_clear, False, False, 0)

    def _key(self, w, ev):
        # Shift+Enter sends the text without a newline, so a long line can be
        # built up or a value typed without running anything.
        try:
            if (ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
                    and (ev.state & Gdk.ModifierType.SHIFT_MASK)):
                self.send(False)
                return True
        except Exception:
            pass
        return False

    def _term(self):
        p = self.app.current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            return l.term if l else None
        return None

    def send(self, newline=True):
        term = self._term()
        if term is None:
            return
        txt = self.entry.get_text()
        if not txt and newline is False:
            return
        try:
            term.feed_child((txt + ("\n" if newline else "")).encode("utf-8"))
        except Exception:
            return
        self.entry.set_text("")
        self.entry.grab_focus()

    def retranslate(self):
        self.entry.set_placeholder_text(
            t(self.app, "Type here, Enter sends it to the focused pane"))
        self.btn_send.set_label(t(self.app, "Send"))
        self.btn_type.set_label(t(self.app, "Type only"))
        self.btn_clear.set_label(t(self.app, "Clear"))


class ExtraKeysRow(Gtk.Box):
    """Termux-style extra keys row (F6): Esc/Tab/Ctrl latch/arrows and more."""
    KEYS = [("Esc", b"\x1b"), ("Tab", b"\t"), ("Ctrl", None),
            ("←", b"\x1b[D"), ("↑", b"\x1b[A"),
            ("→", b"\x1b[C"), ("↓", b"\x1b[B"),
            ("Home", b"\x1b[H"), ("End", b"\x1b[F"),
            ("PgUp", b"\x1b[5~"), ("PgDn", b"\x1b[6~"),
            ("|", b"|"), ("~", b"~"), ("-", b"-")]

    def __init__(self, app):
        super().__init__(spacing=0)
        self.app = app
        self.ctrl = False
        self.ctrl_btn = None
        # 0.9.35: every key keeps its natural width; a narrow window scrolls
        # the row sideways instead of squeezing or clipping the labels
        inner = Gtk.Box(spacing=2, margin=2)
        for name, seq in self.KEYS:
            b = Gtk.Button(label=name)
            b.connect("clicked", self._press, seq)
            if name == "Ctrl":
                self.ctrl_btn = b
            inner.pack_start(b, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        sw.set_propagate_natural_height(True)
        sw.set_shadow_type(Gtk.ShadowType.NONE)
        sw.add(inner)
        self.pack_start(sw, True, True, 0)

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

def show_error_dialog(parent, title, text):
    """0.9.22: a visible reason instead of a silent no-op. Never raises.

    0.9.299: width and placement live in one place for every dialog - the
    prefit hook zt_skin() installs, which wraps a message dialog's body inside
    the window it belongs to and centres it there."""
    try:
        log_crash_line("%s: %s" % (title, text.splitlines()[0] if text else ""))
    except Exception:
        pass
    try:
        d = Gtk.MessageDialog(transient_for=parent, modal=True,
                              message_type=Gtk.MessageType.ERROR,
                              buttons=Gtk.ButtonsType.CLOSE, text=title)
        zt_skin(d)
        d.format_secondary_text(text)
        d.run()
        d.destroy()
    except Exception:
        pass


def run_dialog_safely(parent, title, factory):
    """Build and run a modal dialog. If building or running it fails for any
    reason, the reason is shown in a dialog (and written to crash.log)."""
    d = None
    try:
        d = factory()
        d.run()
    except Exception as e:
        import traceback as _tb
        if d is not None:
            try:
                d.destroy()
            except Exception:
                pass
            d = None
        show_error_dialog(parent, "%s could not open" % title,
                          "%s: %s\n\n%s" % (type(e).__name__, e, _tb.format_exc()[-900:]))
    finally:
        if d is not None:
            try:
                d.destroy()
            except Exception:
                pass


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


class ZtDialog(Gtk.Dialog):
    """0.9.118: base for the app's own dialogs. zt_skin gives them the app's
    shell, so no window keeps the window manager's light frame inside a dark
    app."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        zt_skin(self)


class SSHDialog(ZtDialog):
    """Tabby-style SSH profiles: pick a saved profile (fills the form), edit,
    save, delete, connect, import ~/.ssh/config. Every failure is shown in the
    status line."""
    PATH = property(lambda self: conf_read_path("ssh.json"))

    def __init__(self, win):
        super().__init__(title="SSH profiles", transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.win = win
        # 0.9.305: this dialog is built from a window and never had self.app,
        # so every loc(self.app, ...) in it raised AttributeError: Delete
        # removed the profile from the file and then died before redrawing the
        # list, and Save, Connect and Import died on their error paths. The
        # window's application answers for the language, the same way _tt does.
        try:
            self.app = win.get_application()
        except Exception:
            self.app = None
        if self.app is None:
            self.app = _CURRENT_APP[0]
        # 0.9.219: this dialog is built from a window, not an app object, so
        # loc(self.app, ...) is not available here. Read the language off the
        # window's config instead: the labels around these fields are Arabic
        # in Arabic mode and the four inside them were left in English.
        def _L(en, ar):
            # the same resolution _tt uses: the widget's app, else the running
            # app. Reading win.conf directly was wrong - it is not the app.
            return loc(_CURRENT_APP[0], en, ar)
        self.selected = None
        self.load_error = ""
        self.profiles = self._load()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.connect("row-selected", self._row_selected)
        # 0.9.305: a Gtk.ListBox activates a row on a SINGLE click by default,
        # so one click on a profile connected straight away. The form below
        # never filled, so a profile could not be looked at or edited before
        # connecting, and Delete had no picked row to work on. One click now
        # selects the row and fills the form; connecting is a double click or
        # the Connect button.
        self.list.set_activate_on_single_click(False)
        self.list.connect("row-activated", lambda lb, r: self._connect(None))
        # 0.9.181: the list used to be a fixed 160px box, so a third profile sat
        # below the edge with no scrollbar and no way to reach it with the mouse.
        # It now grows with the content up to a cap, and keeps a visible bar.
        scr = Gtk.ScrolledWindow()
        # 0.9.183: with five profiles the fifth row still fell past the bottom on
        # a small screen, so the bar is always shown and the list always scrolls.
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        # 0.9.184: GTK's overlay scrolling keeps the bar invisible until the
        # mouse enters the list, so a fifth profile looked unreachable. With
        # overlay scrolling off the bar is drawn all the time.
        try:
            scr.set_overlay_scrolling(False)
        except Exception:
            pass
        scr.set_min_content_width(420)
        scr.set_min_content_height(160)
        scr.set_max_content_height(360)
        scr.set_propagate_natural_height(True)
        scr.add(self.list)
        box.pack_start(scr, True, True, 0)
        grid = Gtk.Grid(column_spacing=6, row_spacing=6, margin=8)
        self.name = Gtk.Entry(); self.name.set_placeholder_text("name")
        self.host = Gtk.Entry(); self.host.set_placeholder_text("user@host or /dev/ttyUSB0")
        self.scan_btn = Gtk.Button(label=_L('Scan serial ports', 'افحص منافذ السيريال'))
        self.scan_btn.set_tooltip_text(_tt(self.scan_btn, "list /dev/ttyUSB*, /dev/ttyACM* and "
                                       "/dev/serial/by-id/* for a serial profile"))
        self.scan_btn.connect("clicked", self._scan_serial)
        self.port = Gtk.Entry(); self.port.set_placeholder_text("port (22) / baud for serial")
        self.ptype = Gtk.ComboBoxText()
        # 0.9.274: the loop variable was named t, which shadows the t() string
        # function for the whole function - every t(self.app, ...) call in this
        # __init__ raised UnboundLocalError and the SSH dialog never opened.
        for _ptype in ("ssh", "mosh", "telnet", "serial"):
            self.ptype.append(_ptype, _ptype)
        self.ptype.set_active_id("ssh")
        self.ptype.connect("changed", self._apply_type)
        # 0.9.214: the terminal type this profile reports (Tabby has the same
        # switch). vt220 is the honest answer for old hosts: 8/16 colours and
        # no xterm-only escape sequences.
        self.term = Gtk.ComboBoxText()
        for tid, tlab in (("", "default (xterm-256color)"),
                          ("xterm-256color", "xterm-256color"),
                          ("xterm", "xterm"),
                          ("screen-256color", "screen-256color"),
                          ("vt220", "vt220"),
                          ("vt100", "vt100"),
                          ("ansi", "ansi"),
                          ("dumb", "dumb")):
            self.term.append(tid, tlab)
        self.term.set_active_id("")
        self.key = Gtk.Entry(); self.key.set_placeholder_text("key file (optional, ssh)")
        self.jump = Gtk.Entry(); self.jump.set_placeholder_text("jump host user@jumphost (optional)")
        self.forwards = Gtk.Entry(); self.forwards.set_placeholder_text("forwards: 8080:localhost:80, R 9090:db:90")
        self.startup = Gtk.Entry(); self.startup.set_placeholder_text("startup command (optional)")
        self.keepalive = Gtk.Entry(); self.keepalive.set_placeholder_text("keepalive seconds (optional, e.g. 30)")
        # 0.9.182: serial input mode and hex view
        self.smode = Gtk.ComboBoxText()
        for _m in ("raw", "line", "cooked"):
            self.smode.append(_m, _m)
        self.smode.set_active_id("raw")
        self.smode.set_tooltip_text(_tt(self.smode, "serial input: raw sends every byte as typed, "
                                       "line edits the line here and sends it on Enter, "
                                       "cooked does the same and sends CRLF"))
        self.seol = Gtk.ComboBoxText()
        for _e in ("", "lf", "cr", "crlf"):
            self.seol.append(_e, _e or "default")
        self.seol.set_active_id("")
        self.seol.set_tooltip_text(_tt(self.seol, "serial line ending: what Enter sends and what "
                                      "the pane shows. default follows the input mode"))
        self.shex = Gtk.CheckButton(label=_L("hex view", "عرض hex"))
        self.shex.set_tooltip_text(_L(
            "show what the device sends as hex rows",
            "اعرض اللي الجهاز بيبعته كصفوف hex"))
        self.x11 = Gtk.CheckButton(label="X11 forwarding (ssh -X)")
        self.afwd = Gtk.CheckButton(label=_L("Agent forwarding (ssh -A)",
                                            "تمرير agent بتاع SSH (ssh -A)"))
        self.afwd.set_tooltip_text(_L(
            "let programs on the server use your local ssh keys",
            "خلي البرامج على السيرفر تستخدم مفاتيح SSH بتاعتك"))
        # 0.9.314: -A lets the server *use* the keys; -Y also lets it add keys
        # to the agent. Both are off unless the profile asks.
        self.afwd_y = Gtk.CheckButton(label=_L(
            "Trusted agent forwarding (ssh -Y)",
            "تمرير agent موثوق (ssh -Y)"))
        self.afwd_y.set_tooltip_text(_L(
            "also let the server add keys to your agent - only for a server you fully trust",
            "خلي السيرفر كمان يضيف مفاتيح للـagent — للسيرفر اللي بتثق فيه بالكامل بس"))
        self.password = Gtk.Entry()
        self.password.set_visibility(False)
        # 0.9.312: this was a raw English literal - never translated, and wide
        # enough that GTK clipped it even in English.
        self.password.set_placeholder_text(
            _tt(self.password, "password (optional, not encrypted)"))
        # 0.9.313: the "..." was part of the label, so it read as a cut word.
        self.key_btn = Gtk.Button(label=_L('Key file', 'ملف المفتاح'))
        self.key_btn.set_tooltip_text(_tt(self.key_btn, "pick the private key for this profile"))
        self.key_btn.connect("clicked", self._pick_key)
        grid.attach(self.name, 0, 0, 1, 1); grid.attach(self.ptype, 1, 0, 1, 1)
        grid.attach(self.host, 0, 1, 2, 1); grid.attach(self.port, 2, 1, 1, 1)
        # 0.9.18: the key entry used to sit in the SAME grid cell as the scan
        # button, so it was invisible and no profile could carry a key.
        grid.attach(self.key, 0, 2, 2, 1); grid.attach(self.key_btn, 2, 2, 1, 1)
        grid.attach(self.scan_btn, 0, 3, 3, 1)
        grid.attach(self.password, 0, 7, 3, 1)
        grid.attach(self.jump, 0, 4, 3, 1)
        grid.attach(self.forwards, 0, 5, 3, 1)
        grid.attach(self.startup, 0, 6, 3, 1)
        grid.attach(self.keepalive, 0, 8, 2, 1); grid.attach(self.x11, 2, 8, 1, 1)
        # 0.9.225: its own row. Row 9 is the serial mode row, and a 3-wide
        # attach there drew the checkbox on top of the hex switch.
        grid.attach(self.afwd, 0, 12, 3, 1)
        grid.attach(self.afwd_y, 0, 13, 3, 1)
        grid.attach(Gtk.Label(label=_L("terminal type (TERM sent to the server)", "نوع الترمنال (TERM اللي بيتبعت للسيرفر)"),
                              xalign=0), 0, 10, 2, 1)
        grid.attach(self.term, 2, 10, 1, 1)
        self._lbl_smode = Gtk.Label(label=_L("serial input mode", "طريقة إدخال السيريال"), xalign=0)
        grid.attach(self._lbl_smode, 0, 9, 1, 1)
        grid.attach(self.smode, 1, 9, 1, 1); grid.attach(self.shex, 2, 9, 1, 1)
        self._lbl_seol = Gtk.Label(label=_L("line ending", "نهاية السطر"), xalign=0)
        grid.attach(self._lbl_seol, 0, 11, 1, 1)
        grid.attach(self.seol, 1, 11, 1, 1)
        # 0.9.301: the form is what makes this dialog taller than the window.
        # It scrolls now, and the buttons below it stay where they are: on a
        # 1360x860 screen the Close button sat on the window edge and the
        # version strip was covered.
        _form = Gtk.ScrolledWindow()
        _form.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        # the list above expands too, and without a floor the form was squeezed
        # to a ten-pixel strip - the fields a profile needs were unreachable
        _form.set_min_content_height(250)
        _form.add(grid)
        box.pack_start(_form, True, True, 0)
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
        localize_dialog(self)
        route_status(self.win.get_application(), self.status)
        # 0.9.308: last, because show_all() and localize_dialog() both re-show
        # every child; the rows that do not belong to the picked type go away
        # after they have finished showing the form.
        self._apply_type()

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
            bad = [k for k, v in data.items() if not isinstance(v, dict)]
            if bad:
                self.load_error = (_tr(
                    "Skipped %d unusable profile(s) in ssh.json (not objects): %s",
                    "اتخطى %d بروفايل مش صالح في ssh.json (مش كائنات): %s")
                    % (len(bad), ", ".join(map(str, bad[:5]))))
                data = {k: v for k, v in data.items() if isinstance(v, dict)}
            return data
        except Exception as e:
            bak = p + ".bad"
            try:
                shutil.copy(p, bak)
            except OSError:
                bak = "(backup failed)"
            self.load_error = (_tr(
                "Saved profiles file is unreadable (%s). Kept a copy at %s; "
                "starting empty.",
                "ملف البروفايلات المحفوظ مش مقروء (%s). اتاخدت نسخة في %s؛ "
                "وبنبدأ فاضي.")
                % (e, bak))
            return {}

    def _store(self):
        try:
            pth = conf_write_path("ssh.json")
            fd = os.open(pth, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(self.profiles, f, indent=2)
            try:
                os.chmod(pth, 0o600)
            except OSError:
                pass
            return True
        except Exception as e:
            self._say(loc(_CURRENT_APP[0], "Could not save profiles: %s", "مش قادر أحفظ البروفايلات: %s") % e, True)
            return False

    def _fill(self):
        for row in self.list.get_children():
            self.list.remove(row)
        if not self.profiles:
            # 0.9.301: SSHDialog has no self.app (it is built from a window),
            # so this line raised AttributeError and the dialog never opened
            # on a machine with no saved profiles. The running app answers for
            # the language the same way _tt does.
            self.list.add(Gtk.Label(label=t(_CURRENT_APP[0], 'No profiles yet - add one below'),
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

    def _apply_type(self, *_a):
        """0.9.308: show only the rows that belong to the picked type.

        The form used to draw every row for every profile, so an ssh profile
        showed serial input mode, hex view and line ending, and a serial
        profile showed key file, jump host, forwards, X11 and agent forwarding.
        A row that does not apply is HIDDEN, not greyed out: a disabled row
        still tells the reader the field is part of this profile."""
        serial = (self.ptype.get_active_id() or "ssh") == "serial"
        for w in (self.scan_btn, self.smode, self.shex, self.seol,
                  self._lbl_smode, self._lbl_seol):
            w.set_visible(serial)
        for w in (self.key, self.key_btn, self.jump, self.forwards,
                  self.x11, self.afwd, self.afwd_y, self.password, self.keepalive):
            w.set_visible(not serial)
        # 0.9.318 (row 191): hiding a row is not enough. The entries kept the
        # previous profile's values, so Save wrote them into the new profile -
        # and a "startup command" left from an ssh profile ran as a command on
        # a serial connection. Clear them, but only when the type actually
        # changes: loading a profile sets the type first and fills after.
        now = "serial" if serial else "ssh"
        if getattr(self, "_last_type", None) not in (None, now):
            for w in (self.key, self.jump, self.forwards, self.keepalive,
                      self.password, self.startup):
                w.set_text("")
            for w in (self.x11, self.afwd, self.afwd_y):
                w.set_active(False)
        self._last_type = now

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
        self.term.set_active_id(p.get("term") or "")
        self.host.set_text(p.get("host", ""))
        self.port.set_text(str(p.get("port", "")))
        self.key.set_text(p.get("key", ""))
        self.smode.set_active_id(p.get("serial_mode") or "raw")
        self.shex.set_active(bool(p.get("serial_hex")))
        self.seol.set_active_id(p.get("serial_eol") or "")
        self.password.set_text(p.get("password", ""))
        self.jump.set_text(p.get("jump", ""))
        self.forwards.set_text(p.get("forwards", ""))
        self.startup.set_text(p.get("startup", ""))
        self.keepalive.set_text(str(p.get("keepalive", "")))
        self.x11.set_active(bool(p.get("x11")))
        self.afwd.set_active(bool(p.get("agent_forward")))
        self.afwd_y.set_active(bool(p.get("agent_forward_trusted")))
        # the type did not necessarily change (clicking a second ssh profile
        # leaves the picker on "ssh"), so the rows are applied here too
        self._apply_type()

    def _pick_key(self, _b=None):
        """0.9.18: pick the private-key file for this SSH profile."""
        d = Gtk.FileChooserDialog(title=_tr("Private key file", "ملف المفتاح"),
                                  transient_for=self, action=Gtk.FileChooserAction.OPEN)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Use key", "استخدم المفتاح"),
                      Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name(_tr("private keys", "مفاتيح خاصة"))
        d.add_filter(f)
        keys = os.path.expanduser("~/.ssh")
        if os.path.isdir(keys):
            d.set_current_folder(keys)
        if d.run() == Gtk.ResponseType.OK and d.get_filename():
            self.key.set_text(d.get_filename())
            self._say(loc(self.app, "key file: %s", "ملف المفتاح: %s") % d.get_filename())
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
            self.status.set_text(_tr("no serial devices found "
                                     "(/dev/ttyUSB*, /dev/ttyACM*)",
                                     "مفيش منافذ سيريال (/dev/ttyUSB*، /dev/ttyACM*)"))
            return
        self.host.set_text(devs[0])
        self.port.set_text("115200")
        self.status.set_text(t(self.app, 'found: ')+ ", ".join(devs))

    def _new(self, b):
        self.selected = None
        self.list.unselect_all()
        for e in (self.name, self.host, self.port, self.key, self.jump,
                  self.forwards, self.startup, self.password, self.keepalive):
            e.set_text("")
        self.x11.set_active(False)
        self.afwd.set_active(False)
        self.afwd_y.set_active(False)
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
            self._say(loc(self.app, "Fill in a name and a host first.", "اكتب الاسم والهوست الأول."), True)
            return
        t = self.ptype.get_active_id() or "ssh"
        port = self.port.get_text().strip()
        if t != "serial":
            h, hp = normalize_ssh_host(h)
            if hp and not port:
                port = hp
            err = check_ssh_host(h)
            if err:
                self._say(loc(self.app, "Not saved: ", "مش محفوظ: ") + err, True)
                return
            self.host.set_text(h)
        p = {"type": t, "host": h,
             "port": port or ("115200" if t == "serial" else "22")}
        # row 191: an ssh profile's key file, jump host, forwards and keepalive
        # are not serial fields, so a serial profile must not save them.
        fields = ((("startup", self.startup),) if t == "serial" else
                  (("key", self.key), ("jump", self.jump),
                   ("forwards", self.forwards), ("startup", self.startup),
                   ("keepalive", self.keepalive)))
        for k, e in fields:
            if e.get_text().strip():
                p[k] = e.get_text().strip()
        if self.term.get_active_id():
            p["term"] = self.term.get_active_id()
        if t != "serial":
            if self.x11.get_active():
                p["x11"] = True
            if self.afwd_y.get_active():
                p["agent_forward"] = True
                p["agent_forward_trusted"] = True
            elif self.afwd.get_active():
                p["agent_forward"] = True
        if t == "serial":
            p["serial_mode"] = self.smode.get_active_id() or "raw"
            _seol = self.seol.get_active_id() or ""
            if _seol:
                p["serial_eol"] = _seol
            else:
                p.pop("serial_eol", None)
            if self.shex.get_active():
                p["serial_hex"] = True
        if t != "serial" and self.password.get_text():
            p["password"] = self.password.get_text()
        renamed = self.selected and self.selected != n and self.selected in self.profiles
        self.profiles[n] = p
        if renamed:
            del self.profiles[self.selected]
        self.selected = n
        if self._store():
            self._say(loc(self.app, "Saved '%s'%s.", "اتحفظ '%s'%s.")
                      % (n, loc(self.app, " (renamed)", " (باسم جديد)")
                         if renamed else ""))
        self._fill()

    def _del(self, b):
        n = self._current()
        if n in self.profiles:
            del self.profiles[n]
            self.selected = None
            if self._store():
                # 0.9.305: the form used to keep the deleted profile's values,
                # so Save would quietly write it back. Clear the form, then say
                # what happened (the reset clears the status line too).
                self._new(None)
                self._say(loc(self.app, "Deleted '%s'.", "اتمسح '%s'.") % n)
            self._fill()
        else:
            self._say(loc(self.app, "Pick a profile in the list (or type its exact name) to delete it.",
                          "اختار بروفايل من القايمة (أو اكتب اسمه بالظبط) علشان تمسحه."), True)

    def _connect(self, b):
        n = self._current()
        p = self.profiles.get(n)
        if not p:
            self._say(loc(self.app, "Pick a profile in the list first (nothing selected).",
                          "اختار بروفايل من القايمة الأول (مفيش حاجة محددة)."), True)
            return
        err = check_ssh_host(p.get("host", "")) if p.get("type", "ssh") != "serial" else ""
        if err:
            self._say(loc(self.app, "Cannot connect: ", "مش قادر أتصل: ") + err, True)
            return
        app = self.win.get_application() if self.win else None
        if app is None:
            self._say(loc(self.app, "Internal error: no application window.",
                          "خطأ داخلي: مفيش نافذة تطبيق."), True)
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
            self._say(loc(self.app, "Cannot read %s: %s", "مش قادر أقرا %s: %s") % (path, e), True)
            return
        new = 0
        for n, p in found.items():
            if n not in self.profiles:
                self.profiles[n] = p
                new += 1
        if self._store():
            self._say(loc(self.app,
                          "Imported %d new host(s) from ~/.ssh/config (%d already existed).",
                          "اتستورد %d هوست جديد من ~/.ssh/config (%d كان موجود قبل كده).")
                      % (new, len(found) - new))
        self._fill()

def _chars_that_fit(label, px):
    """How many characters of this label's own font fit in px.

    0.9.299: the message-dialog body was capped at a flat 64 characters, and
    64 characters of this font measure 668 px - wider than the 544 px window
    the dialog belongs to, so the dialog hung over its parent's edge and
    covered the parent's own buttons. Measuring the font keeps the body inside
    the window whatever that window's size is."""
    try:
        lay = label.create_pango_layout("n" * 20)
        w = lay.get_pixel_size()[0]
        if w > 0:
            return max(16, int(px * 20 / w))
    except Exception:
        pass
    return max(16, int(px / 7.0))


def centre_on_parent(d, win):
    """0.9.83: put a modal dialog in the middle of the window it belongs to.

    With no window manager GTK parks a dialog at the top-left corner, so a
    wide one covers the terminal and leaves a strip of the pane at the edge."""
    def _do():
        try:
            ww = win.get_allocated_width()
            wh = win.get_allocated_height()
            dw = d.get_allocated_width()
            dh = d.get_allocated_height()
            if ww > 1 and wh > 1 and dw > 1:
                x, y = win.get_position()
                d.move(x + max(0, (ww - dw) // 2),
                       y + max(0, (wh - dh) // 2))
        except Exception:
            pass
        return False
    GLib.idle_add(_do)
    # the first pass can run before the dialog has its final size
    GLib.timeout_add(150, _do)


class VmDialog(ZtDialog):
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
        add = Gtk.Button(label=t(self.app, 'Scan folder'))
        add.set_tooltip_text(_tt(add, "Add this folder to the scan and list its VMs"))
        add.connect("clicked", lambda b: self._add_scan_dir())
        top.pack_start(add, False, False, 0)
        ref = glyph_button("refresh")
        ref.set_tooltip_text(_tt(ref, "Refresh (auto-scan the usual folders again)"))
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
        # 0.9.83: but 980px is wider than a small window, and a panel that
        # covers the terminal leaves a strip of the pane showing at the edge
        # that reads as a squeezed grid. Take 85% of the window it opens in.
        _ww = app.win.get_allocated_width()
        _wh = app.win.get_allocated_height()
        _pw = min(980, max(420, int(_ww * 0.85) - 40)) if _ww > 1 else 700
        # 0.9.84: the height has to fit too, or the panel runs off the bottom
        # edge and its Close button lands on the window border.
        # 0.9.136: 260 plus the 140px output box made the dialog almost as
        # tall as the window, so it covered the tab strip. The list is the
        # part that can give way.
        _ph = min(160, max(90, int(_wh * 0.45))) if _wh > 1 else 160
        scr.set_size_request(_pw, _ph)
        scr.add(self.list)
        self.scr = scr
        box.pack_start(scr, True, True, 0)
        self.status = Gtk.Label(label="", xalign=0, margin=6)
        # 0.9.265: a long status ("start ok - kind: libvirt - ran: virsh ...")
        # ran into the dialog's right edge. Give it room on both sides.
        self.status.set_margin_start(14)
        self.status.set_margin_end(14)
        self.status.set_line_wrap(True)
        box.pack_start(self.status, False, False, 0)
        # full output of the last action, so a failure shows the tool's own
        # error text in full
        self.out_view = Gtk.TextView(editable=False, monospace=True)
        self.out_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        oscr = Gtk.ScrolledWindow()
        oscr.set_size_request(-1, 100)
        oscr.add(self.out_view)
        box.pack_start(oscr, False, False, 0)
        self._fill()
        self.show_all()
        centre_on_parent(self, app.win)
        localize_dialog(self)
        route_status(self.app, self.status)

    def _dirs(self):
        """Remembered extra scan folders from the conf."""
        try:
            return list(self._conf().get("vm_scan_dirs") or [])
        except Exception:
            return []

    def _add_scan_dir(self):
        d = self.scan_entry.get_text().strip()
        if not d:
            self.status.set_text(_tr("type a folder first", "اكتب مسار مجلد الأول"))
            return
        d = os.path.abspath(os.path.expanduser(d))
        if not os.path.isdir(d):
            self.status.set_text(t(self.app, 'not a folder: ')+ d)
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
        self.list.add(Gtk.Label(label=_tr("Scanning...", "بيدوّر..."), xalign=0, margin=8,
                                sensitive=False))
        self.list.show_all()
        self.status.set_text(t(self.app, 'scanning - ')+ ", ".join(self._scan_dirs()))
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
            msg = loc(self.app,
                      "No VMs found. Checked: " + ", ".join(self._scan_dirs())
                      + " - and vmrun / virsh / VBoxManage / vagrant",
                      "مفيش أجهزة وهمية. دوّرت في: "
                      + "، ".join(self._scan_dirs())
                      + " - وكمان vmrun / virsh / VBoxManage / vagrant")
            # 0.9.299: the RLM and the per-segment bidi isolates are there for
            # an Arabic line. Put in front of an English one they make the
            # paragraph right-to-left, so the segments and their " | " run in
            # reverse and the line reads as one scrambled sentence
            # ("~/VMs, ~/ scan dirs: | not installed vagrant: | ..."). Only
            # isolate when the interface is Arabic.
            _ar = False
            try:
                _ar = self.app.conf.get("language", "en") == "ar"
            except Exception:
                _ar = False
            self.list.add(Gtk.Label(label=("\u200f" if _ar else "") + msg,
                                    xalign=0, margin=8, sensitive=False,
                                    wrap=True))
            try:
                _rows = [loc(self.app, r,
                             r.replace("not installed", "مش مثبت")
                              .replace("scan dirs:", "مجلدات البحث:"))
                         for r in self.backend.report()]
                if _ar:
                    self.status.set_text("\u200f" + " | ".join(
                        bidi_iso(r) for r in _rows))
                else:
                    self.status.set_text(" | ".join(_rows))
            except Exception:
                pass
            self.list.show_all()
            return
        try:
            if getattr(self, "_hold_status", None):
                self.status.set_text(self._hold_status)
                self._hold_status = None
            else:
                self.status.set_text(t(self.app, '%d VM(s) - %s')% (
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
                    ("Restart", "reboot (vagrant reload / provider reset)",
                     self._restart),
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
                b.set_tooltip_text(_tt(b, tip))
                b.connect("clicked", fn, vm)
                # a button that cannot work for this kind is switched off
                # and says why, instead of sitting there doing nothing
                kind = self.backend.kind(vm) if self.backend else ""
                if kind == "vagrant-nofile" and lbl in (
                        "Start", "Restart", "Stop", "Force", "Susp", "Del",
                        "SSH"):
                    b.set_sensitive(False)
                    b.set_tooltip_text(_tt(b, "no Vagrantfile in %s" % (vm.path or "?")))
                rowb.pack_start(b, False, False, 0)
            self.list.add(rowb)
        self.list.show_all()

    def _msg(self, rc, out):
        tail = out.strip().splitlines()[-1] if out.strip() else ""
        self.status.set_text(("ok" if rc == 0 else "failed")
                             + (": " + tail if tail else ""))

    def _act(self, b, vm, action):
        """One path for every power button: off the GUI thread, live status,
        full output, and the status names the kind and the command run."""
        kind = self.backend.kind(vm)
        b.set_sensitive(False)
        self.out_view.get_buffer().set_text("")
        self.status.set_text(t(self.app, '%s: %s on %s (%s) ...')% (
            action, kind, vm.name, "running"))

        def line(t):
            def add():
                buf = self.out_view.get_buffer()
                buf.insert(buf.get_end_iter(), t + "\n")
                self.status.set_text("%s (%s): %s" % (action, kind, t[-100:]))
                return False
            GLib.idle_add(add)

        def work():
            try:
                rc, out, k, cmd = self.backend.perform(vm, action, line)
            except Exception as e:                      # noqa: BLE001
                rc, out, k, cmd = 1, str(e), kind, "?"

            def done():
                buf = self.out_view.get_buffer()
                if not buf.get_char_count():
                    buf.set_text(out or "")
                msg = "%s %s - kind: %s - ran: %s" % (
                    action, "ok" if rc == 0 else "FAILED (exit %s)" % rc,
                    k, cmd)
                self.status.set_text(msg)
                self._hold_status = msg
                b.set_sensitive(True)
                self._fill()
                return False
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()

    def _start(self, b, vm): self._act(b, vm, "start")
    def _restart(self, b, vm): self._act(b, vm, "restart")
    def _stop(self, b, vm): self._act(b, vm, "stop")
    def _force(self, b, vm): self._act(b, vm, "force")
    def _suspend(self, b, vm): self._act(b, vm, "suspend")

    def _destroy(self, b, vm):
        d = Gtk.MessageDialog(transient_for=self,
                              flags=Gtk.DialogFlags.MODAL,
                              message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE,
                              text=loc(self.app, "Delete VM %s?",
                                       "تمسح الجهاز الوهمي %s؟") % vm.name)
        zt_skin(d)
        d.format_secondary_text(loc(
            self.app,
            "This removes the VM (%s). Vagrant and VirtualBox also delete its "
            "disk; libvirt keeps the disk image. This cannot be undone.",
            "ده بيشيل الجهاز الوهمي (%s). Vagrant وVirtualBox بيمسحوا القرص "
            "كمان؛ libvirt بيسيب صورة القرص. ده مينفعش يترجع تاني.")
            % vm.source)
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"),
                      Gtk.ResponseType.CANCEL,
                      loc(self.app, "Delete", "امسح"),
                      Gtk.ResponseType.YES)
        ok = d.run() == Gtk.ResponseType.YES
        d.destroy()
        if ok:
            self._act(b, vm, "destroy")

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
            self.status.set_text(t(self.app, 'detected %s (%s)')% (info["ip"],
                                                       info.get("note", "")))
        else:
            self.status.set_text(str(info.get("note", "no IP")))
        cmdline, cwd = self.backend.ssh_command(
            vm, user, ssh_bin=self._ssh_bin())
        if cmdline is None:
            self.status.set_text(t(self.app, 'ssh failed: ')+ str(cwd))
            show_error_dialog(self, "SSH to %s failed" % vm.name, str(cwd))
            return
        if user:
            d = self._conf()
            d["vm_ssh_user"] = user
            self._save_conf(d)
        self.app.open_cmd_tab("vm " + vm.name, cmdline, cwd)
        self.status.set_text(t(self.app, 'ssh tab opened for %s - only the password is asked')% vm.name)

    @staticmethod
    def _ssh_bin():
        import shutil
        return "zssh" if shutil.which("zssh") else "ssh"


class ShellSettingsDialog(ZtDialog):
    """Live zeroshell settings: prompt, colors, options, aliases, history."""
    ZS_CONF = os.path.expanduser("~/.zeroshell/config")
    ZS_RC = os.path.expanduser("~/.zeroshellrc")
    THEMES = ("default", "classic", "fish", "minimal")
    COLOR_ROWS = ("prompt.user", "prompt.path", "syntax.command",
                  "syntax.string", "ls.dir", "error", "autosuggest")
    OPT_ROWS = ("AUTO_CD", "CORRECT", "HIST_IGNORE_DUPS", "EXTENDED_GLOB", "DANGER_CONFIRM", "GHOST_COMPLETION")
    # 0.9.41: what each colour key is called on screen. The key itself
    # (syntax.variable) is a config name, not a label, and must never be drawn.
    COLOUR_NAMES = {
        "prompt.user": ("user name in the prompt", "اسم المستخدم في البرومبت"),
        "prompt.host": ("host name in the prompt", "اسم الجهاز في البرومبت"),
        "prompt.path": ("folder path in the prompt", "مسار المجلد في البرومبت"),
        "prompt.symbol": ("prompt symbol", "رمز البرومبت"),
        "prompt.symbol.error": ("prompt symbol after an error", "رمز البرومبت بعد الخطأ"),
        "prompt.git": ("git branch in the prompt", "فرع git في البرومبت"),
        "syntax.command": ("commands", "الأوامر"),
        "syntax.string": ("quoted text", "النصوص بين علامات التنصيص"),
        "syntax.variable": ("variables", "المتغيرات"),
        "syntax.operator": ("operators", "المعاملات"),
        "syntax.unknown": ("unknown commands", "الأوامر غير المعروفة"),
        "menu.text": ("menu text", "كلام القائمة"),
        "menu.background": ("menu background", "خلفية القائمة"),
        "menu.current.background": ("selected menu row", "سطر القائمة المحدد"),
        "ls.dir": ("folders in ls", "المجلدات في ls"),
        "ls.file": ("files in ls", "الملفات في ls"),
        "ls.exec": ("executables in ls", "الملفات التنفيذية في ls"),
        "ls.link": ("links in ls", "الروابط في ls"),
        "ls.sock": ("sockets in ls", "السوكيت في ls"),
        "ls.pipe": ("pipes in ls", "الأنابيب في ls"),
        "ls.image": ("images in ls", "الصور في ls"),
        "ls.archive": ("archives in ls", "الأرشيفات في ls"),
        "error": ("errors", "الأخطاء"),
        "autosuggest": ("autosuggestion", "الاقتراح التلقائي"),
        "editor.string": ("text in the editor", "النصوص في المحرر"),
        "editor.number": ("numbers in the editor", "الأرقام في المحرر"),
        "editor.keyword": ("keywords in the editor", "الكلمات المفتاحية في المحرر"),
        "editor.comment": ("comments in the editor", "التعليقات في المحرر"),
    }

    def _preview(self):
        """Draw the prompt line the shell will show, in its own colours."""
        try:
            import getpass
            import socket
            from gi.repository import GLib as _GL
            items, _p = ZSC.resolve()
            def hexof(key, fb):
                try:
                    return items[key]["hex"] or fb
                except Exception:
                    return fb
            u = _GL.markup_escape_text(getpass.getuser())
            h = _GL.markup_escape_text(socket.gethostname().split(".")[0])
            sym = _GL.markup_escape_text(self.sym.get_text() or ">")
            self.preview.set_markup(
                '<span font_family="monospace" foreground="%s">%s@%s</span>'
                '<span font_family="monospace">:</span>'
                '<span font_family="monospace" foreground="%s">~</span>'
                '<span font_family="monospace"> </span>'
                '<span font_family="monospace" foreground="%s">%s</span>'
                % (hexof("prompt.user", "#8ab4f8"), u, h,
                   hexof("prompt.path", "#8ab4f8"),
                   hexof("prompt.symbol", "#8ab4f8"), sym))
        except Exception as e:
            try:
                self.preview.set_text(loc(
                    self, "nothing to preview (internal error: %s)",
                    "مفيش معاينة (خطأ داخلي: %s)") % e)
            except Exception:
                pass

    def _app(self):
        return self.win.get_application()

    def colour_name(self, key):
        """The readable name of a colour item, in the interface language."""
        en, ar = self.COLOUR_NAMES.get(key, (key, key))
        return loc(self._app(), en, ar)

    def __init__(self, win):
        super().__init__(title=_tr("Shell settings (zeroshell)",
                                  "إعدادات الشل (zeroshell)"),
                         transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.win = win
        # 0.9.284: the body below calls t(self.app, ...) for every page label
        # and the class never set self.app, so building this dialog raised
        # AttributeError inside the action handler and the button did nothing
        # at all - no window, no message. The application is taken from the
        # window that owns the dialog, the way _app() already did.
        self.app = self._app()
        self.add_button(loc(self.app, "Close", "اقفل"),
                        Gtk.ResponseType.CLOSE)
        nb = Gtk.Notebook(margin=8)
        _sc = Gtk.ScrolledWindow()
        _sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        _sc.set_max_content_height(520)
        _sc.set_propagate_natural_height(True)
        _sc.set_propagate_natural_width(True)
        _sc.add(nb)
        self.get_content_area().pack_start(_sc, True, True, 0)
        conf = self._read_conf()
        # prompt tab
        pg = Gtk.Grid(column_spacing=10, row_spacing=10, margin=12)
        pg.attach(Gtk.Label(label=t(self.app, 'Prompt theme'), xalign=0), 0, 0, 1, 1)
        self.theme_cb = Gtk.ComboBoxText()
        # 0.9.274: same shadowing as the SSH dialog - t here hid t().
        for _theme in self.THEMES:
            self.theme_cb.append(_theme, _theme)
        self.theme_cb.set_active_id(conf.get("theme", "default"))
        self.theme_cb.connect("changed", self._theme)
        pg.attach(self.theme_cb, 1, 0, 1, 1)
        pg.attach(Gtk.Label(label=t(self.app, 'Prompt symbol'), xalign=0), 0, 1, 1, 1)
        self.sym = Gtk.Entry(); self.sym.set_text(conf.get("symbol", ">"))
        self.sym.set_max_length(4); self.sym.set_width_chars(6)
        self.sym.connect("changed", self._symbol)
        pg.attach(self.sym, 1, 1, 1, 1)
        # 0.9.266: a live preview of the prompt line, built from the colours
        # zeroshell actually uses and the symbol chosen here. The tab had two
        # controls and a large empty area, which read as a half-built page.
        pg.attach(Gtk.Label(label=t(self, "Preview:"), xalign=0), 0, 2, 1, 1)
        self.preview = Gtk.Label(xalign=0)
        self.preview.set_selectable(True)
        pg.attach(self.preview, 1, 2, 1, 1)
        self._preview()
        self.sym.connect("changed", lambda *a: self._preview())
        self.theme_cb.connect("changed", lambda *a: self._preview())
        nb.append_page(pg, Gtk.Label(label=t(self.app, 'Prompt')))
        # colors tab (0.9.22: shows the colours the shell really uses)
        cbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.color_status = Gtk.Label(label="", xalign=0, wrap=True, selectable=True)
        cbox.pack_start(self.color_status, False, False, 0)
        self.color_grid = Gtk.Grid(column_spacing=10, row_spacing=4, margin=4)
        # 0.9.42: 640px cut the item names; the table needs the width of the
        # widest row, not a guess.
        csc = Gtk.ScrolledWindow(); csc.set_size_request(820, 300)
        csc.add(self.color_grid)
        cbox.pack_start(csc, True, True, 0)
        self.color_notes = Gtk.Label(label="", xalign=0, wrap=True, selectable=True)
        cbox.pack_start(self.color_notes, False, False, 0)
        cbb = Gtk.Box(spacing=6)
        rb = Gtk.Button(label=t(self.app, 'Reset colors to defaults'))
        rb.connect("clicked", self._color_reset)
        rv = Gtk.Button(label=t(self.app, 'Revert to values when opened'))
        rv.connect("clicked", self._color_revert)
        rl = Gtk.Button(label=t(self.app, 'Reload from files'))
        rl.connect("clicked", lambda b: self._load_colors("reloaded from the files"))
        for w in (rb, rv, rl):
            cbb.pack_start(w, False, False, 0)
        cbox.pack_start(cbb, False, False, 0)
        self.color_btns = {}
        self.color_opened = None
        self._file_at_open = ZSC.read_file_items()
        nb.append_page(cbox, Gtk.Label(label=t(self.app, 'Colors')))
        # options tab
        og = Gtk.Grid(column_spacing=10, row_spacing=8, margin=12)
        self.opt_sw = {}
        for row, opt in enumerate(self.OPT_ROWS):
            og.attach(Gtk.Label(label=opt, xalign=0), 0, row, 1, 1)
            sw = Gtk.Switch(active=conf.get("opt_" + opt, "on") == "on")
            sw.connect("notify::active", self._opt, opt)
            og.attach(sw, 1, row, 1, 1)
            self.opt_sw[opt] = sw
        nb.append_page(og, Gtk.Label(label=t(self.app, 'Options')))
        # aliases tab
        ab = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=12)
        self.alias_view = Gtk.TextView(); self.alias_view.set_monospace(True)
        self.alias_view.get_buffer().set_text(self._read_aliases())
        scr = Gtk.ScrolledWindow(); scr.set_size_request(420, 180); scr.add(self.alias_view)
        ab.pack_start(scr, True, True, 0)
        sv = Gtk.Button(label=t(self.app, 'Save aliases'))
        sv.connect("clicked", self._aliases_save)
        ab.pack_start(sv, False, False, 0)
        # row 203: Save used to type every alias line into the running shell
        # with no word about it. Save now writes the file only, and this
        # button - which appears once there is something to apply - is the one
        # that touches the live shell.
        self.alias_live_btn = Gtk.Button(
            label=t(self.app, 'Type them into the live shell'))
        self.alias_live_btn.set_no_show_all(True)
        self.alias_live_btn.connect("clicked", self._aliases_type_live)
        ab.pack_start(self.alias_live_btn, False, False, 0)
        self._pending_aliases = []
        nb.append_page(ab, Gtk.Label(label=t(self.app, 'Aliases')))
        # history tab
        hb2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        hb2.pack_start(Gtk.Label(label=t(self.app, 'History lives in ~/.zeroshell_history'), xalign=0), False, False, 0)
        ch = Gtk.Button(label=t(self.app, 'Clear history (live shell + file)'))
        ch.connect("clicked", self._hist_clear)
        hb2.pack_start(ch, False, False, 0)
        nb.append_page(hb2, Gtk.Label(label=t(self.app, 'History')))
        self.live_note = Gtk.Label(xalign=0, wrap=True, margin=6)
        self.get_content_area().pack_start(self.live_note, False, False, 0)
        self._update_live_note()
        self.set_size_request(700, 460)
        self.show_all()
        localize_dialog(self)
        self._load_colors()

    # ----- colours (0.9.22) -----
    @staticmethod
    def _rgba_hex(rgba):
        return "#%02x%02x%02x" % tuple(int(round(max(0.0, min(1.0, v)) * 255))
                                       for v in (rgba.red, rgba.green, rgba.blue))

    @staticmethod
    def _color_arg(value):
        """0315: the value as the shell must read it. An unquoted #rrggbb is a
        comment to the shell, so `color set prompt.user #ff0000` arrived with no
        value and the pane never changed."""
        v = str(value)
        return "'%s'" % v if v.startswith("#") else v

    def _load_colors(self, why=""):
        """Fill the page from what the shell really resolves right now:
        theme default < ~/.zeroshell/colors < `color set` lines of the rc
        files. Every row names the file the value came from."""
        for c in self.color_grid.get_children():
            self.color_grid.remove(c)
        self.color_btns = {}
        items, problems = ZSC.resolve()
        self.resolved = items
        if self.color_opened is None:
            self.color_opened = {k: dict(v) for k, v in items.items()}
        app = self._app()
        for col, head in enumerate(("item", "colour", "value and where it comes from", "when opened")):
            head_lab = Gtk.Label(label="<b>%s</b>" % t(app, head),
                                 use_markup=True, xalign=0)
            # 0.9.43: this grid is filled after the dialog was localized and
            # its page is not the one the dialog opens on, so the header needs
            # the right-leading rule here.
            if _BI_AR.search(head_lab.get_text()):
                _bi_lead(head_lab)
            self.color_grid.attach(head_lab, col, 0, 1, 1)
        for row, item in enumerate(sorted(items), 1):
            r = items[item]
            # 0.9.42: a name too long for the column shows an ellipsis and
            # keeps the full text in the tooltip, so nothing is silently cut.
            name_lab = Gtk.Label(label=self.colour_name(item), xalign=0)
            name_lab.set_max_width_chars(30)
            name_lab.set_ellipsize(Pango.EllipsizeMode.END)
            name_lab.set_tooltip_text(self.colour_name(item))
            self.color_grid.attach(name_lab, 0, row, 1, 1)
            b = Gtk.ColorButton()
            b.set_use_alpha(False)
            if r["hex"]:
                rg = Gdk.RGBA(); rg.parse(r["hex"]); b.set_rgba(rg)
                b.connect("color-set", self._color, item)
                src = "%s   (%s)" % (t(app, str(r["value"])),
                                     t(app, str(r["source"])))
            else:
                b.set_sensitive(False)
                src = loc(app, "cannot be resolved: %r (%s)",
                          "مش قادر أحسبها: %r (%s)") % (r["value"], r["source"])
            self.color_grid.attach(b, 1, row, 1, 1)
            self.color_btns[item] = b
            src_lab = Gtk.Label(label=src, xalign=0, selectable=True)
            src_lab.set_line_wrap(True)
            src_lab.set_max_width_chars(64)
            src_lab.set_tooltip_text(src)
            self.color_grid.attach(src_lab, 2, row, 1, 1)
            was = self.color_opened.get(item, {})
            wl = Gtk.Label(xalign=0, use_markup=True)
            wl.set_markup('<span foreground="%s">\u25a0\u25a0</span> %s' % (
                was.get("hex") or "#888888",
                GLib.markup_escape_text(t(app, str(was.get("value", "?"))))))
            self.color_grid.attach(wl, 3, row, 1, 1)
        self.color_grid.show_all()
        notes = list(problems)
        ov = ZSC.rc_overrides()
        for item, where in sorted(ov.items()):
            notes.append(loc(
                app,
                "%s sets %s and runs after the colours file, so it wins at "
                "every start; change that line to change it for good."
                % (where, self.colour_name(item)),
                "%s بيحدد %s وبيشتغل بعد ملف الألوان، يعني بيكسب في كل تشغيل؛ "
                "غيّر السطر ده لو عايز تغيّره نهائيًا."
                % (where, self.colour_name(item))))
        bash = ZSC.bash_colour_lines()
        if bash:
            notes.append(loc(app,
                             "bash colour settings found (read only, the shell "
                             "here is zeroshell):",
                             "لقيت إعدادات ألوان لـbash (قراءة بس، الشل هنا "
                             "zeroshell):"))
            notes.extend("   " + b for b in bash)
        self.color_notes.set_text("\n".join(notes))
        if why:
            self._color_say(why)
        elif not self.color_status.get_text():
            self._color_say(t(app, "showing the colours zeroshell uses now. "
                                  "Files read: ~/.zeroshell/colors, "
                                  "/etc/zeroshell/zeroshellrc, ~/.zeroshellrc"))

    def _color_say(self, text, bad=False):
        text = bi(text)
        if bad:
            self.color_status.set_markup('<span foreground="#ff6b6b">%s</span>'
                                         % GLib.markup_escape_text(text))
        else:
            self.color_status.set_text(text)

    def _apply_color(self, item, hexv):
        """Write the file, then change the running shell. Returns the status."""
        try:
            path = ZSC.write_colors({item: hexv})
        except OSError as e:
            self._color_say(loc(self._app(), "NOT saved: %s",
                                "مش محفوظ: %s") % e, True)
            show_error_dialog(self, loc(self._app(), "Colour not saved",
                                        "اللون مش اتحفظ"), str(e))
            return False
        live = self._feed("color set %s %s" % (item, self._color_arg(hexv)))
        self._load_colors()
        self._color_say(loc(
            self._app(), "saved to %s: %s = %s. %s", "اتحفظ في %s: %s = %s. %s") % (
            path, self.colour_name(item), hexv,
            loc(self._app(),
                "Applied to the running zeroshell pane now." if live else
                "No zeroshell pane is focused at its prompt, so it applies to "
                "new zeroshell sessions.",
                "اتطبق على جزء zeroshell الشغال دلوقتي." if live else
                "مفيش جزء zeroshell واقف على البرومبت دلوقتي، فبيطبق على جلسات "
                "zeroshell الجديدة.")))
        return True

    def _color(self, b, item):
        self._apply_color(item, self._rgba_hex(b.get_rgba()))

    def _color_reset(self, b=None):
        try:
            path = ZSC.write_colors({}, remove_all=True)
        except OSError as e:
            self._color_say(loc(self._app(), "NOT reset: %s",
                                "مش مرجّع: %s") % e, True)
            show_error_dialog(self, loc(self._app(), "Colours not reset",
                                        "الألوان مش اترجعت"), str(e))
            return
        live = self._feed("color reset")
        self._load_colors()
        self._color_say(loc(
            self._app(),
            "reset to the theme defaults and wrote %s (no overrides left in "
            "it). %s",
            "رجعت لافتراضي الثيم وكتبت %s (مفيش تعديلات فاضلة فيه). %s") % (
            path,
            loc(self._app(),
                "Applied to the running pane." if live else
                "Applies to new zeroshell sessions.",
                "اتطبق على الجزء الشغال." if live else
                "بيطبق على جلسات zeroshell الجديدة.")))

    def _color_revert(self, b=None):
        before = dict(self._file_at_open)
        try:
            path = ZSC.write_colors(before, remove_all=True)
        except OSError as e:
            self._color_say(loc(self._app(), "NOT reverted: %s",
                                "مش رجعتها: %s") % e, True)
            show_error_dialog(self, loc(self._app(), "Colours not reverted",
                                        "الألوان مش اترجعت"), str(e))
            return
        defaults = ZSC.theme_defaults()
        live = False
        for item, rec in self.color_opened.items():
            now = self.resolved.get(item, {}).get("value")
            if now != rec["value"]:
                live = self._feed("color set %s %s"
                                  % (item, self._color_arg(rec["value"]))) or live
        self._load_colors()
        self._color_say(loc(self._app(),
                            "reverted to the values from when the dialog "
                            "opened; wrote %s",
                            "رجعت للقيم اللي كانت وقت ما الحوار اتفتح؛ وكتبت %s")
                        % path)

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

    def _session_leaf(self):
        """The focused leaf when it is a root or ssh session (0.9.73).

        Those sessions run their own shell with their own HOME, so a file
        written here never reaches them."""
        try:
            p = self.win.get_application().current_page()
        except Exception:
            return None
        if not isinstance(p, TermPage):
            return None
        l = p.focused_leaf()
        if l is not None and getattr(l, "session_kind", None) in ("root", "ssh"):
            return l
        return None

    def _push_to_session(self, leaf, updates):
        """Write the same keys inside that session, by that session's shell.

        The shell removes the keys first so a value is replaced, not stacked,
        and the payload is base64 so a value can hold any character."""
        import base64
        if not updates:
            return False
        keys = sorted(updates)
        payload = "".join("%s=%s\n" % (k, updates[k]) for k in keys)
        blob = base64.b64encode(payload.encode("utf-8")).decode("ascii")
        cmd = ('f="$HOME/.zeroshell/config"; mkdir -p "$HOME/.zeroshell"; '
               'touch "$f"; for k in %s; do sed -i "/^$k=/d" "$f" 2>/dev/null; done; '
               'printf %%s %s | base64 -d >> "$f"; '
               'echo "zterminal: shell settings written to $f"'
               % (" ".join(keys), blob))
        try:
            leaf.term.feed_child((cmd + "\n").encode("utf-8"))
            return True
        except Exception:
            return False

    def _write_conf(self, updates):
        conf = self._read_conf()
        conf.update(updates)
        _sess = self._session_leaf()
        if _sess is not None:
            self._push_to_session(_sess, updates)
        try:
            os.makedirs(os.path.dirname(self.ZS_CONF), exist_ok=True)
            order = ["symbol", "theme"] + sorted(k for k in conf if k.startswith("opt_"))
            # anything else the file had (a hand-written key, a future
            # option) is kept after the known ones instead of being dropped
            order += sorted(k for k in conf if k not in order)
            with open(self.ZS_CONF, "w") as f:
                f.write("# zeroshell config - Developed by Eng. Zeyad Hossam\n")
                for k in order:
                    if k in conf:
                        f.write("%s=%s\n" % (k, conf[k]))
        except OSError as e:
            show_error_dialog(self, "Settings not saved",
                              "%s could not be written: %s" % (self.ZS_CONF, e))
        # 0.9.73: say where it went, so "saved" is not a guess about a session
        # whose HOME is somewhere else.
        try:
            if _sess is not None:
                self.live_note.set_text(loc(
                    self._app(),
                    "Saved here and inside the focused %s session, in that "
                    "session's own ~/.zeroshell/config.",
                    "اتحفظ هنا وجوه جلسة %s المفتوحة، في ~/.zeroshell/config "
                    "بتاعتها هي.") % getattr(_sess, "session_kind", "session"))
        except Exception:
            pass

    def _read_aliases(self):
        try:
            with open(self.ZS_RC) as f:
                lines = [l.rstrip() for l in f if l.strip().startswith("alias ")]
        except OSError:
            lines = []
        return "\n".join(lines) + ("\n" if lines else "")

    # ----- live feed to the focused zeroshell pane -----
    def _live_leaf(self):
        p = self.win.get_application().current_page()
        if isinstance(p, TermPage):
            l = p.focused_leaf()
            if l and "zeroshell" in getattr(l, "shell_cmd", ""):
                return l
        return None

    def _update_live_note(self):
        if self._live_leaf() is not None:
            self.live_note.set_text(loc(
                self._app(),
                "Changes apply live in the focused zeroshell tab and are saved. "
                "Other open tabs pick them up after they restart their shell; "
                "new tabs use them straight away.",
                "التغييرات بتطبق فورًا في تبويب zeroshell المفتوح وبتتحفظ. "
                "التبويبات التانية بتاخدها بعد ما تعيد تشغيل الشل، والتبويبات "
                "الجديدة بتستخدمها على طول."))
        else:
            self.live_note.set_markup(
                '<span foreground="#e0a030">%s</span>'
                % GLib.markup_escape_text(t(
                    self._app(),
                    "The focused tab is not running zeroshell: changes are saved "
                    "only and apply to the next zeroshell tab you open.")))

    def _feed(self, line):
        """Send a command to the focused zeroshell pane. True when sent."""
        l = self._live_leaf()
        if l is None:
            return False
        l.term.feed_child((line + "\n").encode())
        return True

    def _theme(self, cb):
        t = cb.get_active_id()
        if t:
            self._write_conf({"theme": t})
            self._feed("theme " + t)

    def _symbol(self, e):
        sid = getattr(self, "_sym_timer", None)
        if sid:
            GLib.source_remove(sid)
        self._sym_timer = GLib.timeout_add(700, self._symbol_now, e)

    def _symbol_now(self, e):
        self._sym_timer = None
        v = e.get_text().strip()
        if v:
            self._write_conf({"symbol": v})
            # zeroshell's theme builtin only knows default/classic/fish/
            # minimal; the symbol lives on the prompt builtin, so feeding
            # "theme symbol x" made the shell answer "unknown theme" and the
            # symbol never changed
            self._feed("prompt symbol " + v)
        return False

    def _opt(self, sw, pspec, opt):
        on = sw.get_active()
        self._write_conf({"opt_" + opt: "on" if on else "off"})
        self._feed(("setopt " if on else "unsetopt ") + opt)

    def _alias_note(self, text, warn=False):
        """row 203: the aliases tab says what it did, in its own line."""
        if warn:
            self.live_note.set_markup(
                '<span foreground="#e0a030">%s</span>'
                % GLib.markup_escape_text(text))
        else:
            self.live_note.set_text(text)

    def _aliases_save(self, b):
        """row 203: write the file. Never type into the live shell here.

        The old body wrote the file and then fed every alias line to the
        focused zeroshell, so a Save quietly executed commands in the user's
        session and nothing on screen said so. Applying is now its own
        button, and this one says what it left undone."""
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
        except OSError as e:
            self._alias_note(loc(self.app, "Could not write %s (%s). "
                                           "Nothing changed.",
                                "مش قادر أكتب %s (%s). مفيش حاجة اتغيرت.")
                             % (self.ZS_RC, e), warn=True)
            return
        self._pending_aliases = list(new)
        if new:
            self.alias_live_btn.show()
            self._alias_note(loc(
                self.app,
                "Saved %d alias line(s) to %s. Nothing was typed into the "
                "shell yet - the button below applies them to this session; "
                "other open tabs need their shell restarted, new tabs read "
                "the file.",
                "اتحفظ %d سطر اختصار في %s. مفيش حاجة اتكتبت في الشل لسه - "
                "الزر اللي تحت بيطبقهم على الجلسة دي؛ التبويبات التانية "
                "محتاجة الشل يترست، والتبويبات الجديدة بتقرا الملف.")
                % (len(new), self.ZS_RC))
        else:
            self.alias_live_btn.hide()
            self._alias_note(loc(
                self.app, "Saved %s. It holds no alias lines.",
                "اتحفظ %s. مفيش فيه سطور اختصارات.") % self.ZS_RC)

    def _aliases_type_live(self, _b=None):
        """row 203: the explicit second step - type the saved lines in."""
        lines = list(getattr(self, "_pending_aliases", []) or [])
        if not lines:
            self._alias_note(loc(
                self.app, "Nothing saved to apply. Press Save aliases first.",
                "مفيش حاجة محفوظة تتطبق. اضغط حفظ الأسماء المستعارة الأول."),
                warn=True)
            return
        sent = sum(1 for ln in lines if self._feed(ln))
        if sent == 0:
            self._alias_note(loc(
                self.app, "No zeroshell tab is open, so nothing was typed. "
                "The aliases are in %s.",
                "مفيش تبويب zeroshell مفتوح، فمفيش حاجة اتكتبت. الاختصارات "
                "محفوظة في %s.") % self.ZS_RC, warn=True)
            return
        self._alias_note(loc(self.app,
                             "Typed %d alias line(s) into the live shell.",
                             "اتكتب %d سطر اختصار في الشل الحالي.") % sent)

    def _hist_clear(self, b):
        self._feed("history -c")
        try:
            os.remove(os.path.expanduser("~/.zeroshell_history"))
        except OSError:
            pass

from clickable import URL_RX, IP_RX, PATH_RX, find_clickable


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
        prevb = glyph_button("left")
        prevb.connect("clicked", lambda b: self.move(-1))
        nextb = glyph_button("right")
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

class PluginsDialog(ZtDialog):
    """0.9.11: list every discovered plugin, enable/disable it, reload."""

    def __init__(self, win):
        # 0.9.272: the window title and the Close button were the last two
        # English strings here - the body was translated in 0.9.266 and nobody
        # re-read the frame afterwards.
        _app = win.get_application()
        super().__init__(title=loc(_app, "Plugins", "الإضافات"), transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = _app
        self.add_button(loc(_app, "Close", "إغلاق"), Gtk.ResponseType.CLOSE)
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
        rel = Gtk.Button(label=t(self.app, 'Reload plugins'))
        rel.connect("clicked", self._reload)
        opn = Gtk.Button(label=t(self.app, 'Open plugins folder'))
        opn.connect("clicked", self._open_folder)
        hb.pack_start(rel, False, False, 0)
        hb.pack_start(opn, False, False, 0)
        vb.pack_start(hb, False, False, 0)
        # 0.9.223: pack manager - install and update plugins from an index
        vb.pack_start(Gtk.Separator(), False, False, 0)
        vb.pack_start(Gtk.Label(
            label=loc(self.app, "Pack index (URL or file path)",
                      "فهرس الحزم (لينك أو مسار ملف)"), xalign=0),
            False, False, 0)
        src = Gtk.Box(spacing=6)
        self.pack_entry = Gtk.Entry()
        self.pack_entry.set_text(self.app.conf.get("pack_source") or "")
        self.pack_entry.connect("activate", self._pack_load)
        load = Gtk.Button(label=loc(self.app, "Load index", "اقرأ الفهرس"))
        load.connect("clicked", self._pack_load)
        src.pack_start(self.pack_entry, True, True, 0)
        src.pack_start(load, False, False, 0)
        vb.pack_start(src, False, False, 0)
        # row 99: a search box over the pack list - a name and a description
        # are what a person remembers, and a long index is unusable without it
        self.pack_filter = Gtk.Entry()
        self.pack_filter.set_placeholder_text(
            loc(self.app, "search packs by name or description",
                "دوّر في الحزم بالاسم أو الوصف"))
        self.pack_filter.connect("changed", lambda *a: self._refresh_packs())
        vb.pack_start(self.pack_filter, False, False, 0)
        self.pack_info = Gtk.Label(label="", xalign=0)
        self.pack_info.set_line_wrap(True)
        vb.pack_start(self.pack_info, False, False, 0)
        psw = Gtk.ScrolledWindow()
        psw.set_min_content_height(130)
        self.packbox = Gtk.ListBox()
        psw.add(self.packbox)
        vb.pack_start(psw, False, False, 0)
        self.pack_entries = []
        self.show_all()
        localize_dialog(self)
        route_status(self.app, self.info)
        self._refresh()
        if (self.app.conf.get("pack_source") or "").strip():
            self._pack_load()

    def _refresh(self):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        recs = self.app.plugins.plugins
        ok = sum(1 for r in recs if r["status"] == "loaded")
        # 0.9.266: the folder path sat inside the Arabic sentence and the
        # line read as a jumble. The path gets its own line, like the vault
        # status, so nothing can reorder the sentence around it.
        self.info.set_text(loc(
            self.app, "%s plugin(s), %s loaded\nFolder: %s",
            "%s إضافة، %s محمّلة\nالمجلد: %s") % (
            ar_num(self.app, len(recs)), ar_num(self.app, ok),
            self.app.plugins.dirs()[0]))
        for r in recs:
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=8, margin=3)
            cb = Gtk.CheckButton()
            cb.set_active(r["status"] != "disabled")
            cb.connect("toggled", self._toggle, r["file"])
            # 0.9.318 (row 193): the row was 27 px tall and only the 16x17
            # checkbox toggled, so a click on the row body selected it and did
            # nothing. The whole row toggles now; a click that lands on the
            # box itself is left to the box.
            hb.connect("button-press-event", self._row_clicked, cb)
            hb.pack_start(cb, False, False, 0)
            lab = r["name"] + (" v" + r["version"] if r["version"] else "")
            hb.pack_start(Gtk.Label(label=lab, xalign=0), True, True, 0)
            st = r["status"]
            if r["status"] == "error":
                st += ": " + r["error"]
            # 0.9.266: the state word was English inside an Arabic row.
            st = loc(self.app, st, {"loaded": "محمّل",
                                    "disabled": "مقفول",
                                    "error": "خطأ"}.get(r["status"], st))
            hb.pack_start(Gtk.Label(label=st, xalign=1), False, False, 0)
            # 0.9.318 (row 193): a Gtk.Box has no window of its own, so a
            # click on the row body never reached it - only the 16x17 checkbox
            # (which has a window) toggled. An EventBox owns a window, so the
            # whole row is clickable.
            eb = Gtk.EventBox()
            eb.add(hb)
            eb.connect("button-press-event", self._row_clicked, cb)
            row.add(eb)
            self.listbox.add(row)
        self.listbox.show_all()
        localize_dialog(self)

    def _row_clicked(self, w, ev, cb):
        """row 193: a click anywhere on the row toggles the plugin."""
        a = cb.get_allocation()
        x, y = cb.translate_coordinates(w, 0, 0)
        if a and x <= ev.x <= x + a.width and y <= ev.y <= y + a.height:
            return False                      # the checkbox handles its own click
        cb.set_active(not cb.get_active())
        return True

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

    def _pack_load(self, _b=None):
        src = (self.pack_entry.get_text() or "").strip()
        if not src:
            self.pack_info.set_text(loc(
                self.app, "Put the index URL or path first",
                "حط لينك الفهرس أو مساره الأول"))
            return
        entries, err = pack_load_index(src)
        if err:
            self.pack_entries = []
            self.pack_info.set_text(loc(
                self.app, "Could not read the index: %s",
                "مقدرتش أقرا الفهرس: %s") % err)
            self._refresh_packs()
            return
        self.pack_entries = entries
        self.app.conf["pack_source"] = src
        save_conf(self.app.conf)
        self._refresh_packs()

    def _refresh_packs(self):
        for c in self.packbox.get_children():
            self.packbox.remove(c)
        dest = self.app.plugins.dirs()[0]
        found = pack_filter_entries(self.pack_entries,
                                    self.pack_filter.get_text())
        rows = pack_status(found, dest) if found else []
        if not rows and not self.pack_info.get_text():
            self.pack_info.set_text(loc(
                self.app, "No index loaded yet", "مفيش فهرس متقرري لسه"))
        for e in rows:
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=8, margin=3)
            lab = e["name"] + (" v" + e["version"] if e["version"] else "")
            # row 197: a long catalog name made the row 40 px wider than the
            # dialog, so the scroller cut Remove down to "Rem". The name
            # ellipsizes instead; the full name stays in the tooltip.
            nl = Gtk.Label(label=lab, xalign=0)
            nl.set_ellipsize(Pango.EllipsizeMode.END)
            nl.set_max_width_chars(26)
            nl.set_tooltip_text(lab)
            hb.pack_start(nl, True, True, 0)
            words = {"missing": ("not installed", "مش متثبتة"),
                     "update": ("update available", "فيه تحديث"),
                     "installed": ("installed", "متثبتة"),
                     # row 99: a second entry with a name already in this
                     # index, and an install whose checksum was checked
                     "duplicate": ("duplicate name", "اسم مكرر"),
                     "unverified": ("installed, no checksum",
                                    "متثبتة، من غير تحقق")}
            en, ar = words.get(e["state"], (e["state"], e["state"]))
            sl = Gtk.Label(label=loc(self.app, en, ar), xalign=1)
            sl.set_ellipsize(Pango.EllipsizeMode.END)
            sl.set_max_width_chars(16)
            hb.pack_start(sl, False, False, 0)
            btn = Gtk.Button(label=loc(
                self.app, "Update" if e["state"] == "update" else "Install",
                "حدّث" if e["state"] == "update" else "ثبّت"))
            btn.connect("clicked", self._pack_install, e)
            hb.pack_start(btn, False, False, 0)
            if e["state"] in ("installed", "update"):
                rm = Gtk.Button(label=loc(self.app, "Remove", "اشيل"))
                rm.connect("clicked", self._pack_remove, e)
                hb.pack_start(rm, False, False, 0)
            row.add(hb)
            self.packbox.add(row)
        self.packbox.show_all()
        localize_dialog(self)

    def _pack_remove(self, _b, entry):
        dest = self.app.plugins.dirs()[0]
        ok, err = pack_remove(entry["name"], dest)
        if err:
            self.pack_info.set_text(loc(
                self.app, "%s was not removed: %s",
                "%s ماتشالتش: %s") % (entry["name"], err))
        else:
            self.pack_info.set_text(loc(
                self.app, "%s removed from\n%s", "%s اتشالت من\n%s") % (
                    entry["name"], dest))
            self.app.reload_plugins()
            # 0.9.228: the loaded-plugins list above the pack list was left
            # stale after a removal, so it still counted the deleted plugin
            self._refresh()
        self._refresh_packs()

    def _pack_install(self, _b, entry):
        dest = self.app.plugins.dirs()[0]
        path, err = pack_install(entry, dest)
        if err:
            self.pack_info.set_text(loc(
                self.app, "%s failed:\n%s", "%s فشلت:\n%s") % (entry["name"], err))
        else:
            self.pack_info.set_text(loc(
                self.app, "%s installed in\n%s", "%s اتثبتت في\n%s") % (
                    entry["name"], dest))
            self.app.reload_plugins()
            self._refresh()
        self._refresh_packs()

    def _open_folder(self, _b=None):
        d = self.app.plugins.dirs()[0]
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            pass
        # row 198: the old code wrapped Popen in try/except pass, so on a
        # machine with no xdg-open the button looked dead and said nothing.
        # Say what happened, with the path, either way.
        opener = shutil.which("xdg-open") or shutil.which("gio")
        if opener is None:
            self.pack_info.set_text(loc(
                self.app,
                "Nothing on this machine opens a folder (no xdg-open, no "
                "gio). The plugins folder is:\n%s",
                "مفيش أداة على الجهاز بتفتح مجلد (لا xdg-open ولا gio). "
                "مجلد الإضافات:\n%s") % d)
            return
        try:
            args = ([opener, d] if opener.endswith("xdg-open")
                    else [opener, "open", d])
            subprocess.Popen(args, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            self.pack_info.set_text(loc(
                self.app, "Opened the plugins folder:\n%s",
                "اتفتح مجلد الإضافات:\n%s") % d)
        except Exception as e:
            self.pack_info.set_text(loc(
                self.app, "Could not open %s (%s)",
                "مش قادر أفتح %s (%s)") % (d, e))


def zt_confirm(parent, title, message, ok_label, cancel_label=None,
               danger=True):
    """0.9.241: the app's own question box.

    The stock Gtk.MessageDialog drew a light grey box with a big question-mark
    icon inside a dark app, and its button row did not follow the interface
    language. This one is built from the app's own widgets: the dialog's skin,
    a bold line that names what is about to happen, a body that says what it
    costs and how to come back, and two buttons at their natural width. In
    Arabic the row is mirrored, so the cancel button sits on the right where
    the eye starts, and Enter always answers cancel.
    """
    app = _CURRENT_APP[0]
    if app is None and parent is not None:
        try:
            app = parent.get_application()
        except Exception:
            app = None
    ar = bool(app is not None and app.conf.get("language", "en") == "ar")
    d = Gtk.Dialog(transient_for=parent, modal=True)
    # 0.9.241: the title goes in BEFORE the skin. zt_skin builds the header
    # label from the title it finds; set afterwards, the header stayed blank in
    # English (Arabic only looked right because the localise pass rewrote it).
    try:
        d.set_title(parent.get_title() if parent is not None else "")
    except Exception:
        pass
    zt_skin(d)
    d.set_resizable(False)
    if ar:
        d.set_direction(Gtk.TextDirection.RTL)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    box = d.get_content_area()
    for side in ("start", "end"):
        getattr(box, "set_margin_" + side)(20)
    box.set_margin_top(16)
    vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.pack_start(vb, True, True, 0)
    tl = Gtk.Label(xalign=0)
    tl.set_markup("<b>%s</b>" % GLib.markup_escape_text(str(title)))
    tl.set_line_wrap(True)
    vb.pack_start(tl, False, False, 0)
    if message:
        bl = Gtk.Label(label=str(message), xalign=0)
        bl.set_line_wrap(True)
        bl.set_max_width_chars(52)
        vb.pack_start(bl, False, False, 0)
    hb = Gtk.Box(spacing=8)
    hb.set_halign(Gtk.Align.END)
    hb.set_margin_top(6)
    hb.set_margin_bottom(4)
    if ar:
        hb.set_direction(Gtk.TextDirection.RTL)
    can = Gtk.Button(label=cancel_label or
                     loc(app, "Cancel", "إلغاء"))
    can.set_can_default(True)
    can.connect("clicked", lambda *_a: d.response(Gtk.ResponseType.CANCEL))
    ok = Gtk.Button(label=ok_label)
    if danger:
        try:
            ok.get_style_context().add_class("destructive-action")
        except Exception:
            pass
    ok.connect("clicked", lambda *_a: d.response(Gtk.ResponseType.OK))
    # the first child of an RTL box sits on the right, which is where the
    # reader starts: cancel goes first in both directions
    hb.pack_start(can, False, False, 0)
    hb.pack_start(ok, False, False, 0)
    vb.pack_start(hb, False, False, 0)
    d.show_all()
    # 0.9.245: the box opened without the keyboard. The terminal kept focus, so
    # a Return pressed at the question went to the shell behind it. present()
    # hands the keyboard to the question before it waits for an answer.
    try:
        d.present()
        _gw = d.get_window()
        if _gw is not None:
            _gw.focus(Gdk.CURRENT_TIME)
    except Exception:
        pass
    # 0.9.244: set_default_response alone did nothing here, because neither
    # button carries a response id - Enter found no default widget and the
    # question just sat there. The cancel button is made the real default.
    d.set_default(can)
    can.grab_focus()
    # 0.9.247: the modal flag alone did not take the keyboard. Typing while the
    # question was up landed in the shell behind it - a real command could run
    # under a "delete this?" box. An explicit keyboard grab on the dialog's own
    # window fixes that; it is released as soon as the question is answered.
    # 0.9.251: this box has no window-manager frame (zt_skin turns decoration
    # off), and an undecorated window is never given the keyboard here, so
    # typing went to the terminal behind the question. Focus tricks, an X
    # focus request and an explicit keyboard grab all failed. The fix is to
    # take the main window out of the input path while the question is up:
    # an insensitive window sends no key to the terminal at all.

    try:
        ans = d.run()
    finally:
        d.destroy()
    return ans == Gtk.ResponseType.OK


def bm_label(label, path):
    """0.9.241: "label  -  path" with the path kept in its own direction.

    A bookmark whose name is Arabic and whose path is Latin used to resolve as
    one RTL run in an English menu, so the leading slash jumped to the end of
    the path and /home/zeyad/work/web read as home/zeyad/work/web/. An LTR
    isolate (U+2066 ... U+2069) around the path keeps it LTR in both
    languages, and leaves the name alone.
    """
    return "%s  -  \u2066%s\u2069" % (label, path)


class SecretsDialog(ZtDialog):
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
        # 0.9.22: a NEW vault asks for the passphrase twice
        self.confirm_entry = Gtk.Entry()
        self.confirm_entry.set_visibility(False)
        self.confirm_entry.set_placeholder_text("type the passphrase again (new vault)")
        vb.pack_start(self.confirm_entry, False, False, 0)
        hb = Gtk.Box(spacing=6)
        self.unlock_btn = Gtk.Button()
        self.unlock_btn.connect("clicked", self._unlock)
        hb.pack_start(self.unlock_btn, False, False, 0)
        lockb = Gtk.Button(label=t(self.app, 'Lock'))
        lockb.connect("clicked", self._lock)
        hb.pack_start(lockb, False, False, 0)
        self.forgot_btn = Gtk.Button(label=t(self.app, 'Forgot passphrase / reset vault'))
        self.forgot_btn.connect("clicked", self._reset)
        hb.pack_start(self.forgot_btn, False, False, 0)
        vb.pack_start(hb, False, False, 0)
        self.file_info = Gtk.Label(label="", xalign=0)
        self.file_info.set_line_wrap(True)
        self.file_info.set_selectable(True)
        vb.pack_start(self.file_info, False, False, 0)
        hbk = Gtk.Box(spacing=6)
        self.backup_btn = Gtk.Button(label=t(self.app, 'Backup vault'))
        self.backup_btn.connect("clicked", self._backup)
        self.restore_btn = Gtk.Button(label=t(self.app, 'Restore from backup'))
        self.restore_btn.connect("clicked", self._restore)
        hbk.pack_start(self.backup_btn, False, False, 0)
        hbk.pack_start(self.restore_btn, False, False, 0)
        vb.pack_start(hbk, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(110)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_max_content_height(190)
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
        add = Gtk.Button(label=t(self.app, 'Save entry'))
        add.connect("clicked", self._add)
        cp = Gtk.Button(label=t(self.app, 'Copy selected'))
        cp.connect("clicked", self._copy)
        rm = Gtk.Button(label=t(self.app, 'Delete selected'))
        rm.connect("clicked", self._remove)
        # 0.9.241: deleting an entry used to be final and silent. It asks now
        # and it can be undone, so the button only becomes live once there is
        # something to bring back.
        self.undo_btn = Gtk.Button(label=t(self.app, 'Undo delete'))
        self.undo_btn.connect("clicked", self._undo_delete)
        self.undo_btn.set_sensitive(False)
        for w in (add, cp, rm, self.undo_btn):
            hb2.pack_start(w, False, False, 0)
        vb.pack_start(hb2, False, False, 0)
        self.show_all()
        localize_dialog(self)
        route_status(self.app, self.info, self.file_info)
        try:
            k = Gtk.AccelGroup()
            self.add_accel_group(k)
            self.undo_btn.add_accelerator(
                "clicked", k, Gdk.KEY_z, Gdk.ModifierType.CONTROL_MASK,
                Gtk.AccelFlags.VISIBLE)
        except Exception:
            pass
        self._refresh()

    def _refresh(self, msg=None):
        if getattr(self, "undo_btn", None) is not None:
            self.undo_btn.set_sensitive(bool(getattr(self, "_undo", None)))
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        unlocked = not self.vault.locked()
        self.unlock_btn.set_label(t(
            self.app, "Unlock" if self.vault.exists() else "Create vault"))
        state = (loc(self.app,
                     "unlocked - %d entries" % len(self.vault.entries),
                     "مفتوحة - %d مدخل" % len(self.vault.entries)) if unlocked
                 else t(self.app, "locked") if self.vault.exists()
                 else t(self.app, "no vault yet"))
        # 0.9.18: the state line and the last action are separate - the
        # action message is never overwritten by a generic "locked".
        self.info.set_text(msg if msg else
                           loc(self.app, "vault: %s  (%s)",
                               "الخزنة: %s  (%s)")
                           % (self.vault.path, state))
        self.info.set_line_wrap(True)
        self.file_info.set_text(
            self.vault.describe(ar=loc(self.app, False, True)))
        # 0.9.241: show_all() re-shows a widget that set_visible(False) hid, so
        # the new-vault field kept appearing on an existing vault. no_show_all
        # keeps it out of that pass.
        if self.vault.exists():
            self.confirm_entry.set_no_show_all(True)
            self.confirm_entry.hide()
        else:
            self.confirm_entry.set_no_show_all(False)
            self.confirm_entry.show()
        self.forgot_btn.set_visible(self.vault.exists())
        self.backup_btn.set_sensitive(self.vault.exists())
        self.listbox.set_hexpand(True)
        for e in self.vault.entries:
            row = Gtk.ListBoxRow()
            row.set_hexpand(True)
            hb = Gtk.Box(spacing=8, margin=3)
            # 0.9.241: the name label was allocated 1px, so every row in this
            # list drew as an empty box and the entry names were never
            # readable. Ellipsize keeps a long name from pushing the row out.
            lbl = Gtk.Label(label=e.get("name", ""), xalign=0)
            try:
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
            except Exception:
                pass
            hb.pack_start(lbl, True, True, 0)
            hb.pack_start(Gtk.Label(label="*" * 6), False, False, 0)
            row.add(hb)
            row.entry = e
            self.listbox.add(row)
        self.listbox.show_all()
        localize_dialog(self)

    def _unlock(self, _b=None):
        pw = self.pass_entry.get_text()
        if not pw:
            self.info.set_text(loc(self.app, "type a passphrase first",
                                   "اكتب كلمة السر الأول"))
            return
        created = not self.vault.exists()
        if created and self.confirm_entry.get_text() != pw:
            self.info.set_text(loc(
                self.app,
                "the two passphrases are not the same - type the new "
                "passphrase twice, exactly alike",
                "كلمتين السر مش زي بعض - اكتب كلمة السر الجديدة مرتين "
                "بالظبط زي بعض"))
            return
        try:
            ok = self.vault.unlock(pw, create=created)
        except ImportError:
            self.info.set_text(loc(
                self.app,
                "vault needs python3-cryptography - install it: sudo apt "
                "install python3-cryptography",
                "الخزنة محتاجة python3-cryptography - ركّبها بالأمر: "
                "sudo apt install python3-cryptography"))
            return
        except Exception as e:
            self.info.set_text(loc(self.app, "vault error: %s",
                                   "خطأ في الخزنة: %s") % e)
            return
        self.pass_entry.set_text("")
        self.confirm_entry.set_text("")
        if not ok:
            why = getattr(self.vault, "last_error", "") or "wrong passphrase"
            self._refresh(loc(self.app,
                              "could not open the vault: %s - it stays locked",
                              "مقدرتش أفتح الخزنة: %s - هتفضل مقفولة")
                          % why)
            return
        self._refresh(loc(
            self.app,
            ("vault created - %d entries" if created else
             "vault unlocked - %d entries"),
            ("الخزنة اتعملت - %d مدخل" if created else
             "الخزنة مفتوحة - %d مدخل")) % len(self.vault.entries))

    def _lock(self, _b=None):
        self.vault.lock()
        self._refresh(loc(self.app,
                          "vault locked - entries stay on disk, encrypted",
                          "الخزنة اتقفلت - المدخلات على القرص ومشفّرة"))

    def _ask(self, text, ok_label):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True,
                                message_type=Gtk.MessageType.WARNING,
                                text=text)
        zt_skin(dlg)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button(ok_label, Gtk.ResponseType.OK)
        r = dlg.run()
        dlg.destroy()
        return r == Gtk.ResponseType.OK

    def _reset(self, _b=None, confirmed=None):
        """Forgot passphrase: the old file is moved aside, never deleted."""
        if not self.vault.exists():
            self._refresh(loc(self.app, "there is no vault to reset",
                              "مفيش خزنة تتصفّر"))
            return
        if confirmed is None:
            # the two-argument warning box (_ask(text, ok_label)), not the
            # three-argument confirm: this call passes two values
            confirmed = self._ask(
                "Reset the vault?\n\nThe old file is NOT deleted: it is moved "
                "to %s.old-<timestamp> and a new empty vault is started with a "
                "new passphrase.\n\nThe entries in the old file CANNOT be "
                "opened without the old passphrase. If you remember it later, "
                "restore that file with 'Restore from backup'."
                % self.vault.path, "Move old vault aside and start a new one")
        if not confirmed:
            self._refresh(loc(self.app, "reset cancelled - nothing was changed",
                              "الضبط اتلغى - مفيش حاجة اتغيرت"))
            return
        try:
            dest = self.vault.move_aside()
        except Exception as e:
            self._refresh(loc(self.app,
                              "could not move the old vault aside (%s) - "
                              "nothing was changed",
                              "مقدرتش أنحّي الخزنة القديمة (%s) - "
                              "مفيش حاجة اتغيرت") % e)
            return
        self._refresh(loc(
            self.app,
            "old vault kept as %s - now type a NEW passphrase twice and press "
            "'Create vault'. Entries in the old file need the old passphrase.",
            "الخزنة القديمة اتحفظت باسم %s - اكتب كلمة سر جديدة مرتين واضغط "
            "'اعمل خزنة'. مدخلات الملف القديم محتاجة كلمة السر القديمة.")
            % dest)

    def _backup(self, _b=None, dest=None):
        import time as _time
        if dest is None:
            fc = Gtk.FileChooserDialog(title="Backup vault", parent=self,
                                       action=Gtk.FileChooserAction.SAVE)
            zt_skin(fc)  # 0.9.253: every dialog takes the guard
            fc.add_button(loc(self.app, "Cancel", "إلغاء"),
                          Gtk.ResponseType.CANCEL)
            fc.add_button(loc(self.app, "Save backup", "احفظ النسخة"),
                          Gtk.ResponseType.OK)
            fc.set_do_overwrite_confirmation(True)
            fc.set_current_name("zterminal-secrets-%s.enc"
                                % _time.strftime("%Y%m%d-%H%M%S"))
            r = fc.run()
            dest = fc.get_filename() if r == Gtk.ResponseType.OK else None
            fc.destroy()
            if not dest:
                return
            dest = _once_ext(dest, ".enc")
        try:
            self.vault.backup(dest)
        except Exception as e:
            self._refresh(loc(self.app, "backup failed: %s",
                              "النسخة الاحتياطية فشلت: %s") % e)
            return
        self._refresh(loc(self.app,
                          "backup written to %s (still encrypted - it needs "
                          "the same passphrase)",
                          "النسخة الاحتياطية اتكتبت في %s (لسه مشفّرة - "
                          "محتاجة نفس كلمة السر)") % dest)

    def _restore(self, _b=None, src=None):
        if src is None:
            fc = Gtk.FileChooserDialog(title="Restore vault from backup",
                                       parent=self,
                                       action=Gtk.FileChooserAction.OPEN)
            zt_skin(fc)  # 0.9.253: every dialog takes the guard
            fc.add_button(loc(self.app, "Cancel", "إلغاء"),
                          Gtk.ResponseType.CANCEL)
            fc.add_button(loc(self.app, "Restore", "استرجع"),
                          Gtk.ResponseType.OK)
            r = fc.run()
            src = fc.get_filename() if r == Gtk.ResponseType.OK else None
            fc.destroy()
            if not src:
                return
        try:
            aside = self.vault.restore(src)
        except Exception as e:
            self._refresh(loc(self.app,
                              "restore refused, nothing was changed: %s",
                              "الاسترجاع اترفض، مفيش حاجة اتغيرت: %s") % e)
            return
        self._refresh(loc(self.app,
                          "restored from %s%s - the vault is locked, unlock "
                          "it with the passphrase it was made with",
                          "اتسترجع من %s%s - الخزنة مقفولة، افتحها بكلمة "
                          "السر اللي اتعملت بيها")
                      % (src, (loc(self.app,
                                   " (the previous file was kept as %s)",
                                   " (الملف السابق اتحفظ باسم %s)") % aside)
                         if aside else ""))

    def _add(self, _b=None):
        name = self.name_entry.get_text().strip()
        val = self.val_entry.get_text()
        if not name or not val:
            self.info.set_text(loc(self.app, "name and value are both required",
                                   "الاسم والقيمة الاتنين مطلوبين"))
            return
        if self.vault.locked():
            self.info.set_text(loc(
                self.app,
                "unlock the vault first (the vault is locked in this session)",
                "افتح الخزنة الأول (الخزنة مقفولة في الجلسة دي)"))
            return
        if not self.vault.add(name, val):
            self._refresh(loc(
                self.app,
                "could not save '%s' - the vault file is not writable: %s",
                "مقدرتش أحفظ '%s' - ملف الخزنة مش قابل للكتابة: %s")
                % (name, self.vault.path))
            return
        self.name_entry.set_text("")
        self.val_entry.set_text("")
        self._refresh(loc(self.app,
                          "saved '%s' - %d entries in the vault",
                          "اتحفظ '%s' - %d مدخل في الخزنة")
                      % (name, len(self.vault.entries)))

    def _copy(self, _b=None):
        row = self.listbox.get_selected_row()
        if row is None or not getattr(row, "entry", None):
            self.info.set_text(loc(self.app, "select an entry first",
                                   "اختار مدخل الأول"))
            return
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(row.entry.get("value", ""), -1)
        cb.store()
        self.info.set_text(loc(self.app, "copied %s to the clipboard",
                               "اتنسخ %s للحافظة") %
                           row.entry.get("name", ""))

    def _ask_confirm(self, title, message, ok_label):
        """0.9.294: renamed from _ask. SecretsDialog had TWO _ask methods and
        the later one won, so the two-argument call in _reset landed in the
        three-argument one and raised TypeError - the reset button died on
        the click (VAULT-RESET-1)."""
        return zt_confirm(self, title, message, ok_label)

    def _remove(self, _b=None):
        row = self.listbox.get_selected_row()
        if row is None or not getattr(row, "entry", None):
            self.info.set_text(loc(self.app, "select an entry first",
                                   "اختار مدخل الأول"))
            return
        ent = dict(row.entry)
        name = ent.get("name", "")
        # say what goes away, and say that it comes back
        ok = self._ask_confirm(
            loc(self.app, "Delete the entry \u201c%s\u201d?", "تمسح المدخل \u201c%s\u201d؟")
            % ("\u2068" + name + "\u2069"),
            loc(self.app,
                "The secret stored under this name is removed from the vault. "
                "You can bring it back with Undo delete (Ctrl+Z).",
                "السر المحفوظ بالاسم ده بيتشال من الخزنة. تقدر ترجّعه بـ«تراجع عن المسح» (Ctrl+Z)."),
            loc(self.app, "Delete", "امسح"))
        if not ok:
            return
        if not self.vault.remove(name):
            self.info.set_text(loc(self.app, "could not delete the entry",
                                   "مقدرتش أمسح المدخل"))
            return
        self._undo = ent
        self._refresh(loc(self.app, "deleted \u201c%s\u201d - Undo delete puts it back",
                          "اتمسح \u201c%s\u201d - «تراجع عن المسح» بيرجّعه")
                          % ("\u2068" + name + "\u2069"))

    def _undo_delete(self, _b=None):
        ent = getattr(self, "_undo", None)
        if not ent:
            return
        name = ent.get("name", "")
        if not self.vault.add(name, ent.get("value", ""), ent.get("note", "")):
            self.info.set_text(loc(self.app, "could not restore the entry",
                                   "مقدرتش أرجّع المدخل"))
            return
        self._undo = None
        self._refresh(loc(self.app, "restored \u201c%s\u201d", "اترجّع \u201c%s\u201d") % name)


class SettingsDialog(ZtDialog):
    def __init__(self, win):
        super().__init__(title="zterminal settings", transient_for=win,
                         flags=Gtk.DialogFlags.MODAL)
        self.win = win
        self.app = win.get_application()
        c = self.app.conf
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        self.get_style_context().add_class("zt-dlg")
        box = self.get_content_area()
        # v0.9.27: the options live in a vertical-only scroller, so the
        # window can stay a sensible size and every control stays reachable.
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(300)
        # 0.9.34: the 16px around the grid was a margin, which the viewport
        # leaves unpainted (black at the edges and at the bottom). It is CSS
        # padding on the grid now, and the grid paints its own background.
        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        grid.get_style_context().add_class("zt-settings-grid")
        sw.add(grid)
        box.pack_start(sw, True, True, 0)
        self.set_default_size(680, 560)
        self.set_resizable(True)
        ep = effective_palette(c)
        ovr = c.setdefault("overrides", {})
        # 0.9.71: the reset base is the THEME colour. ep[] is the
        # effective palette, so with an override in place Reset put the
        # override back and looked dead.
        theme = PALETTES.get(c.get("color_scheme"),
                             next(iter(PALETTES.values())))
        self._ovr_rows = []
        _r = [0]

        def _next_row():
            n = _r[0]
            _r[0] = n + 1
            return n

        def sec(text):
            lab = Gtk.Label(xalign=0)
            lab.set_markup("<b>" + text + "</b>")
            if _r[0]:
                lab.set_margin_top(10)
            grid.attach(lab, 0, _next_row(), 2, 1)

        def row_full(widget):
            grid.attach(widget, 0, _next_row(), 2, 1)

        def row_pair(label, widget):
            n = _next_row()
            grid.attach(Gtk.Label(label=label, xalign=0), 0, n, 1, 1)
            grid.attach(widget, 1, n, 1, 1)

        def row_cells(left, right):
            # 0.9.147: row_pair takes a LABEL STRING on the left. Handing it a
            # ready-made widget put its repr on the page instead of the widget,
            # which is what the chord keys did on the first 0.9.147 build.
            n = _next_row()
            grid.attach(left, 0, n, 1, 1)
            grid.attach(right, 1, n, 1, 1)

        def check_row(en, active=False, sensitive=True, cb=None):
            # 0.9.148: a check button's own label never wraps, so a long Arabic
            # sentence was cut off at the left edge and the words that survived
            # read like broken words ("باش الوصلات"). The text is a child label
            # now: it wraps, it lines up with the right edge like the rest of
            # the page, and bi() keeps each Latin run one token.
            b = Gtk.CheckButton()
            lb = Gtk.Label(xalign=1.0)
            lb.set_text(t(self.app, en))
            lb.set_line_wrap(True)
            lb.set_max_width_chars(52)
            b.add(lb)
            try:
                if self.app.conf.get("language", "en") == "ar":
                    # 0.9.237: in the Arabic interface the indicator sits at the
                    # right edge and the caption leads away from it to the left.
                    # Moving only the text would leave the box stranded on the
                    # far left, so the button itself takes the RTL direction.
                    b.set_direction(Gtk.TextDirection.RTL)
                    _bi_lead(lb)
            except Exception:
                pass
            b.set_active(active)
            if not sensitive:
                b.set_sensitive(False)
            if cb is not None:
                b.connect("toggled", cb)
            row_full(b)
            return b

        sec("Appearance")
        for key, label, base in (
                ("term_bg", "Terminal background", theme["bg"]),
                ("term_fg", "Terminal text", theme["fg"]),
                ("header_bg", "Header bar background", theme["panel"]),
                ("header_fg", "Header bar text", theme["text"]),
                ("tab_active_bg", "Active tab background", theme["bg"]),
                ("tab_active_fg", "Active tab text", theme["text"]),
                ("tab_fg", "Inactive tab text", theme["text"]),
                ("accent", "Accent / buttons", theme["accent"])):
            n = _next_row()
            grid.attach(Gtk.Label(label=label, xalign=0), 0, n, 1, 1)
            hb = Gtk.Box(spacing=6)
            btn = Gtk.ColorButton()
            rgba = Gdk.RGBA(); rgba.parse(ovr.get(key, base)); btn.set_rgba(rgba)
            btn.connect("color-set", self._ovr_set, key)
            self._ovr_rows.append((key, base, btn))
            rst = Gtk.Button(label=t(self.app, 'Reset'))
            rst.connect("clicked", self._ovr_reset, key, base, btn)
            hb.pack_start(btn, False, False, 0)
            hb.pack_start(rst, False, False, 0)
            grid.attach(hb, 1, n, 1, 1)
        rall = Gtk.Button(label=t(self.app, 'Reset all colors to the theme defaults'))
        rall.connect("clicked", self._ovr_reset_all)
        row_full(rall)
        op = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        op.set_value(100 - c["opacity"]); op.set_size_request(200, -1)
        op.connect("value-changed", self._opacity)
        row_pair(tr(self.app, "transp"), op)
        note = Gtk.Label(label=t(self.app, 'Transparency needs a compositor (standard on GNOME/KDE).'), xalign=0)
        note.set_line_wrap(True)
        row_full(note)
        imgbtn = Gtk.FileChooserButton(title="pick an image",
                                       action=Gtk.FileChooserAction.OPEN)
        flt = Gtk.FileFilter(); flt.add_pixbuf_formats(); imgbtn.set_filter(flt)
        if c.get("bg_image"): imgbtn.set_filename(c["bg_image"])
        imgbtn.connect("file-set", self._img)
        self.imgbtn = imgbtn
        clr = Gtk.Button(label=t(self.app, 'Clear')); clr.connect("clicked", self._clear_img)
        imgbox = Gtk.Box(spacing=6)
        imgbox.pack_start(imgbtn, True, True, 0); imgbox.pack_start(clr, False, False, 0)
        row_pair("Background image", imgbox)
        dimsc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 90, 1)
        dimsc.set_value(int(c.get("bg_dim", 0))); dimsc.set_size_request(200, -1)
        dimsc.connect("value-changed", self._bgdim)
        self.dimsc = dimsc      # 0.9.160: _img raises it to 48 when a picture is picked
        row_pair(tr(self.app, "bgdim"), dimsc)
        dimnote = Gtk.Label(label=t(self.app, 'Bright picture, hard to read? Raise Dim image: it lays a dark layer over the picture only, the text stays sharp.'), xalign=0)
        dimnote.set_line_wrap(True)
        row_full(dimnote)
        fbtn = Gtk.FontButton(font=c["font"])
        fbtn.connect("font-set", self._font)
        row_pair("Font", fbtn)
        lang = Gtk.ComboBoxText()
        lang.append("en", "English"); lang.append("ar", "العربية")
        lang.set_active_id(c.get("language", "en"))
        lang.connect("changed", self._lang)
        row_pair(t(self.app, "Language"), lang)

        sec(t(self.app, "Terminal"))
        ntf = Gtk.CheckButton(label="Notify when a long command finishes")
        ntf.set_active(c.get("notify_long_cmd", True))
        ntf.connect("toggled", self._notify_tog)
        row_full(ntf)
        try:
            _na = int(c.get("notify_after", 10))
        except (TypeError, ValueError):
            _na = 10
        nsp = Gtk.SpinButton.new_with_range(1, 3600, 1)
        nsp.set_value(max(1, min(3600, _na)))
        nsp.set_sensitive(ntf.get_active())
        nsp.connect("value-changed", self._notify_after)
        ntf.connect("toggled", lambda b, w=nsp: w.set_sensitive(b.get_active()))
        self.notify_spin = nsp
        row_pair(t(self.app, "Notify after this many seconds (new tabs)"), nsp)
        # 0.9.70: the switch needs a VTE that carries the ligature
        # patch. The package no longer ships one (D-001), so the row
        # stays as a disabled note instead of offering a dead switch.
        lig = check_row("Font ligatures (needs a terminal library built with the ligature patch; the system library does not carry it, so this stays off)",
                        active=False, sensitive=False, cb=self._lig_tog)
        # 0.9.240: a greyed control that never says why reads as broken. VTE, the
        # widget the terminal is drawn with, has no ligature support at all and
        # upstream closed the requests as duplicates; the only patched fork in
        # circulation is vte-ng. No library name beyond that: an invented one in
        # a shipped interface is worse than no name.
        try:
            lig.set_tooltip_text(loc(
                self.app,
                "Off because this build draws the terminal with VTE, which has no "
                "ligature support: upstream closed the ligature requests as "
                "duplicates, and the only patched fork is vte-ng. The switch turns "
                "on only on a system that ships a patched VTE.",
                "مقفول لأن البناء ده بيرسم الطرفية بـVTE، ومفيهوش دعم للحروف "
                "المتصلة: الطلبات اتقفلت upstream كتكرار، والنسخة المعدّلة الوحيدة "
                "المعروفة هي vte-ng. الخيار بيتفتح بس على نظام فيه VTE معدّل."))
        except Exception:
            pass
        prg = check_row("Terminal progress reports (OSC 9;4: a thin bar above the pane) and "
                        "light/dark change reports to programs (CSI 2031); applies to new tabs",
                        active=bool(c.get("progress_osc94", False)), cb=self._osc94_tog)
        zmd = check_row("Receive ZMODEM files inside the terminal (applies to new tabs)",
                        active=bool(c.get("zmodem", True)), cb=self._zmodem_tog)
        # 0.9.192: the receive folder as a row of its own, with a picker.
        zdirb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        zdir = Gtk.Entry()
        zdir.set_placeholder_text(_tr("~/Downloads", "~/التنزيلات"))
        zdir.set_text(str(c.get("zmodem_dir") or ""))
        zdir.set_hexpand(True)
        zdir.connect("changed", self._zmodem_dir_set)
        zb = Gtk.Button(label=t(self.app, "Choose folder"))
        zb.connect("clicked", self._zmodem_dir_pick, zdir)
        zdirb.pack_start(zdir, True, True, 0)
        zdirb.pack_start(zb, False, False, 0)
        self.zmodem_dir_entry = zdir
        # 0.9.194: 0.9.175 attached these four rows here because it thought
        # check_row only built the widget. check_row has attached its own row
        # since 0.9.148, so each of them was attached twice: the second attach
        # failed with "gtk_grid_attach: assertion
        # _gtk_widget_get_parent (child) == NULL failed", the rows kept the
        # position they got at creation, and anything attached between them
        # landed after all four. The receive-folder row is attached here and
        # the close-on-exit row is created after it, so the folder row sits
        # right under the ZMODEM switch.
        row_pair(t(self.app, "Folder for received ZMODEM files (empty: ~/Downloads)"), zdirb)
        coe = check_row("Close the tab when the shell exits (off: keep the pane and show a restart message)",
                        active=bool(c.get("close_on_exit", True)), cb=self._coe_tog)
        tpc = Gtk.ComboBoxText()
        for pid, lab in (("top", "Top"), ("bottom", "Bottom"),
                         ("left", "Left"), ("right", "Right")):
            tpc.append(pid, t(self.app, lab))
        tpc.set_active_id(c.get("tab_position", "top"))
        tpc.connect("changed", self._tabpos)
        row_pair("Tab bar position", tpc)

        # 0.9.195: named shell profiles. Each one is a saved name plus the
        # command to open a tab with, and each appears under "New tab with
        # profile" in the app menu. The list rebuilds in place so an add or a
        # delete shows without closing the dialog.
        sec("Shell profiles")
        self._prof_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        row_full(self._prof_box)
        _pn = Gtk.Entry()
        _pn.set_placeholder_text(t(self.app, "Name"))
        _pn.set_width_chars(14)
        _pc = Gtk.Entry()
        _pc.set_placeholder_text("bash --norc")
        _pc.set_hexpand(True)
        _pb = Gtk.Button(label=t(self.app, "Add profile"))
        _pb.connect("clicked", self._prof_add, _pn, _pc)
        _pbox = Gtk.Box(spacing=6)
        _pbox.pack_start(_pn, False, False, 0)
        _pbox.pack_start(_pc, True, True, 0)
        _pbox.pack_start(_pb, False, False, 0)
        row_pair(t(self.app, "New profile"), _pbox)
        self._prof_status = Gtk.Label(label="", xalign=0)
        self._prof_status.set_line_wrap(True)
        self._prof_status.set_max_width_chars(52)
        row_full(self._prof_status)
        self._prof_rebuild()

        sec("Shell")
        shbox = Gtk.Box(spacing=6)
        self.shell_entry = Gtk.Entry()
        self.shell_entry.set_text(c.get("shell") or pick_shell({}))
        self.shell_entry.set_placeholder_text(_tr("empty = zeroshell if installed",
                                                 "فاضي = zeroshell لو متثبت"))
        shbox.pack_start(self.shell_entry, True, True, 0)
        applysh = Gtk.Button(label=t(self.app, 'Set')); applysh.connect("clicked", self._shell)
        shbox.pack_start(applysh, False, False, 0)
        row_pair("Shell", shbox)
        # 0.9.147: this line mixed Arabic with "python3" and "SSH" and sat in
        # the check button's own label, which never wraps: it ran off the left
        # edge and the tail was lost. The text is a child label now, wrapped,
        # aligned to the same edge as every other row, and it passes through
        # bi() so each Latin run stays one token.
        rz = check_row("Use zeroshell on remote SSH (needs python3 there; falls back to normal shell)",
                       active=bool(c.get("remote_zeroshell", False)), cb=self._remote_z_tog)
        mkdef = Gtk.Button(label=t(self.app, 'Make zterminal the default terminal'))
        mkdef.connect("clicked", self._default)
        row_full(mkdef)
        self.gnome_btn = mkdef
        # 0.9.147: the button used to write the gsettings exec/exec-arg keys and
        # then claim Ctrl+Alt+T was set. Upstream gsettings-desktop-schemas
        # marks both keys "deprecated and ignored" (the default terminal is
        # handled in GIO), so the note says what really changes and the keys are
        # shown as legacy instead of being sold as the fix.
        _note = Gtk.Label(xalign=1.0)
        _note.set_text(t(self.app, "Current desktops take the terminal from the x-terminal-emulator alternative. This button sets that alternative (it asks for your password) and also writes the legacy GNOME keys below."))
        _note.set_line_wrap(True)
        _note.set_max_width_chars(48)
        _note.get_style_context().add_class("dim-label")
        row_full(_note)
        gst = Gtk.Label(label="", xalign=1.0)
        gst.set_line_wrap(True)
        gst.set_max_width_chars(48)
        gst.set_selectable(True)
        self.gnome_status = gst
        row_full(gst)
        # 0.9.147: the real command first, as a wrapped selectable label. It used
        # to be an Entry, which cut the tail off at the box edge.
        _alt = Gtk.Label(xalign=0)
        _alt.set_text("sudo update-alternatives --set x-terminal-emulator /usr/bin/zterminal")
        _alt.set_direction(Gtk.TextDirection.LTR)
        _alt.set_selectable(True)
        _alt.set_line_wrap(True)
        _alt.set_max_width_chars(52)
        _alt.get_style_context().add_class("monospace")
        row_full(_alt)
        _lg = Gtk.Label(xalign=1.0)
        _lg.set_text(t(self.app, "Legacy keys (GNOME 3.26 and older; current GNOME marks them deprecated and ignores them):"))
        _lg.set_line_wrap(True)
        _lg.set_max_width_chars(48)
        _lg.get_style_context().add_class("dim-label")
        row_full(_lg)
        # 0.9.232: one command per line. Joined with && the pair wrapped
        # mid-token and the tail started at the opposite edge, so anyone
        # copying it by hand got two fragments in the wrong order.
        gcmds = ["gsettings set org.gnome.desktop.default-applications.terminal exec zterminal",
                 "gsettings set org.gnome.desktop.default-applications.terminal exec-arg -e"]
        for _i, _cmd in enumerate(gcmds):
            gcmd = Gtk.Label(xalign=0)
            gcmd.set_text(_cmd)
            gcmd.set_direction(Gtk.TextDirection.LTR)
            gcmd.set_selectable(True)
            gcmd.set_line_wrap(True)
            gcmd.set_max_width_chars(52)
            gcmd.get_style_context().add_class("monospace")
            if _i == 0:
                self.gnome_cmd = gcmd
            row_full(gcmd)

        sec("Shortcuts")
        self.chord_entry = Gtk.Entry()
        self.chord_entry.set_text(c.get("chord_prefix") or "")
        self.chord_entry.set_placeholder_text(_tr("press the keys, e.g. Ctrl+B",
                                                 "اضغط المفاتيح، مثلًا Ctrl+B"))
        # 0.9.35: pressing a modifier combo in this field writes it down, so
        # the user does not have to spell it. Plain typing still works.
        self.chord_entry.connect("key-press-event", self._chord_capture)
        chb = Gtk.Box(spacing=6)
        chb.pack_start(self.chord_entry, True, True, 0)
        chset = Gtk.Button(label=t(self.app, 'Set'))
        chset.connect("clicked", self._chord_set)
        chb.pack_start(chset, False, False, 0)
        row_pair("Chord prefix (empty = off)", chb)
        # 0.9.148: the long "chord keys: c new tab, x close pane, ..." paragraph
        # is gone. The table under it lists the same keys, and in Arabic the
        # paragraph's bidi order put "h i j" in the middle of a sentence.
        # 0.9.147: the chord keys were one wrapped label joined with "\n", so
        # the "|" and "-" rows drifted above the rest of the list and lost
        # their descriptions. Each chord is its own row now: the key in a fixed
        # LTR cell, its meaning beside it, in the same two columns as every
        # other row on the page.
        # 0.9.193: the table listed bare letters with no header, so a reader
        # had no way to tell that "c" is one chord key after the prefix and
        # not a truncated shortcut. The header says it, and the key cell is
        # wide enough for the widest key.
        _kh = Gtk.Label(xalign=0.5)
        _kh.set_text(t(self.app, "Key (after the prefix)"))
        _kh.get_style_context().add_class("dim-label")
        _hd = Gtk.Label(xalign=1.0)
        _hd.set_text(t(self.app, "What it does"))
        _hd.get_style_context().add_class("dim-label")
        row_cells(_kh, _hd)
        for _ck, _cen in CHORD_DESC.items():
            _kd = Gtk.Label(xalign=0.5)
            _kd.set_text(_ck)
            _kd.set_direction(Gtk.TextDirection.LTR)
            _kd.set_width_chars(4)
            _kd.get_style_context().add_class("monospace")
            _dd = Gtk.Label(xalign=1.0)
            _dd.set_text(t(self.app, _cen))
            _dd.set_line_wrap(True)
            _dd.set_max_width_chars(44)
            _dd.get_style_context().add_class("dim-label")
            row_cells(_kd, _dd)
        self._chord_note = Gtk.Label(label="", xalign=0)
        self._chord_note.set_line_wrap(True)
        row_full(self._chord_note)
        sacc = merged_shortcuts(c)
        for key in ("new-tab", "split-h", "split-v", "close-tab", "search", "files", "keys", "text-input", "jump",
                    "zoom-in", "zoom-out", "zoom-reset", "ssh-profiles", "palette",
                    "find-files", "focus-left", "focus-right", "focus-up", "focus-down"):
            hb2 = Gtk.Box(spacing=6)
            ent = Gtk.Entry(); ent.set_text(sacc[key]); ent.set_width_chars(18)
            ap = Gtk.Button(label=t(self.app, 'Set'))
            ap.connect("clicked", self._sc_set, key, ent)
            rst2 = Gtk.Button(label=t(self.app, 'Reset'))
            rst2.connect("clicked", self._sc_reset, key, ent)
            hb2.pack_start(ent, True, True, 0)
            hb2.pack_start(ap, False, False, 0)
            hb2.pack_start(rst2, False, False, 0)
            row_pair(t(self.app, SHORTCUT_LABELS[key]), hb2)
            _sd = SHORTCUT_DESC.get(key)
            if _sd:
                _sl = Gtk.Label(label=t(self.app, _sd), xalign=0)
                _sl.set_line_wrap(True)
                _sl.get_style_context().add_class("dim-label")
                row_full(_sl)

        sec("Advanced")
        sxb = Gtk.Box(spacing=6)
        exb = Gtk.Button(label=t(self.app, 'Export settings...'))
        exb.connect("clicked", self._export_settings)
        imb = Gtk.Button(label=t(self.app, 'Import settings...'))
        imb.connect("clicked", self._import_settings)
        sxb.pack_start(exb, False, False, 0)
        sxb.pack_start(imb, False, False, 0)
        row_full(sxb)
        self.status = Gtk.Label(label="", xalign=0, wrap=True)
        row_full(self.status)
        self.show_all()
        localize_dialog(self)

    def _remote_z_tog(self, b):
        self.app.conf["remote_zeroshell"] = b.get_active()
        save_conf(self.app.conf)

    def _notify_after(self, b):
        self.app.conf["notify_after"] = int(b.get_value())
        save_conf(self.app.conf)

    def _notify_tog(self, b):
        self.app.conf["notify_long_cmd"] = b.get_active()
        save_conf(self.app.conf)

    def _coe_tog(self, b):
        self.app.conf["close_on_exit"] = bool(b.get_active())
        save_conf(self.app.conf)

    def _lig_tog(self, b):
        # v0.9.26: opt-in ligatures, which needed a patched libvte.
        # 0.9.70 removed the private copy (owner decision D-001) and the
        # system library ignores VTE_LIGATURES, so Settings disables this
        # row and drawing ligatures is a VTE limit again.
        self.app.conf["ligatures"] = bool(b.get_active())
        save_conf(self.app.conf)
        self.status.set_text(t(self.app, 'Font ligatures: ')+ (t(self.app, "on") if b.get_active() else t(self.app, "off")) +
                             t(self.app, " - restart zterminal to apply."))

    def _osc94_tog(self, b):
        # v0.9.27: opt-in OSC 9;4. When on, new panes are spawned through a
        # small byte-stream tap so progress reports can be shown; when off,
        # panes spawn exactly as before (VTE owns the pty).
        self.app.conf["progress_osc94"] = bool(b.get_active())
        save_conf(self.app.conf)
        self.status.set_text(t(self.app, 'Terminal progress reports: ')+
                             (t(self.app, "on") if b.get_active() else t(self.app, "off")) +
                             t(self.app, " - applies to new tabs."))

    def _zmodem_tog(self, b):
        # 0.9.165: with this off, new panes spawn exactly as before and the
        # zmodem engine never sees the stream.
        self.app.conf["zmodem"] = bool(b.get_active())
        save_conf(self.app.conf)
        self.status.set_text(t(self.app, 'ZMODEM: ')+ (t(self.app, "on") if b.get_active() else t(self.app, "off")) +
                             t(self.app, " - applies to new tabs."))

    def _prof_rebuild(self):
        # 0.9.195: refill the profile list in place.
        box = getattr(self, "_prof_box", None)
        if box is None:
            return
        for ch in list(box.get_children()):
            box.remove(ch)
        profs = self.app.conf.get("shell_profiles") or []
        if not profs:
            lb = Gtk.Label(xalign=0)
            lb.set_text(t(self.app, "No profiles yet"))
            lb.get_style_context().add_class("dim-label")
            box.pack_start(lb, False, False, 0)
        for p in profs:
            rowb = Gtk.Box(spacing=6)
            nm = Gtk.Label(xalign=0)
            _nm = p.get("name") or ""
            _cmd = (p.get("command") or "").strip()
            if _cmd:
                nm.set_text("%s — %s" % (_nm, _cmd))
            else:
                # 0.9.233: a config edited by hand can name a profile with no
                # command. The tab already falls back to the normal shell
                # (new_tab_profile), so the row says that instead of printing a
                # bare separator with nothing after it.
                _fall = loc(self.app, "the current shell", "الشل الحالي")
                try:
                    if self.app.conf.get("language", "en") == "ar":
                        _nm, _fall = bidi_iso(_nm), bidi_iso(_fall)
                except Exception:
                    pass
                nm.set_text("%s — %s" % (_nm, _fall))
            # 0.9.234: the row follows the interface language, not the script of
            # the name. Measured: GTK keeps every widget LTR here and Pango takes
            # the paragraph direction from the first strong character, so in the
            # Arabic interface "Work — bash --norc" laid out LTR (an Arabic
            # reader took the command first) and an Arabic name in the English
            # interface put the name last. An isolate around the whole line pins
            # the base direction; bi() returns a pure-Latin line untouched, so
            # the mark survives the Arabic setter.
            try:
                _txt = nm.get_text() or ""
                if self.app.conf.get("language", "en") == "ar":
                    if not _BI_AR.search(_txt):
                        # both halves Latin: isolate each one so the dash between
                        # them takes the paragraph direction and the name leads
                        # from the right, the way an Arabic reader expects.
                        _sep = "\u2066" + " — " + "\u2069"
                        _nm_i = "\u2066" + _nm + "\u2069"
                        _cmd_i = "\u2066" + (_cmd or _fall) + "\u2069"
                        nm.set_text("\u2067" + _nm_i + _sep + _cmd_i + "\u2069")
                    _bi_lead(nm)
                elif _BI_AR.search(_txt):
                    nm.set_text("\u2066" + _txt + "\u2069")
                    _bi_lead(nm)
            except Exception:
                pass
            nm.set_line_wrap(True)
            nm.set_max_width_chars(48)
            dl = Gtk.Button(label=t(self.app, "Delete"))
            dl.connect("clicked", self._prof_del, p.get("name") or "")
            rowb.pack_start(nm, True, True, 0)
            rowb.pack_start(dl, False, False, 0)
            box.pack_start(rowb, False, False, 0)
        box.show_all()

    def _prof_add(self, b, pn, pc):
        name = pn.get_text().strip()
        cmd = pc.get_text().strip()
        if not name or not cmd:
            self._prof_status.set_text(
                t(self.app, "A profile needs a name and a command"))
            return
        profs = list(self.app.conf.get("shell_profiles") or [])
        if any(p.get("name") == name for p in profs):
            self._prof_status.set_text(
                t(self.app, "There is already a profile with this name"))
            return
        profs.append({"name": name, "command": cmd})
        self.app.conf["shell_profiles"] = profs
        save_conf(self.app.conf)
        pn.set_text("")
        pc.set_text("")
        self._prof_status.set_text(t(self.app, "Profile added: %s") % name)
        self._prof_rebuild()
        try:
            self.app._rebuild_menu()
        except Exception:
            pass

    def _prof_del(self, b, name):
        profs = [p for p in (self.app.conf.get("shell_profiles") or [])
                 if p.get("name") != name]
        self.app.conf["shell_profiles"] = profs
        save_conf(self.app.conf)
        self._prof_status.set_text(t(self.app, "Profile deleted: %s") % name)
        self._prof_rebuild()
        try:
            self.app._rebuild_menu()
        except Exception:
            pass

    def _zmodem_dir_set(self, e):
        # 0.9.192: saved on every keystroke like the other entries, and the
        # status line says plainly when the folder is not there, so an empty
        # transfer result is never a mystery.
        p = e.get_text().strip()
        self.app.conf["zmodem_dir"] = p
        save_conf(self.app.conf)
        if not p:
            self.status.set_text(t(self.app, "ZMODEM files go to ~/Downloads"))
            return
        full = os.path.expanduser(os.path.expandvars(p))
        if os.path.isdir(full):
            self.status.set_text(t(self.app, "ZMODEM files go to %s") % full)
        else:
            self.status.set_text(t(self.app, "No such folder: %s - transfers fall back to ~/Downloads") % full)

    def _zmodem_dir_pick(self, b, entry):
        d = Gtk.FileChooserDialog(
            title=t(self.app, "Folder for received ZMODEM files"),
            transient_for=self.get_toplevel(),
            action=Gtk.FileChooserAction.SELECT_FOLDER)
        d.add_buttons(t(self.app, "Cancel"), Gtk.ResponseType.CANCEL,
                      t(self.app, "Choose"), Gtk.ResponseType.OK)
        zt_skin(d)
        if d.run() == Gtk.ResponseType.OK:
            entry.set_text(d.get_filename() or "")
        d.destroy()

    def _tabpos(self, b):
        pos = b.get_active_id() or "top"
        self.app.conf["tab_position"] = pos
        save_conf(self.app.conf)
        self.app.nb.set_tab_pos({
            "top": Gtk.PositionType.TOP, "bottom": Gtk.PositionType.BOTTOM,
            "left": Gtk.PositionType.LEFT, "right": Gtk.PositionType.RIGHT,
        }.get(pos, Gtk.PositionType.TOP))

    CHORD_CLASH = {"<Control>b": "tmux uses Ctrl+B as its own prefix",
                   "<Control>a": "screen, emacs and the shell use Ctrl+A "
                                 "(line start, screen prefix)",
                   "<Control>w": "the shell uses Ctrl+W to delete a word",
                   "<Control>r": "the shell uses Ctrl+R for history search",
                   "<Control>d": "Ctrl+D ends input or logs out",
                   "<Control>c": "Ctrl+C interrupts the running program"}

    def _chord_clash_text(self, text):
        k, m = Gtk.accelerator_parse(text)
        if not k:
            return ""
        canon = Gtk.accelerator_name(Gdk.keyval_to_lower(k), m).replace(
            "<Primary>", "<Control>")
        why = self.CHORD_CLASH.get(canon)
        return ("Warning: %s. While this prefix is set, zterminal takes "
                "the combo and the program never sees it." % why) if why else ""

    def _chord_capture(self, w, ev):
        mods = ev.state & Gtk.accelerator_get_default_mod_mask()
        want = (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK
                | Gdk.ModifierType.SUPER_MASK)
        bare = (Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Alt_L,
                Gdk.KEY_Alt_R, Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
                Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_Meta_L,
                Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift)
        # Ctrl+A/C/V/X keep their editing meaning (paste a prefix, select all)
        if (mods == Gdk.ModifierType.CONTROL_MASK
                and Gdk.keyval_to_lower(ev.keyval) in (
                    Gdk.KEY_a, Gdk.KEY_c, Gdk.KEY_v, Gdk.KEY_x)):
            return False
        if (mods & want) and ev.keyval not in bare:
            name = Gtk.accelerator_name(Gdk.keyval_to_lower(ev.keyval), mods)
            w.set_text(name.replace("<Primary>", "<Ctrl>"))
            w.set_position(-1)
            self._chord_note.set_text(self._chord_clash_text(name) or
                                      "Press Set to use this prefix.")
            return True
        return False

    def _chord_set(self, _b):
        raw = (self.chord_entry.get_text() or "").strip()
        text = raw
        if text and "<" not in text and "+" in text:
            parts = [p.strip() for p in text.split("+") if p.strip()]
            if len(parts) >= 2:
                text = "".join("<%s>" % m for m in parts[:-1]) + parts[-1].lower() \
                    if len(parts[-1]) == 1 else "".join("<%s>" % m for m in parts[:-1]) + parts[-1]
        if text and not valid_accel(text):
            self._chord_note.set_text(
                t(self.app, 'Not a key combination: %r. Press the keys together in the field (for example Ctrl+B), or type <Ctrl>b. Nothing was changed.')% raw)
            return
        self.app.conf["chord_prefix"] = text
        save_conf(self.app.conf)
        self._chord_note.set_text(
            (("Chord prefix set to %s. Press it, then one key (c, x, |, -, "
              "f, s, k, z, g). Works on any keyboard layout. " % text)
             + self._chord_clash_text(text)) if text
            else "Chord prefix is off.")

    def _export_settings(self, _b=None):
        d = Gtk.FileChooserDialog(title="Export settings",
                                  transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Export", "صدّر"), Gtk.ResponseType.OK)
        d.set_current_name("zterminal-settings.json")
        # 0.9.35: say plainly what the file holds
        warn = Gtk.Label(xalign=0, wrap=True, margin=8)
        warn.set_markup(
            t(self.app, '<b>Keep this file private:</b> it holds your saved SSH passwords in plain text. Do not share it and do not sync it.'))
        d.set_extra_widget(warn)
        warn.show()
        rc = d.run()
        path = d.get_filename()
        d.destroy()
        if rc != Gtk.ResponseType.OK or not path:
            return
        path = _once_ext(path, ".json")
        ok, msg = self.app.export_settings(path)
        self.status.set_text(msg)

    def _import_settings(self, _b=None):
        d = Gtk.FileChooserDialog(title="Import settings",
                                  transient_for=self,
                                  action=Gtk.FileChooserAction.OPEN)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Import", "استورد"), Gtk.ResponseType.OK)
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
        # 0.9.71: Gdk.RGBA.to_string() returns "rgb(r,g,b)" and 0.9.70 cut
        # it to seven characters, so the file got "rgb(246". Write the
        # colour the picker actually shows, as #rrggbb.
        rgba = b.get_rgba()
        val = "#%02x%02x%02x" % (int(rgba.red * 255 + 0.5),
                                 int(rgba.green * 255 + 0.5),
                                 int(rgba.blue * 255 + 0.5))
        self.app.conf.setdefault("overrides", {})[key] = val
        self._apply()

    def _ovr_reset(self, b, key, base, btn):
        self.app.conf.get("overrides", {}).pop(key, None)
        rgba = Gdk.RGBA(); rgba.parse(base); btn.set_rgba(rgba)
        self._apply()

    def _ovr_reset_all(self, b):
        # 0.9.71: the swatches in the open dialog have to follow the
        # reset, not only the running window; they kept the old colour
        # until the dialog was closed and reopened.
        self.app.conf["overrides"] = {}
        for _key, _base, _btn in getattr(self, "_ovr_rows", []):
            _rgba = Gdk.RGBA()
            if _rgba.parse(_base):
                _btn.set_rgba(_rgba)
        self._apply()
    def _opacity(self, s):
        self.app.conf["opacity"] = 100 - int(s.get_value()); self._apply()
    def _bgdim(self, s):
        self.app.conf["bg_dim"] = int(s.get_value()); self._apply()
    def _img(self, b):
        self.app.conf["bg_image"] = b.get_filename() or ""
        # 0.9.160: with the picture at full brightness the prompt and the black
        # text over the light bars were unreadable (reported from a frame).
        # Picking an image therefore lays the dim layer at 48% on its own; the
        # slider right below still lets the user lower it to 0.
        if self.app.conf["bg_image"] and int(self.app.conf.get("bg_dim", 0)) < 20:
            self.app.conf["bg_dim"] = 48
            try:
                self.dimsc.set_value(48)
            except Exception:
                pass
        self._apply()
    def _clear_img(self, b):
        self.app.conf["bg_image"] = ""
        try:
            self.imgbtn.unselect_all()    # the picker showed the old file name
        except Exception:
            pass
        self._apply()
    def _font(self, b):
        self.app.conf["font"] = b.get_font(); self._apply()
    def _shell(self, b):
        self.app.conf["shell"] = self.shell_entry.get_text().strip(); self._apply()
    def _lang(self, combo):
        self.app.conf["language"] = combo.get_active_id() or "en"
        save_conf(self.app.conf)
        # 0.9.254: stock GTK dialogs follow the process locale, not our setting
        apply_process_locale(self.app.conf["language"])
        # 0.9.44: an open pane must follow, not only the panes opened later
        zs_lang_write(self.app.conf["language"])
        RB.set_lang(self.app.conf["language"])
        # 0.9.52: ssh tabs follow too - the remote file is rewritten and the
        # open session re-reads it on its next popup
        try:
            resync_remote_languages(self.app.conf["language"])
        except Exception:
            pass

    def _default_status(self, g, x):
        """two honest lines: the GNOME path and the x-terminal-emulator path."""
        gl = {"ok": "Legacy keys written (current GNOME ignores them; the alternative above is what counts)",
              "no": "Legacy keys not written (gsettings missing or not GNOME)"}[g]
        xl = {"ok": "x-terminal-emulator: set",
              "already": "x-terminal-emulator: already zterminal",
              "pending": "x-terminal-emulator: waiting for your password",
              "cancelled": "x-terminal-emulator: not set (password prompt cancelled)",
              "failed": "x-terminal-emulator: not set (the change failed)",
              "na": "x-terminal-emulator: not set (pkexec or update-alternatives missing)"}[x]
        self.gnome_status.set_text(t(self.app, gl) + "\n" + t(self.app, xl))

    def _default(self, b):
        import shutil as _sh, subprocess as _sp
        g = "ok" if set_gnome_default_terminal() else "no"
        if x_terminal_emulator_is_zterminal():
            self._default_status(g, "already")
            return
        if not (_sh.which("pkexec") and _sh.which("update-alternatives")):
            self._default_status(g, "na")
            return
        try:
            p = _sp.Popen(["pkexec", "update-alternatives", "--set", "x-terminal-emulator",
                           "/usr/bin/zterminal"], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
        except OSError:
            self._default_status(g, "failed")
            return
        self._default_status(g, "pending")

        def _poll():
            rc = p.poll()
            if rc is None:
                return True
            if rc == 0 or x_terminal_emulator_is_zterminal():
                self._default_status(g, "ok")
            elif rc in (126, 127):
                self._default_status(g, "cancelled")
            else:
                self._default_status(g, "failed")
            return False
        GLib.timeout_add(400, _poll)

class ReplayDialog(ZtDialog):
    """Timed step-by-step replay of a recorded session (play, pause, step,
    restart, speed). Uses the recorded time gaps; long idle gaps are capped."""
    SPEEDS = [("0.5x", 0.5), ("1x", 1.0), ("2x", 2.0), ("4x", 4.0), ("10x", 10.0), ("Instant", 0.0)]

    def __init__(self, win, log, title=""):
        self.app = win.get_application()
        _ttl = title or os.path.basename(log)
        super().__init__(title=loc(self.app, "Replay: %s", "إعادة العرض: %s") % _ttl,
                         transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.set_default_size(720, 460)
        # 0.9.73: the control bar used to push this window wider than 720 while
        # a replay played, and the window grew with it, off the screen. The
        # width is asked for and the window cannot be resized.
        self.set_size_request(720, 460)
        self.set_resizable(False)
        self.events = RB.replay_events(log)
        self.idx = 0
        self.playing = False
        self._src = None
        self.add_button(loc(self.app, "Close", "إغلاق"), Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        # 0.9.72: this window paints its own body instead of hoping the theme
        # resolves one. On 0.9.71 the Replay window could come up with no body
        # painted at all, so what was behind it showed straight through and its
        # own step text could not be read. The box below fills the whole
        # content area with the app's background colour, so the window is
        # opaque in every theme and at any opacity setting.
        self.paintbox = Gtk.EventBox()
        try:
            _pb = Gdk.RGBA()
            _pb.parse(effective_palette(getattr(self.app, "conf", None) or {})["bg"])
            self.paintbox.override_background_color(Gtk.StateFlags.NORMAL, _pb)
        except Exception:
            pass
        box.pack_start(self.paintbox, True, True, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.paintbox.add(inner)
        self.tv = Gtk.TextView(); self.tv.set_editable(False); self.tv.set_monospace(True)
        self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(self.tv); sw.set_size_request(680, 330)
        inner.pack_start(sw, True, True, 6)
        bar = Gtk.Box(spacing=6, margin=6)
        self.btn_play = Gtk.Button(label=loc(self.app, "Play", "شغّل")); self.btn_play.connect("clicked", self._toggle)
        self.btn_step = Gtk.Button(label=loc(self.app, "Step", "خطوة")); self.btn_step.connect("clicked", self._step_btn)
        self.btn_restart = Gtk.Button(label=loc(self.app, "Restart", "من الأول")); self.btn_restart.connect("clicked", self._restart)
        bar.pack_start(self.btn_play, False, False, 0)
        bar.pack_start(self.btn_step, False, False, 0)
        bar.pack_start(self.btn_restart, False, False, 0)
        bar.pack_start(Gtk.Label(label=loc(self.app, "Speed", "السرعة")), False, False, 6)
        self.speed = Gtk.ComboBoxText()
        for n, _ in self.SPEEDS: self.speed.append_text(n)
        self.speed.set_active(1)
        bar.pack_start(self.speed, False, False, 0)
        self.cap = Gtk.CheckButton(label=loc(self.app, "skip idle gaps over 2 s",
                                             "يتخطى الوقفات الأطول من ثانيتين")); self.cap.set_active(True)
        bar.pack_start(self.cap, False, False, 6)
        # 0.9.73: the step counter sits on a row of its own. Inside the bar its
        # text widened the bar, and the bar widened the window with it.
        self.status = Gtk.Label(label="", xalign=1)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.set_max_width_chars(72)
        inner.pack_start(self.status, False, False, 6)
        inner.pack_start(bar, False, False, 0)
        self._update_status()
        # 0.9.28: the dialog is shown with show_all(), not run(), so nothing
        # was listening for a response and the Close button (and Escape)
        # did nothing at all. Any response now closes the window.
        self.connect("response", lambda d, r: d.destroy())
        self.connect("destroy", lambda *_: self._cancel())
        self.show_all()

    def _speed(self):
        return self.SPEEDS[max(0, self.speed.get_active())][1]

    def _cancel(self):
        if self._src:
            GLib.source_remove(self._src); self._src = None

    def _update_status(self):
        n = len(self.events)
        tot = self.events[-1]["at"] if n else 0
        cur = self.events[self.idx - 1]["at"] if self.idx else 0
        # 0.9.73: the playing marker lives in the button label now. In the
        # status line it widened the bar on every press of Play.
        # 0.9.241: idx is how many events have been shown, so it is 0 before the
        # first one and the status used to read "step 0 / n" - a step that does
        # not exist. Before the first event the line now reads step 1, the step
        # that is about to play.
        _shown = self.idx if self.idx > 0 else (1 if n else 0)
        # row 86: the counters go through ar_num like every other count in the
        # app, so the Arabic interface shows Arabic-Indic digits here too. The
        # crash this line used to have came from adding 1 to ar_num's string;
        # ar_num_safety_test.py now guards that whole class.
        self.status.set_text(loc(self.app,
                                 "step %s / %s    %s / %s",
                                 "خطوة %s / %s    %s / %s") % (
            ar_num(self.app, _shown), ar_num(self.app, n),
            RB.fmt_dur(cur), RB.fmt_dur(tot)))
        self.btn_play.set_label(loc(self.app, "Pause (playing)",
                                    "إيقاف مؤقت (شغّال)") if self.playing
                                else loc(self.app, "Play", "شغّل"))

    def _show_next(self):
        if self.idx >= len(self.events):
            return False
        ev = self.events[self.idx]
        b = self.tv.get_buffer()
        # 0.9.241: the step that just played is highlighted, so a replay reads
        # as a walk through the session instead of a wall of appended text. The
        # highlight moves with the playhead; earlier steps stay plain.
        try:
            if getattr(self, "_step_tag", None) is None:
                self._step_tag = b.create_tag("stepnow", weight=700)
                # a soft band behind the current step, taken from the theme so
                # it reads on both Z Dark and light
                band = None
                try:
                    ctx = self.tv.get_style_context()
                    for name in ("theme_selected_bg_color", "theme_fg_color"):
                        ok, c = ctx.lookup_color(name)
                        if ok:
                            band = c
                            break
                except Exception:
                    band = None
                try:
                    if band is None:
                        band = Gdk.RGBA()
                        band.parse("#7a8699")
                    band.alpha = 0.22
                    # paragraph background draws a full-width band behind the
                    # step, which is what the eye picks up; the character
                    # background only colours the glyph boxes
                    try:
                        self._step_tag.set_property("paragraph-background-rgba", band)
                    except Exception:
                        self._step_tag.set_property("background-rgba", band)
                except Exception:
                    pass
        except Exception:
            self._step_tag = None
        mark = b.create_mark(None, b.get_end_iter(), True)
        b.insert(b.get_end_iter(), ev["text"] + "\n\n")
        if self._step_tag is not None:
            end = b.get_end_iter()
            start = b.get_iter_at_mark(mark)
            b.remove_tag(self._step_tag, b.get_start_iter(), end)
            b.apply_tag(self._step_tag, start, end)
            b.delete_mark(mark)
        self.idx += 1
        self.tv.scroll_to_iter(b.get_end_iter(), 0, False, 0, 0)
        self._update_status()
        return True

    def _schedule(self):
        self._cancel()
        if not self.playing or self.idx >= len(self.events):
            self.playing = False; self._update_status(); return
        gap = 0.0
        if self.idx:
            prev, cur = self.events[self.idx - 1]["at"], self.events[self.idx]["at"]
            gap = max(0.0, cur - prev)
            sp = self._speed()
            gap = 0.0 if sp <= 0 else (min(gap, 2.0) if self.cap.get_active() else gap) / sp
        self._src = GLib.timeout_add(int(gap * 1000), self._tick)

    def _tick(self):
        self._src = None
        if not self.playing:
            return False
        self._show_next()
        self._schedule()
        return False

    def _toggle(self, b=None):
        if self.playing:
            self.playing = False; self._cancel(); self._update_status(); return
        if self.idx >= len(self.events):
            self._restart()
        self.playing = True
        self._update_status()
        self._schedule()

    def _step_btn(self, b=None):
        self.playing = False; self._cancel()
        self._show_next(); self._update_status()

    def _restart(self, b=None):
        self.playing = False; self._cancel()
        self.idx = 0
        self.tv.get_buffer().set_text("")
        self._update_status()


def _say_nothing_opened(widget, what, message):
    """0.9.299: the one place that tells the user an open went nowhere."""
    try:
        win = widget if isinstance(widget, Gtk.Window) else widget.get_toplevel()
        app = _CURRENT_APP[0]
        show_error_dialog(
            win,
            loc(app, "Nothing opened: %s" % what,
                "مفيش حاجة فتحت: %s" % what),
            message)
    except Exception:
        pass
    return False


def _open_and_say(widget, path, what):
    """Open a path with the desktop handler, and say so when nothing did.

    0.9.298: seven call sites in this file used
    Gio.AppInfo.launch_default_for_uri and threw the answer away. That call
    returns False, without raising, when no application is registered for the
    type, so on a bare machine the button looked dead and said nothing. Every
    one of these now goes through open_html_file() and, when it answers False,
    the user is told which file is on disk instead.
    """
    if open_html_file(path):
        return True
    app = _CURRENT_APP[0]
    return _say_nothing_opened(
        widget, what,
        loc(app,
            "No application is registered to open this file type on this "
            "machine. The file is still there: %s" % path,
            "مفيش تطبيق مسجّل يفتح نوع الملف ده على الجهاز. الملف موجود "
            "على المسار: %s" % path))


def _launch_uri(uri):
    """Start the desktop handler for a URI. Answers whether something started.

    0.9.299: the same defect as _open_and_say, for the two call sites that
    open a link rather than a file. launch_default_for_uri answers False
    without raising, so the old code reported success for an open that never
    happened; the xdg-open/gio fallbacks are what a bare machine has left.
    """
    try:
        if Gio.AppInfo.launch_default_for_uri(uri, None):
            return True
    except Exception:
        pass
    for cmd in (["xdg-open", uri], ["gio", "open", uri]):
        exe = shutil.which(cmd[0])
        if not exe:
            continue
        try:
            subprocess.Popen([exe] + cmd[1:], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
        except Exception:
            continue
    return False


def _launch_uri_and_say(widget, uri, what):
    """Open a link, and say so when nothing did. Answers what happened."""
    if _launch_uri(uri):
        return True
    app = _CURRENT_APP[0]
    return _say_nothing_opened(
        widget, what,
        loc(app,
            "No application is registered to open links on this machine. "
            "The link is still here: %s" % uri,
            "مفيش تطبيق مسجّل يفتح اللينكات على الجهاز. اللينك موجود: %s" % uri))


def open_html_file(path):
    """Open a built file with whatever this system uses for it.

    0.9.72: the Runbooks dialog called Gio.AppInfo.launch_default_for_uri and
    discarded the answer. That call returns False, without raising, when no
    application is registered for the type, so a bare desktop or a fresh
    install got a rebuilt file, no browser, and no word about it. This tries
    the GIO handler, then xdg-open, then `gio open`, and returns True only when
    something was actually started, so the caller can say what happened
    instead of guessing."""
    uri = None
    try:
        uri = Gio.File.new_for_path(path).get_uri()
    except Exception:
        uri = "file://" + path
    try:
        if Gio.AppInfo.launch_default_for_uri(uri, None):
            return True
    except Exception:
        pass
    for cmd in (["xdg-open", path], ["gio", "open", path]):
        exe = shutil.which(cmd[0])
        if not exe:
            continue
        try:
            subprocess.Popen([exe] + cmd[1:], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
        except Exception:
            continue
    return False


class RunbookDialog(ZtDialog):
    def __init__(self, win):
        super().__init__(title="Runbooks", transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.win = win
        # 0.9.206: the app is set here, once, instead of being guessed later -
        # the step list needs it for its digits before the dialog is built.
        try:
            self.app = win.get_application()
        except Exception:
            self.app = None
        self.books = load_runbooks()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        h = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, margin=10)
        # 0.9.145: the content is taller than the window, so the dialog used
        # to open with its own header over the tab strip. set_default_size
        # alone did not help (0.9.144) - the natural height still won. The
        # content scrolls inside a capped scroller now.
        _sc = Gtk.ScrolledWindow()
        _sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        _sc.set_max_content_height(520)
        _sc.set_propagate_natural_height(True)
        _sc.set_propagate_natural_width(True)
        _sc.add(h)
        box.pack_start(_sc, True, True, 0)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        left.set_size_request(200, -1)
        self.list = Gtk.ListBox()
        self.list.connect("row-selected", self._sel)
        self._refresh_books()
        scr = Gtk.ScrolledWindow(); scr.set_size_request(190, 110); scr.add(self.list)
        left.pack_start(scr, False, False, 0)
        # recorded sessions (the recorder's own store - this is what used
        # to be invisible, showing "No runbooks yet")
        left.pack_start(Gtk.Label(label=t(self.app, 'Recorded sessions:'), xalign=0),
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
            self.slist.add(Gtk.Label(label=t(self.app, 'No recorded sessions yet'),
                                     xalign=0, margin=8, sensitive=False))
        for sid, title, rows in self.sessions:
            # 0.9.313: "zterminal session 20261213-001626 (2 خطوة)" was 200px
            # in a 188px row and got squeezed. The dialog is already the
            # runbooks list, so the prefix says nothing the place does not.
            _short = title[len("zterminal session "):] if title.startswith(
                "zterminal session ") else title
            _l = Gtk.Label(label=t(self.app, '%s (%d steps)')% (_short, len(rows)), xalign=0, margin=4)
            _l.set_ellipsize(Pango.EllipsizeMode.END)
            _l.set_max_width_chars(24)
            self.slist.add(_l)
        self.slist.connect("row-selected", self._sel_session)
        scr3 = Gtk.ScrolledWindow(); scr3.set_size_request(190, 110)
        scr3.add(self.slist)
        left.pack_start(scr3, True, True, 0)
        ob = Gtk.Button(label=t(self.app, 'Build HTML runbook'))
        ob.set_tooltip_text(_tt(ob, "rebuild the recorded session as HTML and show where it went"))
        ob.connect("clicked", self._open_session)
        left.pack_start(ob, False, False, 0)
        if not self.books and not self.sessions:
            self.list.add(Gtk.Label(label=t(self.app, 'No runbooks yet - record or type commands and Save'),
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
        # 0.9.24: steps of the selected recorded session with explanations
        # you can edit (saved with the session; generated ones are marked)
        right.pack_start(Gtk.Separator(), False, False, 2)
        right.pack_start(Gtk.Label(
            label=loc(self.win.get_application(),
                      "Steps of the selected session",
                      "خطوات الجلسة المحددة"),
            xalign=0), False, False, 0)
        self.steplist = Gtk.ListBox()
        self.steps = []
        self.cur_sid = None
        self.cur_step = None
        sw = Gtk.ScrolledWindow(); sw.set_size_request(320, 120); sw.add(self.steplist)
        right.pack_start(sw, True, True, 0)
        self.steplist.connect("row-selected", self._sel_step)
        self.step_lbl = Gtk.Label(label="", xalign=0)
        right.pack_start(self.step_lbl, False, False, 0)
        self.ex_en = Gtk.TextView(); self.ex_en.set_wrap_mode(Gtk.WrapMode.WORD)
        self.ex_ar = Gtk.TextView(); self.ex_ar.set_wrap_mode(Gtk.WrapMode.WORD)
        self.ex_ar.set_justification(Gtk.Justification.RIGHT)
        for _tv, _nm in ((self.ex_en, "English explanation"),
                         (self.ex_ar, "الشرح بالعربي")):
            right.pack_start(Gtk.Label(label=_nm, xalign=0), False, False, 0)
            _sc = Gtk.ScrolledWindow(); _sc.set_size_request(320, 56); _sc.add(_tv)
            right.pack_start(_sc, False, False, 0)
        eb = Gtk.Box(spacing=6)
        for lbl, fn in (("Save explanation", self._save_expl),
                        ("Reset to generated", self._reset_expl),
                        ("Replay", self._replay),
                        ("Export PDF", self._export_pdf),
                        ("Export Markdown", self._export_md)):
            bb = Gtk.Button(label=lbl); bb.connect("clicked", fn)
            eb.pack_start(bb, True, True, 0)
        # 0.9.301: this row and its status line are the dialog's actions, so
        # they sit below the scroller instead of inside it. Inside, they were
        # the first thing to go under the window edge - on a 1360x860 screen
        # all five buttons were off screen and the dialog looked like it had
        # none at all.
        box.pack_start(eb, False, False, 6)
        self.expl_status = Gtk.Label(label="", xalign=0)
        box.pack_start(self.expl_status, False, False, 0)
        h.pack_start(right, True, True, 0)
        # 0.9.144: the dialog sized itself to its content, which is taller
        # than the window, so its own header row landed on top of the tab
        # strip. A default size makes the text views scroll inside it.
        self.set_default_size(900, 600)
        self.set_resizable(True)
        self.show_all()
        localize_dialog(self)
        route_status(self.win.get_application(), self.step_lbl,
                     self.expl_status)

    def _refresh_books(self, select=None):
        """0.9.300: rebuild the runbook list from self.books.

        Save and Delete wrote self.books and the file but never touched this
        list, which was built once in __init__. A user who pressed Save saw
        nothing appear and pressed again, and a deleted runbook stayed on
        screen until the dialog was reopened."""
        try:
            for row in list(self.list.get_children()):
                self.list.remove(row)
            names = list(self.books)
            if not names:
                self.list.add(Gtk.Label(
                    label=t(self.app, 'No runbooks yet - record or type '
                                      'commands and Save'),
                    xalign=0, margin=8, sensitive=False))
            for name in names:
                _l = Gtk.Label(label=name, xalign=0, margin=4)
                _l.set_ellipsize(Pango.EllipsizeMode.END)
                _l.set_max_width_chars(24)
                row = Gtk.ListBoxRow()
                row.add(_l)
                self.list.add(row)
                if select is not None and name == select:
                    try:
                        self.list.select_row(row)
                    except Exception:
                        pass
            self.list.show_all()
        except Exception:
            pass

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
        self._load_steps(sid)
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

    # ---- 0.9.24: editable explanations ----
    def _step_title(self, i, r):
        ty = r.get("type")
        if ty == "tui":
            t = "%s %s" % (r.get("prog", ""), " ".join(r.get("argv", [])))
            t = ("REMOTE " if r.get("remote") else "session ") + t
        elif ty == "edit":
            t = "edit " + os.path.basename(r.get("path", ""))
        elif ty == "remote":
            t = "REMOTE %s: %s" % (r.get("host") or "?", r.get("cmd", ""))
        else:
            t = r.get("cmd", "")
        # 0.9.205: RunbookDialog only sets self.app while it builds, so read
        # it defensively - a missing app must not break the step list.
        _ap = self.app
        return "%s. %s%s" % (ar_num(_ap, i + 1),
                             "[edited] " if r.get("edited") else "", t[:80])

    def _load_steps(self, sid, keep=None):
        self.cur_sid = sid
        for c in self.steplist.get_children():
            self.steplist.remove(c)
        try:
            self.steps = RB.annotated_steps(os.path.join(RB.SESSIONS, sid + ".jsonl"))
        except Exception as e:
            self.steps = []
            self.expl_status.set_text(t(self.app, 'Could not read steps: %s')% e)
        for i, r in enumerate(self.steps):
            self.steplist.add(Gtk.Label(label=self._step_title(i, r), xalign=0, margin=3))
        self.steplist.show_all()
        self.cur_step = None
        self.ex_en.get_buffer().set_text("")
        self.ex_ar.get_buffer().set_text("")
        self.step_lbl.set_text("")
        if keep is not None and 0 <= keep < len(self.steps):
            self.steplist.select_row(self.steplist.get_row_at_index(keep))

    def _sel_step(self, lb, row):
        if not row or row.get_index() >= len(self.steps):
            return
        r = self.steps[row.get_index()]
        self.cur_step = row.get_index()
        self.ex_en.get_buffer().set_text(r["shown"]["en"])
        self.ex_ar.get_buffer().set_text(r["shown"]["ar"])
        _a = self.win.get_application()
        self.step_lbl.set_text(
            loc(_a, "Explanation: edited by you", "الشرح: معدّل منك")
            if r.get("edited") else
            loc(_a, "Explanation: generated (edit it, then Save)",
                "الشرح: مولّد (عدّله ثم اضغط حفظ)"))

    @staticmethod
    def _tv_text(tv):
        b = tv.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

    def _save_expl(self, b):
        if self.cur_step is None or not self.cur_sid:
            self.expl_status.set_text(_tr("Select a step first.", "اختار خطوة الأول."))
            return
        r = self.steps[self.cur_step]
        # 0.9.302: save only a real edit - see runbook_engine.save_explanation
        saved = RB.save_explanation(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"),
                                    r["key"], self._tv_text(self.ex_en),
                                    self._tv_text(self.ex_ar))
        i = self.cur_step
        self._load_steps(self.cur_sid, keep=i)
        self.expl_status.set_text(
            _tr("Saved with the session.", "اتحفظ مع الجلسة.") if saved else
            _tr("Same as the generated text, so nothing was saved.",
                "زي النص المولّد بالظبط، فمفيش حاجة اتخزنت."))

    def _reset_expl(self, b):
        if self.cur_step is None or not self.cur_sid:
            return
        r = self.steps[self.cur_step]
        RB.clear_override(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"), r["key"])
        i = self.cur_step
        self._load_steps(self.cur_sid, keep=i)
        self.expl_status.set_text(_tr("Back to the generated explanation.",
                                          "رجوع للشرح المولّد."))

    def _title_of(self):
        for sid, title, rows in self.sessions:
            if sid == self.cur_sid:
                return title
        return None

    def _replay(self, b):
        if not self.cur_sid:
            self.expl_status.set_text(t(self.win.get_application(),
                                        "Select a recorded session first."))
            return
        try:
            ReplayDialog(self.win, os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"),
                         self._title_of())
        except Exception as e:
            self.expl_status.set_text(t(self.win.get_application(), "Replay failed: %s") % e)

    def _export_pdf(self, b):
        if not self.cur_sid:
            self.expl_status.set_text(t(self.win.get_application(),
                                        "Select a recorded session first."))
            return
        try:
            pth = RB.build_pdf(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"),
                               title=self._title_of())
            self.expl_status.set_text(t(self.app, 'PDF: %s')% pth)
            # 0.9.298: same reason as Open HTML - do not guess that it opened
            _open_and_say(self, pth, "PDF")
        except Exception as e:
            self.expl_status.set_text(t(self.win.get_application(), "PDF failed: %s") % e)

    def _export_md(self, b):
        if not self.cur_sid:
            self.expl_status.set_text(t(self.win.get_application(),
                                        "Select a recorded session first."))
            return
        try:
            md, html_p, sh, bundle = RB.build(
                os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"), title=self._title_of())
            self.expl_status.set_text(t(self.app, 'Markdown: %s')% md)
        except Exception as e:
            self.expl_status.set_text(t(self.win.get_application(), "Export failed: %s") % e)

    def _open_session(self, b):
        row = self.slist.get_selected_row()
        if not row or row.get_index() >= len(self.sessions):
            # 0.9.72: this used to return in silence, which is why pressing the
            # button with nothing selected read as a dead button.
            self.expl_status.set_text(t(self.win.get_application(),
                                        "Select a recorded session first."))
            return
        sid, title, rows = self.sessions[row.get_index()]
        try:
            md, html_p, sh, bundle = RB.build(
                os.path.join(RB.SESSIONS, sid + ".jsonl"), title=title)
        except Exception as e:
            m = Gtk.MessageDialog(transient_for=self.win,
                                  flags=Gtk.DialogFlags.MODAL,
                                  type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text=loc(self, "Build failed: %s",
                                           "بناء الدفتر فشل: %s") % e)
            zt_skin(m)
            m.run(); m.destroy()
            return
        # 0.9.72: the button promised to open the HTML and said nothing when
        # nothing opened. It shows where the file went, tries to open it, and
        # says plainly when this system has nothing registered for HTML.
        app = self.win.get_application()
        self.expl_status.set_text(loc(app, "HTML: %s", "HTML: %s") % html_p)
        if open_html_file(html_p):
            return
        self.expl_status.set_text(
            loc(app,
                "HTML: %s  -  built, but nothing here opens HTML",
                "HTML: %s  -  اتعمل، بس "
                "مفيش حاجة "
                "هنا بتفتح HTML") % html_p)
        m = Gtk.MessageDialog(transient_for=self.win,
                              flags=Gtk.DialogFlags.MODAL,
                              type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.CLOSE,
                              text=loc(app, "The runbook was built.",
                                       "الدفتر "
                                       "اتعمل."),
                              secondary_text=loc(
                                  app,
                                  "No application on this system is registered "
                                  "to open HTML.",
                                  "مفيش برنامج "
                                  "على النظام "
                                  "ده مسجل "
                                  "يفتح HTML.")
                              + "\n" + html_p)
        zt_skin(m)
        m.connect("response", lambda d, r: d.destroy())
        m.show()
    def _save(self, b):
        n = self.name.get_text().strip()
        if n:
            self.books[n] = [l for l in self._buf_text().splitlines() if l.strip()]
            save_runbooks(self.books)
            # 0.9.300: show it in the list on the same click
            self._refresh_books(select=n)
    def _del(self, b):
        n = self.name.get_text().strip()
        if n in self.books:
            del self.books[n]; save_runbooks(self.books)
            # 0.9.300: and take the row off the list on the same click
            self._refresh_books()
    def _run(self, b):
        n = self.name.get_text().strip()
        page = self.win.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        if n in self.books and leaf:
            for line in self.books[n]:
                leaf.term.feed_child((line + "\n").encode())

class WorkspaceDialog(ZtDialog):
    """Named sessions, snippets, save output, broadcast input."""
    def __init__(self, app):
        super().__init__(title="Sessions, snippets, output", transient_for=app.win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = app
        self.base = app.conf_base()
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        # 0.9.43: Enter dismisses the dialog. It had no default at all, so the
        # key did nothing, and the highlighted button in a capture was only the
        # mouse pointer resting on Delete.
        self.set_default_response(Gtk.ResponseType.CLOSE)
        self.set_default_size(560, 420)
        nb = Gtk.Notebook()
        self.get_content_area().pack_start(nb, True, True, 0)
        # --- named sessions
        sv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.sess_list = Gtk.ListBox()
        sc = Gtk.ScrolledWindow(); sc.set_size_request(-1, 150); sc.add(self.sess_list)
        sv.pack_start(sc, True, True, 0)
        self.sess_name = Gtk.Entry(); self.sess_name.set_placeholder_text("session name")
        sv.pack_start(self.sess_name, False, False, 0)
        row = Gtk.Box(spacing=6)
        for lbl, fn in (("Save current tabs", self._sess_save), ("Open", self._sess_open),
                        ("Delete", self._sess_del)):
            b = Gtk.Button(label=lbl); b.connect("clicked", fn); row.pack_start(b, True, True, 0)
        sv.pack_start(row, False, False, 0)
        self.sess_status = Gtk.Label(label=t(self.app, 'Opening a session adds new tabs, your current tabs stay.'), xalign=0)
        sv.pack_start(self.sess_status, False, False, 0)
        self.sess_list.connect("row-selected", lambda lb, r: r and self.sess_name.set_text(r.get_child().name))
        nb.append_page(sv, Gtk.Label(label=t(self.app, 'Named sessions')))
        # --- snippets
        tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.snip_list = Gtk.ListBox()
        sc2 = Gtk.ScrolledWindow(); sc2.set_size_request(-1, 110); sc2.add(self.snip_list)
        tv.pack_start(sc2, True, True, 0)
        self.snip_name = Gtk.Entry(); self.snip_name.set_placeholder_text("snippet name")
        tv.pack_start(self.snip_name, False, False, 0)
        self.snip_text = Gtk.TextView(); self.snip_text.set_monospace(True)
        sc3 = Gtk.ScrolledWindow(); sc3.set_size_request(-1, 80); sc3.add(self.snip_text)
        tv.pack_start(sc3, True, True, 0)
        row2 = Gtk.Box(spacing=6)
        for lbl, fn in (("Save snippet", self._snip_save), ("Type into terminal", lambda b: self._snip_send(False)),
                        ("Type + Enter", lambda b: self._snip_send(True)), ("Delete", self._snip_del)):
            b = Gtk.Button(label=lbl); b.connect("clicked", fn); row2.pack_start(b, True, True, 0)
        tv.pack_start(row2, False, False, 0)
        self.snip_status = Gtk.Label(label=t(self.app, 'Snippets are typed, never run, unless you press Type + Enter.'), xalign=0)
        tv.pack_start(self.snip_status, False, False, 0)
        self.snip_list.connect("row-selected", self._snip_sel)
        nb.append_page(tv, Gtk.Label(label=t(self.app, 'Snippets')))
        # --- output + broadcast
        ov = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=8)
        orow = Gtk.Box(spacing=6)
        self.out_scope = Gtk.ComboBoxText()
        for n in ("This pane", "This tab (all its panes)", "Whole window (all tabs)"):
            self.out_scope.append_text(n)
        self.out_scope.set_active(0)
        self.out_fmt = Gtk.ComboBoxText()
        for n in ("Text (no colors)", "HTML + CSS (two files)"):
            self.out_fmt.append_text(n)
        self.out_fmt.set_active(0)
        orow.pack_start(self.out_scope, True, True, 0); orow.pack_start(self.out_fmt, True, True, 0)
        ov.pack_start(orow, False, False, 0)
        b = Gtk.Button(label=t(self.app, 'Save output to a file...'))
        b.connect("clicked", self._out_save)
        ov.pack_start(b, False, False, 0)
        self.bc = Gtk.CheckButton(label="Broadcast input")
        self.bc.set_active(bool(getattr(app, "broadcast", False)))
        self.bc.connect("toggled", lambda c: self._bc_apply())
        ov.pack_start(self.bc, False, False, 0)
        self.bc_scope = Gtk.ComboBoxText()
        for n in ("to ALL panes and tabs", "to the panes of the SAME tab", "to the panes I tick below (only when I type in one of them)"):
            self.bc_scope.append_text(n)
        self.bc_scope.set_active({"all": 0, "tab": 1, "selected": 2}.get(getattr(app, "broadcast_scope", "all"), 0))
        self.bc_scope.connect("changed", lambda c: self._bc_apply())
        ov.pack_start(self.bc_scope, False, False, 0)
        self.bc_panes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.bc_checks = []
        for i in range(app.nb.get_n_pages()):
            pg = app.nb.get_nth_page(i)
            if not hasattr(pg, "leaves"):
                continue
            ttl = app.nb.get_tab_label_text(pg) or "tab"
            for k, lf in enumerate(pg.leaves()):
                cb = Gtk.CheckButton(label=loc(
                    app, "%s / pane %s", "%s / جزء %s")
                    % (ttl, ar_num(app, k + 1)))
                cb.leaf = lf
                cb.set_active(id(lf) in getattr(app, "broadcast_selected", set()))
                cb.connect("toggled", lambda c: self._bc_apply())
                self.bc_panes.pack_start(cb, False, False, 0)
                self.bc_checks.append(cb)
        bsw = Gtk.ScrolledWindow(); bsw.set_size_request(-1, 90); bsw.add(self.bc_panes)
        ov.pack_start(bsw, True, True, 0)
        self.out_status = Gtk.Label(label="", xalign=0)
        ov.pack_start(self.out_status, False, False, 0)
        nb.append_page(ov, Gtk.Label(label=t(self.app, 'Output / broadcast')))
        self._fill_sessions()
        self._fill_snips()
        self.show_all()
        localize_dialog(self)
        route_status(self.app, self.sess_status, self.snip_status,
                     self.out_status)

    def _bc_apply(self):
        sc = ("all", "tab", "selected")[max(0, self.bc_scope.get_active())]
        self.app.broadcast_selected = {id(c.leaf) for c in self.bc_checks if c.get_active()}
        self.app.set_broadcast(self.bc.get_active(), sc)
        self._bc_note()

    def _bc_note(self):
        sc = getattr(self.app, "broadcast_scope", "all")
        self.out_status.set_text(("Broadcast is ON (%s)." % {"all": "every pane and tab", "tab": "the panes of the same tab",
                                                              "selected": "the ticked panes"}[sc]) if self.app.broadcast else "Broadcast is off.")

    def _fill_sessions(self):
        for c in self.sess_list.get_children():
            self.sess_list.remove(c)
        for name, n in ZW.list_named_sessions(self.base):
            _ap2 = self.app
            if _ap2 is not None and _ap2.conf.get("language", "en") == "ar":
                _slab = "%s (%s تاب)" % (name, ar_num(_ap2, n))
            else:
                _slab = "%s (%d tab%s)" % (name, n,
                                           "" if n == 1 else "s")
            l = Gtk.Label(label=_slab, xalign=0, margin=3)
            l.name = name
            self.sess_list.add(l)
        self.sess_list.show_all()

    def _sess_save(self, b):
        try:
            self.app.save_named(self.sess_name.get_text())
            self.sess_status.set_text(_tr("Saved.", "اتحفظ."))
            self._fill_sessions()
        except Exception as e:
            self.sess_status.set_text(t(self.app, 'Not saved: %s')% e)

    def _sess_open(self, b):
        try:
            n = self.app.open_named(self.sess_name.get_text())
            self.sess_status.set_text(t(self.app, 'Opened %d tab(s).')% n)
        except Exception as e:
            self.sess_status.set_text(t(self.app, 'Cannot open: %s')% e)

    def _sess_del(self, b):
        if ZW.delete_named_session(self.base, self.sess_name.get_text()):
            self.sess_status.set_text(_tr("Deleted.", "اتمسح."))
        self._fill_sessions()

    def _fill_snips(self):
        for c in self.snip_list.get_children():
            self.snip_list.remove(c)
        for sn in ZW.load_snippets(self.base):
            l = Gtk.Label(label=sn["name"], xalign=0, margin=3)
            l.snip = sn
            self.snip_list.add(l)
        self.snip_list.show_all()

    def _snip_sel(self, lb, row):
        if row:
            self.snip_name.set_text(row.get_child().snip["name"])
            self.snip_text.get_buffer().set_text(row.get_child().snip["text"])

    def _snip_body(self):
        b = self.snip_text.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

    def _snip_save(self, b):
        try:
            ZW.save_snippet(self.base, self.snip_name.get_text(), self._snip_body())
            self.snip_status.set_text(_tr("Saved.", "اتحفظ."))
            self._fill_snips()
        except Exception as e:
            self.snip_status.set_text(t(self.app, 'Not saved: %s')% e)

    def _snip_del(self, b):
        if ZW.delete_snippet(self.base, self.snip_name.get_text().strip()):
            self.snip_status.set_text(_tr("Deleted.", "اتمسح."))
        self._fill_snips()

    def _ask_vars(self, vs):
        """Ask a value for each {{var}}; returns {name: value} or None."""
        d = Gtk.Dialog(title="Snippet values", transient_for=self, flags=Gtk.DialogFlags.MODAL)
        zt_skin(d)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=8, row_spacing=6, margin=10)
        ents = {}
        for i, (n, dflt) in enumerate(vs):
            grid.attach(Gtk.Label(label=n, xalign=1), 0, i, 1, 1)
            e = Gtk.Entry(); e.set_text(dflt); e.set_activates_default(True)
            e.set_size_request(260, -1)
            grid.attach(e, 1, i, 1, 1)
            ents[n] = e
        d.get_content_area().pack_start(grid, True, True, 0)
        d.show_all()
        r = d.run()
        vals = {n: e.get_text() for n, e in ents.items()}
        d.destroy()
        return vals if r == Gtk.ResponseType.OK else None

    def _snip_send(self, enter):
        page = self.app.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        if not leaf:
            self.snip_status.set_text(_tr("No terminal to type into.",
                                          "مفيش طرفية أكتب فيها."))
            return
        txt = self._snip_body()
        vs = ZW.snippet_vars(txt)
        if vs:
            vals = self._ask_vars(vs)
            if vals is None:
                self.snip_status.set_text(_tr("Cancelled.", "اتلغى."))
                return
            txt = ZW.fill_snippet(txt, vals)
        if enter and not txt.endswith("\n"):
            txt += "\n"
        if not enter:
            txt = txt.rstrip("\n")   # without Enter never run by accident
        leaf.feed_when_ready(txt.encode("utf-8"))
        self.snip_status.set_text(t(self.app, 'Typed%s.') % (
            t(self.app, " and entered") if enter else t(self.app, " (not run)")))

    def _out_save(self, b):
        page = self.app.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        scope = ("pane", "tab", "window")[max(0, self.out_scope.get_active())]
        fmt = ("txt", "html")[max(0, self.out_fmt.get_active())]
        # 0.9.73: the dialog itself holds focus, so no pane was reported
        # focused and the button used to stop at "No terminal." with a
        # terminal open behind it. Fall back to the current tab's own pane.
        if not leaf and isinstance(page, TermPage):
            _ls = page.leaves()
            leaf = _ls[0] if _ls else None
        if not leaf:
            self.out_status.set_text(_tr("No terminal.", "مفيش طرفية."))
            return
        d = Gtk.FileChooserDialog(title="Save output", transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        zt_skin(d)  # 0.9.253: every dialog takes the guard
        d.set_current_name("terminal-output." + ("html" if fmt == "html" else "txt"))
        d.add_buttons(loc(self.app, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self.app, "Save", "احفظ"), Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            _p = _once_ext(d.get_filename(),
                           ".html" if fmt == "html" else ".txt")
            try:
                res = self.app.save_output_scope(_p, scope, leaf, fmt)
                n, secs = res[0], res[1]
                wrote = list(res[2]) if len(res) > 2 and res[2] else [_p]
                self.out_status.set_text(t(self.app, 'Saved %d lines (%d pane(s)) to %s')% (n, secs, " and ".join(wrote)))
            except Exception as e:
                self.out_status.set_text(t(self.app, 'Not saved: %s')% e)
        d.destroy()


def _fuzzy(needle, hay):
    """Subsequence match with a bonus for runs and word starts. -1 = no."""
    n, h = needle.lower(), hay.lower()
    if not n:
        return 0
    i = j = 0
    score = 0
    run = 0
    while i < len(n) and j < len(h):
        if n[i] == h[j]:
            run += 1
            score += 3 + run * 2
            if j == 0 or h[j - 1] in " -_./:":
                score += 6
            i += 1
        else:
            run = 0
            score -= 1
        j += 1
    return score if i == len(n) else -1


class CommandPalette(ZtDialog):
    """0.9.29: one palette over commands, snippets and SSH profiles."""

    def __init__(self, app):
        super().__init__(title=t(app, "Command palette"), transient_for=app.win,
                         flags=Gtk.DialogFlags.MODAL)
        self.app = app
        self.items = []
        self.shown = []
        self.add_button(t(app, "Close"), Gtk.ResponseType.CLOSE)
        self.set_default_size(560, 420)
        box = self.get_content_area()
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text(
            t(app, "type a command, a snippet or an SSH profile  (Enter runs it)"))
        self.entry.connect("changed", self._refresh)
        self.entry.connect("activate", self._run_first)
        box.pack_start(self.entry, False, False, 6)
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.connect("row-activated", lambda lb, r: self._run_row(r))
        scr = Gtk.ScrolledWindow()
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scr.add(self.list)
        self.scr = scr
        box.pack_start(scr, True, True, 0)
        self.note = Gtk.Label(xalign=0, margin=6)
        box.pack_start(self.note, False, False, 0)
        self._collect()
        self._refresh(None)
        self.show_all()
        # 0.9.39: once the widgets have been allocated, fit the dialog height to
        # whole rows; a viewport a few pixels short shows the next entry as a
        # stray sliver at the bottom edge
        try:
            GLib.idle_add(self._fit_height)
        except Exception:
            pass
        self.entry.grab_focus()

    def _fit_height(self):
        _rows = max(1, min(len(self.shown), 13))
        if self.scr.get_allocated_height() > 0:
            self.resize(self.get_size()[0] or 560,
                        self.get_size()[1] - self.scr.get_allocated_height()
                        + _rows * 26)
        return False

    def _collect(self):
        it = self.items
        for name, label in sorted(SHORTCUT_LABELS.items(),
                                  key=lambda kv: kv[1]):
            if name in ("palette", "ssh-profiles"):
                # the palette lists the palette and the SSH profiles dialog
                # explicitly below; a second row for the same action is noise
                continue
            it.append(("command", t(self.app, label), "command", name))
        for name, label in (("settings", "Settings"), ("runbooks", "Runbooks"),
                            ("workspace", "Sessions, snippets, output"),
                            ("secrets", "Vault (secrets)"),
                            ("ssh", "SSH profiles"),
                            ("vms", "Virtual machines"),
                            ("plugins-dialog", "Plugins"),
                            ("guide-en", "Guide (English)"),
                            ("guide-ar", "Guide (Arabic)"),
                            ("quake-toggle", "Quake drop-down: show/hide"),
                            ("shell-settings", "Shell settings"),
                            ("zmodem-send", "Send a file with ZMODEM..."),
                            ("rec-tab", "Record this tab..."),
                            ("rename-tab", "Rename tab..."),
                            ("tab-color", "Tab color..."),
                            ("ws-save", "Save current tabs as workspace..."),
                            ("sync", "Sync now"),
                            ("hotkey-status", "Hotkey status"),
                            ("update-check", "Check for updates"),
                            ("about", "About zterminal")):
            it.append(("command", t(self.app, label), "command", name))
        try:
            for sn in ZW.load_snippets(self.app.conf_base()):
                it.append(("snippet", "snippet: " + sn["name"], "snippet",
                           sn["text"]))
        except Exception:
            pass
        try:
            import json as _json
            path = SSHProfileDialog.PATH
            if os.path.exists(path):
                with open(path) as f:
                    for p in _json.load(f):
                        if not isinstance(p, dict) or not p.get("name"):
                            continue
                        it.append(("profile", "ssh: " + p["name"] + "  ("
                                   + str(p.get("host", "")) + ")", "profile",
                                   p))
        except Exception:
            pass
        # 0.9.39: an entry with no letter or digit in its label is not a
        # command, it is a stray line, so it is never offered
        self.items = [e for e in it
                      if any(ch.isalnum() for ch in str(e[1]))]

    def _refresh(self, _w):
        q = self.entry.get_text().strip()
        self.shown = []
        scored = []
        for kind, label, what, payload in self.items:
            sc = _fuzzy(q, label)
            if sc >= 0:
                scored.append((sc, kind, label, what, payload))
        scored.sort(key=lambda t: (-t[0], t[2].lower()))
        self.shown = scored[:200]
        for r in self.list.get_children():
            self.list.remove(r)
        for sc, kind, label, what, payload in self.shown:
            row = Gtk.ListBoxRow()
            row.set_size_request(-1, 26)
            h = Gtk.Box(spacing=8, margin=2)
            _ar = self.app.conf.get("language", "en") == "ar"
            tag = Gtk.Label(label={"command": "cmd", "snippet": "snip",
                                   "profile": "ssh"}[kind], xalign=0)
            if _ar:
                tag.set_text({"command": "أمر",
                              "snippet": "مقتطف",
                              "profile": "ssh"}[kind])
            tag.set_size_request(38, -1)
            body = Gtk.Label(label=label, xalign=1.0 if _ar else 0)
            if _ar:
                # 0.9.39: a right-to-left list puts the badge at the right
                # edge and the text runs leftwards from it
                h.set_direction(Gtk.TextDirection.RTL)
            h.pack_start(tag, False, False, 0)
            h.pack_start(body, True, True, 0)
            row.add(h)
            self.list.add(row)
        # 0.9.39: size the dialog to whole rows, so the viewport can never clip
        # an entry into a stray line at the bottom edge
        _rows = max(1, min(len(self.shown), 13))
        _h = 40 + _rows * 26 + 56
        self.set_default_size(560, _h)
        if self.get_realized() and self.scr.get_allocated_height() > 0:
            # size the dialog so the list viewport is an exact multiple of the
            # row height: a few pixels short and the next entry shows as a
            # stray sliver at the bottom edge
            self.resize(560, self.get_size()[1] - self.scr.get_allocated_height()
                        + _rows * 26)

        self.list.show_all()
        first = self.list.get_row_at_index(0)
        if first is not None:
            self.list.select_row(first)
        self.note.set_text(entries_note(self.app, len(self.shown),
                                        len(self.items)))

    def _run_first(self, _w=None):
        row = self.list.get_selected_row() or self.list.get_row_at_index(0)
        if row is not None:
            self._run_row(row)

    def _run_row(self, row):
        idx = row.get_index()
        if not (0 <= idx < len(self.shown)):
            return
        sc, kind, label, what, payload = self.shown[idx]
        self.destroy()
        self.app.palette_run(what, payload)


# 0.9.40: the About dialog carries the one limitation a user would otherwise
# only find in the manual (DECISIONS.md D-001, wording kept verbatim).
ABOUT_COMMENTS = ("Tabs, splits, runbooks, full GUI settings.\n\n"
                  "Arabic inside the terminal pane is not right yet on a stock "
                  "system. The interface, the dialogs and the manual are "
                  "available in Arabic and English; the text drawn inside the "
                  "terminal grid still lays out left to right.")

AR_ABOUT_TITLE = "عن zterminal"
AR_ABOUT_CLOSE = "إغلاق"
ABOUT_COMMENTS_AR = (
    "تبويبات، تقسيمات، دفاتر تشغيل، وإعدادات كاملة بالواجهة.\n\n"
    "العربي جوه منطقة الطرفية لسه مش مظبوط على النظام العادي. "
    "الواجهة والحوارات والدليل متاحة بالعربي والإنجليزي، لكن النص اللي بيترسم جوه "
    "شبكة الطرفية لسه بيتعرض من الشمال لليمين.")

def _once_ext(path, ext):
    """0.9.258: GTK's save chooser appends the filter's own extension, so a
    name that already ended with it came back doubled ("notes.txt.txt"). Keep
    the name exactly as typed when it ends with the extension, in any case,
    and add it once when it does not."""
    if not path:
        return path
    low, ext = path.lower(), ext.lower()
    while low.endswith(ext + ext):
        path = path[:-len(ext)]
        low = path.lower()
    return path if low.endswith(ext) else path + ext


class ZTerminalApp(Gtk.Application):
    def __init__(self):
        _CURRENT_APP[0] = self
        super().__init__(application_id="dev.zeyadhossam.zterminal",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.conf = load_conf()
        # 0.9.254: the saved language also sets the process locale at start, so
        # a stock GTK dialog opens in the same language as the app
        apply_process_locale(self.conf.get("language", "en"))
        # 0.9.241: the interface language sets the default text direction
        # before any widget exists. A popup menu bakes its row layout at
        # realise time, so setting direction on the menu afterwards did
        # nothing; this is the one lever that reaches every widget, including
        # popups. English is untouched.
        try:
            if self.conf.get("language", "en") == "ar":
                Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        except Exception:
            pass
        zs_lang_write(self.conf.get("language", "en"))
        RB.set_lang(self.conf.get("language", "en"))
        self.recorder = RunbookRecorder(app=self)

    def do_activate(self):
        # 0.9.28: the chord handler read this before anything set it,
        # so with a prefix configured the first key raised AttributeError
        self._chord_pending = False
        bi_hooks(self)
        self.win = Gtk.ApplicationWindow(application=self, title="zterminal")
        # 0.9.74: the transparency rules in refresh_chrome are scoped to
        # this class, so the main window keeps its slider and its
        # background image and no dialog inherits them.
        try:
            self.win.get_style_context().add_class("zt-glass")
        except Exception:
            pass
        self.win.set_default_size(980, 640)
        self.win.set_icon_name("utilities-terminal")
        screen = self.win.get_screen()
        visual = screen.get_rgba_visual()
        if visual: self.win.set_visual(visual)
        # 0.9.28: without app_paintable the theme still paints the window
        # background opaque, so the transparency slider (and any background
        # image) can never show anything behind the window.
        try:
            self.win.set_app_paintable(True)
        except Exception:
            pass
        # 0.9.77: the brand left the header. The button row leaves the title
        # about 60 px, so "Developed by Eng. Zeyad Hossam" always came out
        # clipped there; it now sits in a footer line with room for the whole
        # sentence, and the window title carries it too.
        # 0.9.78: no title text in the header. It had the sliver the button row
        # leaves and rendered as "zter..."; the tab strip names the pane and the
        # window title carries the name and the brand.
        hb = Gtk.HeaderBar(show_close_button=True)
        self.hb = hb
        def hbtn(kind, tip, fn):
            b = glyph_button(kind)
            # 0.9.37: a clicked button kept focus, so typing died and SPACE
            # re-pressed it (Record toggled off mid-session)
            b.set_can_focus(False)
            b.set_tooltip_text(_tt(b, tip)); b.connect("clicked", fn); hb.pack_start(b); return b
        hbtn("plus", tr(self, "newtab"), lambda b: self.new_tab())
        # 0.9.35: drawn here in the button's own text colour, so they show in
        # every theme and icon set (the named icons were missing or came out
        # the button's background colour in light themes)
        for _horiz, _tip, _o in (
                (True, tr(self, "splith"), Gtk.Orientation.HORIZONTAL),
                (False, tr(self, "splitv"), Gtk.Orientation.VERTICAL)):
            _b = Gtk.Button()
            _b.set_can_focus(False)
            _b.add(SplitGlyph(_horiz))
            _b.set_tooltip_text(_tt(_b, _tip))
            _b.connect("clicked", lambda b, o=_o: self.split(o))
            hb.pack_start(_b)
        hbtn("close", t(self, "Close pane (Ctrl+Shift+W)"),
             lambda b: self.close_pane())
        # 0.9.35 (ZS-26): root tab. Real `sudo -i`: sudo asks the password in
        # the new tab itself; nothing is stored, and the tab shows the true
        # root prompt.
        hbtn("root", t(self, "Root tab: runs sudo -i; sudo asks your password "
                              "in the new tab (nothing is saved)"),
             lambda b: self._root_tab())
        self.rec_btn = Gtk.Button(label=tr(self, "record"))
        # 0.9.300: the label switches to the short "REC" while recording, so
        # the button used to shrink and every button after it slid left - the
        # click that followed landed on SSH profiles instead. Pin the width to
        # the longer of the two labels.
        try:
            _lay = self.rec_btn.create_pango_layout(tr(self, "record"))
            _lay2 = self.rec_btn.create_pango_layout(tr(self, "rec_on"))
            self.rec_btn.set_size_request(
                max(_lay.get_pixel_size()[0], _lay2.get_pixel_size()[0]) + 34, -1)
        except Exception:
            pass
        self.rec_btn.set_can_focus(False)
        self.rec_btn.set_tooltip_text(_tt(self.rec_btn, t(self, "Zeyad Runbook")))
        self.rec_btn.connect("clicked", self.toggle_record)
        hb.pack_start(self.rec_btn)
        hbtn("server", t(self, "SSH profiles"),
             lambda b: self.lookup_action("ssh").activate(None))
        hbtn("disks", t(self, "VMs"),
             lambda b: self.lookup_action("vms").activate(None))
        tb = Gtk.MenuButton()
        tb.set_can_focus(False)
        tb.add(Glyph("palette"))
        tb.set_tooltip_text(_tt(tb, t(self, "Themes")))
        tmenu = Gio.Menu()
        for key, pal in PALETTES.items():
            tmenu.append(pal["label"], "app.theme::" + key)
        tb.set_menu_model(tmenu)
        hb.pack_start(tb)
        # 0.9.32: one click cycles the theme and the label says which one
        cur = PALETTES.get(self.conf.get("color_scheme")) or {}
        self.theme_btn = Gtk.Button(label=cur.get("label")
                                    or t(self, "Theme"))
        self.theme_btn.set_can_focus(False)
        self.theme_btn.set_tooltip_text(_tt(self.theme_btn, 
            t(self, "theme: click to cycle through them")))
        self.theme_btn.connect("clicked", lambda _b: self._theme_cycle())
        hb.pack_start(self.theme_btn)
        # 0.9.76: the language button, right next to the theme button. His ask
        # (Dec 4, 7:38 PM): one click, Arabic or English, no restart.
        self.lang_btn = Gtk.Button(
            label=("AR" if self.conf.get("language", "en") == "ar" else "EN"))
        self.lang_btn.set_can_focus(False)
        self.lang_btn.set_tooltip_text(self._lang_tip())
        self.lang_btn.connect("clicked", lambda _b: self.toggle_language())
        hb.pack_start(self.lang_btn)
        # 0.9.172: one click hides the tab bar and gives the window to the
        # shell; the same button (and F9) brings it back. The state is saved.
        self.tabs_btn = Gtk.Button(label="\u25a4")
        self.tabs_btn.set_can_focus(False)
        self.tabs_btn.set_tooltip_text(_tt(self.tabs_btn,
            t(self, "show/hide the tab bar (F9)")))
        self.tabs_btn.connect("clicked", lambda _b: self.toggle_tabs())
        hb.pack_start(self.tabs_btn)
        hbtn("folder-remote", t(self, "Browse remote (SFTP / FTP / FTPS)"),
             lambda b: self._tb_remote())
        hbtn("folder", t(self, "File manager (F4)"),
             lambda b: self.lookup_action("files").activate(None))
        gb = ScrollMenuButton()
        gb.set_can_focus(False)
        gb.add(Glyph("menu"))
        menu = Gio.Menu()
        self._fill_app_menu(menu)
        menu.append(t(self, "SSH profiles"), "app.ssh")
        menu.append(t(self, "VMs"), "app.vms")
        menu.append(t(self, "File manager (F4)"), "app.files")
        menu.append(t(self, "Shell settings"), "app.shell-settings")
        menu.append(t(self, "Send a file with ZMODEM..."), "app.zmodem-send")
        menu.append(t(self, "Guide AR"), "app.guide-ar")
        menu.append(t(self, "Guide EN"), "app.guide-en")
        menu.append(t(self, "Sessions, snippets, output..."), "app.workspace")
        menu.append(t(self, "Secrets vault"), "app.secrets")
        menu.append(tr(self, "settings"), "app.settings")
        menu.append(tr(self, "runbooks"), "app.runbooks")
        menu.append(t(self, "Quake hotkey..."), "app.hotkey-status")
        menu.append(t(self, "Check for updates..."), "app.update-check")
        menu.append(t(self, "Settings sync..."), "app.sync")
        menu.append(t(self, "Startup (start with the session)..."),
                    "app.startup-toggle")
        menu.append(tr(self, "about"), "app.about")
        gb.set_menu_model(menu); hb.pack_end(gb)
        self._menu_button = gb
        self.win.set_titlebar(hb)
        main_v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.searchbar = SearchBar(self)
        main_v.pack_start(self.searchbar, False, False, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.nb = Gtk.Notebook(scrollable=True)
        # 0.9.101: looking at a tab clears its activity mark
        self.nb.connect("switch-page", self._on_switch_page)
        self.nb.set_tab_pos({
            "top": Gtk.PositionType.TOP, "bottom": Gtk.PositionType.BOTTOM,
            "left": Gtk.PositionType.LEFT, "right": Gtk.PositionType.RIGHT,
        }.get(self.conf.get("tab_position", "top"), Gtk.PositionType.TOP))
        # 0.9.172: the tab bar can be hidden to give the whole window to the
        # shell, and the choice is remembered.
        try:
            self.nb.set_show_tabs(bool(self.conf.get("show_tabs", True)))
        except Exception:
            pass
        body.pack_start(self.nb, True, True, 0)
        self.filepanel = FilePanel(self)
        self.filepanel2 = None
        self.fmbody = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.fmbody.pack1(self.filepanel, True, False)
        body.pack_start(self.fmbody, False, False, 0)
        main_v.pack_start(body, True, True, 0)
        self.keysrow = ExtraKeysRow(self)
        main_v.pack_start(self.keysrow, False, False, 0)
        # 0.9.95: Termux-style text input bar, off until F7 asks for it
        self.textbar = TextInputBar(self)
        self.textbar.set_no_show_all(True)
        self.textbar.hide()
        main_v.pack_start(self.textbar, False, False, 0)
        # 0.9.77: the brand, in full, on its own line at the foot of the window.
        # 0.9.94: the version rides on the brand line, so any screenshot of
        # the window names the build it came from.
        _brandline = BRAND + "   \u00b7   v" + VERSION
        self.brand_lbl = Gtk.Label(label=_brandline, xalign=0.5, margin_top=2,
                                   margin_bottom=3)
        self.brand_lbl.set_tooltip_text(_brandline)
        # 0.9.81: a plain label painted the stock GTK background, a light band
        # across a dark window. The class is styled by refresh_chrome.
        self.brand_lbl.get_style_context().add_class("zt-brandbar")
        # 0.9.97: the status note gets its own slot at the end of the foot line.
        # It used to overwrite the brand text, so "Developed by ... v0.9.x"
        # disappeared for four seconds every time something was saved.
        self.note_lbl = Gtk.Label(label="", xalign=1.0, margin_top=2,
                                  margin_bottom=3)
        self.note_lbl.get_style_context().add_class("zt-brandbar")
        _foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        _foot.pack_start(self.brand_lbl, True, True, 0)
        _foot.pack_end(self.note_lbl, False, False, 10)
        main_v.pack_start(_foot, False, True, 0)
        self.win.add(main_v)
        self.win.set_title("zterminal - " + BRAND)
        # 0.9.79: GTK copies the window title into the header bar, which is why
        # 0.9.78 still drew it clipped. Clear it after the window title is set.
        # 0.9.80: set_title("") also wipes the window title (the header bar IS the
        # titlebar), so an empty custom title widget hides the drawn text and
        # leaves the window title, and the brand in it, alone.
        # 0.9.173: a custom title replaces the header's title AND subtitle, so
        # an empty box here made every flash message invisible. A label that
        # stays empty when there is nothing to say keeps the look and gives
        # those messages somewhere to appear.
        self.hb_title = Gtk.Label(label="")
        try:
            self.hb_title.set_ellipsize(Pango.EllipsizeMode.END)
        except Exception:
            pass
        hb.set_custom_title(self.hb_title)
        ta = Gio.SimpleAction.new("theme", GLib.VariantType.new("s"))
        ta.connect("activate", lambda a, p: self.apply_theme(p.get_string()))
        self.add_action(ta)
        sa = Gio.SimpleAction.new("shell-settings", None)
        sa.connect("activate", lambda a, p: self.open_shell_settings())
        zsa = Gio.SimpleAction.new("zmodem-send", None)
        zsa.connect("activate", lambda a, p: self.zmodem_send_dialog())
        self.add_action(zsa)
        va = Gio.SimpleAction.new("vms", None)
        va.connect("activate", lambda a, p: self._vms())
        self.add_action(va)
        self.add_action(sa)
        self.broadcast = False
        self.broadcast_scope = "all"
        self.broadcast_selected = set()
        self._bcast_busy = False
        # 0.9.196: shell profiles get one parameterless action each (see
        # _append_profile_menu). The 0.9.195 parameterised app.profile item
        # lost its string target inside the popover, so the action arrived
        # with parameter NULL and GIO refused it:
        # g_simple_action_activate: assertion 'simple->parameter_type == NULL
        # ? parameter == NULL : (parameter != NULL && ...)' failed.
        for name, cb in (("settings", self._settings), ("runbooks", self._runbooks),
                         ("workspace", self._workspace),
                         ("secrets", self._secrets),
                         ("quake-toggle", lambda *a: self.quake_toggle()),
                         ("quake", lambda *a: self.quake_apply()),
                         ("quake-off", lambda *a: self.quake_restore()),
                         ("hotkey-status", self._hotkey_status),
                         ("update-check", self._update_check),
                         ("sync", self._sync_dialog),
                         ("startup-toggle", self._startup_toggle),
                         ("plugins-dialog", self._plugins_dialog),
                         ("about", self._about), ("ssh", self._ssh),
                         ("guide-ar", self._guide_ar),
                         ("guide-en", self._guide_en),
                         ("ws-save", self._ws_save),
                         ("rename-tab", self._rename_tab),
                         ("tab-color", self._tab_color),
                         ("rec-tab", self._rec_tab),
                         ("freeze-log", self._toggle_freeze_log),
                         ("sleep-inhibit", self._toggle_sleep)):
            a = Gio.SimpleAction.new(name, None); a.connect("activate", cb); self.add_action(a)
        # 0.9.97: a plain action, not a stateful one. A checked menu item on
        # this theme paints a white row under near-white text (1.04:1), so the
        # row looked empty; the state now rides in the label instead.
        _cos = Gio.SimpleAction.new("copy-on-select", None)
        _cos.connect("activate", self._toggle_copy_on_select)
        self.add_action(_cos)
        _wso = Gio.SimpleAction.new("ws-open", GLib.VariantType.new("s"))
        _wso.connect("activate", lambda a, p: self._ws_open(p.get_string()))
        self.add_action(_wso)
        for name in DEFAULT_SHORTCUTS:
            a = Gio.SimpleAction.new(name, None); a.connect("activate", self._accel)
            self.add_action(a)
        self.plugins = PluginManager(self)
        self.reload_plugins()
        self.apply_shortcuts()
        self.win.connect("delete-event", lambda *a: self.save_session() or False)
        if _EXEC_CMD:
            # zterminal -e cmd args... : run the command in the first tab
            # instead of restoring a session
            self.new_tab(list(_EXEC_CMD))
        else:
            restored = self.restore_session()
            if not restored:
                self.new_tab()
        # 0.9.28: paint the chrome from the saved palette at startup (it was
        # only done after a theme change, so a light scheme on a dark GTK
        # theme started with dark bands around the terminal)
        try:
            self.refresh_chrome()
        except Exception:
            pass
        self.win.show_all()
        # 0.9.177: with the transparency slider below 100 (or a background
        # picture) the containers painted the theme's own window colour on
        # the first map, before the transparent sheet was in effect, and that
        # opaque layer stayed under the terminal until something forced a
        # repaint - a window resize did it, nothing else did. One nudge after
        # the window is on screen settles it (a 1px resize and back).
        if self.conf.get("opacity", 100) < 100 or self.conf.get("bg_image"):
            self.win.connect("map", self._settle_transparency)
        self.searchbar.hide()
        self.fmbody.hide()
        self.keysrow.hide()
        if _QUAKE:
            # after show_all(), which would otherwise re-show what the strip
            # hides; idle so the window is realized before the first move
            GLib.idle_add(self._quake_apply_idle)
        self._hotkey_init()
        self.win.connect("destroy", lambda *a: self.quit())
        self.connect("shutdown", self._on_shutdown_flush)
        self.connect("shutdown", lambda *a: self._hotkey_stop())

    # ---------- 0.9.32: global quake hotkey ----------
    def _hotkey_init(self):
        """Grab the quake hotkey on the X root window so it fires from any
        application. X11 only: on Wayland a client cannot grab a key
        globally, and that is reported instead of pretending it works."""
        self.hotkey = None
        self.hotkey_problem = ""
        if not self.conf.get("quake_hotkey_enabled", True):
            self.hotkey_problem = "the quake hotkey is switched off"
            return
        combo = self.conf.get("quake_hotkey") or "ctrl+alt+grave"
        try:
            from zt_hotkey import X11Hotkey
        except Exception as e:                     # noqa: BLE001
            self.hotkey_problem = "hotkey module missing: %s" % e
            return
        hk = X11Hotkey(combo, self.quake_toggle)
        if hk.start():
            self.hotkey = hk
        else:
            self.hotkey_problem = hk.problem

    # ---------- 0.9.35: Startup and Quake hotkey as real controls ----------
    @staticmethod
    def _info_label(text, small=False):
        l = Gtk.Label(label=text, xalign=0)
        l.set_line_wrap(True)
        l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        l.set_max_width_chars(58)
        if small:
            l.get_style_context().add_class("dim-label")
        return l

    AUTOSTART = "~/.config/autostart/zterminal.desktop"

    def _startup_mode(self):
        path = os.path.expanduser(self.AUTOSTART)
        if not os.path.exists(path):
            return "off"
        try:
            txt = open(path).read()
        except OSError:
            return "off"
        return "quake" if "--quake" in txt else "window"

    def _startup_write(self, mode):
        path = os.path.expanduser(self.AUTOSTART)
        if mode == "off":
            if os.path.exists(path):
                os.remove(path)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if mode == "quake":
            name, exe = "zterminal quake", "zterminal --quake"
            comment = "Hold the quake hotkey from login, window hidden"
        else:
            name, exe = "zterminal", "zterminal"
            comment = "Open a zterminal window at login"
        with open(path, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=%s\nComment=%s\n"
                    "Exec=%s\nX-GNOME-Autostart-enabled=true\n"
                    % (name, comment, exe))

    def _startup_toggle(self, *_a):
        d = Gtk.Dialog(title="Startup", transient_for=self.win, modal=True)
        zt_skin(d)
        d.set_default_size(540, -1)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        box.set_spacing(10)
        box.pack_start(self._info_label(
            "What should happen when you log in to this desktop?"), False, False, 0)
        cur = self._startup_mode()
        choices = (
            ("off", "Do nothing",
             "zterminal starts only when you open it. The quake hotkey works "
             "only while it is running."),
            ("quake", "Start hidden, with the quake hotkey ready",
             "zterminal runs without a window. The hotkey summons it."),
            ("window", "Start a zterminal window",
             "A normal window opens at login, with the hotkey active."))
        note = self._info_label("", small=True)
        group = None
        radios = {}
        for mode, label, help_ in choices:
            r = Gtk.RadioButton.new_with_label_from_widget(group, label)
            group = group or r
            r.set_active(mode == cur)
            radios[mode] = r
            box.pack_start(r, False, False, 0)
            h = self._info_label(help_, small=True)
            h.set_margin_start(26)
            box.pack_start(h, False, False, 0)
        box.pack_start(note, False, False, 0)

        def chosen(btn, mode):
            if not btn.get_active():
                return
            try:
                self._startup_write(mode)
            except OSError as e:
                note.set_text(t(self.app, 'Could not change it: %s')% e)
                return
            note.set_text(t(self.app, 'Saved: %s. File: %s')% (
                dict((m, l) for m, l, _h in choices)[mode],
                os.path.expanduser(self.AUTOSTART)) if mode != "off" else
                "Saved: do nothing at login (startup entry removed).")
        for mode, r in radios.items():
            r.connect("toggled", chosen, mode)
        d.show_all()
        d.run()
        d.destroy()

    def _hotkey_status(self, *_a):
        d = Gtk.Dialog(title="Quake hotkey", transient_for=self.win, modal=True)
        zt_skin(d)
        d.set_default_size(540, -1)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        box.set_spacing(10)
        box.pack_start(self._info_label(
            "Press the hotkey from any application to drop zterminal down, "
            "and again to roll it up."), False, False, 0)
        sw = Gtk.Switch(); sw.set_halign(Gtk.Align.START)
        sw.set_active(bool(self.conf.get("quake_hotkey_enabled", True)))
        row = Gtk.Box(spacing=10)
        row.pack_start(sw, False, False, 0)
        row.pack_start(Gtk.Label(label=t(self, 'Hotkey enabled')), False, False, 0)
        box.pack_start(row, False, False, 0)
        kr = Gtk.Box(spacing=8)
        kr.pack_start(Gtk.Label(label=t(self, 'Keys')), False, False, 0)
        keybtn = Gtk.Button()
        keybtn.set_size_request(240, -1)
        kr.pack_start(keybtn, False, False, 0)
        reset = Gtk.Button(label=t(self, 'Reset to default'))
        kr.pack_start(reset, False, False, 0)
        box.pack_start(kr, False, False, 0)
        status = self._info_label("")
        box.pack_start(status, False, False, 0)
        box.pack_start(self._info_label(
            "It is held by the running zterminal process (X11 only). "
            "While zterminal is closed the key does nothing. To keep it "
            "available after login, choose a startup option in Startup.",
            small=True), False, False, 0)
        st = {"cap": False}
        DEFAULT = "ctrl+alt+grave"

        def pretty(c):
            return "+".join(p.capitalize() if len(p) > 1 else p.upper()
                            for p in c.split("+"))

        def refresh():
            combo = self.conf.get("quake_hotkey") or DEFAULT
            keybtn.set_label(loc(self, "Press the new keys...", "دوس المفاتيح الجديدة...") if st["cap"] else pretty(combo))
            on = getattr(self, "hotkey", None) is not None and self.hotkey.ok
            if not self.conf.get("quake_hotkey_enabled", True):
                status.set_text(loc(self, "Off. The hotkey is not held.",
                                   "الاختصار مقفول، ومش مربوط بأي مفتاح."))
            elif on:
                status.set_text(loc(self, "Active: %s", "شغال: %s") % pretty(combo))
            else:
                status.set_text(loc(self, "Not active: %s", "مش شغال: %s") % (
                    getattr(self, "hotkey_problem", "") or "unknown"))

        def reapply():
            self._hotkey_stop()
            self._hotkey_init()
            refresh()

        def on_switch(sw_, _p):
            self.conf["quake_hotkey_enabled"] = sw_.get_active()
            save_conf(self.conf)
            reapply()

        def on_click(_b):
            st["cap"] = not st["cap"]
            refresh()
            if st["cap"]:
                keybtn.grab_focus()

        def on_key(w, ev):
            if not st["cap"]:
                return False
            if ev.keyval == Gdk.KEY_Escape:
                st["cap"] = False; refresh(); return True
            bare = (Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Alt_L,
                    Gdk.KEY_Alt_R, Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
                    Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_Meta_L,
                    Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift)
            if ev.keyval in bare:
                return True
            m = ev.state & Gtk.accelerator_get_default_mod_mask()
            parts = []
            if m & Gdk.ModifierType.CONTROL_MASK: parts.append("ctrl")
            if m & Gdk.ModifierType.MOD1_MASK: parts.append("alt")
            if m & Gdk.ModifierType.SHIFT_MASK: parts.append("shift")
            if m & Gdk.ModifierType.SUPER_MASK: parts.append("super")
            if not (set(parts) & {"ctrl", "alt", "super"}):
                status.set_text(_tr("Hold Ctrl, Alt or Super together with a key "
                                    "(a bare key would be taken from every app).",
                                    "امسك Ctrl أو Alt أو Super مع مفتاح "
                                    "(مفتاح لوحده هيتاخد من كل البرامج)."))
                return True
            name = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or ""
            if not name:
                return True
            st["cap"] = False
            self.conf["quake_hotkey"] = "+".join(parts + [name])
            save_conf(self.conf)
            reapply()
            return True

        def on_reset(_b):
            st["cap"] = False
            self.conf["quake_hotkey"] = DEFAULT
            save_conf(self.conf)
            reapply()

        sw.connect("notify::active", on_switch)
        keybtn.connect("clicked", on_click)
        reset.connect("clicked", on_reset)
        d.connect("key-press-event", on_key)
        refresh()
        d.show_all()
        d.run()
        d.destroy()

    # ---------- 0.9.32: settings sync UI ----------
    def _sync_dialog(self, *_a):
        d = Gtk.Dialog(title=loc(self, "Settings sync", "مزامنة الإعدادات"),
                       transient_for=self.win,
                       modal=False)
        zt_skin(d)
        d.set_default_size(720, 380)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        # 0.9.132: margins on the content area are margins on the dialog's
        # own box, which padded the header bar and the button row with them
        # and left the bar floating inside the frame. Pad an inner box.
        outer = d.get_content_area()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        outer.pack_start(box, True, True, 0)

        intro = Gtk.Label(xalign=0, wrap=True)
        intro.set_size_request(660, -1)
        intro.set_text(loc(
            self,
            "A sync folder keeps this machine's settings in step with another "
            "one: point both machines at the same folder, then push here and "
            "pull there. Nothing is imported until you have seen every setting "
            "it would change, and the current config is copied to a "
            "timestamped backup first.",
            "مجلد المزامنة بيخلّي إعدادات الجهاز ده ماشية مع جهاز تاني: "
            "خلّي الجهازين على نفس المجلد، وبعدين ارفع من هنا واسحب هناك. "
            "مفيش حاجة بتتنسخ غير لما تشوف كل إعداد هيتغير، والإعدادات "
            "الحالية بتتحفظ في نسخة احتياطية بتاريخ قبل أي كتابة."))
        box.pack_start(intro, False, False, 0)

        row = Gtk.Box(spacing=6)
        ent = HintEntry(loc(self,
                            "folder you already sync (Dropbox, git, USB disk)",
                            "مجلد بتزامنه أصلاً (Dropbox أو git أو فلاشة)"))
        ent.set_text(self.sync_dir())
        ent.set_hexpand(True)
        browse = Gtk.Button(label=loc(self, "Browse...", "اختار..."))
        row.pack_start(ent, True, True, 0)
        row.pack_start(browse, False, False, 0)
        box.pack_start(row, False, False, 0)

        warn = Gtk.Label(xalign=0, wrap=True)
        warn.set_size_request(660, -1)
        warn.set_text(loc(
            self,
            "Saved SSH passwords are never pushed: the file in this folder "
            "is plain text and is often synced to a cloud or shared. Your "
            "profiles (host, user, key) are pushed, so on the other machine "
            "re-enter any password, or use a key. Pulling never removes a "
            "password saved on that machine.",
            "كلمات سر SSH المحفوظة مش بتترفع أبداً: الملف اللي في المجلد ده "
            "نص مكشوف وكتير بيتزامن على كلاود أو بيتشارك. البروفايلات "
            "(الجهاز والمستخدم والمفتاح) هي اللي بتترفع، فعلى الجهاز التاني "
            "اكتب كلمة السر تاني أو استخدم مفتاح. السحب مش بيمسح كلمة سر "
            "محفوظة على الجهاز ده."))
        warn.get_style_context().add_class("dim-label")
        box.pack_start(warn, False, False, 0)

        btns = Gtk.Box(spacing=6)
        save_b = Gtk.Button(label=loc(self, "Save folder", "احفظ المجلد"))
        push_b = Gtk.Button(label=loc(self, "Push my settings", "ارفع إعداداتي"))
        pull_b = Gtk.Button(label=loc(self, "Pull from another machine...",
                                       "اسحب من جهاز تاني..."))
        for b in (save_b, push_b, pull_b):
            btns.pack_start(b, False, False, 0)
        box.pack_start(btns, False, False, 0)

        log = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True)
        log.set_size_request(660, -1)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_size_request(-1, 120)
        sw.add(log)
        box.pack_start(sw, True, True, 0)

        def say(text):
            log.set_text(text)

        def on_browse(_b):
            fc = Gtk.FileChooserDialog(
                title=loc(self, "Sync folder", "مجلد المزامنة"),
                transient_for=d,
                action=Gtk.FileChooserAction.SELECT_FOLDER)
            zt_skin(fc)  # 0.9.253: every dialog takes the guard
            fc.add_buttons(loc(self, "Cancel", "إلغاء"),
                           Gtk.ResponseType.CANCEL,
                           loc(self, "Use this folder", "استخدم المجلد ده"),
                           Gtk.ResponseType.OK)
            cur = self.sync_dir()
            if cur and os.path.isdir(os.path.expanduser(cur)):
                try:
                    fc.set_current_folder(os.path.expanduser(cur))
                except Exception:
                    pass
            if fc.run() == Gtk.ResponseType.OK and fc.get_filename():
                ent.set_text(fc.get_filename())
            fc.destroy()

        def on_save(_b):
            path = ent.get_text().strip()
            if path and not os.path.isdir(os.path.expanduser(path)):
                say(loc(self, "That folder does not exist:\n%s",
                        "المجلد ده مش موجود:\n%s") % path)
                return
            self.conf["sync_folder"] = path
            save_conf(self.conf)
            say(loc(self, "Sync folder saved: %s",
                    "مجلد المزامنة اتحفظ: %s")
                % (path or loc(self, "(none)", "(مفيش)")))

        def on_push(_b):
            on_save(None)
            ok, msg = self.sync_push()
            say(msg)

        def on_pull(_b):
            on_save(None)
            self._sync_pull_dialog()

        browse.connect("clicked", on_browse)
        save_b.connect("clicked", on_save)
        push_b.connect("clicked", on_push)
        pull_b.connect("clicked", on_pull)

        say(loc(self, "Sync folder: %s", "مجلد المزامنة: %s")
            % (self.sync_dir() or loc(self, "(not set)", "(مش متظبّط)")))
        # 0.9.35: this dialog is shown, not run(), so nothing handled the
        # Close response and the button did nothing.
        d.connect("response", lambda dl, _r: dl.destroy())
        d.show_all()
        return d

    def _sync_pull_dialog(self):
        bundles = self.sync_bundles()
        if not bundles:
            d = Gtk.MessageDialog(transient_for=self.win, modal=True,
                                  message_type=Gtk.MessageType.INFO,
                                  buttons=Gtk.ButtonsType.CLOSE,
                                  text=loc(self, "No settings found",
                                           "مفيش إعدادات"))
            zt_skin(d)
            d.format_secondary_text(loc(
                self,
                "There is no %s<name>.json in the sync folder yet. Push from "
                "the other machine first." % self.SYNC_PREFIX,
                "مفيش %s<name>.json في مجلد المزامنة لسه. ارفع من الجهاز "
                "التاني الأول." % self.SYNC_PREFIX))
            d.run()
            d.destroy()
            return
        d = Gtk.Dialog(title=loc(self, "Pull settings", "سحب الإعدادات"),
                       transient_for=self.win,
                       modal=True)
        zt_skin(d)
        d.set_default_size(760, 540)
        d.add_buttons(loc(self, "Cancel", "إلغاء"), Gtk.ResponseType.CANCEL,
                      loc(self, "Import selected", "انسخ المختار"),
                      Gtk.ResponseType.OK)
        # 0.9.132: margins on the content area are margins on the dialog's
        # own box, which padded the header bar and the button row with them
        # and left the bar floating inside the frame. Pad an inner box.
        outer = d.get_content_area()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        outer.pack_start(box, True, True, 0)
        head = Gtk.Label(xalign=0, wrap=True)
        head.set_size_request(700, -1)
        head.set_text(loc(
            self,
            "Pick a machine. The list below shows exactly what its settings "
            "would change here, and your current config is copied to a backup "
            "before anything is written.",
            "اختار جهاز. اللستة تحت بتوريك بالظبط إعداداته هتغيّر إيه هنا، "
            "وإعداداتك الحالية بتتحفظ في نسخة احتياطية قبل أي كتابة."))
        box.pack_start(head, False, False, 0)

        store = Gtk.ListStore(str, str, str, str, str)
        for b in bundles:
            store.append([b["host"],
                          time.strftime("%Y-%m-%d %H:%M",
                                        time.localtime(b["mtime"])),
                          b["version"],
                          str(len(self.sync_diff(b))),
                          b["path"]])
        tree = Gtk.TreeView(model=store)
        cols = (loc(self, "machine", "الجهاز"),
                loc(self, "written", "اتكتب"),
                loc(self, "version", "النسخة"),
                loc(self, "settings it would change", "الإعدادات اللي هتتغير"))
        for i, title in enumerate(cols):
            r = Gtk.CellRendererText()
            tree.append_column(Gtk.TreeViewColumn(title, r, text=i))
        tree.set_size_request(-1, 130)
        box.pack_start(tree, False, False, 0)

        pv = Gtk.TextView()
        pv.set_editable(False)
        pv.set_cursor_visible(False)
        pv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        psw = Gtk.ScrolledWindow()
        psw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        psw.add(pv)
        box.pack_start(psw, True, True, 0)

        def show_preview():
            sel = tree.get_selection().get_selected()
            if not sel[1]:
                pv.get_buffer().set_text("")
                return
            path = sel[0].get_value(sel[1], 4)
            bundle = [b for b in bundles if b["path"] == path]
            if not bundle:
                return
            rows = self.sync_diff(bundle[0])
            if not rows:
                pv.get_buffer().set_text(loc(
                    self,
                    "Nothing to change: this machine already matches.",
                    "مفيش حاجة تتغير: الجهاز ده مطابق خلاص."))
                return
            lines = []
            for k, mine, theirs in rows:
                lines.append("%s\n  here:   %s\n  theirs: %s"
                             % (k, json.dumps(mine, ensure_ascii=False),
                                json.dumps(theirs, ensure_ascii=False)))
            pv.get_buffer().set_text(loc(
                self, "%d setting(s) would change:\n\n%s",
                "%d إعداد هيتغير:\n\n%s")
                % (len(rows), "\n\n".join(lines)))

        tree.get_selection().connect("changed", lambda *a: show_preview())
        tree.get_selection().select_path(Gtk.TreePath.new_first())
        show_preview()
        # 0.9.94: run() alone left this dialog's content area blank on a
        # bare X server (no window manager): the buttons appeared, the list
        # did not, and with nothing realised the selection came back empty,
        # so "Import selected" did nothing at all. Show the content first.
        box.show_all()
        d.show_all()

        rc = d.run()
        sel = tree.get_selection().get_selected()
        path = None
        if sel[1]:
            path = sel[0].get_value(sel[1], 4)
        d.destroy()
        if rc != Gtk.ResponseType.OK or not path:
            return
        ok, msg, backup, diff = self.sync_import(path)
        res = Gtk.MessageDialog(transient_for=self.win, modal=True,
                                message_type=(Gtk.MessageType.INFO if ok
                                              else Gtk.MessageType.ERROR),
                                buttons=Gtk.ButtonsType.CLOSE,
                                text=loc(self, "Settings imported",
                                         "الإعدادات اتنسخت") if ok
                                else loc(self, "Import failed",
                                         "نسخ الإعدادات فشل"))
        zt_skin(res)
        lines = [msg]
        if ok and backup:
            lines.append("")
            lines.append(loc(self, "Previous settings kept at:",
                             "الإعدادات القديمة محفوظة في:"))
        res.format_secondary_text("\n".join(lines))
        if ok and backup:
            res.get_message_area().pack_start(Gtk.Label(label=backup,
                                                        xalign=0,
                                                        selectable=True),
                                              False, False, 0)
        # 0.9.94: same reason as the pull list above - the dialog is built
        # and then run, so the backup path packed last stayed invisible.
        res.show_all()
        res.run()
        res.destroy()

    # ---------- 0.9.32: updates ----------
    def _update_check(self, *_a):
        import threading
        url = self.conf.get("update_manifest_url", "")
        d = Gtk.MessageDialog(transient_for=self.win, modal=True,
                              message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.CLOSE,
                              text=loc(self, "Updates", "التحديثات"))
        zt_skin(d)
        d.format_secondary_text(loc(self,
                                    "Checking the update source...",
                                    "بيتحقق من مصدر التحديث..."))
        d.show_all()
        box = [None]

        def work():
            import zt_update
            try:
                man = zt_update.fetch_manifest(url)
                GLib.idle_add(done, man, None)
            except Exception as e:               # noqa: BLE001
                GLib.idle_add(done, None, str(e))

        def done(man, err):
            if not d.get_visible():
                return False
            cur = VERSION
            if err:
                why = upd_err(self, err)
                d.format_secondary_text(loc(
                    self,
                    "Cannot check for updates.\n\n%s\n\nInstalled: %s"
                    % (why, cur),
                    "مش قادر يتحقق من التحديثات.\n\n%s\n\nالمثبّت: %s"
                    % (why, cur)))
                localize_dialog(d)
                return False
            import zt_update
            newer = zt_update.is_newer(man["version"], cur)
            if newer:
                verdict = loc(self, "A new version is ready to install.",
                              "فيه نسخة جديدة جاهزة للتركيب.")
            elif man["version"] == cur:
                verdict = loc(self,
                              "This is the latest version. "
                              "Nothing is downloaded.",
                              "دي آخر نسخة، ومفيش حاجة اتحمّلت.")
            else:
                verdict = loc(self,
                              "The source offers %s, which is older than %s. "
                              "The updater never downgrades, so nothing will "
                              "be installed." % (man["version"], cur),
                              "المصدر عنده %s، وده أقدم من %s. المحدّث "
                              "مبيرجعش لورا، فمفيش حاجة هتتركب."
                              % (man["version"], cur))
            d.format_secondary_text(loc(
                self,
                "Installed: %s\nAvailable: %s\nsha256: %s\n\n%s"
                % (cur, man["version"], man["sha256"][:16] + "...", verdict),
                "المثبّت: %s\nالمتاح: %s\nsha256: %s\n\n%s"
                % (cur, man["version"], man["sha256"][:16] + "...", verdict)))
            if newer:
                d.add_button(loc(self, "Update now", "حدّث دلوقتي"),
                             Gtk.ResponseType.OK)
            localize_dialog(d)
            box[0] = man
            return False

        threading.Thread(target=work, daemon=True).start()
        resp = d.run()
        d.destroy()
        if resp == Gtk.ResponseType.OK and box[0]:
            self._update_install(box[0])

    def _handoff_dialog(self, title, body, command, hint, fallback):
        """Long text needs a real dialog: margins, wrapped labels bounded to
        a readable width, and a command field that scrolls instead of
        stretching the window."""
        d = Gtk.Dialog(title=title, transient_for=self.win, modal=True)
        zt_skin(d)
        d.set_resizable(True)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for side in ("start", "end"):
            getattr(box, "set_margin_" + side)(16)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        d.get_content_area().pack_start(box, True, True, 0)

        def para(text):
            lab = Gtk.Label(xalign=0)
            lab.set_line_wrap(True)
            lab.set_max_width_chars(72)
            lab.set_size_request(560, -1)
            lab.set_text(text)
            return lab

        box.pack_start(para(body), False, False, 0)

        def cmd_field(text):
            tv = Gtk.TextView()
            tv.set_editable(False)
            tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            tv.get_buffer().set_text(text)
            tv.set_left_margin(8)
            tv.set_right_margin(8)
            tv.set_top_margin(6)
            tv.set_bottom_margin(6)
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sw.set_size_request(560, 58)
            sw.add(tv)
            return sw

        box.pack_start(cmd_field(command), False, False, 0)
        box.pack_start(para(hint), False, False, 0)
        box.pack_start(cmd_field(fallback), False, False, 0)
        d.show_all()
        d.run()
        d.destroy()

    def _update_install(self, man):
        import threading
        d = Gtk.MessageDialog(transient_for=self.win, modal=True,
                              message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.CLOSE,
                              text=loc(self, "Updating to %s",
                                       "بيتحدّث لـ %s") % man["version"])
        zt_skin(d)
        d.format_secondary_text(loc(
            self, "Downloading and checking the package...",
            "بينزّل الحزمة وبيتحقق منها..."))
        d.show_all()

        def work():
            import zt_update
            try:
                path = zt_update.download(man)
                version = zt_update.verify(man, path)
                GLib.idle_add(stage, loc(
                    self, "Package %s verified. Installing...",
                    "الحزمة %s اتأكدت. بيتركّب...") % version, path)
            except Exception as e:               # noqa: BLE001
                GLib.idle_add(fail, str(e))

        def stage(msg, path):
            if not d.get_visible():
                return False
            d.format_secondary_text(msg)
            threading.Thread(target=do_install, args=(path,),
                             daemon=True).start()
            return False

        def do_install(path):
            import zt_update
            ok, msg, needs_cmd, cmd = zt_update.install(path)
            GLib.idle_add(result, ok, msg, needs_cmd, cmd, path)

        def result(ok, msg, needs_cmd, cmd, path):
            if not d.get_visible():
                return False
            if ok:
                d.format_secondary_text(loc(
                    self,
                    "Updated from %s to %s.\n\nRestart zterminal to run the "
                    "new version: this window is still the old one.",
                    "اتحدّث من %s لـ %s.\n\nاقفل zterminal وافتحه من جديد عشان "
                    "تشتغل النسخة الجديدة: الشباك ده لسه النسخة القديمة.")
                    % (VERSION, man["version"]))
                return False
            import zt_update as _zu
            why = msg or "installing needs an administrator password"
            the_cmd = cmd if needs_cmd and cmd else _zu.manual_command(path)
            d.destroy()
            # a few reasons come straight out of zt_update; the ones a user
            # can meet get an Arabic line, anything else stays as it came.
            WHY_AR = {
                "no administrator helper on this system":
                    "مفيش مساعد إداري على الجهاز ده",
                "installing needs an administrator password":
                    "التركيب محتاج كلمة سر المدير",
            }
            self._handoff_dialog(
                loc(self, "Updating to %s", "بيتحدّث لـ %s") % man["version"],
                loc(self,
                    "The package is downloaded and checked, and the sha256 "
                    "matches. It waits on one command from you.\n\nWhy it "
                    "did not install by itself: %s\n\nRun this in a "
                    "terminal, then reopen zterminal:",
                    "الحزمة اتنزّلت واتأكدت، والـsha256 مطابق. فاضل أمر واحد "
                    "منك.\n\nليه ماركّبتش لوحدها: %s\n\nنفّذ الأمر ده في "
                    "طرفية، وبعدين افتح zterminal من جديد:")
                % WHY_AR.get(why, why),
                the_cmd,
                loc(self,
                    "The file stays at %s, so the command keeps working "
                    "later.\n\nIf apt-get says a dependency is missing or "
                    "refuses the file, run this instead:",
                    "الملف باقي في %s، فالأمر هيفضل شغال بعد كده.\n\nلو "
                    "apt-get قال إن فيه اعتمادية ناقصة أو رفض الملف، نفّذ ده "
                    "بدلًا منه:") % path,
                _zu.fallback_command(path))
            return False

        def fail(msg):
            if d.get_visible():
                d.format_secondary_text(loc(
                    self,
                    "Update stopped before anything was installed.\n\n%s",
                    "التحديث وقف قبل ما يتركّب أي حاجة.\n\n%s") % msg)
            return False

        threading.Thread(target=work, daemon=True).start()
        d.run()
        d.destroy()

    def _hotkey_stop(self):
        hk = getattr(self, "hotkey", None)
        if hk is not None:
            try:
                hk.stop()
            except Exception:
                pass
            self.hotkey = None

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
            self.fmbody.queue_resize()
        else:
            self.fmbody.remove(self.filepanel2)
            self.filepanel.peer = None
            self.filepanel2.destroy()
            self.filepanel2 = None

    def _palette(self, *_a):
        """0.9.29: the command palette."""
        d = CommandPalette(self)
        d.run()
        d.destroy()

    def palette_run(self, what, payload):
        """Run one palette entry: a Gio action, a snippet or a profile."""
        try:
            if what == "command":
                # 0.9.291: an entry whose context is missing (no tab, no
                # session) says so in the palette instead of raising out of
                # the click handler and leaving the user with nothing.
                try:
                    self.activate_action(payload, None)
                except Exception as exc:                # noqa: BLE001
                    log_crash_line("palette command %r failed: %s"
                                   % (payload, exc))
            elif what == "snippet":
                page = self.current_page()
                leaf = page.focused_leaf() if isinstance(page, TermPage) else None
                if leaf is not None:
                    leaf.term.feed_child(payload.rstrip("\n").encode("utf-8"))
            elif what == "profile":
                # 0.9.51: same one-shot language setup as a profile tab
                try:
                    sync_remote_language(
                        payload,
                        "ar" if getattr(self, "conf", {}).get("language", "en") == "ar" else "en")
                except Exception:
                    pass
                _miss = profile_tool_missing(payload)
                if _miss:
                    self.new_tab(note_argv(
                        loc(self, _miss[0], _miss[1]),
                        loc(self, "press Enter to close this tab",
                            "اضغط Enter عشان تقفل التبويب")))
                else:
                    self.new_tab(["/bin/sh", "-c", build_conn_command(payload)])
        except Exception as e:
            log_crash_line("palette entry failed: %r" % (e,))

    def head_text(self, text):
        """0.9.173: the header's one line of text (empty when idle)."""
        lbl = getattr(self, "hb_title", None)
        if lbl is not None:
            try:
                lbl.set_text(text or "")
            except Exception:
                pass

    def flash(self, msg, seconds=2.5, detail=None):
        """Transient header-bar notice: copy/paste confirmations and small
        warnings - visible, never a modal, never silent.

        0.9.173: the header's text area is narrow, so a long value is cut
        short on screen and kept whole in the tooltip."""
        try:
            self.head_text(msg)
            lbl = getattr(self, "hb_title", None)
            if lbl is not None:
                try:
                    lbl.set_tooltip_text(detail or msg or None)
                except Exception:
                    pass
            GLib.timeout_add(int(seconds * 1000), self._flash_off, msg)
        except Exception as e:
            log_crash_line("flash failed: %r" % (e,))

    def _flash_off(self, msg):
        try:
            lbl = getattr(self, "hb_title", None)
            if lbl is not None and lbl.get_text() == msg:
                lbl.set_text("")
        except Exception as e:
            log_crash_line("flash_off failed: %r" % (e,))
        return False

    def _accel(self, a, p):
        n = a.get_name()
        if n == "palette":
            self._palette()
            return
        if n == "find-files":
            # 0.9.33: opens the file-list find bar whichever pane has focus.
            # Ctrl+F still works while the file list itself has focus.
            self.fmbody.set_visible(True)
            try:
                self.fmbody.show_all()
            except Exception:
                pass
            if not self.filepanel.find_bar.get_visible():
                self.filepanel._find_toggle()
            else:
                self.filepanel.find_name.grab_focus()
            return
        if n == "search":
            if self.searchbar.get_visible():
                self.searchbar.close()
            else:
                self.searchbar.set_visible(True)
                self.searchbar.entry.grab_focus()
        elif n == "files":
            self.fmbody.set_visible(not self.fmbody.get_visible())
        elif n == "jump":
            self._jump_anywhere()
        elif n == "keys":
            self.keysrow.set_visible(not self.keysrow.get_visible())
        elif n == "text-input":
            if self.textbar.get_visible():
                self.textbar.set_no_show_all(True)
                self.textbar.hide()
            else:
                self.textbar.set_no_show_all(False)
                self.textbar.show_all()
                self.textbar.entry.grab_focus()
        elif n == "new-tab": self.new_tab()
        elif n == "split-h": self.split(Gtk.Orientation.HORIZONTAL)
        elif n == "split-v": self.split(Gtk.Orientation.VERTICAL)
        elif n == "close-tab": self.close_pane()
        elif n == "duplicate-tab": self.duplicate_tab()
        elif n == "zoom-in": self.zoom(1)
        elif n == "zoom-out": self.zoom(-1)
        elif n == "zoom-reset": self.zoom(0)
        elif n == "ssh-profiles": self._ssh(None, None)
        elif n == "focus-left": self.focus_pane("left")
        elif n == "focus-right": self.focus_pane("right")
        elif n == "focus-up": self.focus_pane("up")
        elif n == "focus-down": self.focus_pane("down")
        elif n == "toggle-tabs": self.toggle_tabs()

    def focus_pane(self, direction):
        """0.9.39: move keyboard focus to the pane in that direction, so
        panes can be driven without a mouse (Tabby behaves this way)."""
        p = self.current_page()
        if isinstance(p, TermPage):
            return p.focus_direction(direction)
        return False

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
            self.head_text(
                t(self, "chord: press the second key (Esc cancels)") if on else "")
        except Exception:
            pass

    @staticmethod
    def _key_alternatives(keyval, keycode):
        """Every keysym this physical key makes in any keyboard group, so a
        chord works while an Arabic (or any non-Latin) layout is active."""
        alts = [keyval]
        try:
            ok, _keys, kvs = Gdk.Keymap.get_for_display(
                Gdk.Display.get_default()).get_entries_for_keycode(keycode)
            if ok:
                alts += [Gdk.keyval_to_lower(k) for k in kvs if k]
        except Exception:
            pass
        return alts

    def _chord_key(self, _c, keyval, _kc, state):
        """Capture-phase handler: a configured prefix chord arms the next
        key; the second key runs a CHORD_TABLE action. Returns True when
        the event was consumed so the terminal never sees it."""
        pref = (self.conf.get("chord_prefix") or "").strip()
        if not pref:
            self._chord_pending = False
            return False
        if getattr(self, "_chord_pending", False):
            if keyval in MOD_KEYVALS:
                return False                      # Shift on its way to the key
            self._chord_pending = False
            self._chord_hint(False)
            if keyval == Gdk.KEY_Escape:
                return True
            name = None
            for kv in self._key_alternatives(keyval, _kc):
                name = CHORD_TABLE.get(Gdk.keyval_name(kv) or "")
                if name:
                    break
            if name:
                self.activate_action(name, None)
            return True
        pkey, pmods = Gtk.accelerator_parse(pref)
        if pkey and pkey in self._key_alternatives(keyval, _kc) and \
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
                # 0.9.309: the manual's keycap next to "search all commands"
                # says Ctrl K, and nothing was bound to it. The palette is the
                # thing that searches every command, so Ctrl K opens it.
                if (name == "palette"
                        and accstr.strip() == DEFAULT_SHORTCUTS["palette"]):
                    accels.append("<Ctrl>k")
                self.set_accels_for_action("app." + name, accels)

    def _root_tab(self, *_a):
        """ZS-26: a root shell via real sudo -i in its own labelled tab.
        0.9.37: the launcher no longer depends on the configured login
        shell being zeroshell - with shell=bash the button quietly built
        plain `sudo -i` and root landed on bash. And when zeroshell is
        not installed the tab SAYS so instead of silently showing bash."""
        cands = []
        sh = pick_shell(self.conf)
        if "zeroshell" in os.path.basename(sh):
            cands.append(os.path.join(os.path.dirname(sh), "zeroshell"))
        cands.append("/usr/lib/zeroshell/zeroshell")
        launcher = None
        for c in cands:
            if os.access(c, os.X_OK):
                launcher = c
                break
        if launcher is not None:
            # 0.9.48: sudo -i resets the environment and uses
            # /root as HOME, so the language has to be handed over
            # explicitly or root falls back to Arabic whatever the
            # interface says.
            zl = "ar" if self.conf.get("language", "en") == "ar" else "en"
            # 0.9.49: write root's own language file as well - zeroshell
            # reads that file before any variable - and keep the variable
            # for a build that ignores the file. sudo -i keeps the login
            # environment and the caller's terminal; only the wrapper runs
            # in between, and it execs the launcher.
            # 0.9.57: hand the session bus through sudo -i (it resets the
            # environment), and keep the tab open with a message when the
            # root shell cannot start at all, instead of closing it.
            import shlex
            env_bits = []
            for _n in ("DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
                _v = os.environ.get(_n) or ""
                if _v:
                    env_bits.append("export %s=%s" % (_n, shlex.quote(_v)))
            inner = ("mkdir -p /root/.config/zeroshell; "
                     "printf %%s %s > /root/.config/zeroshell/language; "
                     "export ZS_LANG=%s%s; exec %s"
                     % (zl, zl,
                        ("; " + "; ".join(env_bits)) if env_bits else "",
                        launcher))
            self.new_tab(["/bin/sh", "-c",
                          "sudo -i /bin/sh -c %s || { printf '\nzterminal: "
                          "the root shell did not start (the message above "
                          "says why). This tab stays open so you can read "
                          "it.\n'; exec /bin/sh; }" % shlex.quote(inner)])
            title = "root (zeroshell)"
        else:
            self.new_tab(["/bin/sh", "-c",
                          "echo 'zterminal: zeroshell was not found at "
                          "/usr/lib/zeroshell/zeroshell, so this is a plain "
                          "root shell. Install zeroshell and the root tab "
                          "will use it.'; sudo -i || { printf '\n"
                          "zterminal: sudo did not start a root shell (the "
                          "message above says why). This tab stays open so "
                          "you can read it.\n'; exec /bin/sh; }"])
            title = "root (sudo -i, no zeroshell)"
        page = self.nb.get_nth_page(self.nb.get_n_pages() - 1)
        if page is not None:
            # 0.9.73: a root tab is a session with its own HOME, so the shell
            # settings dialog has to write inside it as well
            for _lf in (page.leaves() if hasattr(page, "leaves") else []):
                _lf.session_kind = "root"
            lbl = Gtk.Label(label=title)
            self.nb.set_tab_label(page, lbl)
            lbl.show()

    def duplicate_tab(self):
        """0.9.178: Ctrl+Shift+D gives you the tab you are in a second time,
        same command and same pane count, so a duplicate is one keystroke and
        never a retyped command."""
        p = self.current_page()
        argv = None
        panes = 1
        if isinstance(p, TermPage):
            try:
                leaves = p.leaves()
                panes = max(1, len(leaves))
                argv = getattr(leaves[0], "argv", None)
            except Exception:
                argv = None
                panes = 1
        self.new_tab(argv)
        for _i in range(panes - 1):
            try:
                page = self.current_page()
                if page is None:
                    break
                page.split(Gtk.Orientation.HORIZONTAL)
            except Exception:
                break
    def new_tab(self, argv=None, rec=False, profile=None):
        page = TermPage(self, argv)
        n = self.nb.get_n_pages() + 1
        # 0.9.195: a tab opened from a named shell profile says which profile
        # it is, instead of a bare number.
        lbl = Gtk.Label(label=profile or tab_title(self, n))
        if rec:
            # 0.9.127: a recorded tab has to say so from the tab strip, not
            # only in a status line that scrolls away
            lbl.set_text(tab_title(self, n) + " \u25cf")
            lbl.set_tooltip_text(loc(self, "This tab is being recorded",
                                     "التبويب ده بيتسجل"))
        self.nb.append_page(page, lbl)
        # show BEFORE switching: set_current_page on a not-yet-shown page
        # is a silent no-op in GTK3 (tabs used to stay in the background)
        self.nb.show_all()
        self.nb.set_current_page(self.nb.get_n_pages() - 1)
        page.root_leaf.term.grab_focus()

    def new_tab_profile(self, name):
        # 0.9.195: one tab per named shell profile. shlex keeps "bash --norc"
        # together, and a missing or empty profile falls back to the normal
        # shell instead of opening an empty pane.
        profs = self.conf.get("shell_profiles") or []
        p = next((x for x in profs if x.get("name") == name), None)
        if not p:
            self.new_tab()
            return
        try:
            argv = shlex.split(p.get("command") or "")
        except ValueError:
            argv = []
        if not argv:
            self.new_tab()
            return
        self.new_tab(argv=argv, profile=name)

    def close_tab(self):
        i = self.nb.get_current_page()
        if self.nb.get_n_pages() > 1:
            self.nb.remove_page(i)
        else:
            self.win.destroy()

    def _ask_close_last_tab(self, leaf):
        """0.9.178: the shell in the only tab ended by itself. Ask before the
        window goes with it."""
        try:
            d = Gtk.MessageDialog(
                transient_for=self.win, modal=True,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE,
                text=t(self, "The shell exited. Close zterminal?"))
            d.format_secondary_text(t(self, "This was the last tab. Cancel keeps it open, and Enter starts a new shell in it."))
            zt_skin(d)   # 0.9.179: the app's own dark shell, not the desktop frame
            d.add_button(t(self, "Cancel"), Gtk.ResponseType.CANCEL)
            d.add_button(t(self, "Close zterminal"), Gtk.ResponseType.YES)
            d.set_default_response(Gtk.ResponseType.CANCEL)
            r = d.run()
            d.destroy()
        except Exception as e:
            log_crash_line("last tab dialog failed: %r" % (e,))
            r = Gtk.ResponseType.YES
        if r == Gtk.ResponseType.YES:
            self.close_leaf(leaf)
            return False
        try:
            leaf.term.feed(("\r\n[shell exited - press Enter to start a new "
                            "shell, or Ctrl+Shift+W to close this tab]\r\n"
                            ).encode())
        except Exception:
            pass
        return False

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

    def zmodem_send_dialog(self):
        """0.9.169: send a file out of the focused pane over ZMODEM.

        The far side runs rz (or any ZMODEM receiver); the engine speaks first
        with ZRQINIT and the receiver answers, which is how rz behaves.
        """
        page = self.current_page()
        if not isinstance(page, TermPage):
            return
        leaf = page.focused_leaf()
        if leaf is None or getattr(leaf, "_tap", None) is None:
            return
        if getattr(leaf._tap, "zmodem_active", False):
            return
        chooser = Gtk.FileChooserDialog(
            title=t(self, "Send a file with ZMODEM..."),
            transient_for=self.win, action=Gtk.FileChooserAction.OPEN)
        zt_skin(chooser)  # 0.9.253: every dialog takes the guard
        chooser.add_button(t(self, "Cancel"), Gtk.ResponseType.CANCEL)
        chooser.add_button(t(self, "Send"), Gtk.ResponseType.OK)
        path = None
        if chooser.run() == Gtk.ResponseType.OK:
            path = chooser.get_filename()
        chooser.destroy()
        if path:
            leaf._tap._zmodem_send_file(path)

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
                    node = page.serialize()
                except Exception:
                    continue
                # 0.9.117: the tab colour travels with the tab, so a session
                # that comes back looks like the one that was closed
                lbl = self.nb.get_tab_label(page)
                col = getattr(lbl, "_zt_color", "") if lbl is not None else ""
                tabs.append({"tree": node, "color": col or ""})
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
        pending = []

        def build(page, leaf, node):
            if node[0] != "split":
                return
            page.split(Gtk.Orientation.HORIZONTAL if node[1] == "h" else Gtk.Orientation.VERTICAL, leaf=leaf)
            paned = getattr(leaf, "last_paned", None)
            if paned is None:
                return
            if node[2]:
                pending.append((paned, node[2], node[1] == "h"))
            c1, c2 = paned.get_child1(), paned.get_child2()
            if isinstance(c1, TermLeaf): build(page, c1, node[3])
            if isinstance(c2, TermLeaf): build(page, c2, node[4])
        TermLeaf.DEFER_SPAWN = True
        try:
            for ent in tabs:
                node = ent.get("tree") if isinstance(ent, dict) else ent
                col = (ent.get("color") or "") if isinstance(ent, dict) else ""
                if not node:
                    continue
                self.new_tab()
                page = self.current_page()
                build(page, page.root_leaf, node)
                if col:
                    try:
                        self._apply_tab_color(page, col)
                    except Exception:
                        pass
        finally:
            TermLeaf.DEFER_SPAWN = False
        _paned_apply_later(pending, self)
        return True

    def _profile_action_id(self, name):
        """0.9.196: a stable, action-name-safe id for one shell profile."""
        import hashlib
        return "prof-" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:12]

    def _append_profile_menu(self, menu):
        """0.9.196: "New tab with profile" rows, one parameterless action each.

        Both menu builders call this, so a rebuilt menu keeps the submenu.
        """
        profs = self.conf.get("shell_profiles") or []
        if not profs:
            return
        pm = Gio.Menu()
        for p in profs:
            name = p.get("name") or "?"
            aid = self._profile_action_id(name)
            if self.lookup_action(aid) is None:
                act = Gio.SimpleAction.new(aid, None)
                act.connect("activate",
                            lambda _a, _p, n=name: self.new_tab_profile(n))
                self.add_action(act)
            pm.append(name, "app." + aid)
        menu.append_submenu(t(self, "New tab with profile"), pm)

    def _fill_app_menu(self, menu):
        """0.9.76: the app menu in one place, so a language switch can rebuild it."""
        themes = Gio.Menu()
        for key, pal in PALETTES.items():
            themes.append(pal["label"], "app.theme::" + key)
        menu.append_submenu(t(self, "Themes"), themes)
        menu.append(t(self, "SSH profiles"), "app.ssh")
        self._append_profile_menu(menu)
        menu.append(t(self, "VMs"), "app.vms")
        menu.append(t(self, "File manager (F4)"), "app.files")
        self._fill_workspaces_menu(menu)
        menu.append(t(self, "Text input bar (F7)"), "app.text-input")
        menu.append(t(self, "Rename tab..."), "app.rename-tab")
        menu.append(t(self, "Tab color..."), "app.tab-color")
        menu.append(t(self, "Record this tab..."), "app.rec-tab")
        menu.append(self._cos_label(), "app.copy-on-select")
        menu.append(self._freeze_label(), "app.freeze-log")
        menu.append(self._sleep_label(), "app.sleep-inhibit")
        menu.append(t(self, "Shell settings"), "app.shell-settings")
        menu.append(t(self, "Send a file with ZMODEM..."), "app.zmodem-send")
        menu.append(t(self, "Guide AR"), "app.guide-ar")
        menu.append(t(self, "Guide EN"), "app.guide-en")
        menu.append(t(self, "Sessions, snippets, output..."), "app.workspace")
        menu.append(t(self, "Secrets vault"), "app.secrets")
        menu.append(tr(self, "settings"), "app.settings")
        menu.append(tr(self, "runbooks"), "app.runbooks")
        menu.append(t(self, "Quake hotkey..."), "app.hotkey-status")
        menu.append(t(self, "Check for updates..."), "app.update-check")
        menu.append(t(self, "Settings sync..."), "app.sync")
        menu.append(t(self, "Startup (start with the session)..."),
                    "app.startup-toggle")
        menu.append(tr(self, "about"), "app.about")

    def _fill_workspaces_menu(self, menu):
        """0.9.95: the saved tab groups as plain menu rows. A submenu was tried
        first and its hover state drew an empty white row on this GTK theme, so
        every workspace is one click here instead."""
        try:
            saved = ZW.list_named_sessions(self.conf_base())
        except Exception:
            saved = []
        for name, n in saved:
            menu.append(t(self, "Open workspace: ") + "%s  (%d)" % (name, n),
                        "app.ws-open::" + name)
        menu.append(t(self, "Save current tabs as workspace..."), "app.ws-save")
        menu.append(t(self, "Manage workspaces..."), "app.workspace")

    def _ws_save(self, *a):
        """Save every open tab (layout, titles, each pane's folder) under a
        name. Same store as the Sessions dialog, so both see one list."""
        d = Gtk.Dialog(title=t(self, "Save current tabs as workspace..."),
                       transient_for=self.win, modal=True)
        zt_skin(d)
        d.add_buttons(t(self, "Cancel"), Gtk.ResponseType.CANCEL,
                      t(self, "Save"), Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(6)
        box.set_margin_start(12); box.set_margin_end(12)
        box.set_margin_top(8); box.set_margin_bottom(8)
        e = Gtk.Entry()
        e.set_placeholder_text(t(self, "Workspace name"))
        e.set_activates_default(True)
        box.add(e)
        try:
            d.set_default_response(Gtk.ResponseType.OK)
        except Exception:
            pass
        d.show_all()
        r = d.run()
        name = e.get_text().strip()
        d.destroy()
        if r != Gtk.ResponseType.OK or not name:
            return
        try:
            self.save_named(name)
        except Exception as ex:
            self._ws_note(t(self, "Could not save the workspace: ") + str(ex))
            return
        self._ws_note("%s: %d" % (t(self, "Workspace saved"), self.nb.get_n_pages()))
        try:
            gb = getattr(self, "_menu_button", None)
            if gb is not None:
                fresh = Gio.Menu(); self._fill_app_menu(fresh)
                gb.set_menu_model(fresh)
        except Exception:
            pass

    def _ws_open(self, name):
        try:
            n = self.open_named(name)
        except Exception as ex:
            self._ws_note(t(self, "Could not open the workspace: ") + str(ex))
            return
        if n:
            self._ws_note("%s: %d" % (t(self, "Workspace opened"), n))

    def _cos_label(self):
        return "%s: %s" % (t(self, "Copy on select"),
                           t(self, "on") if self.conf.get("copy_on_select")
                           else t(self, "off"))

    def _toggle_copy_on_select(self, action, param):
        new = not bool(self.conf.get("copy_on_select"))
        self.conf["copy_on_select"] = new
        save_conf(self.conf)
        try:
            self._rebuild_menu()
        except Exception:
            pass
        self._ws_note(self._cos_label())

    # 0.9.98: Tabby's tab colour. The colour is painted on the tab label only,
    # so the terminal text keeps its own palette.
    TAB_COLORS = [("Default", ""), ("Red", "#e06c75"), ("Green", "#98c379"),
                  ("Yellow", "#e5c07b"), ("Blue", "#61afef"),
                  ("Purple", "#c678dd"), ("Orange", "#d19a66"),
                  ("Grey", "#8b9299")]

    def _tab_mark(self, page, on):
        """0.9.101: a dot on the tab that rang the bell while you were
        elsewhere. A colour the tab already carries is kept."""
        lbl = self.nb.get_tab_label(page)
        if lbl is None or not hasattr(lbl, "get_text"):
            return
        try:
            base = getattr(lbl, "_zt_base_title", None)
            if base is None:
                base = (lbl.get_text() or "").replace("\u25cf ", "", 1)
                lbl._zt_base_title = base
            col = getattr(lbl, "_zt_color", "") or ""
            if not col:
                for a in (lbl.get_attributes() or []):
                    if a.type == Pango.AttrType.FOREGROUND:
                        col = "#%02x%02x%02x" % (
                            a.red >> 8, a.green >> 8, a.blue >> 8)
                        break
                lbl._zt_color = col
            txt = ("\u25cf " + base) if on else base
            if col:
                lbl.set_markup('<span foreground="%s">%s</span>'
                               % (col, GLib.markup_escape_text(txt)))
            else:
                lbl.set_text(txt)
        except Exception:
            pass

    def _leaf_bell(self, leaf):
        nb = self.nb
        cur = nb.get_current_page()
        for i in range(nb.get_n_pages()):
            page = nb.get_nth_page(i)
            try:
                leaves = page.leaves()
            except Exception:
                leaves = []
            if leaf in leaves:
                if i != cur:
                    self._tab_mark(page, True)
                return

    def _on_switch_page(self, nb, page, idx):
        self._tab_mark(page, False)

    def _apply_tab_color(self, page, col):
        """0.9.99: the tab label is a Gtk.Label, so the colour goes on as markup.
        A CSS provider on the label lost to the notebook's own tab rule, which
        is why 0.9.98 painted nothing."""
        lbl = self.nb.get_tab_label(page)
        if lbl is None:
            return
        try:
            base = getattr(lbl, "_zt_base_title", None)
            if base is None:
                base = self.nb.get_tab_label_text(page) or ""
                lbl._zt_base_title = base
            lbl._zt_color = col or ""
            if col:
                lbl.set_markup('<span foreground="%s">%s</span>'
                               % (col, GLib.markup_escape_text(base)))
            else:
                lbl.set_text(base)
        except Exception:
            pass

    def _sleep_recheck(self):
        inh = getattr(self, "_inhibitor", None)
        if inh is not None and not inh.is_active():
            self._sleep_err = "systemd-inhibit exited"
        return False

    def _sleep_label(self):
        inh = getattr(self, "_inhibitor", None)
        err = getattr(self, "_sleep_err", "")
        if inh is not None and inh.is_active():
            state = loc(self, "on", "شغال")
        elif err:
            state = "%s (%s)" % (loc(self, "unavailable", "مش متاح"), err)
        else:
            state = loc(self, "off", "واقف")
        return "%s: %s" % (t(self, "Keep the machine awake"), state)

    def _toggle_sleep(self, action, param):
        inh = getattr(self, "_inhibitor", None)
        if inh is None:
            inh = self._inhibitor = SleepInhibitor()
        if inh.is_active():
            inh.stop()
            self._sleep_err = ""
        else:
            ok, err = inh.start()
            self._sleep_err = "" if ok else err
            if ok:
                # a holder that dies right away (no systemd on this machine)
                # must not leave the menu claiming the machine is held
                try:
                    GLib.timeout_add(700, self._sleep_recheck)
                except Exception:
                    pass
            if not ok:
                try:
                    self.win.set_title("zterminal - " + err)
                except Exception:
                    pass

    def _freeze_label(self):
        return "%s: %s" % (t(self, "Freeze log"),
                           t(self, "on") if self.conf.get("freeze_watchdog", True)
                           else t(self, "off"))

    def _toggle_freeze_log(self, action, param):
        global FREEZE_WD
        new = not bool(self.conf.get("freeze_watchdog", True))
        self.conf["freeze_watchdog"] = new
        save_conf(self.conf)
        try:
            if new:
                if FREEZE_WD is None:
                    FREEZE_WD = FreezeWatchdog(CONF_DIR)
                FREEZE_WD.start()
            elif FREEZE_WD is not None:
                FREEZE_WD.stop()
        except Exception:
            pass
        try:
            self._rebuild_menu()
        except Exception:
            pass
        self._ws_note(self._freeze_label())

    def _tab_color(self, *a):
        i = self.nb.get_current_page()
        if i < 0:
            return
        page = self.nb.get_nth_page(i)
        d = Gtk.Dialog(title=t(self, "Tab color"), transient_for=self.win,
                       modal=True)
        zt_skin(d)
        d.add_buttons(t(self, "Cancel"), Gtk.ResponseType.CANCEL)
        box = d.get_content_area()
        box.set_spacing(6)
        box.set_margin_start(12); box.set_margin_end(12)
        box.set_margin_top(8); box.set_margin_bottom(8)
        grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        pick = []

        def _choose(col):
            pick.append(col)
            d.response(Gtk.ResponseType.OK)
        for n, (name, col) in enumerate(self.TAB_COLORS):
            b = Gtk.Button(label=t(self, name.lower()))
            b.connect("clicked", lambda w, c=col: _choose(c))
            grid.attach(b, n % 4, n // 4, 1, 1)
        box.add(grid)
        d.show_all()
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.OK or not pick:
            return
        self._apply_tab_color(page, pick[0])

    def _rec_tab(self, *a):
        """0.9.125: open a tab whose shell runs under script(1), so everything
        typed and printed in it is written to a file as it happens. The file is
        a plain typescript, so it opens in any editor and in `less`.

        Deliberately a separate tab: the recording is done by wrapping the
        shell, which cannot be switched on inside a shell that is already
        running."""
        try:
            d = os.path.expanduser("~/zterminal-sessions")
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, time.strftime("session-%Y%m%d-%H%M%S.log"))
            # the recorded shell is the app's own shell, rcfile included, so
            # the tab keeps zterminal's prompt and aliases instead of falling
            # back to a bare sh
            sh = pick_shell(self.conf)
            if sh.endswith("bash") and os.path.exists(BASHRC):
                inner = [sh, "--rcfile", BASHRC]
            else:
                inner = [sh]
            self.new_tab(["script", "-q", "-f", path, "-c", " ".join(inner)],
                         rec=True)
            say_t(self, loc(self, "Recording this tab to %s",
                            "التسجيل شغال، وبيكتب في %s") % path)
        except Exception as e:
            say_t(self, loc(self, "Recording did not start: %s",
                            "التسجيل مبدأش: %s") % e)

    def _rename_tab(self, *a):
        i = self.nb.get_current_page()
        if i < 0:
            return
        page = self.nb.get_nth_page(i)
        cur = self.nb.get_tab_label_text(page) or ""
        d = Gtk.Dialog(title=t(self, "Rename tab"), transient_for=self.win,
                       modal=True)
        zt_skin(d)
        d.add_buttons(t(self, "Cancel"), Gtk.ResponseType.CANCEL,
                      t(self, "Save"), Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(6)
        box.set_margin_start(12); box.set_margin_end(12)
        box.set_margin_top(8); box.set_margin_bottom(8)
        e = Gtk.Entry(); e.set_text(cur); e.set_activates_default(True)
        box.add(e)
        try:
            d.set_default_response(Gtk.ResponseType.OK)
        except Exception:
            pass
        d.show_all()
        r = d.run()
        name = e.get_text().strip()
        d.destroy()
        if r == Gtk.ResponseType.OK and name:
            try:
                lbl = self.nb.get_tab_label(page)
                if lbl is not None and hasattr(lbl, "_zt_base_title"):
                    del lbl._zt_base_title
                self.nb.set_tab_label_text(page, name)
            except Exception:
                pass

    def _ws_note(self, msg):
        """One line of feedback in its own slot of the foot line, so the brand
        and the version stay on screen the whole time."""
        lbl = getattr(self, "note_lbl", None)
        if lbl is None:
            return
        try:
            lbl.set_text(msg)
        except Exception:
            return
        def _back():
            try:
                lbl.set_text("")
            except Exception:
                pass
            return False
        GLib.timeout_add(4000, _back)

    def _lang_tip(self):
        if self.conf.get("language", "en") == "ar":
            return "اللغة: اضغط للتبديل بين العربي والإنجليزي"
        return "Language: click to switch Arabic/English"

    def retranslate_ui(self):
        """0.9.76: re-label the chrome in the current interface language.

        Only chrome: the panes keep their own content, and the tabs are named by
        the shell they run, so nothing there is translated.
        """
        try:
            self.win.set_title("zterminal")
            if getattr(self, "rec_btn", None) is not None:
                self.rec_btn.set_label(tr(self, "record"))
                self.rec_btn.set_tooltip_text(
                    _tt(self.rec_btn, t(self, "Zeyad Runbook")))
            if getattr(self, "lang_btn", None) is not None:
                self.lang_btn.set_label(
                    "AR" if self.conf.get("language", "en") == "ar" else "EN")
                self.lang_btn.set_tooltip_text(self._lang_tip())
            if getattr(self, "theme_btn", None) is not None:
                cur = PALETTES.get(self.conf.get("color_scheme")) or {}
                self.theme_btn.set_label(cur.get("label") or t(self, "Theme"))
            gb = getattr(self, "_menu_button", None)
            if gb is not None:
                fresh = Gio.Menu()
                self._fill_app_menu(fresh)
                gb.set_menu_model(fresh)
            # 0.9.77: the tabs are set when a tab is created, so a live switch
            # left them in the old language. tab_title() knows both forms.
            for _i in range(self.nb.get_n_pages()):
                _page = self.nb.get_nth_page(_i)
                _lbl = self.nb.get_tab_label(_page)
                if isinstance(_lbl, Gtk.Label):
                    _lbl.set_text(tab_title(self, _i + 1))
            for _fp in (getattr(self, "filepanel", None),
                        getattr(self, "filepanel2", None)):
                if _fp is not None:
                    _fp.retranslate()
            if getattr(self, "textbar", None) is not None:
                self.textbar.retranslate()
            if self.conf.get("language", "en") == "ar":
                localize(self, self.win)
        except Exception:
            log_crash_line("retranslate_ui failed")

    def toggle_tabs(self):
        """Hide or show the tab bar and remember the choice (0.9.172)."""
        want = not bool(self.conf.get("show_tabs", True))
        self.conf["show_tabs"] = want
        save_conf(self.conf)
        try:
            self.nb.set_show_tabs(want)
        except Exception:
            pass
        btn = getattr(self, "tabs_btn", None)
        if btn is not None:
            try:
                btn.set_tooltip_text(_tt(btn, t(self, "show/hide the tab bar (F9)")))
            except Exception:
                pass
        return False

    def toggle_language(self):
        """0.9.76: switch the whole interface now, and tell zeroshell."""
        cur = self.conf.get("language", "en")
        new = "en" if cur == "ar" else "ar"
        self.conf["language"] = new
        save_conf(self.conf)
        apply_process_locale(new)
        try:
            zs_lang_write(new)
            RB.set_lang(new)
        except Exception:
            log_crash_line("language side effects failed")
        try:
            resync_remote_languages(new)
        except Exception:
            pass
        self.retranslate_ui()

    def _theme_cycle(self, *_a):
        keys = list(PALETTES.keys())
        cur = self.conf.get("color_scheme")
        i = keys.index(cur) if cur in keys else -1
        nxt = keys[(i + 1) % len(keys)]
        self.apply_theme(nxt)
        btn = getattr(self, "theme_btn", None)
        if btn is not None:
            btn.set_label(PALETTES[nxt].get("label", nxt))

    def apply_theme(self, name):
        if name not in PALETTES:
            return
        self.conf["color_scheme"] = name
        save_conf(self.conf)
        self.apply_conf_all()
        self.refresh_chrome()
        btn = getattr(self, "theme_btn", None)
        if btn is not None:
            btn.set_label(PALETTES[name].get("label", name))
        # row 100: report the change to the programs that asked for it. The
        # earlier hang was the test's own child sitting in canonical mode (the
        # report waited for a newline), not this call - measured, and with the
        # child in raw mode scheme_notify_test is 7/7. notify_scheme sends only
        # to a pane whose program subscribed, so a program that never asked
        # still gets nothing (0.9.224 sent to all of them and was pulled).
        try:
            notify_scheme(self)
        except Exception:
            log_crash_line("scheme notify failed on a theme change")
        # live-recolor zeroshell panes so shell text follows the theme
        pal = effective_palette(self.conf)
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if not isinstance(page, TermPage):
                continue
            for leaf in page.leaves():
                if "zeroshell" in getattr(leaf, "shell_cmd", ""):
                    for item, val in zeroshell_color_map(pal).items():
                        # 0.9.35: --session so a theme switch never rewrites
                        # his saved ~/.zeroshell/colors
                        leaf.term.feed_child(("color set --session %s %s\n" % (
                            item, ShellSettingsDialog._color_arg(val))).encode())

    # ---------- quake / drop-down mode (0.9.10) ----------
    def _quake_strip_size(self):
        scr = self.win.get_screen()
        return scr.get_width(), max(200, int(scr.get_height() * 0.4))

    @staticmethod
    def _quake_hide(wdg):
        # no_show_all keeps a later show_all() from re-showing the widget
        try:
            wdg.set_no_show_all(True)
            wdg.hide()
        except Exception:
            pass

    def quake_apply(self):
        """Make this window the drop-down strip. Safe to call at any time:
        --quake from a second process reaches it through the D-Bus action."""
        self._quake = True
        for wdg in (getattr(self, "hb", None), getattr(self, "keysrow", None),
                    getattr(self, "fmbody", None), getattr(self, "textbar", None)):
            if wdg is not None:
                self._quake_hide(wdg)
        try:
            self.nb.set_show_tabs(False)      # no tab bar in the strip
        except Exception:
            pass
        try:
            w, h = self._quake_strip_size()
            self.win.set_decorated(False)
            self.win.set_keep_above(True)
            self.win.set_skip_taskbar_hint(True)
            self.win.set_skip_pager_hint(True)
            try:
                self.win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            except Exception:
                pass
            self.win.set_default_size(w, h)
            self.win.resize(w, h)
            self.win.move(0, 0)
        except Exception:
            pass
        return False

    def quake_restore(self):
        """Leave quake mode: every piece of chrome comes back."""
        self._quake = False
        hb = getattr(self, "hb", None)
        if hb is not None:
            try:
                hb.set_no_show_all(False)
                hb.show()
            except Exception:
                pass
        for wdg in (getattr(self, "keysrow", None), getattr(self, "fmbody", None)):
            if wdg is not None:
                # they stay hidden (they are opt-in rows), but the
                # no_show_all must go or their shortcuts could not show them
                try:
                    wdg.set_no_show_all(False)
                except Exception:
                    pass
        try:
            self.nb.set_show_tabs(True)
        except Exception:
            pass
        try:
            self.win.set_decorated(True)
            self.win.set_keep_above(False)
            self.win.set_skip_taskbar_hint(False)
            self.win.set_skip_pager_hint(False)
            self.win.set_default_size(980, 640)
            self.win.resize(980, 640)
        except Exception:
            pass
        return False

    def _quake_apply_idle(self):
        self.quake_apply()
        return False

    def quake_toggle(self):
        try:
            # 0.9.57: decide on what the window IS, not on whether it holds
            # focus. is_active() is false when another window has focus, and
            # false under a session with no window manager even when the strip
            # is the only thing on screen, so the hotkey alternated between
            # hiding and "showing" an already visible window at random.
            if self.win.get_visible() and self.win.get_mapped():
                self.win.hide()           # unmap, never iconify
            else:
                # 0.9.35: the hotkey always summons the drop-down: top edge,
                # full width, above everything, out of the taskbar and pager.
                # present() without the X server time is treated by many
                # window managers as a focus-steal and only flashes a
                # taskbar entry, so the real time is passed.
                self.win.deiconify()
                self.win.show()
                if getattr(self, "_quake", False):
                    # the geometry has to be applied once the window is really
                    # mapped: a resize issued during the map is dropped
                    GLib.idle_add(self._quake_apply_idle)
                else:
                    # a normally opened window stays a normal window: plain
                    # show/hide, kept out of the taskbar and pager
                    self.win.set_skip_taskbar_hint(True)
                    self.win.set_skip_pager_hint(True)
                stamp = 0
                try:
                    gw = self.win.get_window()
                    if gw is not None:
                        import gi
                        gi.require_version("GdkX11", "3.0")
                        from gi.repository import GdkX11
                        stamp = GdkX11.x11_get_server_time(gw)
                except Exception:
                    stamp = 0
                if stamp:
                    self.win.present_with_time(stamp)
                    try:
                        self.win.get_window().focus(stamp)
                    except Exception:
                        pass
                else:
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
        menu.append_submenu(t(self, "Themes"), themes)
        menu.append(t(self, "SSH profiles"), "app.ssh")
        self._append_profile_menu(menu)
        menu.append(t(self, "VMs"), "app.vms")
        menu.append(t(self, "File manager (F4)"), "app.files")
        self._fill_workspaces_menu(menu)
        menu.append(t(self, "Text input bar (F7)"), "app.text-input")
        menu.append(t(self, "Rename tab..."), "app.rename-tab")
        menu.append(t(self, "Tab color..."), "app.tab-color")
        menu.append(t(self, "Record this tab..."), "app.rec-tab")
        menu.append(self._cos_label(), "app.copy-on-select")
        menu.append(self._freeze_label(), "app.freeze-log")
        menu.append(self._sleep_label(), "app.sleep-inhibit")
        for name in self._plugin_action_names:
            menu.append(t(self, "Plugin: ")
                        + self._plugin_cbs.get(name, name),
                        "app." + name)
        menu.append(t(self, "Plugins..."), "app.plugins-dialog")
        menu.append(t(self, "Shell settings"), "app.shell-settings")
        menu.append(t(self, "Send a file with ZMODEM..."), "app.zmodem-send")
        menu.append(t(self, "Guide AR"), "app.guide-ar")
        menu.append(t(self, "Guide EN"), "app.guide-en")
        menu.append(t(self, "Sessions, snippets, output..."), "app.workspace")
        menu.append(t(self, "Secrets vault"), "app.secrets")
        menu.append(tr(self, "settings"), "app.settings")
        menu.append(tr(self, "runbooks"), "app.runbooks")
        # 0.9.32: the rebuild used to drop the new entries, so they were only
        # in the first build of the menu and vanished after a plugin reload
        menu.append(t(self, "Quake hotkey..."), "app.hotkey-status")
        menu.append(t(self, "Check for updates..."), "app.update-check")
        menu.append(t(self, "Settings sync..."), "app.sync")
        menu.append(t(self, "Startup (start with the session)..."),
                    "app.startup-toggle")
        menu.append(tr(self, "about"), "app.about")
        gb.set_menu_model(menu)

    def _jump_anywhere(self, *_a):
        """CTRL-J-FOCUS-1: the quick-jump box from any focus.

        Ctrl+J only reached the panel because _panel_key owns it, so with the
        cursor in the terminal the same key arrived as a line feed and the box
        never opened - while the button tooltip promised it everywhere. This
        window chord (Ctrl+Shift+J by default) opens it without taking Ctrl+J
        away from the shell."""
        try:
            if not self.fmbody.get_visible():
                self.fmbody.set_visible(True)
            self.filepanel._jump_dialog()
        except Exception as e:
            log_crash_line("quick jump from the window chord failed: %r" % (e,))

    def _plugins_dialog(self, _a=None, _p=None):
        d = PluginsDialog(self.win)
        d.run()
        d.destroy()

    # ---------- settings export / import (0.9.13) ----------
    EXPORT_SKIP = ("dir_history",)

    def export_settings(self, path, passwords=True):
        """Write a portable bundle: settings + SSH profiles. Machine-local
        history and the encrypted vault are deliberately left out."""
        try:
            bundle = {
                "app": "zterminal",
                "version": VERSION,
                # 0.9.94: the sync folder is a local path, not a setting to
                # share. Pushing it made the other machine's pull offer to
                # repoint it. Older bundles may still carry it; the import
                # side drops it there too.
                "settings": {k: v for k, v in self.conf.items()
                             if k not in self.EXPORT_SKIP
                             and k != "sync_folder"},
                "profiles": {},
            }
            try:
                pp = conf_read_path("ssh.json")
                if os.path.exists(pp):
                    with open(pp) as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        if not passwords:
                            data = {k: ({a: b for a, b in v.items()
                                         if a != "password"}
                                        if isinstance(v, dict) else v)
                                    for k, v in data.items()}
                        bundle["profiles"] = data
            except Exception:
                pass
            # 0.9.257: the bundle holds the saved SSH passwords in plain text,
            # so it is written 0600 the way the vault backup is, not left
            # world-readable the way open() left it.
            self._write_private(path, json.dumps(bundle, indent=2,
                                                 sort_keys=True))
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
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
        # 0.9.93: the sync folder is this machine's, never the other one's.
        # Importing it made a pull point this machine at the other machine's
        # folder: the next push then wrote nowhere (or somewhere wrong) and
        # the dialog looked like it had taken a local path. A background image
        # is the same kind of path, but only when that file is not here.
        dropped = []
        for k in ("sync_folder", "bg_image"):
            if k not in settings:
                continue
            v = settings.get(k)
            if k == "bg_image" and v and os.path.exists(os.path.expanduser(v)):
                continue
            keep.setdefault(k, self.conf.get(k))
            settings.pop(k, None)
            dropped.append(k)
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
                try:
                    with open(pp + ".bak") as f:
                        old = json.load(f)
                except Exception:
                    old = {}
                if isinstance(old, dict):
                    for k, v in prof.items():
                        ov = old.get(k)
                        if (isinstance(v, dict) and isinstance(ov, dict)
                                and not v.get("password") and ov.get("password")):
                            v["password"] = ov["password"]
                with open(pp, "w") as f:
                    json.dump(prof, f, indent=2)
                n_prof = len(prof)
            except Exception:
                pass
        self._import_dropped = dropped
        try:
            self.apply_conf_all()
            self.refresh_chrome()
        except Exception:
            pass
        return True, "imported settings (%d profile(s))" % n_prof

    # ---------- 0.9.32: settings sync ----------
    SYNC_PREFIX = "zterminal-settings-"

    def sync_dir(self):
        return (self.conf.get("sync_folder") or "").strip()

    def sync_host(self):
        try:
            h = os.uname().nodename or "machine"
        except Exception:
            h = "machine"
        h = re.sub(r"[^A-Za-z0-9_.-]", "-", h.split(".")[0]) or "machine"
        return h

    def sync_bundle_path(self):
        d = self.sync_dir()
        if not d:
            return None
        return os.path.join(os.path.expanduser(d),
                            self.SYNC_PREFIX + self.sync_host() + ".json")

    def sync_push(self):
        """Write this machine's bundle into the sync folder. Nothing local
        changes, so this is always safe to repeat."""
        p = self.sync_bundle_path()
        if not p:
            return False, loc(self, "set a sync folder first",
                             "ظبّط مجلد مزامنة الأول")
        d = os.path.dirname(p)
        if not os.path.isdir(d):
            return False, loc(self, "folder does not exist: %s",
                             "المجلد مش موجود: %s") % d
        ok, msg = self.export_settings(p, passwords=False)
        if not ok:
            return False, msg
        return True, loc(self,
                         "pushed this machine's settings to\n%s\n"
                         "(saved SSH passwords left out)",
                         "إعدادات الجهاز ده اترفعت على\n%s\n"
                         "(من غير كلمات سر SSH المحفوظة)") % p

    def sync_bundles(self):
        """Every zterminal bundle in the folder, newest first."""
        d = os.path.expanduser(self.sync_dir())
        out = []
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return out
        for n in names:
            if not (n.startswith(self.SYNC_PREFIX) and n.endswith(".json")):
                continue
            p = os.path.join(d, n)
            try:
                with open(p) as f:
                    b = json.load(f)
                if not isinstance(b, dict) or b.get("app") != "zterminal":
                    continue
                out.append({"path": p,
                            "host": n[len(self.SYNC_PREFIX):-5],
                            "mtime": os.path.getmtime(p),
                            "version": b.get("version") or "?",
                            "settings": b.get("settings") or {}})
            except Exception:
                continue
        out.sort(key=lambda x: -x["mtime"])
        return out

    def sync_diff(self, bundle):
        """What importing this bundle would change: (key, mine, theirs)."""
        rows = []
        for k in sorted((bundle.get("settings") or {})):
            # 0.9.94: the sync folder is never imported, so it must never be
            # offered as a change either. This list promises exactly what an
            # import would do.
            if k in self.EXPORT_SKIP or k == "sync_folder":
                continue
            theirs = bundle["settings"][k]
            mine = self.conf.get(k)
            try:
                same = json.dumps(theirs, sort_keys=True) == \
                    json.dumps(mine, sort_keys=True)
            except Exception:
                same = theirs == mine
            if not same:
                rows.append((k, mine, theirs))
        return rows

    def sync_backup(self):
        """Timestamped copy of the config before an import touches it."""
        try:
            src = conf_write_path("config.json")
        except Exception:
            src = os.path.expanduser("~/.config/zterminal/config.json")
        if not os.path.exists(src):
            return None
        dst = src + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
        try:
            shutil.copyfile(src, dst)
            return dst
        except OSError:
            return None

    def sync_import(self, path):
        """Import one bundle. The previous config is copied first and its path
        is returned, so an import can always be undone."""
        try:
            with open(path) as f:
                b = json.load(f)
        except Exception as e:
            return False, "cannot read %s: %s" % (path, e), None, []
        if not isinstance(b, dict) or b.get("app") != "zterminal":
            return False, "not a zterminal settings bundle", None, []
        diff = self.sync_diff(b)
        if not diff:
            return True, "nothing to change: every setting already matches", None, []
        backup = self.sync_backup()
        ok, msg = self.import_settings(path)
        if not ok:
            return False, msg, backup, []
        return True, "imported %d changed setting(s)" % len(diff), backup, diff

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
        # 0.9.32: a 25% mix is invisible on a light panel, so light themes get
        # a stronger separator so tab strips and borders stay visible
        _bg_lum = (0.299 * int(cc["header_bg"][1:3], 16)
                   + 0.587 * int(cc["header_bg"][3:5], 16)
                   + 0.114 * int(cc["header_bg"][5:7], 16)) / 255.0
        edge = mix_hex(cc["header_bg"], cc["header_fg"],
                       0.45 if _bg_lum > 0.5 else 0.25)
        # a hovered button shifts only slightly, so its label keeps the same
        # contrast as the resting state
        hover_bg = mix_hex(cc["header_bg"], cc["header_fg"],
                           0.12 if _bg_lum > 0.5 else 0.18)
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
        # 0.9.32: a provider that is already attached keeps the old style on
        # widgets that exist, so it is removed and rebuilt every refresh
        scr = Gdk.Screen.get_default()
        # 0.9.28: with the transparency slider below 100, or a background
        # image, the containers above the terminal must stop painting an
        # opaque background, otherwise nothing behind the window is visible
        # and the image never shows.
        css += (" window.background, notebook, notebook > stack,"
                " notebook > stack > box { background-color: %s; }"
                " paned > separator { background-color: %s;"
                " background-image: none; min-width: 2px; min-height: 2px; }"
                % (pal["bg"], edge))
        # 0.9.32: the widgets that were still on the GTK default
        def _lum(h):
            h = (h or "#000000").lstrip("#")
            if len(h) != 6:
                return 0.0
            r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

        err_col = "#ff6b6b" if _lum(pal["bg"]) < 0.5 else "#c01c28"
        css += (
            # 0.9.32: a GTK theme paints its own background-image gradient on
            # these nodes, which covers a plain background-color, so the
            # gradient is cleared before the theme colour is set.
            " dialog, dialog.background, messagedialog {"
            " background-image: none; background-color: %(panel)s;"
            " color: %(text)s; }"
            " dialog label, messagedialog label, dialog textview text"
            " { color: %(text)s; }"
            " tooltip, tooltip.background { background-image: none;"
            " background-color: %(panel)s; color: %(text)s;"
            " border: 1px solid %(edge)s; border-radius: 4px; }"
            " tooltip label { color: %(text)s; }"
            " .zt-fp, .zt-fp:backdrop, .zt-fp eventbox, .zt-fp eventbox:backdrop,"
            " .zt-fp box:backdrop { background-image: none;"
            " background-color: %(panel)s; }"
            " window.background { background-image: none;"
            " background-color: %(bg)s; }"
            " paned > separator, paned > separator:backdrop {"
            " background-image: none; background-color: %(edge)s;"
            " min-width: 1px; min-height: 1px; }"
            " .zt-fp { padding: 4px; border-left: 1px solid %(edge)s; }"
            " .zt-fp box, .zt-fp grid, .zt-fp notebook,"
            " .zt-fp notebook > header, .zt-fp notebook > stack,"
            " .zt-fp frame, .zt-fp label { background-image: none;"
            " background-color: %(panel)s; }"
            " .zt-fp .zt-fp-path, .zt-fp .zt-fp-path:backdrop { color: %(text)s; }"
            " .zt-fp undershoot.top, .zt-fp undershoot.bottom,"
            " .zt-fp overshoot.top, .zt-fp overshoot.bottom {"
            " background: none; background-image: none; border: none; }"
            " window.background:backdrop, dialog.background:backdrop,"
            " notebook:backdrop, notebook > stack:backdrop,"
            " paned:backdrop { background-image: none;"
            " background-color: %(bg)s; }"
            " dialog:backdrop, .zt-dlg:backdrop, .zt-settings-grid:backdrop {"
            " background-image: none; background-color: %(panel)s; }"
            " .zt-settings-grid { padding: 16px; background-image: none;"
            " background-color: %(panel)s; }"
            " .zt-dlg .dialog-action-box, .zt-dlg .dialog-action-area {"
            " background-image: none; background-color: %(panel)s;"
            " border-top: 1px solid %(edge)s; }"
            " headerbar { background-color: %(hbg)s; color: %(hfg)s; }"
            " menubar, menubar > menuitem { background-image: none;"
            " background-color: %(hbg)s; color: %(hfg)s; }"
            " menu, .menu, menu > menuitem { background-image: none;"
            " background-color: %(hbg)s; color: %(hfg)s; }"
            " menu menuitem:hover, menubar > menuitem:hover {"
            " background-color: %(acc)s; color: %(acfg)s; }"
            " entry, searchentry, spinbutton, textview {"
            " background-image: none; background-color: %(bg)s;"
            " color: %(text)s; }"
            # 0.9.32: the theme's placeholder is alpha(fg, 0.55), which is
            # nearly invisible on a light field, so hints get their own colour
            " entry placeholder, entry > placeholder, entry text placeholder,"
            " spinbutton placeholder, textview placeholder {"
            " color: %(ph)s; }"
            # GTK3 draws a plain entry placeholder in the insensitive state, so
            # that state carries the hint colour instead of the theme default
            " entry:disabled, entry:disabled text { color: %(ph)s; }"
            # 0.9.32: the GTK theme paints a button with a background-image
            # gradient, which covers any background-color we set. The gradient
            # is removed so the fill and the label are always set as a pair.
            " button, button.text-button, button.flat {"
            " background-image: none; box-shadow: none;"
            " background-color: %(panel)s; color: %(text)s;"
            " border-color: %(edge)s; }"
            " button label, button > label { color: %(text)s; }"
            " button:hover { background-image: none;"
            " background-color: %(hover)s; color: %(text)s; }"
            # 0.9.35: a button that does nothing must look like it does
            # nothing: dimmed text, no border, and hover changes nothing
            " button:disabled, button:disabled:hover, button:disabled:active {"
            " background-image: none; background-color: transparent;"
            " border-color: transparent; box-shadow: none; color: %(dim)s; }"
            " button:disabled label, button:disabled:hover label,"
            " button:disabled:active label { color: %(dim)s; }"
            # 0.9.97: the theme paints a hovered menu row pure white and leaves
            # the label light, so a hovered row read 1.04:1 and looked empty.
            # Menus get the app's own palette in both states.
            " menu, .menu, popover.background, popover.background > contents {"
            " background-color: %(panel)s; color: %(text)s; }"
            " menuitem, menuitem label, modelbutton label {"
            " color: %(text)s; background-color: transparent; }"
            " menu menuitem:hover, menuitem:hover, modelbutton:hover,"
            " popover.background menuitem:hover {"
            " background-color: %(hover)s; color: %(text)s; }"
            " menu menuitem:hover label, menuitem:hover label,"
            " modelbutton:hover label { color: %(text)s; }"
            " menuitem:disabled, menuitem:disabled label { color: %(dim)s; }"
            " treeview.view { background-image: none;"
            " background-color: %(bg)s; color: %(text)s; }"
            " treeview.view:selected { background-color: %(acc)s;"
            " color: %(acfg)s; }"
            " progressbar trough { background-color: %(edge)s; }"
            " progressbar progress { background-color: %(acc)s; }"
            " scrollbar, scrollbar button, scrollbar trough"
            " { background-image: none; background-color: %(bg)s;"
            " border: none; }"
            " scrollbar slider { background-color: %(edge)s;"
            " border-radius: 6px; min-width: 8px; min-height: 8px; }"
            " scrollbar slider:hover { background-color: %(muted)s; }"
            " .zt-brandbar, .zt-brandbar label { background-color: %(hbg)s;"
            " color: %(btxt)s; }"
            " .zt-task-error { color: %(err)s; }"
            " .zt-task-state { color: %(text)s; }"
            % {"panel": cc["header_bg"], "text": pal["text"],
               "hbg": cc["header_bg"], "hfg": cc["header_fg"],
               "acc": cc["accent"], "acfg": cc["accent_fg"],
               "bg": pal["bg"], "edge": edge, "err": err_col,
               "muted": cc.get("muted") or pal["text"],
               "dim": mix_hex(pal["bg"], pal["text"], 0.45),
               "hover": hover_bg,
               "ph": mix_hex(pal["bg"], pal["text"], 0.62),
               "btxt": mix_hex(pal["bg"], pal["text"], 0.80)})
        if self.conf.get("opacity", 100) < 100 or self.conf.get("bg_image"):
            # 0.9.74: this block used the bare "window", "window.background",
            # "notebook", "scrolledwindow" and "viewport" selectors, and the
            # sheet is attached for the whole screen at user priority, so every
            # toplevel on the screen inherited it - a dialog painted its text with
            # nothing behind it. The rules follow the main window class now.
            css += (" .zt-glass, .zt-glass.background,"
                    " .zt-glass notebook, .zt-glass notebook > stack,"
                    " .zt-glass notebook > stack > box,"
                    " .zt-glass notebook > stack > box > box,"
                    " .zt-glass scrolledwindow, .zt-glass viewport"
                    " { background-color: transparent;"
                    " background-image: none; }"
                    " .zt-fp box, .zt-fp grid, .zt-fp notebook,"
                    " .zt-fp notebook > header, .zt-fp notebook > stack,"
                    " .zt-fp frame { background-image: none;"
                    " background-color: %s; }"
                    " .zt-fp scrolledwindow, .zt-fp viewport, .zt-fp treeview,"
                    " .zt-fp treeview.view, .zt-fp textview text,"
                    " .zt-fp textview { background-image: none;"
                    " background-color: %s; }" % (pal["panel"], pal["bg"]))
            # 0.9.283: the rule just above paints every file-panel row with the
            # program background, and it is attached after
            # `treeview.view:selected` with the same specificity, so it also
            # wiped the selection fill. A selected row then drew the accent
            # foreground on the plain background - dark on dark - and a
            # selected file looked like a bare icon with no name. The
            # selection is put back here, after that rule.
            css += (" .zt-fp treeview:selected,"
                    " .zt-fp treeview.view:selected,"
                    " .zt-fp treeview.view:selected:focus {"
                    " background-color: %s; color: %s; }"
                    % (cc["accent"], cc["accent_fg"]))
            # 0.9.177: the terminal widget itself resolved an opaque CSS
            # background (#1e1e1e from the theme), and the see-through pane
            # colour was then blended against that instead of the desktop -
            # the slider barely moved the pixel. Naming the widget's own CSS
            # node removes the layer instead of repainting over it.
            css += (" .zt-glass vte-terminal, .zt-glass vte-terminal text"
                    " { background-image: none;"
                    " background-color: transparent; }")
        # 0.9.72: a dialog is chrome and must never inherit the terminal's
        # transparency. The branch above leaves containers transparent so the
        # desktop shows through the terminal window, and a dialog that relied
        # on the theme for its body could come up see-through (the Replay
        # window on 0.9.71).
        # 0.9.74: the transparency branch is scoped to the main window above,
        # and a dialog also has to read as its own surface where no window
        # manager draws a frame round it. The theme paints the window, the
        # panel and the header bar one colour, so a dialog body on that same
        # colour looked like no background at all: the dialog body is lifted
        # 8% toward the text colour and carries a 1px border, while the areas
        # inside it stay on the plain program background so only the body is
        # raised.
        dlg_bg = mix_hex(pal["bg"], pal["text"], 0.08)
        css += (" dialog, dialog.background, window.dialog, .zt-dlg,"
                " .zt-dlg.background { background-image: none;"
                " background-color: %s; border: 1px solid %s; }"
                " dialog box, dialog grid, dialog notebook,"
                " dialog notebook > stack, dialog .dialog-vbox,"
                " dialog .dialog-action-area, dialog .dialog-action-box,"
                " .zt-dlg box, .zt-dlg grid, .zt-dlg notebook,"
                " .zt-dlg notebook > stack, .zt-dlg .dialog-vbox,"
                " .zt-dlg .dialog-action-area, .zt-dlg .dialog-action-box"
                " { background-image: none; background-color: %s;"
                " border: none; }"
                " dialog scrolledwindow, dialog viewport, dialog textview,"
                " dialog textview text, dialog treeview, dialog treeview.view,"
                " dialog list, .zt-dlg scrolledwindow, .zt-dlg viewport,"
                " .zt-dlg textview, .zt-dlg textview text,"
                " .zt-dlg treeview, .zt-dlg treeview.view, .zt-dlg list"
                " { background-image: none; background-color: %s; }"
                % (dlg_bg, edge, dlg_bg, pal["bg"]))
        # 0.9.115: GTK draws a dialog's own titlebar; paint it with the same
        # raised colour as the dialog body instead of the theme's light bar.
        # 0.9.307: a list row in a dialog drew no selection at all - the theme
        # paints every row the same colour, so a picked row looked exactly like
        # an unpicked one. The fix is the same fill the file panel already uses
        # for a selected row, so one app has one look for "this row is picked":
        # accent background, accent foreground, and the row's own box and label
        # made transparent so the theme cannot paint over the fill.
        css += (" dialog list row:selected, dialog list row:selected:focus,"
                " dialog list row:selected:hover {"
                " background-image: none; background-color: %s; color: %s; }"
                " dialog list row:selected box,"
                " dialog list row:selected label,"
                " dialog list row:selected image {"
                " background-image: none; background-color: transparent;"
                " color: %s; }"
                % (cc["accent"], cc["accent_fg"], cc["accent_fg"]))
        css += (" dialog headerbar, dialog headerbar.dialog,"
                " .zt-dlg headerbar, headerbar { background-image: none;"
                " background-color: %s; border: none; box-shadow: none;"
                " color: %s; min-height: 28px; }"
                " dialog headerbar .title, .zt-dlg headerbar .title,"
                " headerbar .title { color: %s; }"
                % (dlg_bg, pal["text"], pal["text"]))
        # 0.9.32: the new stylesheet is loaded before it is attached and the
        # old provider is dropped only afterwards. Attaching an empty provider
        # first made widgets resolve one theme behind the one on screen, which
        # is why button fills lagged and their labels went invisible.
        # 0.9.115: a dialog's titlebar is drawn by GTK, not by this sheet, so
        # the Adwaita variant has to be the dark one - a light titlebar inside
        # a dark app read as a different program.
        try:
            Gtk.Settings.get_default().set_property(
                "gtk-application-prefer-dark-theme", True)
        except Exception:
            pass
        prov = Gtk.CssProvider()
        if os.environ.get("ZT_CSS_DEBUG"):
            def _css_err(_p, _section, error):
                sys.stderr.write("CSSERR %s\n" % error.message)
            prov.connect("parsing-error", _css_err)
        prov.load_from_data(css.encode())
        old_prov = getattr(self, "_chrome_css", None)
        # 0.9.32: user priority so a theme's colours win over the GTK theme
        # for every widget, including button labels inside dialogs
        Gtk.StyleContext.add_provider_for_screen(
            scr, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        if old_prov is not None:
            try:
                Gtk.StyleContext.remove_provider_for_screen(scr, old_prov)
            except Exception:
                pass
        self._chrome_css = prov
        set_hint_rgba(mix_hex(pal["bg"], pal["text"], 0.62))
        # 0.9.197: a user stylesheet, Tabby-style. user.css sits next to
        # config.json and is applied after the built-in sheet (one priority
        # step above it) so the user's rules win. GTK skips rules it cannot
        # parse on its own; the try/except here covers a file that cannot be
        # read at all, so a bad user.css never takes the window down.
        _old_user = getattr(self, "_user_css", None)
        if _old_user is not None:
            try:
                Gtk.StyleContext.remove_provider_for_screen(scr, _old_user)
            except Exception:
                pass
            self._user_css = None
        try:
            _ucss = os.path.join(self.conf_base(), "user.css")
        except Exception:
            _ucss = ""
        if _ucss and os.path.exists(_ucss):
            try:
                uprov = Gtk.CssProvider()
                uprov.load_from_path(_ucss)
                Gtk.StyleContext.add_provider_for_screen(
                    scr, uprov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
                self._user_css = uprov
            except Exception as _ue:
                log_crash_line("user.css: %r" % (_ue,))
        # force every widget on this screen to re-resolve the new colours
        try:
            Gtk.StyleContext.reset_widgets(scr)
        except Exception:
            pass

        def _restyle(w):
            try:
                w.reset_style()
            except Exception:
                pass
            # 0.9.32: a widget whose style resolves to the new colours still
            # paints its old pixels until it is queued for drawing, which is
            # what left button fills one theme behind the rest of the window.
            try:
                w.queue_draw()
            except Exception:
                pass
            if isinstance(w, Gtk.Container):
                for ch in w.get_children():
                    _restyle(ch)

        for _top in Gtk.Window.list_toplevels():
            _restyle(_top)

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
            _why = self.recorder.hook_problem()
            if _why:
                show_error_dialog(self.win, "Recording may not capture commands", _why)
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
            else:
                _a = self.win.get_application()
                show_error_dialog(
                    self.win,
                    loc(_a, "Nothing was recorded", "لم يتم تسجيل أي خطوات"),
                    loc(_a,
                        "No commands were captured, so no runbook was saved. "
                        "Click Record, run your commands in a terminal tab, "
                        "then stop.",
                        "لم يتم التقاط أي أمر، فلم يتم حفظ runbook. اضغط "
                        "Record ثم نفّذ أوامرك في تبويب الطرفية ثم أوقف التسجيل."))

    def _show_runbook_result(self, paths):
        """Full Zeyad Runbook output: md, html, sh and the portable .zrunbook
        bundle, written to ~/.local/share/zeyad-runbook/runbooks - the same
        folder the Zeyad Runbook app and Z Code use."""
        md, html_p, sh, zrb = paths
        d = Gtk.Dialog(title="Zeyad Runbook", transient_for=self.win,
                       flags=Gtk.DialogFlags.MODAL)
        zt_skin(d)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        box.pack_start(Gtk.Label(
            label=loc(self.win.get_application(), "Runbook saved",
                      "تم حفظ الـ Runbook"), xalign=0, margin=10), False, False, 0)
        for p in paths:
            lab = Gtk.Label(label=p, xalign=0, margin=6, selectable=True)
            box.pack_start(lab, False, False, 0)
        hb = Gtk.Box(spacing=6, margin=8)
        op = Gtk.Button(label=loc(_CURRENT_APP[0], "Open HTML", "افتح HTML"))
        # 0.9.298: open_html_file() tries GIO, then xdg-open, then gio open and
        # says whether anything started. The bare GIO call returned False with
        # no exception when no browser was registered, so the button did
        # nothing and said nothing.
        op.connect("clicked", lambda *a: _open_and_say(
            op, html_p, loc(_CURRENT_APP[0], "Open HTML", "افتح HTML")))
        # 0.9.241: "Open folder" opened the folder the runbook was written to,
        # which is not where the recordings are. The label now says which folder
        # it opens, and a second button opens the recordings folder, so neither
        # one is a guess.
        of = Gtk.Button(label=loc(_CURRENT_APP[0], "Open output folder",
                                  "افتح مجلد المخرجات"))
        of.connect("clicked", lambda *a: _open_and_say(
            of, os.path.dirname(md),
            loc(_CURRENT_APP[0], "Open output folder", "افتح مجلد المخرجات")))
        rec = Gtk.Button(label=loc(_CURRENT_APP[0], "Recordings folder",
                                   "مجلد التسجيلات"))
        rec.connect("clicked", lambda *a: _open_and_say(
            rec, _runbook_sessions_dir(),
            loc(_CURRENT_APP[0], "Recordings folder", "مجلد التسجيلات")))
        hb.pack_start(op, True, True, 0); hb.pack_start(of, True, True, 0)
        hb.pack_start(rec, True, True, 0)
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

    def show_file_panel_at(self, path):
        """0.9.173: bring the F4 panel up on this directory (a Ctrl+click on
        a path in the terminal lands here)."""
        try:
            if not self.fmbody.get_visible():
                self.fmbody.set_visible(True)
                self.fmbody.show_all()
        except Exception:
            pass
        try:
            self.filepanel.chdir(path)
        except Exception:
            pass
        return True

    def _tb_remote(self):
        """Toolbar SFTP/FTP button: show the file panel, then open its
        remote-browse connect dialog."""
        if not self.fmbody.get_visible():
            self.fmbody.set_visible(True)
        self.filepanel._connect_remote(None)

    def _vms(self):
        run_dialog_safely(self.win, "Virtual machines", lambda: VmDialog(self))

    def next_tab_id(self):
        self._tab_seq = getattr(self, "_tab_seq", 0) + 1
        return "t%d" % self._tab_seq

    # ---------- 0.9.24: named sessions, snippets, output, broadcast ----------
    def conf_base(self):
        return os.path.dirname(conf_write_path("session.json"))

    def save_named(self, name):
        tabs = []
        for i in range(self.nb.get_n_pages()):
            page = self.nb.get_nth_page(i)
            if isinstance(page, TermPage):
                try:
                    tabs.append({"title": self.nb.get_tab_label_text(page) or "",
                                 "layout": page.serialize()})
                except Exception:
                    pass
        if not tabs:
            raise ValueError("no terminal tabs to save")
        return ZW.save_named_session(self.conf_base(), name, tabs)

    def open_named(self, name):
        """Open a saved session in NEW tabs (current tabs stay): layout,
        tab titles and each pane's folder."""
        data = ZW.load_named_session(self.conf_base(), name)
        n = 0

        def cd(leaf, path):
            if path and os.path.isdir(path):
                # the shell is still starting: type the cd a moment later,
                # once it is reading its prompt (typed-ahead text is lost
                # when the rc file resets the tty)
                GLib.timeout_add(900, lambda l=leaf, p=path: (
                    l.term.feed_child(("cd %s\n" % shlex.quote(p)).encode()), False)[1])

        pending = []

        def build(page, leaf, node):
            if node[0] != "split":
                cd(leaf, node[1] if len(node) > 1 else "")
                return
            page.split(Gtk.Orientation.HORIZONTAL if node[1] == "h" else Gtk.Orientation.VERTICAL, leaf=leaf)
            paned = getattr(leaf, "last_paned", None)
            if paned is None:
                return
            if node[2]:
                pending.append((paned, node[2], node[1] == "h"))
            c1, c2 = paned.get_child1(), paned.get_child2()
            if isinstance(c1, TermLeaf):
                build(page, c1, node[3])
            if isinstance(c2, TermLeaf):
                build(page, c2, node[4])

        TermLeaf.DEFER_SPAWN = True
        try:
            for t in data.get("tabs") or []:
                self.new_tab()
                page = self.current_page()
                build(page, page.root_leaf, t.get("layout") or ["leaf", ""])
                if t.get("title"):
                    try:
                        self.nb.set_tab_label_text(page, t["title"])
                    except Exception:
                        pass
                n += 1
        finally:
            TermLeaf.DEFER_SPAWN = False
        _paned_apply_later(pending, self)
        return n

    def save_output(self, leaf, path):
        """Write the pane's text (scrollback + screen) to a file, 0600."""
        txt = ""
        try:
            term = leaf.term
            try:
                rows = term.get_row_count()
                first = -(term.get_scrollback_lines() or 0)
                got = term.get_text_range(first, 0, rows - 1, -1, None)
                txt = got[0] if isinstance(got, tuple) else (got or "")
            except Exception:
                txt = ""
            if not txt:
                got = term.get_text()
                txt = got[0] if isinstance(got, tuple) else (got or "")
        except Exception:
            txt = ""
        lines = [l.rstrip() for l in txt.split("\n")]
        while lines and not lines[-1]:
            lines.pop()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return len(lines)

    def set_broadcast(self, on, scope=None):
        self.broadcast = bool(on)
        if scope in ("all", "tab", "selected"):
            self.broadcast_scope = scope

    def broadcast_targets(self, src):
        """Which panes receive what is typed in pane `src`:
        scope all = every other pane in every tab; tab = the other panes of
        the SAME tab; selected = the other panes ticked in the dialog, and only
        when `src` is itself one of them (typing elsewhere is not sent)."""
        scope = getattr(self, "broadcast_scope", "all")
        leaves = [l for l in self.all_leaves() if l is not src and not getattr(l, "dead", False)]
        if scope == "tab":
            for i in range(self.nb.get_n_pages()):
                pg = self.nb.get_nth_page(i)
                if hasattr(pg, "leaves") and src in pg.leaves():
                    sib = pg.leaves()
                    return [l for l in leaves if l in sib]
            return []
        if scope == "selected":
            sel = getattr(self, "broadcast_selected", set())
            if id(src) not in sel:
                return []
            return [l for l in leaves if id(l) in sel]
        return leaves

    # ---- 0.9.25: save output as text or HTML, per pane / tab / window ----
    ANSI_RX = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Za-z0-9]|\x1b[=>]")

    def _pane_text_attrs(self, leaf):
        term = leaf.term
        rows = first = None
        try:
            rows = term.get_row_count()
            first = -(term.get_scrollback_lines() or 0)
            got = term.get_text_range(first, 0, rows - 1, -1, None)
            txt, attrs = (got[0], got[1]) if isinstance(got, tuple) and len(got) > 1 else ((got[0] if isinstance(got, tuple) else got) or "", None)
        except Exception:
            txt, attrs = "", None
        if not txt:
            # 0.9.257: VTE 0.76 (Ubuntu 24.04) refuses the attributes array the
            # python binding hands to vte_terminal_get_text_range and returns
            # NULL, so the pane came back empty and "Save output to a file..."
            # wrote a 1-byte file while telling the user "Saved 1 lines". The
            # format call takes no attributes array, so ask it for the range.
            try:
                fmt = Vte.Format(value=True)
                g = term.get_text_range_format(fmt, first, 0, rows - 1, -1)
                txt = (g[0] if isinstance(g, tuple) else g) or ""
                attrs = None
            except Exception:
                pass
        if not txt:
            g = term.get_text()
            txt, attrs = (g[0] if isinstance(g, tuple) else (g or "")), None
        if txt:
            # 0.9.257: asking for the whole scrollback range makes VTE hand back
            # the rows above the first line as empty ones, so the top of the
            # file was thousands of blank lines. Drop them here, the same way
            # pane_output already drops the blank rows at the bottom.
            lines = txt.split("\n")
            while lines and not lines[0].strip():
                lines.pop(0)
            txt = "\n".join(lines)
        return txt or "", attrs

    def pane_output(self, leaf, fmt="txt"):
        """Pane text, escape sequences stripped. fmt html = coloured, escaped."""
        if fmt == "html":
            # 0.9.259: VTE 0.76 dropped the attributes array the python binding
            # hands to vte_terminal_get_text_range, so the per-character
            # styling built below came out empty and the HTML export had no
            # colours at all. 0.76 has an html format of its own (Vte.Format is
            # an enum there: text, html), so ask VTE for the coloured markup.
            try:
                _fv = None
                for _v in Vte.Format.__info__.get_values():
                    if _v.get_name() == "html":
                        _fv = Vte.Format(_v.get_value())
                        break
                if _fv is not None:
                    _t = leaf.term
                    _rows = _t.get_row_count()
                    _first = -(_t.get_scrollback_lines() or 0)
                    _g = _t.get_text_range_format(_fv, _first, 0, _rows - 1, -1)
                    _h = (_g[0] if isinstance(_g, tuple) else _g) or ""
                    if _h.startswith("<pre>"):
                        _h = _h[5:]
                    if _h.endswith("</pre>"):
                        _h = _h[:-6]
                    _h = _h.lstrip("\n").rstrip("\n")
                    if _h.strip():
                        return _h
            except Exception:
                pass
        txt, attrs = self._pane_text_attrs(leaf)
        txt = self.ANSI_RX.sub("", txt)
        if fmt != "html":
            lines = [l.rstrip() for l in txt.split("\n")]
            while lines and not lines[-1]:
                lines.pop()
            return "\n".join(lines)
        import html as _h
        fg = bg = None
        try:
            c = leaf.term.get_color_foreground_for_draw(); fg = (c.red, c.green, c.blue)
            c = leaf.term.get_color_background_for_draw(); bg = (c.red, c.green, c.blue)
        except Exception:
            pass
        def col(c):
            return "#%02x%02x%02x" % (int(c.red * 255), int(c.green * 255), int(c.blue * 255)) if isinstance(c, Gdk.RGBA) else \
                "#%02x%02x%02x" % (c.red >> 8, c.green >> 8, c.blue >> 8)
        out, cur = [], None
        use = attrs is not None and len(attrs) == len(txt) + 0
        if not use and attrs is not None:
            use = abs(len(attrs) - len(txt)) <= 1 and len(attrs) >= len(txt)
        for i, ch in enumerate(txt):
            style = ""
            if use and ch != "\n" and i < len(attrs):
                a = attrs[i]
                f, b = (a.fore.red >> 8, a.fore.green >> 8, a.fore.blue >> 8), (a.back.red >> 8, a.back.green >> 8, a.back.blue >> 8)
                parts = []
                if fg is None or f != tuple(int(x * 255) for x in fg):
                    parts.append("color:#%02x%02x%02x" % f)
                if bg is None or b != tuple(int(x * 255) for x in bg):
                    parts.append("background:#%02x%02x%02x" % b)
                if getattr(a, "strikethrough", False):
                    parts.append("text-decoration:line-through")
                style = ";".join(parts)
            if style != cur:
                if cur:
                    out.append("</span>")
                if style:
                    out.append('<span style="%s">' % style)
                cur = style
            out.append(_h.escape(ch))
        if cur:
            out.append("</span>")
        body = "".join(out)
        lines = [l.rstrip() for l in body.split("\n")]
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines)

    def _doc(self, sections, fmt):
        import html as _h
        if fmt != "html":
            parts = []
            for title, body in sections:
                if len(sections) > 1:
                    parts.append("=== %s ===" % title)
                parts.append(body)
                parts.append("")
            return "\n".join(parts).rstrip("\n") + "\n"
        try:
            c = self.filepanel  # noqa
        except Exception:
            pass
        # 0.9.73: the stylesheet is a real .css file beside the HTML, not a
        # <style> block, so both formats are written. __ZT_CSS__ is replaced
        # with the stylesheet's own file name when the pair is written.
        h = ['<!doctype html><meta charset="utf-8"><title>zterminal output</title>',
             '<link rel="stylesheet" href="__ZT_CSS__">']
        for title, body in sections:
            h.append("<h3>%s</h3><pre>%s</pre>" % (_h.escape(title), body))
        return "\n".join(h) + "\n"

    def _write_private(self, path, data):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)

    def save_output_scope(self, path, scope="pane", leaf=None, fmt=None):
        """scope: pane (one leaf), tab (all panes of the current tab) or window
        (every pane of every tab). fmt txt|html (default: from the file name)."""
        fmt = fmt or ("html" if str(path).lower().endswith((".html", ".htm")) else "txt")
        sections = []
        if scope == "pane":
            sections.append(("pane", self.pane_output(leaf, fmt)))
        else:
            pages = [self.current_page()] if scope == "tab" else [self.nb.get_nth_page(i) for i in range(self.nb.get_n_pages())]
            for pg in pages:
                if not hasattr(pg, "leaves"):
                    continue
                title = self.nb.get_tab_label_text(pg) or "tab"
                ls = pg.leaves()
                for k, lf in enumerate(ls):
                    sections.append((loc(self.app, "%s / pane %s",
                                         "%s / جزء %s")
                                     % (title, ar_num(self.app, k + 1))
                                     if len(ls) > 1 else title,
                                     self.pane_output(lf, fmt)))
        data = self._doc(sections, fmt)
        if fmt == "html":
            # 0.9.73: two files, and both paths go back to the caller so the
            # dialog can name them.
            css_path = os.path.splitext(path)[0] + ".css"
            data = data.replace("__ZT_CSS__", os.path.basename(css_path))
            self._write_private(path, data)
            self._write_private(css_path, self._css_doc())
            return len(data.splitlines()), len(sections), [path, css_path]
        self._write_private(path, data)
        return len(data.splitlines()), len(sections)

    def _css_doc(self):
        """The stylesheet written beside an HTML export (0.9.73)."""
        return ("body{background:#1e1e1e;color:#ddd;font-family:monospace}\n"
                "pre{white-space:pre-wrap}\n"
                "h3{color:#7cc;font-family:sans-serif;"
                "border-bottom:1px solid #444}\n")

    def _workspace(self, *_a):
        d = WorkspaceDialog(self)
        d.run()
        d.destroy()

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
        run_dialog_safely(self.win, "SSH profiles", lambda: SSHDialog(self.win))

    def open_ssh_tab(self, host, port):
        self.open_profile_tab({"type": "ssh", "host": host, "port": port})

    def open_profile_tab(self, p):
        # 0.9.314: a profile that asks for agent forwarding with no agent
        # running used to open a tab that failed with ssh's own "no agent".
        # Say it here, and drop the flag so the connection itself still works.
        if p.get("agent_forward") and not os.environ.get("SSH_AUTH_SOCK"):
            p = dict(p)
            p["agent_forward"] = False
            p["agent_forward_trusted"] = False
            self.flash(loc(self, "No SSH agent is running (SSH_AUTH_SOCK is empty): "
                                 "connecting without agent forwarding",
                           "مفيش SSH agent شغال (SSH_AUTH_SOCK فاضي): الاتصال هيكمل "
                           "من غير تمرير الـagent"))
        # 0.9.210: when the program this profile needs is not installed the
        # tab carries a written note instead of a command line, so the user
        # never sees an internal command echoed and then "command not found".
        _miss = profile_tool_missing(p)
        if _miss:
            cmdline = None
            _note = loc(self, _miss[0], _miss[1])
        else:
            # 0.9.51: the language file is written by a separate short
            # connection first; it never blocks and its failure changes
            # nothing here.
            sync_remote_language(p, "ar" if self.conf.get("language", "en") == "ar" else "en")
            cmdline = build_conn_command(p)
            _note = None
        _argv = profile_argv(cmdline) if cmdline else None
        page = TermPage(self, _argv or (None if cmdline else note_argv(
            _note, loc(self, "press Enter to close this tab",
                       "اضغط Enter عشان تقفل التبويب"))), p.get("term"))
        leaf = page.root_leaf
        if cmdline and not _argv:
            leaf.feed_when_ready((cmdline + "\n").encode())
        if p.get("startup") and cmdline:
            cmd = (p["startup"] + "\n").encode()
            GLib.timeout_add(700, lambda: leaf.feed_when_ready(cmd) and False or False)
        title = p.get("name") or (p.get("type", "ssh") + " " + p["host"])
        # 0.9.73: an ssh tab's HOME is on the other machine
        for _lf in (page.leaves() if hasattr(page, "leaves") else []):
            _lf.session_kind = "ssh"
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

    def _settle_transparency(self, *a):
        """Force the first transparent paint after the window is mapped.

        Measured in the rig: right after the map the pane blended against the
        theme's own window colour (#242424) instead of the desktop, and only a
        real size change made the containers repaint with the transparent
        sheet in effect. So: re-resolve the style on the whole tree, then
        change the size by a few pixels and change it back.
        """
        def _restyle(w):
            try:
                w.reset_style()
            except Exception:
                pass
            try:
                w.queue_draw()
            except Exception:
                pass
            if isinstance(w, Gtk.Container):
                for ch in w.get_children():
                    _restyle(ch)

        def _nudge():
            try:
                _restyle(self.win)
                w, h = self.win.get_size()
                self.win.resize(w + 6, h + 2)
                GLib.timeout_add(80, lambda: (self.win.resize(w, h), False)[1])
            except Exception:
                pass
            return False
        GLib.timeout_add(500, _nudge)

    def _settings(self, a, p):
        d = SettingsDialog(self.win); d.run(); d.destroy()
    def _runbooks(self, a, p):
        d = RunbookDialog(self.win); d.run(); d.destroy()
    def _about(self, a, p):
        """0.9.280: our own About window, not Gtk.AboutDialog.

        Gtk.AboutDialog adds a "license" button whose label comes from the
        system's GTK translation, not from this app, so an Arabic window kept
        one English word no matter how the dialog was walked (0.9.276-0.9.279
        tried three ways). Everything the user reads is ours now.
        """
        ar = self.conf.get("language", "en") == "ar"
        L = (lambda en, ara: ara) if ar else (lambda en, ara: en)
        d = Gtk.Dialog(title=L("About zterminal", AR_ABOUT_TITLE),
                       transient_for=self.win, flags=Gtk.DialogFlags.MODAL)
        zt_skin(d)
        d.set_default_size(460, -1)
        d.add_button(L("Close", AR_ABOUT_CLOSE), Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        box.set_spacing(10)
        box.set_border_width(16)
        name = Gtk.Label(xalign=0.5)
        name.set_markup("<b>zterminal %s</b>" % VERSION)
        box.add(name)
        who = Gtk.Label(label=BRAND, xalign=0.5)
        box.add(who)
        sep = Gtk.Separator()
        box.add(sep)
        about = Gtk.Label(label=(ABOUT_COMMENTS_AR if ar else ABOUT_COMMENTS),
                          xalign=0)
        about.set_line_wrap(True)
        about.set_max_width_chars(52)
        box.add(about)
        lic = Gtk.Label(xalign=0)
        lic.set_text(L("License", "الرخصة") + ": " +
                     L("free software, no warranty",
                       "برنامج حر، من غير أي ضمان"))
        box.add(lic)
        d.show_all()
        d.run()
        d.destroy()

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


# 0.9.100: a freeze on someone else's machine has to arrive as data. The main
# loop answers a pulse every couple of seconds; when it stops answering, every
# thread's stack goes to a small log next to the settings.
FREEZE_WD = None
FREEZE_PREFIX = "zterminal-freeze-"


class FreezeWatchdog:
    def __init__(self, logdir, threshold=5.0, period=2.0, keep=3,
                 max_bytes=262144):
        self.logdir = logdir
        self.threshold = threshold
        self.period = period
        self.keep = keep
        self.max_bytes = max_bytes
        self._last = time.monotonic()
        self._stop = threading.Event()
        self._thread = None
        self._warned = 0.0

    def _pulse(self):
        self._last = time.monotonic()
        return False

    def _run(self):
        while not self._stop.wait(self.period):
            try:
                GLib.idle_add(self._pulse)
            except Exception:
                pass
            late = time.monotonic() - self._last
            if late >= self.threshold and (time.monotonic() - self._warned) > 30.0:
                self._warned = time.monotonic()
                self.dump("main loop did not answer for %.1fs" % late)

    def dump(self, why):
        try:
            os.makedirs(self.logdir, exist_ok=True)
            name = FREEZE_PREFIX + time.strftime("%Y%m%d-%H%M%S") + ".log"
            path = os.path.join(self.logdir, name)
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                f.write("zterminal %s freeze dump\n" % VERSION)
                f.write("when: %s\npid: %d\nwhy: %s\n\n"
                        % (time.strftime("%Y-%m-%d %H:%M:%S"), os.getpid(), why))
                try:
                    import faulthandler
                    faulthandler.dump_traceback(file=f, all_threads=True)
                except Exception as e:
                    f.write("stack dump failed: %r\n" % (e,))
                f.write("\nconfig: %s\n" % CONF_PATH)
            if os.path.getsize(tmp) > self.max_bytes:
                with open(tmp, "rb") as f:
                    head = f.read(self.max_bytes)
                with open(tmp, "wb") as f:
                    f.write(head)
            os.replace(tmp, path)
            self._prune()
            return path
        except Exception:
            return None

    def _prune(self):
        try:
            files = sorted(glob.glob(os.path.join(self.logdir, FREEZE_PREFIX + "*.log")))
            for old in files[:-self.keep] if self.keep > 0 else files:
                try:
                    os.remove(old)
                except Exception:
                    pass
        except Exception:
            pass

    def start(self):
        if self._thread is not None:
            return
        self._stop.clear()
        self._last = time.monotonic()
        self._thread = threading.Thread(target=self._run, name="zt-freeze",
                                        daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread = None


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


def _activate_running(action_name):
    """Ask a running zterminal to run one of its app actions."""
    try:
        conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        conn.call_sync(
            "dev.zeyadhossam.zterminal",
            "/dev/zeyadhossam/zterminal",
            "org.gtk.Actions", "Activate",
            GLib.Variant("(sava{sv})", (action_name, [], {})),
            None, Gio.DBusCallFlags.NONE, 3000, None)
        return True
    except Exception as e:
        print("zterminal: no running zterminal on this session (%s)" % e)
        return False


def selftest():
    """0.9.162: the smoke suite behind `zterminal --selftest`.

    Each check compares the shipped code against something outside it - the
    installed package version, the literal terminal commands, the Arabic
    store - so a broken build goes red instead of looking fine. Exit code is
    1 when anything is red.
    """
    import subprocess
    red = 0
    rows = []

    def chk(name, ok, detail=""):
        nonlocal red
        if not ok:
            red += 1
        rows.append((name, bool(ok), detail))

    def has_arabic(txt):
        return bool(txt) and any("؀" <= ch <= "ۿ" for ch in txt)

    try:
        out = subprocess.run(["dpkg-query", "-W", "-f=${Version}", "zterminal"],
                             capture_output=True, text=True, timeout=10)
        pkg = (out.stdout or "").strip()
        chk("version matches the installed package", pkg == VERSION,
            "package %r, module %r" % (pkg, VERSION))
    except Exception as e:
        chk("version matches the installed package", False, "dpkg-query: %r" % (e,))

    bad = [k for k, v in TEXT.items() if not has_arabic(v)]
    chk("every chrome string has Arabic", not bad,
        "%d bad: %s" % (len(bad), bad[:3]))

    class _Ar(object):
        conf = {"language": "ar"}

    class _En(object):
        conf = {"language": "en"}

    chk("t() returns Arabic in Arabic mode", has_arabic(t(_Ar(), "Language")),
        repr(t(_Ar(), "Language")))
    chk("t() passes English through", t(_En(), "Language") == "Language",
        repr(t(_En(), "Language")))

    c = load_conf()
    missing = [k for k in DEFAULT_CONF if k not in c]
    chk("config has every default key", not missing, "missing %s" % (missing,))
    chk("opacity default is opaque", DEFAULT_CONF.get("opacity") == 100,
        repr(DEFAULT_CONF.get("opacity")))

    want = [["gsettings", "set", "org.gnome.desktop.default-applications.terminal",
             "exec", "zterminal"],
            ["gsettings", "set", "org.gnome.desktop.default-applications.terminal",
             "exec-arg", "-e"]]
    chk("gsettings commands are the documented ones",
        gnome_default_terminal_cmds() == want, repr(gnome_default_terminal_cmds()))

    src = ""
    try:
        with open(os.path.realpath(__file__)) as f:
            src = f.read()
    except Exception as e:
        src = ""
        chk("source readable", False, repr(e))
    if src:
        # 0.9.163: the searched string is assembled at run time. Written as one
        # literal it was also matched inside this very check, so the test
        # stayed green with the dialog's command replaced by another binary.
        _alt = "update-alternatives --set x-terminal-emulator " + "/usr/bin/zterminal"
        _hits = [ln for ln in src.splitlines()
                 if _alt in ln and not ln.lstrip().startswith("#")]
        chk("update-alternatives line present in the code", bool(_hits),
            "%d line(s)" % len(_hits))

    bad = [k for k, d in CHORD_DESC.items() if not has_arabic(TEXT.get(d, ""))]
    chk("every chord row has Arabic", not bad, "%d bad: %s" % (len(bad), bad[:4]))

    # 0.9.164: the ZMODEM engine has its own test that runs a real transfer
    # over a socket and then refuses a deliberately corrupted block, so this
    # line goes red if either half breaks.
    zt = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                      "test", "zmodem_test.py")
    okz, detz = False, "missing %s" % zt
    if os.path.exists(zt):
        try:
            pr = subprocess.run([sys.executable, zt], capture_output=True,
                                text=True, timeout=180)
            okz = pr.returncode == 0
            lines = [l for l in (pr.stdout or "").splitlines() if l.strip()]
            detz = lines[-1] if lines else (pr.stderr or "")[-160:]
        except Exception as e:
            detz = repr(e)
    chk("zmodem roundtrip and CRC refusal", okz, detz)

    detail = ""
    ok_term = False
    try:
        term = Vte.Terminal()
        fg = Gdk.RGBA(); fg.parse("#ffffff")
        bg = Gdk.RGBA(); bg.parse("#000000"); bg.alpha = 0.0
        term.set_colors(fg, bg, [])
        ok_term = True
    except Exception as e:
        detail = repr(e)
    chk("a terminal builds with a see-through background", ok_term, detail)

    green = 0
    for name, ok, detail in rows:
        if ok:
            green += 1
            print("\033[32mPASS\033[0m %s" % name)
        else:
            print("\033[31mFAIL\033[0m %s%s" % (name, ("  <- " + detail) if detail else ""))
    print("\n%d green, %d red  (zterminal %s)" % (green, red, VERSION))
    return 1 if red else 0


def gate_selftest(argv=None):
    """row 200: `zterminal --self-test` runs the shipped gate.

    The gate lives in /usr/lib/zterminal/test (it ships in the package on
    purpose - the proof is made on the unpacked package itself). Hunting for
    that folder is the user's problem this removes: one command runs every
    test the package carries, prints one line per test and a total, and exits
    non-zero when anything is red.

    A test that skips is reported as SKIP and is neither green nor red: a
    SKIP means this machine cannot measure that thing (no poppler, no fzf),
    not that the code is wrong. A display is needed because the tests build
    real GTK windows; without DISPLAY the run goes through xvfb-run when it
    exists, and says so plainly when it does not."""
    import subprocess
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    tdir = os.environ.get("ZTERMINAL_TEST_DIR") or os.path.join(
        os.path.dirname(os.path.realpath(__file__)), "test")
    if not os.path.isdir(tdir):
        print("No test folder at %s. This package was built without the "
              "tests, so there is nothing to run." % tdir, file=sys.stderr)
        return 2
    tests = sorted(f for f in os.listdir(tdir) if f.endswith("_test.py"))
    if not tests:
        print("No *_test.py files in %s." % tdir, file=sys.stderr)
        return 2
    head = []
    if not os.environ.get("DISPLAY"):
        runner = shutil.which("xvfb-run")
        if runner:
            head = [runner, "-a"]
        else:
            print("No display and no xvfb-run: the tests open real windows, so "
                  "they cannot run here. Install xvfb or run inside a desktop "
                  "session.", file=sys.stderr)
            return 2
    green, red, skip = [], [], []
    rows = []
    for name in tests:
        path = os.path.join(tdir, name)
        cmd = head + [sys.executable, path]
        out = ""
        try:
            pr = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=300)
            out = (pr.stdout or "") + (pr.stderr or "")
            code = pr.returncode
        except subprocess.TimeoutExpired:
            out, code = "timeout after 300s", 124
        except Exception as e:
            out, code = repr(e), 125
        lines = [l for l in out.splitlines() if l.strip()]
        last = lines[-1] if lines else ""
        if code == 0 and ("SKIP" in last.upper() or
                          any(l.strip().upper().startswith("SKIP:")
                              for l in lines)):
            state = "SKIP"
            skip.append(name)
        elif code == 0:
            state = "PASS"
            green.append(name)
        else:
            state = "FAIL"
            red.append(name)
        rows.append({"test": name, "state": state, "exit": code,
                     "last": last[:200],
                     "fails": [l for l in lines if l.startswith("FAIL ")][:6]})
        if not as_json:
            colour = {"PASS": "\033[32m", "FAIL": "\033[31m",
                      "SKIP": "\033[33m"}[state]
            print("%s%s\033[0m %s%s" % (colour, state, name,
                                         ("  <- " + last) if last and
                                         state != "PASS" else ""), flush=True)
    if as_json:
        import json as _json
        print(_json.dumps({"version": VERSION, "test_dir": tdir,
                           "pass": len(green), "fail": len(red),
                           "skip": len(skip), "tests": rows}, indent=1))
    else:
        print("\n%d pass, %d fail, %d skip  (%d tests, zterminal %s)"
              % (len(green), len(red), len(skip), len(tests), VERSION))
        if red:
            print("A failing test names its own check above; nothing was "
                  "changed by this run.")
    return 1 if red else 0


def main():
    if "--self-test" in sys.argv or "--gate" in sys.argv:
        # row 200: the gate, from the shipped package, one command.
        return gate_selftest()
    if "--selftest" in sys.argv:
        return selftest()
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
    global FREEZE_WD
    try:
        if load_conf().get("freeze_watchdog", True):
            FREEZE_WD = FreezeWatchdog(CONF_DIR)
            FREEZE_WD.start()
    except Exception:
        FREEZE_WD = None
    try:
        import signal as _sig
        _sig.signal(_sig.SIGUSR1, lambda *a: (FREEZE_WD and
                                              FREEZE_WD.dump("SIGUSR1")))
    except Exception:
        pass
    argv = list(sys.argv)
    if "--quake-toggle" in argv:
        # ask the running instance to drop down / roll up, then exit
        sys.exit(0 if _activate_running("quake-toggle") else 1)
    if "--quake-off" in argv:
        sys.exit(0 if _activate_running("quake-off") else 1)
    if "--quake" in argv:
        # v0.9.27: the window belongs to the running instance, so a second
        # process cannot just set a flag - ask it to go quake over D-Bus.
        # Nothing running: start normally with _QUAKE set, as before.
        if _activate_running("quake"):
            sys.exit(0)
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
