#!/usr/bin/env python3
"""zterminal - Developed by Eng. Zeyad Hossam.
A modern terminal: tabs, splits, GUI settings, runbooks, image/transparency."""
import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
import json, os, sys, re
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
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
from gi.repository import Gtk, Vte, GLib, Gdk, Gio, Pango, GdkPixbuf, GObject
from gi.repository import PangoCairo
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

DEFAULT_CONF = {"opacity": 100, "bg_image": "", "chord_prefix": "<Ctrl><Shift>b",
                "font": "Monospace 11", "shell": "", "language": "en", "color_scheme": "Z Dark",
                "ligatures": False, "progress_osc94": False,
                "close_on_exit": True, "bg_dim": 0}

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
        "record":"سجّل رن بوك","stoprec":"وقف التسجيل","rec_on":"● تسجيل",
        "export":"تصدير الرن بوك","bgc":"لون الخلفية","fgc":"لون النص",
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
    "Terminal progress reports (OSC 9;4: a thin bar above the pane; applies to "
    "new tabs)":
        "تقارير تقدم الطرفية (OSC 9;4: شريط رفيع فوق الجزء؛ بيطبق على "
        "التبويبات الجديدة)",
    "Font ligatures (needs a ligature font like Fira Code; applies after "
    "restarting zterminal)":
        "وصلات الحروف في الخط (محتاج خط فيه وصلات زي Fira Code؛ بيطبق بعد "
        "إعادة تشغيل zterminal)",
    "Notify when a long command finishes": "نبهني لما أمر طويل يخلص",
    'Ctrl+Alt+T and Open in Terminal: set': 'اختصار \u2068Ctrl+Alt+T\u2069 و \u2068Open in Terminal\u2069: اتضبط',
    'Ctrl+Alt+T and Open in Terminal: not set (gsettings missing or not GNOME)': 'اختصار \u2068Ctrl+Alt+T\u2069 و \u2068Open in Terminal\u2069: ماتضبطش (\u2068gsettings\u2069 مش موجود أو مش \u2068GNOME\u2069)',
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
    "Right": "يمين",
    # 0204: one language at a time on the row label, like every other row
    "Language": "اللغة",
}

# 0.9.41: the strings the seven dialogs build. Same table, same
# lookup, so a label, a button, a placeholder, a tooltip and a combo
# item all resolve through t().
DIALOG_TEXT = {'Save': 'حفظ', 'Delete': 'امسح', 'Open': 'افتح', 'Run': 'شغّل', 'New': 'جديد', 'Connect': 'اتصل', 'Replay': 'إعادة العرض', 'Lock': 'اقفل', 'Scan folder': 'دوّر على مجلد', 'Shell settings (zeroshell)': 'إعدادات الشل (zeroshell)', 'Prompt': 'البرومبت', 'Colors': 'الألوان', 'Options': 'الخيارات', 'Aliases': 'الاختصارات', 'History': 'السجل', 'Prompt symbol': 'رمز البرومبت', 'Prompt theme': 'ثيم البرومبت', 'Reset colors to defaults': 'إرجاع الألوان للافتراضي', 'Revert to values when opened': 'إرجاع للقيم وقت الفتح', 'Reload from files': 'إعادة القراءة من الملفات', 'Save aliases (applies live)': 'حفظ الاختصارات (بيطبق فورًا)', 'History lives in ~/.zeroshell_history': 'السجل محفوظ في ~/.zeroshell_history', 'Clear history (live shell + file)': 'امسح السجل (الشل الحالي والملف)', 'item': 'العنصر', 'colour': 'اللون', 'value and where it comes from': 'القيمة ومنين جاية', 'when opened': 'لما اتفتح', 'AUTO_CD': 'AUTO_CD — تغيير المجلد من غير ما تكتب cd', 'CORRECT': 'CORRECT — تصحيح غلطات الكتابة في الأوامر', 'HIST_IGNORE_DUPS': 'HIST_IGNORE_DUPS — ميكررش نفس الأمر في السجل', 'EXTENDED_GLOB': 'EXTENDED_GLOB — أنماط توسيع أوسع في الشل', 'DANGER_CONFIRM': 'DANGER_CONFIRM — يسأل قبل الأمر الخطير', 'GHOST_COMPLETION': 'GHOST_COMPLETION — اقتراح باقي الأمر وانته بتكتب', 'yellow': 'أصفر', 'red': 'أحمر', 'green': 'أخضر', 'magenta': 'ماجنتا', 'cyan': 'سماوي', 'white': 'أبيض', 'blue': 'أزرق', 'brightblack': 'أسود فاتح', 'theme default': 'افتراضي الثيم', 'showing the colours zeroshell uses now. Files read: ~/.zeroshell/colors, /etc/zeroshell/zeroshellrc, ~/.zeroshellrc': 'بيعرض الألوان اللي zeroshell بيستخدمها دلوقتي. الملفات المقروءة: ~/.zeroshell/colors، /etc/zeroshell/zeroshellrc، ~/.zeroshellrc', 'SSH profiles': 'بروفايلات SSH', 'No profiles yet - add one below': 'مفيش بروفايلات لسه، ضيف واحد تحت', 'X11 forwarding (ssh -X)': 'تمرير X11 (ssh -X)', 'Scan serial ports': 'دوّر على منافذ السيريال', 'Key file...': 'ملف المفتاح...', 'Import ~/.ssh/config': 'استورد ~/.ssh/config', 'name': 'الاسم', 'keepalive seconds (optional, e.g. 30)': 'ثواني الـkeepalive (اختياري، مثلًا 30)', 'startup command (optional)': 'أمر يشتغل عند البداية (اختياري)', 'forwards: 8080:localhost:80, R 9090:db:90': 'التمريرات: 8080:localhost:80، R 9090:db:90', 'jump host user@jumphost (optional)': 'جهاز العبور user@jumphost (اختياري)', 'password (optional, saved in ssh.json, mode 0600, NOT encrypted)': 'كلمة السر (اختياري، بتتحفظ في ssh.json بصلاحية 0600، ومش مشفرة)', 'key file (optional, ssh)': 'ملف المفتاح (اختياري، ssh)', 'port (22) / baud for serial': 'البورت (22) / الباود للسيريال', 'user@host (or /dev/ttyUSB0 for serial)': 'user@host (أو /dev/ttyUSB0 للسيريال)', 'Runbooks': 'دفاتر التشغيل', 'No runbooks yet - record or type commands and Save': 'مفيش دفاتر تشغيل لسه، سجّل أو اكتب الأوامر واضغط حفظ', 'Recorded sessions:': 'الجلسات المسجلة:', 'No recorded sessions yet': 'مفيش جلسات مسجلة لسه', 'Build + open HTML': 'اعمل HTML وافتحه', 'runbook name': 'اسم الدفتر', 'English explanation': 'الشرح بالإنجليزي', 'Save explanation': 'حفظ الشرح', 'Reset to generated': 'إرجاع للمولّد', 'Export PDF': 'تصدير PDF', 'Export Markdown': 'تصدير Markdown', 'Sessions, snippets, output': 'الجلسات والمقتطفات والمخرجات', 'session name': 'اسم الجلسة', 'Save current tabs': 'احفظ التبويبات الحالية', 'Opening a session adds new tabs, your current tabs stay.': 'فتح جلسة بيضيف تبويبات جديدة، والتبويبات الحالية بتفضل زي ما هي.', 'snippet name': 'اسم المقتطف', 'Save snippet': 'حفظ المقتطف', 'Type into terminal': 'اكتبه في الطرفية', 'Type + Enter': 'اكتب + Enter', 'Snippets are typed, never run, unless you press Type + Enter.': 'المقتطفات بتتكتب بس ومش بتتنفذ، إلا لو ضغطت اكتب + Enter.', 'Save output to a file...': 'احفظ المخرجات في ملف...', 'Broadcast input': 'بث الإدخال', 'Output / broadcast': 'المخرجات / البث', 'This pane': 'الجزء ده', 'Text (no colors)': 'نص (من غير ألوان)', 'to ALL panes and tabs': 'لكل الأجزاء والتبويبات', 'Secrets vault': 'خزنة الأسرار', 'passphrase': 'كلمة السر', 'type the passphrase again (new vault)': 'اكتب كلمة السر تاني (خزنة جديدة)', 'Create vault': 'اعمل خزنة', 'no vault yet - unlocking will create one': 'مفيش خزنة لسه، فتحها هيعمل واحدة جديدة', 'Backup vault': 'خد نسخة من الخزنة', 'Restore from backup': 'رجّع من نسخة', 'Forgot passphrase / reset vault': 'نسيت كلمة السر / إعادة ضبط الخزنة', 'secret value (hidden)': 'قيمة السر (مخفية)', 'Save entry': 'حفظ المدخل', 'Copy selected': 'انسخ المحدد', 'Delete selected': 'امسح المحدد', 'Virtual machines': 'الأجهزة الوهمية', 'folder with .vmx / .vbox / Vagrantfile (auto-scan also runs)': 'مجلد فيه .vmx / .vbox / Vagrantfile (البحث التلقائي بيشتغل كمان)', 'ssh user (remembered)': 'مستخدم SSH (بيتفتكر)', 'Plugins': 'الإضافات', 'Reload plugins': 'إعادة تحميل الإضافات', 'Open plugins folder': 'افتح مجلد الإضافات'}
TEXT.update(DIALOG_TEXT)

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
})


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
 'quick jump (Ctrl+J)': 'انتقال سريع بين المجلدات (Ctrl+J)',
 'reboot (vagrant reload / provider reset)': 'يعيد تشغيل الجهاز الوهمي (vagrant reload أو reset من المزوّد)',
 'rebuild the recorded session and open the HTML runbook': 'يبني الجلسة المسجلة من جديد ويفتح الرن بوك بصيغة HTML',
 'show/hide hidden files': 'تخفي أو تظهر الملفات المخفية اللي بتبدأ بنقطة',
 'sort: name -> size -> mtime -> type': 'ترتيب الملفات: بالاسم، بعدين الحجم، بعدين تاريخ التعديل، بعدين النوع',
 'ssh (zssh) tab - IP is auto-detected, user remembered; asks only for the password': 'تبويب SSH: بيكشف الـIP لوحده ويفتكر المستخدم، ومبيطلبش غير كلمة السر',
 'suspend to disk': 'يوقف الجهاز ويحفظ حالته على القرص',
 'upload a local file to the remote': 'يرفع ملف من جهازك للجهاز البعيد',
 'upload new/changed files of the local folder to the remote folder (never deletes)': 'يرفع الملفات الجديدة أو اللي اتعدلت من المجلد المحلي للبعيد، ومبيمسحش حاجة',
})


_CURRENT_APP = [None]


def _tt(widget, text):
    """The tooltip line in the interface language. The widget's own app wins,
    then the running app, so a tooltip can never fall back to English just
    because the widget is not a child of the window yet."""
    if not isinstance(text, str):
        return text
    app = getattr(widget, "app", None) or _CURRENT_APP[0]
    return t(app, text)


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
_BI_AR = re.compile(r"[\u0600-\u06FF]")
_BI_ALNUM = re.compile(r"[A-Za-z0-9]")
# 0.9.43: a run carries its internal single spaces, so a path
# with a space in it ("~/Virtual Machines") stays one token.
_BI_RUN = re.compile(r"[~/.A-Za-z0-9#][A-Za-z0-9:./@_+\-~*?%$=#,]*"
                     r"(?:[ ][A-Za-z0-9:./@_+\-~*?%$=#][A-Za-z0-9:./@_+\-~*?%$=#,]*)*")
# 0.9.43: punctuation that belongs to the sentence, not to the
# token, is never taken inside the isolate.
_BI_TAIL = "[:,;.!?\u060c\u061b"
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
        out.append(text[pos:m.start()])
        out.append("\u2068" + body + "\u2069")
        out.append(tail)
        pos = m.end()
    out.append(text[pos:])
    return "".join(out)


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
    try:
        if w.get_xalign() < 0.99:
            w.set_xalign(1.0)
    except Exception:
        pass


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
                            and not isinstance(self.get_parent(), Gtk.Button)
                            and self.get_xalign() < 0.99):
                        self.set_xalign(1.0)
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


def ask_yes(parent, title, text, yes="Continue", no="Cancel"):
    """0.9.58: one confirm dialog for every action that replaces or removes
    something. The caller names exactly what goes; the safe answer is the
    default, so Enter never destroys anything."""
    m = Gtk.MessageDialog(transient_for=parent, modal=True,
                          message_type=Gtk.MessageType.WARNING, text=title)
    m.format_secondary_text(text)
    m.add_button(no, Gtk.ResponseType.CANCEL)
    m.add_button(yes, Gtk.ResponseType.OK)
    m.set_default_response(Gtk.ResponseType.CANCEL)
    # focus the safe button too: the default only covers Enter on some
    # themes, and a focused Delete would fire on the first key press
    btn = m.get_widget_for_response(Gtk.ResponseType.CANCEL)
    if btn is not None:
        btn.grab_focus()
    r = m.run()
    m.destroy()
    return r == Gtk.ResponseType.OK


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
        if isinstance(w, Gtk.Label):
            # 0.9.43: one() returns as soon as it has localized a string, so
            # the right-leading rule is applied here instead.
            try:
                cur = w.get_text()
            except Exception:
                cur = None
            if (isinstance(cur, str) and _BI_AR.search(cur)
                    and not isinstance(w.get_parent(), Gtk.Button)):
                try:
                    if w.get_xalign() < 0.99:
                        w.set_xalign(1.0)
                except Exception:
                    pass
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
    localize(app, d)


_AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤"
                           "٥٦٧٨٩")


def ar_num(app, n):
    """A number written in the interface language: Arabic-Indic digits in
    Arabic mode, plain digits otherwise."""
    s = str(n)
    try:
        if app is not None and app.conf.get("language", "en") == "ar":
            return s.translate(_AR_DIGITS)
    except Exception:
        pass
    return s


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
    return "%d of %d entries" % (shown, total)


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
                     "zoom-reset": "<Ctrl>0",
                     "ssh-profiles": "<Ctrl><Shift>h",
                     "palette": "<Ctrl><Shift>p",
                     "find-files": "<Ctrl><Shift>g",
                     "focus-left": "<Ctrl><Alt>Left",
                     "focus-right": "<Ctrl><Alt>Right",
                     "focus-up": "<Ctrl><Alt>Up",
                     "focus-down": "<Ctrl><Alt>Down"}
ZOOM_STEP = 1.1
ZOOM_MIN, ZOOM_MAX = 0.5, 3.0
SHORTCUT_LABELS = {"new-tab": "New tab", "split-h": "Split right",
                   "split-v": "Split down", "close-tab": "Close pane",
                   "search": "Search scrollback", "files": "File manager",
                   "keys": "Extra keys row", "zoom-in": "Zoom in (bigger font)",
                   "zoom-out": "Zoom out (smaller font)", "zoom-reset": "Zoom reset",
                   "ssh-profiles": "SSH profiles",
                   "palette": "Command palette",
                   "find-files": "Find in file list (any pane)",
                   "focus-left": "Focus the pane on the left",
                   "focus-right": "Focus the pane on the right",
                   "focus-up": "Focus the pane above",
                   "focus-down": "Focus the pane below"}
# 0.9.7: multi-chord shortcuts - prefix chord, then one of these keys
CHORD_TABLE = {"c": "new-tab", "x": "close-tab", "bar": "split-h",
               "minus": "split-v", "f": "files", "s": "search",
               "k": "keys", "z": "zoom-reset", "g": "find-files",
               "h": "focus-left", "l": "focus-right",
               "j": "focus-down", "i": "focus-up"}
CHORD_HELP = ("chord keys: c new tab, x close pane, bar (|) split right, "
              "minus (-) split down, f files, s search, k keys, z zoom reset, "
              "g find files, h l i j move focus left right up down")


# 0.9.39: what each shortcut is for, separate from its label.
SHORTCUT_DESC = {
    'new-tab': 'a second shell without losing the one you are in',
    'split-h': 'two panes side by side when you compare two things at once',
    'split-v': 'one pane above the other when you follow a log under the command',
    'close-tab': 'closes the pane you are in; the shell inside it ends with it',
    'search': 'looks through what already scrolled past when the answer went by',
    'files': 'the file manager opens on the folder you are working in',
    'keys': 'the extra keys row, for keys your keyboard does not have',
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
        if shutil.which("zt-serial"):
            return "zt-serial %s %s" % (dev, baud)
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
    parts = [exe, "-p", q(str(p.get("port") or "22"))]
    if p.get("password") and p.get("name"):
        # 0.9.22: a profile with a saved password must really offer it.
        # SSH_ASKPASS_REQUIRE=force feeds ssh's password prompt from
        # zt-askpass (reads the profile by name; the secret is not on this
        # line, in history or in the process list). Key first, then password.
        ap = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zt-askpass")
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


def build_lang_sync_command(p, lang):
    """The one-shot setup line: no TTY, nothing to answer, write and exit."""
    q = GLib.shell_quote
    parts = shlex.split(build_conn_command(p))
    host = parts[-1]
    opts = ["-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5"]
    remote = ("mkdir -p ~/.config/zeroshell && printf %%s %s > "
              "~/.config/zeroshell/language" % lang)
    return " ".join(parts[:-1] + opts + [host, q(remote)])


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
        # 0.9.23: write the flag to EVERY config location we can. The shell
        # hooks used to read the primary copy first, so a stale primary that
        # could not be rewritten (root-owned dir after a sudo run) sent every
        # recorded command to an old log: Record looked like it did nothing.
        _flag = "ZR_LOG=%s\nZR_PY=%s\n" % (
            self.log, os.path.join(os.path.dirname(os.path.abspath(__file__)),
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

def load_conf():
    try:
        with open(conf_read_path("config.json")) as f:
            c = json.load(f)
        for k, v in DEFAULT_CONF.items():
            c.setdefault(k, v)
        return migrate_conf(c)
    except Exception:
        return migrate_conf(dict(DEFAULT_CONF))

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

def pick_shell(conf):
    if conf.get("shell") and os.path.exists(conf["shell"]):
        return conf["shell"]
    if os.path.exists("/usr/lib/zeroshell/zeroshell.py"):
        return "/usr/lib/zeroshell/zeroshell.py"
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
class Osc94Tap:
    MARK = b"\x1b]9;4;"
    RX = re.compile(rb"\x1b\]9;4;(\d+)(?:;(\d*))?(?:\x07|\x1b\\)")
    MAXBUF = 4096

    def __init__(self, leaf):
        self.leaf = leaf
        self.mb = self.sb = self.ma = None
        self.pid = None
        self.buf = b""
        self.watches = []
        self.closed = False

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
            try:
                os.write(self.sb, keep)
            except OSError:
                return False
        return True

    def _scan(self, data):
        """Strip OSC 9;4 reports, hand the state to the leaf, return the rest."""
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

    def _in(self, fd, cond):
        try:
            data = os.read(fd, 65536)
        except OSError:
            return False
        if not data:
            return False
        try:
            os.write(self.ma, data)
        except OSError:
            return False
        return True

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
    def __init__(self, app, argv=None):
        super().__init__()
        self.app = app
        self.argv = argv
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
        self.term.connect("button-press-event", self._click)
        self.term.connect("key-press-event", self._key_press)
        self.term.show()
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
        self.shell_cmd = " ".join(cmd)
        self.via_hook = bool(
            self.shell_cmd.endswith("--rcfile " + BASHRC)
            or (" bash --rcfile " in " " + self.shell_cmd + " ")
            or ("zeroshell" in self.shell_cmd))   # zeroshell >= 1.20.6 hook
        env = ["TERM=xterm-256color", "COLORTERM=truecolor",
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
        self._spawned = False
        self._pending_feed = []
        if self._tap is not None:
            self._tap.stop()
            self._tap = None
        if (self.app.conf.get("progress_osc94")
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
                if term.get_has_selection():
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
        try:
            got = term.get_text_range(0, 0, 100000, -1, None)
            cands.append(got[0] if isinstance(got, tuple) else (got or ""))
        except Exception as e:
            log_crash_line("get_text_range failed: %r" % (e,))
        try:
            got = term.get_text()
            cands.append(got[0] if isinstance(got, tuple) else (got or ""))
        except Exception as e:
            log_crash_line("get_text failed: %r" % (e,))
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
        if not self.term.get_has_selection():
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

    def _draw_bg(self, w, cr):
        pb = self._bg_pb
        if pb is None:
            return False
        a = w.get_allocation()
        iw, ih = pb.get_width(), pb.get_height()
        if not iw or not ih or a.width < 2 or a.height < 2:
            return False
        sc = max(a.width / float(iw), a.height / float(ih))
        cr.save()
        cr.translate((a.width - iw * sc) / 2.0, (a.height - ih * sc) / 2.0)
        cr.scale(sc, sc)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
        try:
            dim = int(self.app.conf.get("bg_dim", 0))
        except Exception:
            dim = 0
        if dim > 0:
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
        bg.alpha = 0.0 if _img else c["opacity"] / 100.0
        fg = Gdk.RGBA(); fg.parse(pal["fg"])
        self.term.set_colors(fg, bg, rgba_list(pal["colors"]))
        self.term.set_bold_is_bright(True)
        self.term.set_font(Pango.FontDescription(c["font"]))
        self.term.set_font_scale(float(c.get("font_scale", 1.0)))
        img = c.get("bg_image") or ""
        if img and os.path.exists(img):
            try:
                self.term.set_clear_background(False)
            except Exception:
                pass
            try:
                self._bg_pb = GdkPixbuf.Pixbuf.new_from_file(img)
            except Exception:
                self._bg_pb = None
            self.term.queue_draw()
            uri = GLib.filename_to_uri(os.path.abspath(img), None)
            self.css.load_from_data((".zterm-bg-%d { background-image: url('%s');"
                                     " background-size: cover; }" % (id(self), uri)).encode())
            ctx = self.get_style_context()
            for cls in ctx.list_classes():
                ctx.remove_class(cls)
            ctx.add_class("zterm-bg-%d" % id(self))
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
            p.set_position(size // 2)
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
        self.pack_start(self.entry, False, False, 0)
        nb = glyph_button("down")
        nb.connect("clicked", lambda b: self.search(1))
        pb = glyph_button("up")
        pb.connect("clicked", lambda b: self.search(-1))
        xb = glyph_button("close")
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
        self.bmk = Gtk.MenuButton()
        self.bmk.set_image(Glyph("bookmark"))
        self.bmk.set_tooltip_text(_tt(self.bmk, "bookmarks"))
        self.bmk.set_popup(self._bookmarks_menu())
        top.pack_end(self.bmk, False, False, 0)
        self.jump_btn = glyph_button("jump")
        self.jump_btn.set_tooltip_text(_tt(self.jump_btn, "quick jump (Ctrl+J)"))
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
        self.tasks_btn = Gtk.Button(label="Tasks")
        self.tasks_btn.set_tooltip_text(_tt(self.tasks_btn, 
            "file operations: one row each, progress and cancel"))
        self.tasks_btn.connect("clicked", lambda _b: self._tasks_dialog())
        top.pack_end(self.tasks_btn, False, False, 0)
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
        self.find_name = HintEntry("name pattern (fd)")
        self.find_name.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_name, True, True, 0)
        self.find_text = HintEntry("content text (rg)")
        self.find_text.connect("activate", self._find_run)
        self.find_bar.pack_start(self.find_text, True, True, 0)
        go = Gtk.Button(label="Find")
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
                             ("with", "open with: pick the app", self._open_with_menu),
                             ("link", "link the selection into a folder (symlink/hardlink)", self._link_dialog),
                             ("up^", "upload a local file to the remote", self._upload),
                             ("sync", "upload new/changed files of the local folder to the remote folder (never deletes)", self._sync_up),
                             ("dnv", "download the selected remote file", self._download)):
            b = Gtk.Button(label=lbl)
            b.set_tooltip_text(_tt(b, tip))
            b.connect("clicked", fn)
            ops2.pack_start(b, True, True, 0)
        b = Gtk.Button(label="c>")
        b.set_tooltip_text(_tt(b, "copy the selection to the other pane (dual view)"))
        b.connect("clicked", self._copy_to_other)
        ops2.pack_start(b, True, True, 0)
        ops2_sw = Gtk.ScrolledWindow()
        ops2_sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        ops2_sw.set_propagate_natural_height(True)
        ops2_sw.set_shadow_type(Gtk.ShadowType.NONE)
        ops2_sw.add(ops2)
        self.pack_start(ops2_sw, False, False, 0)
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
        if ctrl and key in ("f", "F"):
            self._find_toggle()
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
    # ---------- 0.9.31: parallel tasks ----------
    def _task_by_id(self, tid):
        for t in self.tasks:
            if t["id"] == tid:
                return t
        return None

    def _tasks_label(self):
        live = [t for t in self.tasks if t["state"] == "running"]
        self.tasks_btn.set_label(
            "Tasks (%d)" % len(live) if live else "Tasks")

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

    def _task_copy_any(self, src, dst, task):
        if os.path.isdir(src) and not os.path.islink(src):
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
        else:
            self._task_copy_file(src, dst, task)

    def _confirm(self, title, message):
        d = Gtk.MessageDialog(
            transient_for=getattr(self.app, "win", None), modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL, text=title)
        d.format_secondary_text(message)
        ans = d.run()
        d.destroy()
        return ans == Gtk.ResponseType.OK

    def _tasks_dialog(self):
        d = Gtk.Dialog(title="Tasks",
                       transient_for=getattr(self.app, "win", None),
                       modal=False)
        d.set_default_size(640, 340)
        d.move(470, 120)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin=6)
        d.get_content_area().pack_start(box, True, True, 0)
        rows = {}

        def build():
            for ch in list(box.get_children()):
                box.remove(ch)
            rows.clear()
            if not self.tasks:
                box.pack_start(Gtk.Label(label="No file operations yet.",
                                         xalign=0), False, False, 0)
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
                cb = Gtk.Button(label="Cancel")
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
                    st.set_text("running %ds" % int(time.time() - t["started"]))
                    erl.hide()
                elif t["state"] == "failed":
                    st.set_text("failed")
                    erl.set_text(t["error"])
                    erl.show()
                else:
                    st.set_text(t["state"])
                    erl.hide()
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
        m.format_secondary_text(text)
        m.add_button("Cancel", Gtk.ResponseType.CANCEL)
        m.add_button("Connect anyway", Gtk.ResponseType.OK)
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
        pwnote = Gtk.Label(label="", xalign=0, wrap=True)
        bx.pack_start(pwnote, False, False, 0)
        def _pick(c):
            pid = c.get_active_id()
            pwnote.set_text("")
            if pid:
                if not profs[pid].get("password"):
                    pwnote.set_text("profile '%s' has NO saved password (read from %s): "
                                    "type it in the password box, or only keys "
                                    "are tried" % (pid, conf_read_path("ssh.json")))
                else:
                    pwnote.set_text("profile '%s': password stored (%d characters), "
                                    "filled into the password box. Password "
                                    "login is used, keys are skipped unless a "
                                    "key file is set." % (pid, len(profs[pid]["password"])))
                host.set_text(profs[pid]["host"])
                port.set_text(profs[pid].get("port", "22"))
                if profs[pid].get("key"):
                    keyf.set_text(profs[pid]["key"])
                if profs[pid].get("password"):
                    pw.set_text(profs[pid]["password"])
        combo.connect("changed", _pick)
        if profs:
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

    def _sync_up(self, b):
        """0.9.25: two-way, conflict-detecting folder sync. Shows the plan
        first. A file changed on BOTH sides is a conflict: it is never
        overwritten; you choose to skip it or keep both. NOTHING is deleted."""
        if self.backend is None:
            self._show_err("sync needs a connected remote (SFTP/FTP): connect, then Tab flips local/remote")
            return
        lroot = self.cwd if not self.view_remote else (self._saved_local_cwd or os.path.expanduser("~"))
        rroot = self.cwd if self.view_remote else (self._saved_remote_cwd or getattr(self.backend, "home", "") or ".")
        try:
            plan = ZW.plan_sync2(lroot, rroot, self.backend.ls,
                                 manifest=ZW.load_manifest(self.app.conf_base(), self.backend.host))
        except Exception as e:
            self._show_err("sync: %s" % e)
            return
        ups, dns, cons = plan["uploads"], plan["downloads"], plan["conflicts"]
        self._sync_plan = plan
        if not ups and not dns and not cons and not plan["mkdirs"] and not plan["lmkdirs"]:
            self._show_note("sync: %s and %s already match" % (lroot, rroot))
            return
        tot = sum(u[2] for u in ups)
        dtot = sum(u[2] for u in dns)
        lines = ["up: " + os.path.relpath(u[0], lroot) for u in ups[:6]]
        lines += ["down: " + os.path.relpath(u[1], lroot) for u in dns[:6]]
        lines += ["CONFLICT: " + os.path.relpath(u[0], lroot) for u in cons[:8]]
        d = Gtk.MessageDialog(transient_for=self.app.win, flags=Gtk.DialogFlags.MODAL,
                              type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                              text="Sync %s <-> %s: upload %d (%d KB), download %d (%d KB), %d conflict(s)" % (
                                  lroot, rroot, len(ups), tot // 1024, len(dns), dtot // 1024, len(cons)))
        d.format_secondary_text(
            "Nothing is deleted and nothing is overwritten. A conflict means the file changed on both sides "
            "since the last sync: 'Skip conflicts' leaves both copies as they are, 'Keep both' also uploads "
            "your local copy next to the remote one as NAME.local-DATE.%s\n\n%s" % (
                " %d item(s) skipped (links, specials)." % plan["skipped"] if plan["skipped"] else "",
                "\n".join(lines) + ("\n..." if len(ups) + len(dns) + len(cons) > len(lines) else "")))
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Skip conflicts", Gtk.ResponseType.OK,
                      "Keep both", Gtk.ResponseType.YES)
        r = d.run()
        d.destroy()
        if r in (Gtk.ResponseType.OK, Gtk.ResponseType.YES):
            self._sync_do(ups, plan["mkdirs"], downloads=dns, lmkdirs=plan["lmkdirs"],
                          keep_both=cons if r == Gtk.ResponseType.YES else ())

    def _sync_do(self, ups, mks, on_done=None, downloads=(), lmkdirs=(), keep_both=()):
        be = self.backend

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
                        lambda r: (self.reload(), self._show_note("sync: %s file(s) transferred" % r),
                                   on_done(r) if on_done else None), None)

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
            self._show_err("viewer: %s" % e)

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
                self._show_err("viewer: %s" % e)

        self._start_job("view " + name,
                        lambda: self.backend.get(full, dst), done, None,
                        cancellable=False)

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
        # The prompt text lives INSIDE the dialog: the window title only
        # shows in a WM-drawn titlebar (absent on undecorated/no-WM
        # sessions) and GTK's placeholder is invisible while the entry has
        # focus, so this dialog used to appear nameless.
        _k = {"New folder": "ask_newfolder", "New file": "ask_newfile",
              "Rename to": "ask_rename",
              "Bulk rename pattern": "ask_bulk"}.get(title)
        if _k:
            title = tr(self.app, _k)
        d = Gtk.Dialog(title=title, transient_for=self.app.win, flags=Gtk.DialogFlags.MODAL)
        d.add_buttons(tr(self.app, "cancel"), Gtk.ResponseType.CANCEL,
                      tr(self.app, "ok"), Gtk.ResponseType.OK)
        lab = Gtk.Label(label=title, xalign=0, margin=8)
        d.get_content_area().pack_start(lab, False, False, 0)
        e = HintEntry(placeholder, show_focused=True, margin=8)
        e.set_size_request(220, -1)
        d.get_content_area().pack_start(e, True, True, 0)
        _entry_dialog_keys(d, e)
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
        rows = self._selected_rows()
        if not rows:
            full, isd = self.selected()
            if full:
                rows = [(full, isd, os.path.basename(full))]
        if not rows:
            return
        if self._remote():
            # 0.9.58: a remote delete is permanent - there is no trash on the
            # other side - so it asks first and names the paths that go
            what = rows[0][2] if len(rows) == 1 else "%d items" % len(rows)
            names = "\n".join(r[0] for r in rows[:8]) + (
                "\n(+%d more)" % (len(rows) - 8) if len(rows) > 8 else "")
            if not ask_yes(
                    getattr(getattr(self, "app", None), "win", None),
                    "Delete %s on the server?" % what,
                    "%s\n\nThis runs rm on the other side: there is no trash "
                    "and no undo." % names, yes="Delete"):
                return
            for full, isd, nm in rows:
                self._start_job(
                    "delete " + nm,
                    lambda f=full, i=isd: self.backend.rm(f, i),
                    lambda _r: self.reload())
            return
        # 0.9.31: destructive, so it asks before anything is queued
        what = rows[0][2] if len(rows) == 1 else "%d items" % len(rows)
        if not self._confirm(
                "Delete %s?" % what,
                "Delete %s? It goes to the trash." % what):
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
                    "Overwrite %s?" % os.path.basename(dst),
                    "%s already exists here. Replace it?" % dst):
                continue
            jobs.append((src, dst))
        if not jobs:
            return
        left = [len(jobs)]
        verb = "move " if mode == "cut" else "copy "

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
                    shutil.move(src, dst)
                    task["done"] = task["total"]
                else:
                    task["total"] += self._task_size(src)
                    self._task_copy_any(src, dst, task)

            self._start_task(verb + name, work, one_done)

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

    def describe(self, info=None):
        """One readable paragraph about the file, safe to show locked."""
        i = info or self.inspect()
        if not i["exists"]:
            return "no vault yet - unlocking will create one"
        if i["problem"]:
            return "vault file: " + i["problem"]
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
    """0.9.22: a visible reason instead of a silent no-op. Never raises."""
    try:
        log_crash_line("%s: %s" % (title, text.splitlines()[0] if text else ""))
    except Exception:
        pass
    try:
        d = Gtk.MessageDialog(transient_for=parent, modal=True,
                              message_type=Gtk.MessageType.ERROR,
                              buttons=Gtk.ButtonsType.CLOSE, text=title)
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
        self.scan_btn.set_tooltip_text(_tt(self.scan_btn, "list /dev/ttyUSB*, /dev/ttyACM* and "
                                       "/dev/serial/by-id/* for a serial profile"))
        self.scan_btn.connect("clicked", self._scan_serial)
        self.port = Gtk.Entry(); self.port.set_placeholder_text("port (22) / baud for serial")
        self.ptype = Gtk.ComboBoxText()
        for t in ("ssh", "mosh", "telnet", "serial"):
            self.ptype.append(t, t)
        self.ptype.set_active_id("ssh")
        self.key = Gtk.Entry(); self.key.set_placeholder_text("key file (optional, ssh)")
        self.jump = Gtk.Entry(); self.jump.set_placeholder_text("jump host user@jumphost (optional)")
        self.forwards = Gtk.Entry(); self.forwards.set_placeholder_text("forwards: 8080:localhost:80, R 9090:db:90")
        self.startup = Gtk.Entry(); self.startup.set_placeholder_text("startup command (optional)")
        self.keepalive = Gtk.Entry(); self.keepalive.set_placeholder_text("keepalive seconds (optional, e.g. 30)")
        self.x11 = Gtk.CheckButton(label="X11 forwarding (ssh -X)")
        self.password = Gtk.Entry()
        self.password.set_visibility(False)
        self.password.set_placeholder_text(
            "password (optional, saved in ssh.json, mode 0600, NOT encrypted)")
        self.key_btn = Gtk.Button(label="Key file...")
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
        localize_dialog(self)
        route_status(self.win.get_application(), self.status)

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
                self.load_error = ("Skipped %d unusable profile(s) in "
                                   "ssh.json (not objects): %s"
                                   % (len(bad), ", ".join(map(str, bad[:5]))))
                data = {k: v for k, v in data.items() if isinstance(v, dict)}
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

    def _store(self, change=None):
        """0.9.58: write THIS change, not the copy of the file that was on
        disk when the dialog opened. The zssh connect dialog and other windows
        save profiles to the same ssh.json; writing self.profiles wholesale put
        the old copy back, so deleting one profile could drop a password that
        had been saved after this dialog opened."""
        try:
            pth = conf_write_path("ssh.json")
            try:
                with open(conf_read_path("ssh.json")) as f:
                    cur = json.load(f)
                if not isinstance(cur, dict):
                    raise ValueError("not an object")
            except (OSError, ValueError):
                cur = {}
            cur = {k: v for k, v in cur.items() if isinstance(v, dict)}
            if change is None:
                cur = dict(self.profiles)
            else:
                change(cur)
            fd = os.open(pth, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(cur, f, indent=2)
            try:
                os.chmod(pth, 0o600)
            except OSError:
                pass
            self.profiles = dict(cur)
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
        self.password.set_text(p.get("password", ""))
        self.jump.set_text(p.get("jump", ""))
        self.forwards.set_text(p.get("forwards", ""))
        self.startup.set_text(p.get("startup", ""))
        self.keepalive.set_text(str(p.get("keepalive", "")))
        self.x11.set_active(bool(p.get("x11")))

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
                  self.forwards, self.startup, self.password, self.keepalive):
            e.set_text("")
        self.x11.set_active(False)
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
                     ("forwards", self.forwards), ("startup", self.startup),
                     ("keepalive", self.keepalive)):
            if e.get_text().strip():
                p[k] = e.get_text().strip()
        if self.x11.get_active():
            p["x11"] = True
        if self.password.get_text():
            p["password"] = self.password.get_text()
        renamed = self.selected and self.selected != n and self.selected in self.profiles
        opened_here = (self.selected == n)
        old_name = self.selected if renamed else n

        def change(cur):
            # 0.9.58: an empty password box only clears a password when the
            # form was actually filled from that profile. Saving over a
            # profile this dialog never opened keeps the password on disk.
            if not p.get("password"):
                old = cur.get(old_name) if isinstance(cur.get(old_name), dict) else {}
                if old.get("password") and (renamed or not opened_here):
                    p["password"] = old["password"]
            if renamed:
                cur.pop(old_name, None)
            cur[n] = p

        self.profiles[n] = p
        if renamed:
            del self.profiles[self.selected]
        self.selected = n
        if self._store(change):
            kept = ""
            if not self.password.get_text() and p.get("password"):
                kept = " (its saved password was kept: the box was empty)"
            self._say("Saved '%s'%s%s." % (n, " (renamed)" if renamed else "", kept))
        self._fill()

    def _del(self, b):
        n = self._current()
        if n in self.profiles:
            p = self.profiles[n] or {}
            extra = (" Its saved password goes with it."
                     if p.get("password") else "")
            if not ask_yes(self, "Delete the profile '%s'?" % n,
                           "The profile %s (%s:%s) is removed from ssh.json.%s "
                           "The other profiles and their passwords stay as they "
                           "are." % (n, p.get("host", "?"), p.get("port", "22"),
                                     extra), yes="Delete"):
                return

            def change(cur):
                cur.pop(n, None)

            del self.profiles[n]
            self.selected = None
            if self._store(change):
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
        scr.set_size_request(980, 260)
        scr.add(self.list)
        self.scr = scr
        box.pack_start(scr, True, True, 0)
        self.status = Gtk.Label(label="", xalign=0, margin=6)
        self.status.set_line_wrap(True)
        box.pack_start(self.status, False, False, 0)
        # full output of the last action, so a failure shows the tool's own
        # error text in full
        self.out_view = Gtk.TextView(editable=False, monospace=True)
        self.out_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        oscr = Gtk.ScrolledWindow()
        oscr.set_size_request(-1, 140)
        oscr.add(self.out_view)
        box.pack_start(oscr, False, False, 0)
        self._fill()
        self.show_all()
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
            msg = loc(self.app,
                      "No VMs found. Checked: " + ", ".join(self._scan_dirs())
                      + " - and vmrun / virsh / VBoxManage / vagrant",
                      "مفيش أجهزة وهمية. دوّرت في: "
                      + "، ".join(self._scan_dirs())
                      + " - وكمان vmrun / virsh / VBoxManage / vagrant")
            self.list.add(Gtk.Label(label=msg, xalign=0, margin=8,
                                    sensitive=False, wrap=True))
            try:
                self.status.set_text(" | ".join(
                    loc(self.app, r,
                        r.replace("not installed", "مش مثبت")
                         .replace("scan dirs:", "مجلدات البحث:"))
                    for r in self.backend.report()))
            except Exception:
                pass
            self.list.show_all()
            return
        try:
            if getattr(self, "_hold_status", None):
                self.status.set_text(self._hold_status)
                self._hold_status = None
            else:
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
        self.status.set_text("%s: %s on %s (%s) ..." % (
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
            self.status.set_text("detected %s (%s)" % (info["ip"],
                                                       info.get("note", "")))
        else:
            self.status.set_text(str(info.get("note", "no IP")))
        cmdline, cwd = self.backend.ssh_command(
            vm, user, ssh_bin=self._ssh_bin())
        if cmdline is None:
            self.status.set_text("ssh failed: " + str(cwd))
            show_error_dialog(self, "SSH to %s failed" % vm.name, str(cwd))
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

    def _app(self):
        return self.win.get_application()

    def colour_name(self, key):
        """The readable name of a colour item, in the interface language."""
        en, ar = self.COLOUR_NAMES.get(key, (key, key))
        return loc(self._app(), en, ar)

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
        # colors tab (0.9.22: shows the colours the shell really uses)
        cbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.color_status = Gtk.Label(label="", xalign=0, wrap=True, selectable=True)
        cbox.pack_start(self.color_status, False, False, 0)
        self.color_grid = Gtk.Grid(column_spacing=10, row_spacing=4, margin=4)
        # 0.9.42: 640px cut the item names; the table needs the width of the
        # widest row, not a guess.
        csc = Gtk.ScrolledWindow(); csc.set_size_request(900, 320)
        csc.add(self.color_grid)
        cbox.pack_start(csc, True, True, 0)
        self.color_notes = Gtk.Label(label="", xalign=0, wrap=True, selectable=True)
        cbox.pack_start(self.color_notes, False, False, 0)
        cbb = Gtk.Box(spacing=6)
        rb = Gtk.Button(label="Reset colors to defaults")
        rb.connect("clicked", self._color_reset)
        rv = Gtk.Button(label="Revert to values when opened")
        rv.connect("clicked", self._color_revert)
        rl = Gtk.Button(label="Reload from files")
        rl.connect("clicked", lambda b: self._load_colors("reloaded from the files"))
        for w in (rb, rv, rl):
            cbb.pack_start(w, False, False, 0)
        cbox.pack_start(cbb, False, False, 0)
        self.color_btns = {}
        self.color_opened = None
        self._file_at_open = ZSC.read_file_items()
        nb.append_page(cbox, Gtk.Label(label="Colors"))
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
                head_lab.set_xalign(1.0)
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
        live = self._feed("color set %s %s" % (item, hexv))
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
                live = self._feed("color set %s %s" % (item, rec["value"])) or live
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

    def _write_conf(self, updates):
        conf = self._read_conf()
        conf.update(updates)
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
        localize_dialog(self)
        route_status(self.app, self.info)
        self._refresh()

    def _refresh(self):
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        recs = self.app.plugins.plugins
        ok = sum(1 for r in recs if r["status"] == "loaded")
        self.info.set_text(loc(
            self.app, "%d plugin(s), %d loaded - folder: %s",
            "%d إضافة، %d محمّلة - المجلد: %s") % (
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
        localize_dialog(self)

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
        # 0.9.22: a NEW vault asks for the passphrase twice
        self.confirm_entry = Gtk.Entry()
        self.confirm_entry.set_visibility(False)
        self.confirm_entry.set_placeholder_text("type the passphrase again (new vault)")
        vb.pack_start(self.confirm_entry, False, False, 0)
        hb = Gtk.Box(spacing=6)
        self.unlock_btn = Gtk.Button()
        self.unlock_btn.connect("clicked", self._unlock)
        hb.pack_start(self.unlock_btn, False, False, 0)
        lockb = Gtk.Button(label="Lock")
        lockb.connect("clicked", self._lock)
        hb.pack_start(lockb, False, False, 0)
        self.forgot_btn = Gtk.Button(label="Forgot passphrase / reset vault")
        self.forgot_btn.connect("clicked", self._reset)
        hb.pack_start(self.forgot_btn, False, False, 0)
        vb.pack_start(hb, False, False, 0)
        self.file_info = Gtk.Label(label="", xalign=0)
        self.file_info.set_line_wrap(True)
        self.file_info.set_selectable(True)
        vb.pack_start(self.file_info, False, False, 0)
        hbk = Gtk.Box(spacing=6)
        self.backup_btn = Gtk.Button(label="Backup vault")
        self.backup_btn.connect("clicked", self._backup)
        self.restore_btn = Gtk.Button(label="Restore from backup")
        self.restore_btn.connect("clicked", self._restore)
        hbk.pack_start(self.backup_btn, False, False, 0)
        hbk.pack_start(self.restore_btn, False, False, 0)
        vb.pack_start(hbk, False, False, 0)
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
        localize_dialog(self)
        route_status(self.app, self.info, self.file_info)
        self._refresh()

    def _refresh(self, msg=None):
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
        self.file_info.set_text(self.vault.describe())
        self.confirm_entry.set_visible(not self.vault.exists())
        self.forgot_btn.set_visible(self.vault.exists())
        self.backup_btn.set_sensitive(self.vault.exists())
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
        localize_dialog(self)

    def _unlock(self, _b=None):
        pw = self.pass_entry.get_text()
        if not pw:
            self.info.set_text("type a passphrase first")
            return
        created = not self.vault.exists()
        if created and self.confirm_entry.get_text() != pw:
            self.info.set_text("the two passphrases are not the same - type "
                               "the new passphrase twice, exactly alike")
            return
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
        self.confirm_entry.set_text("")
        if not ok:
            why = getattr(self.vault, "last_error", "") or "wrong passphrase"
            self._refresh("could not open the vault: %s - it stays locked" % why)
            return
        self._refresh(("vault created - %d entries" if created else
                       "vault unlocked - %d entries") % len(self.vault.entries))

    def _lock(self, _b=None):
        self.vault.lock()
        self._refresh("vault locked - entries stay on disk, encrypted")

    def _ask(self, text, ok_label):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True,
                                message_type=Gtk.MessageType.WARNING,
                                text=text)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button(ok_label, Gtk.ResponseType.OK)
        r = dlg.run()
        dlg.destroy()
        return r == Gtk.ResponseType.OK

    def _reset(self, _b=None, confirmed=None):
        """Forgot passphrase: the old file is moved aside, never deleted."""
        if not self.vault.exists():
            self._refresh("there is no vault to reset")
            return
        if confirmed is None:
            confirmed = self._ask(
                "Reset the vault?\n\nThe old file is NOT deleted: it is moved "
                "to %s.old-<timestamp> and a new empty vault is started with a "
                "new passphrase.\n\nThe entries in the old file CANNOT be "
                "opened without the old passphrase. If you remember it later, "
                "restore that file with 'Restore from backup'."
                % self.vault.path, "Move old vault aside and start a new one")
        if not confirmed:
            self._refresh("reset cancelled - nothing was changed")
            return
        try:
            dest = self.vault.move_aside()
        except Exception as e:
            self._refresh("could not move the old vault aside (%s) - "
                          "nothing was changed" % e)
            return
        self._refresh("old vault kept as %s - now type a NEW passphrase twice "
                      "and press 'Create vault'. Entries in the old file need "
                      "the old passphrase." % dest)

    def _backup(self, _b=None, dest=None):
        import time as _time
        if dest is None:
            fc = Gtk.FileChooserDialog(title="Backup vault", parent=self,
                                       action=Gtk.FileChooserAction.SAVE)
            fc.add_button("Cancel", Gtk.ResponseType.CANCEL)
            fc.add_button("Save backup", Gtk.ResponseType.OK)
            fc.set_do_overwrite_confirmation(True)
            fc.set_current_name("zterminal-secrets-%s.enc"
                                % _time.strftime("%Y%m%d-%H%M%S"))
            r = fc.run()
            dest = fc.get_filename() if r == Gtk.ResponseType.OK else None
            fc.destroy()
            if not dest:
                return
        try:
            self.vault.backup(dest)
        except Exception as e:
            self._refresh("backup failed: %s" % e)
            return
        self._refresh("backup written to %s (still encrypted - it needs the "
                      "same passphrase)" % dest)

    def _restore(self, _b=None, src=None):
        if src is None:
            fc = Gtk.FileChooserDialog(title="Restore vault from backup",
                                       parent=self,
                                       action=Gtk.FileChooserAction.OPEN)
            fc.add_button("Cancel", Gtk.ResponseType.CANCEL)
            fc.add_button("Restore", Gtk.ResponseType.OK)
            r = fc.run()
            src = fc.get_filename() if r == Gtk.ResponseType.OK else None
            fc.destroy()
            if not src:
                return
        try:
            aside = self.vault.restore(src)
        except Exception as e:
            self._refresh("restore refused, nothing was changed: %s" % e)
            return
        self._refresh("restored from %s%s - the vault is locked, unlock it "
                      "with the passphrase it was made with"
                      % (src, (" (the previous file was kept as %s)" % aside)
                         if aside else ""))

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

        sec("Appearance")
        for key, label, base in (
                ("term_bg", "Terminal background", ep["bg"]),
                ("term_fg", "Terminal text", ep["fg"]),
                ("header_bg", "Header bar background", ep["panel"]),
                ("header_fg", "Header bar text", ep["text"]),
                ("tab_active_bg", "Active tab background", ep["bg"]),
                ("tab_active_fg", "Active tab text", ep["text"]),
                ("tab_fg", "Inactive tab text", ep["text"]),
                ("accent", "Accent / buttons", ep["accent"])):
            n = _next_row()
            grid.attach(Gtk.Label(label=label, xalign=0), 0, n, 1, 1)
            hb = Gtk.Box(spacing=6)
            btn = Gtk.ColorButton()
            rgba = Gdk.RGBA(); rgba.parse(ovr.get(key, base)); btn.set_rgba(rgba)
            btn.connect("color-set", self._ovr_set, key)
            rst = Gtk.Button(label="Reset")
            rst.connect("clicked", self._ovr_reset, key, base, btn)
            hb.pack_start(btn, False, False, 0)
            hb.pack_start(rst, False, False, 0)
            grid.attach(hb, 1, n, 1, 1)
        rall = Gtk.Button(label="Reset all colors to the theme defaults")
        rall.connect("clicked", self._ovr_reset_all)
        row_full(rall)
        op = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        op.set_value(100 - c["opacity"]); op.set_size_request(200, -1)
        op.connect("value-changed", self._opacity)
        row_pair(tr(self.app, "transp"), op)
        note = Gtk.Label(label="Transparency needs a compositor (standard on GNOME/KDE).", xalign=0)
        note.set_line_wrap(True)
        row_full(note)
        imgbtn = Gtk.FileChooserButton(title="pick an image",
                                       action=Gtk.FileChooserAction.OPEN)
        flt = Gtk.FileFilter(); flt.add_pixbuf_formats(); imgbtn.set_filter(flt)
        if c.get("bg_image"): imgbtn.set_filename(c["bg_image"])
        imgbtn.connect("file-set", self._img)
        self.imgbtn = imgbtn
        clr = Gtk.Button(label="Clear"); clr.connect("clicked", self._clear_img)
        imgbox = Gtk.Box(spacing=6)
        imgbox.pack_start(imgbtn, True, True, 0); imgbox.pack_start(clr, False, False, 0)
        row_pair("Background image", imgbox)
        dimsc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 90, 1)
        dimsc.set_value(int(c.get("bg_dim", 0))); dimsc.set_size_request(200, -1)
        dimsc.connect("value-changed", self._bgdim)
        row_pair(tr(self.app, "bgdim"), dimsc)
        dimnote = Gtk.Label(label="Bright picture, hard to read? Raise Dim image: it lays a dark layer over the picture only, the text stays sharp.", xalign=0)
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

        sec("Terminal")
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
        lig = Gtk.CheckButton(label="Font ligatures (needs a ligature font like Fira Code; applies after restarting zterminal)")
        lig.set_active(bool(c.get("ligatures", False)))
        lig.connect("toggled", self._lig_tog)
        row_full(lig)
        prg = Gtk.CheckButton(label="Terminal progress reports (OSC 9;4: a thin bar above the pane; applies to new tabs)")
        prg.set_active(bool(c.get("progress_osc94", False)))
        prg.connect("toggled", self._osc94_tog)
        row_full(prg)
        coe = Gtk.CheckButton(label="Close the tab when the shell exits (off: keep the pane and show a restart message)")
        coe.set_active(bool(c.get("close_on_exit", True)))
        coe.connect("toggled", self._coe_tog)
        row_full(coe)
        tpc = Gtk.ComboBoxText()
        for pid, lab in (("top", "Top"), ("bottom", "Bottom"),
                         ("left", "Left"), ("right", "Right")):
            tpc.append(pid, t(self.app, lab))
        tpc.set_active_id(c.get("tab_position", "top"))
        tpc.connect("changed", self._tabpos)
        row_pair("Tab bar position", tpc)

        sec("Shell")
        shbox = Gtk.Box(spacing=6)
        self.shell_entry = Gtk.Entry()
        self.shell_entry.set_text(c.get("shell") or pick_shell({}))
        self.shell_entry.set_placeholder_text("empty = zeroshell if installed")
        shbox.pack_start(self.shell_entry, True, True, 0)
        applysh = Gtk.Button(label="Set"); applysh.connect("clicked", self._shell)
        shbox.pack_start(applysh, False, False, 0)
        row_pair("Shell", shbox)
        rz = Gtk.CheckButton(label="Use zeroshell on remote SSH (needs python3 there; falls back to normal shell)")
        rz.set_active(bool(c.get("remote_zeroshell", False)))
        rz.connect("toggled", self._remote_z_tog)
        row_full(rz)
        mkdef = Gtk.Button(label="Make zterminal the default terminal")
        mkdef.connect("clicked", self._default)
        row_full(mkdef)
        self.gnome_btn = mkdef
        gst = Gtk.Label(label="", xalign=0)
        gst.set_line_wrap(True)
        gst.set_selectable(True)
        self.gnome_status = gst
        row_full(gst)
        gcmd = Gtk.Entry()
        gcmd.set_editable(False)
        gcmd.set_text("gsettings set org.gnome.desktop.default-applications.terminal exec zterminal && gsettings set org.gnome.desktop.default-applications.terminal exec-arg -e && sudo update-alternatives --set x-terminal-emulator /usr/bin/zterminal")
        gcmd.set_direction(Gtk.TextDirection.LTR)
        self.gnome_cmd = gcmd
        row_full(gcmd)

        sec("Shortcuts")
        self.chord_entry = Gtk.Entry()
        self.chord_entry.set_text(c.get("chord_prefix") or "")
        self.chord_entry.set_placeholder_text("press the keys, e.g. Ctrl+B")
        # 0.9.35: pressing a modifier combo in this field writes it down, so
        # the user does not have to spell it. Plain typing still works.
        self.chord_entry.connect("key-press-event", self._chord_capture)
        chb = Gtk.Box(spacing=6)
        chb.pack_start(self.chord_entry, True, True, 0)
        chset = Gtk.Button(label="Set")
        chset.connect("clicked", self._chord_set)
        chb.pack_start(chset, False, False, 0)
        row_pair("Chord prefix (empty = off)", chb)
        chelp = Gtk.Label(label=t(self.app, CHORD_HELP), xalign=0)
        _chl = Gtk.Label(label=chord_desc_lines(self.app), xalign=0)
        _chl.set_line_wrap(True)
        _chl.get_style_context().add_class("dim-label")
        row_full(_chl)
        chelp.set_line_wrap(True)
        row_full(chelp)
        self._chord_note = Gtk.Label(label="", xalign=0)
        self._chord_note.set_line_wrap(True)
        row_full(self._chord_note)
        sacc = merged_shortcuts(c)
        for key in ("new-tab", "split-h", "split-v", "close-tab", "search", "files", "keys",
                    "zoom-in", "zoom-out", "zoom-reset", "ssh-profiles", "palette",
                    "find-files", "focus-left", "focus-right", "focus-up", "focus-down"):
            hb2 = Gtk.Box(spacing=6)
            ent = Gtk.Entry(); ent.set_text(sacc[key]); ent.set_width_chars(18)
            ap = Gtk.Button(label="Set")
            ap.connect("clicked", self._sc_set, key, ent)
            rst2 = Gtk.Button(label="Reset")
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
        exb = Gtk.Button(label="Export settings...")
        exb.connect("clicked", self._export_settings)
        imb = Gtk.Button(label="Import settings...")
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
        # v0.9.26: opt-in ligatures. The launcher reads this flag and only
        # then loads the bundled patched libvte with VTE_LIGATURES=1; with the
        # flag off, zterminal runs the system libvte exactly as before.
        self.app.conf["ligatures"] = bool(b.get_active())
        save_conf(self.app.conf)
        self.status.set_text("Font ligatures: " + ("on" if b.get_active() else "off") +
                             " - restart zterminal to apply.")

    def _osc94_tog(self, b):
        # v0.9.27: opt-in OSC 9;4. When on, new panes are spawned through a
        # small byte-stream tap so progress reports can be shown; when off,
        # panes spawn exactly as before (VTE owns the pty).
        self.app.conf["progress_osc94"] = bool(b.get_active())
        save_conf(self.app.conf)
        self.status.set_text("Terminal progress reports: " +
                             ("on" if b.get_active() else "off") +
                             " - applies to new tabs.")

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
                "Not a key combination: %r. Press the keys together in the "
                "field (for example Ctrl+B), or type <Ctrl>b. Nothing was "
                "changed." % raw)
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
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Export", Gtk.ResponseType.OK)
        d.set_current_name("zterminal-settings.json")
        # 0.9.35: say plainly what the file holds
        warn = Gtk.Label(xalign=0, wrap=True, margin=8)
        warn.set_markup(
            "<b>Keep this file private:</b> it holds your saved SSH "
            "passwords in plain text. Do not share it and do not sync it.")
        d.set_extra_widget(warn)
        warn.show()
        rc = d.run()
        path = d.get_filename()
        d.destroy()
        if rc != Gtk.ResponseType.OK or not path:
            return
        # 0.9.58: the chooser no longer writes over a file without a word
        if os.path.exists(path):
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            if not ask_yes(self, "Replace %s?" % os.path.basename(path),
                           "%s is already there (%d bytes). Exporting writes "
                           "over it and the old file is not kept."
                           % (path, size), yes="Replace"):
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
    def _bgdim(self, s):
        self.app.conf["bg_dim"] = int(s.get_value()); self._apply()
    def _img(self, b):
        self.app.conf["bg_image"] = b.get_filename() or ""; self._apply()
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
        gl = {"ok": "Ctrl+Alt+T and Open in Terminal: set",
              "no": "Ctrl+Alt+T and Open in Terminal: not set (gsettings missing or not GNOME)"}[g]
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

class ReplayDialog(Gtk.Dialog):
    """Timed step-by-step replay of a recorded session (play, pause, step,
    restart, speed). Uses the recorded time gaps; long idle gaps are capped."""
    SPEEDS = [("0.5x", 0.5), ("1x", 1.0), ("2x", 2.0), ("4x", 4.0), ("10x", 10.0), ("Instant", 0.0)]

    def __init__(self, win, log, title=""):
        self.app = win.get_application()
        _ttl = title or os.path.basename(log)
        super().__init__(title=loc(self.app, "Replay: %s", "إعادة العرض: %s") % _ttl,
                         transient_for=win, flags=Gtk.DialogFlags.MODAL)
        self.set_default_size(720, 460)
        self.events = RB.replay_events(log)
        self.idx = 0
        self.playing = False
        self._src = None
        self.add_button(loc(self.app, "Close", "إغلاق"), Gtk.ResponseType.CLOSE)
        box = self.get_content_area()
        self.tv = Gtk.TextView(); self.tv.set_editable(False); self.tv.set_monospace(True)
        self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(self.tv); sw.set_size_request(680, 330)
        box.pack_start(sw, True, True, 6)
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
        self.status = Gtk.Label(label="", xalign=1)
        bar.pack_end(self.status, True, True, 0)
        box.pack_start(bar, False, False, 0)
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
        _play = loc(self.app, "    (playing)", "    (شغّال)") if self.playing else ""
        self.status.set_text(loc(self.app,
                                 "step %d / %d    %s / %s%s",
                                 "خطوة %d / %d    %s / %s%s") % (
            self.idx, n, RB.fmt_dur(cur), RB.fmt_dur(tot), _play))
        self.btn_play.set_label(loc(self.app, "Pause", "إيقاف مؤقت") if self.playing
                                else loc(self.app, "Play", "شغّل"))

    def _show_next(self):
        if self.idx >= len(self.events):
            return False
        ev = self.events[self.idx]
        b = self.tv.get_buffer()
        b.insert(b.get_end_iter(), ev["text"] + "\n\n")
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
        left.set_size_request(200, -1)
        self.list = Gtk.ListBox()
        for name in self.books:
            _l = Gtk.Label(label=name, xalign=0, margin=4)
            _l.set_ellipsize(Pango.EllipsizeMode.END)
            _l.set_max_width_chars(24)
            self.list.add(_l)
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
            _l = Gtk.Label(label="%s (%d steps)" % (title, len(rows)), xalign=0, margin=4)
            _l.set_ellipsize(Pango.EllipsizeMode.END)
            _l.set_max_width_chars(24)
            self.slist.add(_l)
        self.slist.connect("row-selected", self._sel_session)
        scr3 = Gtk.ScrolledWindow(); scr3.set_size_request(190, 110)
        scr3.add(self.slist)
        left.pack_start(scr3, True, True, 0)
        ob = Gtk.Button(label="Build + open HTML")
        ob.set_tooltip_text(_tt(ob, "rebuild the recorded session and open the HTML runbook"))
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
                         (self.ex_ar, "\u0627\u0644\u0634\u0631\u062d \u0628\u0627\u0644\u0639\u0631\u0628\u064a")):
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
        right.pack_start(eb, False, False, 0)
        self.expl_status = Gtk.Label(label="", xalign=0)
        right.pack_start(self.expl_status, False, False, 0)
        h.pack_start(right, True, True, 0)
        self.show_all()
        localize_dialog(self)
        route_status(self.win.get_application(), self.step_lbl,
                     self.expl_status)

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
        return "%d. %s%s" % (i + 1, "[edited] " if r.get("edited") else "", t[:80])

    def _load_steps(self, sid, keep=None):
        self.cur_sid = sid
        for c in self.steplist.get_children():
            self.steplist.remove(c)
        try:
            self.steps = RB.annotated_steps(os.path.join(RB.SESSIONS, sid + ".jsonl"))
        except Exception as e:
            self.steps = []
            self.expl_status.set_text("Could not read steps: %s" % e)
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
            self.expl_status.set_text("Select a step first.")
            return
        r = self.steps[self.cur_step]
        RB.set_override(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"), r["key"],
                        self._tv_text(self.ex_en), self._tv_text(self.ex_ar))
        i = self.cur_step
        self._load_steps(self.cur_sid, keep=i)
        self.expl_status.set_text("Saved with the session.")

    def _reset_expl(self, b):
        if self.cur_step is None or not self.cur_sid:
            return
        r = self.steps[self.cur_step]
        RB.clear_override(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"), r["key"])
        i = self.cur_step
        self._load_steps(self.cur_sid, keep=i)
        self.expl_status.set_text("Back to the generated explanation.")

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
        pdfp = os.path.join(RB.OUT, self.cur_sid + ".pdf")
        if os.path.exists(pdfp):
            try:
                size = os.path.getsize(pdfp)
            except OSError:
                size = 0
            if not ask_yes(self, "Replace %s?" % os.path.basename(pdfp),
                           "A PDF of this recording is already there (%d "
                           "bytes). Exporting writes over it." % size,
                           yes="Replace"):
                return
        try:
            pth = RB.build_pdf(os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"),
                               title=self._title_of())
            self.expl_status.set_text("PDF: %s" % pth)
            Gio.AppInfo.launch_default_for_uri("file://" + pth, None)
        except Exception as e:
            self.expl_status.set_text(t(self.win.get_application(), "PDF failed: %s") % e)

    def _export_md(self, b):
        if not self.cur_sid:
            self.expl_status.set_text(t(self.win.get_application(),
                                        "Select a recorded session first."))
            return
        old = [os.path.join(RB.OUT, self.cur_sid + e)
               for e in (".md", ".html", ".sh", ".zrunbook")]
        old = [f for f in old if os.path.exists(f)]
        if old:
            if not ask_yes(self, "Replace the earlier export of this recording?",
                           "These files are already there and exporting writes "
                           "over them:\n%s" % "\n".join(old), yes="Replace"):
                return
        try:
            md, html_p, sh, bundle = RB.build(
                os.path.join(RB.SESSIONS, self.cur_sid + ".jsonl"), title=self._title_of())
            self.expl_status.set_text("Markdown: %s" % md)
        except Exception as e:
            self.expl_status.set_text(t(self.win.get_application(), "Export failed: %s") % e)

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
            lines = [l for l in self._buf_text().splitlines() if l.strip()]
            if n in self.books and self.books[n] != lines:
                if not ask_yes(self, "Replace the runbook '%s'?" % n,
                               "A runbook called '%s' with %d line(s) is saved. "
                               "Saving replaces those lines with the %d line(s) "
                               "in the box." % (n, len(self.books[n]), len(lines)),
                               yes="Replace"):
                    return
            self.books[n] = lines
            save_runbooks(self.books)
    def _del(self, b):
        n = self.name.get_text().strip()
        if n in self.books:
            if not ask_yes(self, "Delete the runbook '%s'?" % n,
                           "The runbook '%s' (%d line(s)) is removed from "
                           "runbooks.json." % (n, len(self.books[n])),
                           yes="Delete"):
                return
            del self.books[n]; save_runbooks(self.books)
    def _run(self, b):
        n = self.name.get_text().strip()
        page = self.win.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        if n in self.books and leaf:
            for line in self.books[n]:
                leaf.term.feed_child((line + "\n").encode())

class WorkspaceDialog(Gtk.Dialog):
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
        self.sess_status = Gtk.Label(label="Opening a session adds new tabs, your current tabs stay.", xalign=0)
        sv.pack_start(self.sess_status, False, False, 0)
        self.sess_list.connect("row-selected", lambda lb, r: r and self.sess_name.set_text(r.get_child().name))
        nb.append_page(sv, Gtk.Label(label="Named sessions"))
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
        self.snip_status = Gtk.Label(label="Snippets are typed, never run, unless you press Type + Enter.", xalign=0)
        tv.pack_start(self.snip_status, False, False, 0)
        self.snip_list.connect("row-selected", self._snip_sel)
        nb.append_page(tv, Gtk.Label(label="Snippets"))
        # --- output + broadcast
        ov = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=8)
        orow = Gtk.Box(spacing=6)
        self.out_scope = Gtk.ComboBoxText()
        for n in ("This pane", "This tab (all its panes)", "Whole window (all tabs)"):
            self.out_scope.append_text(n)
        self.out_scope.set_active(0)
        self.out_fmt = Gtk.ComboBoxText()
        for n in ("Text (no colors)", "HTML (with colors)"):
            self.out_fmt.append_text(n)
        self.out_fmt.set_active(0)
        orow.pack_start(self.out_scope, True, True, 0); orow.pack_start(self.out_fmt, True, True, 0)
        ov.pack_start(orow, False, False, 0)
        b = Gtk.Button(label="Save output to a file...")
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
                cb = Gtk.CheckButton(label="%s / pane %d" % (ttl, k + 1))
                cb.leaf = lf
                cb.set_active(id(lf) in getattr(app, "broadcast_selected", set()))
                cb.connect("toggled", lambda c: self._bc_apply())
                self.bc_panes.pack_start(cb, False, False, 0)
                self.bc_checks.append(cb)
        bsw = Gtk.ScrolledWindow(); bsw.set_size_request(-1, 90); bsw.add(self.bc_panes)
        ov.pack_start(bsw, True, True, 0)
        self.out_status = Gtk.Label(label="", xalign=0)
        ov.pack_start(self.out_status, False, False, 0)
        nb.append_page(ov, Gtk.Label(label="Output / broadcast"))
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
            l = Gtk.Label(label="%s (%d tab%s)" % (name, n, "" if n == 1 else "s"), xalign=0, margin=3)
            l.name = name
            self.sess_list.add(l)
        self.sess_list.show_all()

    def _sess_path(self, name):
        return os.path.join(ZW.sessions_dir(self.base), ZW._slug(name) + ".json")

    def _sess_save(self, b):
        # 0.9.58: saving over a saved session asks first and keeps the old
        # file as .bak, so a mis-typed name cannot quietly replace a layout
        name = self.sess_name.get_text().strip()
        if not name:
            self.sess_status.set_text("Give the session a name first.")
            return
        try:
            pth = self._sess_path(name)
            if os.path.exists(pth):
                try:
                    old = len(ZW.load_named_session(self.base, name).get("tabs") or [])
                except Exception:
                    old = 0
                if not ask_yes(self, "Replace the saved session '%s'?" % name,
                               "A saved session called '%s' with %d tab(s) is "
                               "already there. Saving replaces it, and the old "
                               "file is kept as %s.bak."
                               % (name, old, os.path.basename(pth)),
                               yes="Replace"):
                    return
                try:
                    shutil.copy2(pth, pth + ".bak")
                except OSError:
                    pass
            self.app.save_named(name)
            self.sess_status.set_text("Saved.")
            self._fill_sessions()
        except Exception as e:
            self.sess_status.set_text("Not saved: %s" % e)

    def _sess_open(self, b):
        # 0.9.58: opening a session used to only ever ADD tabs, so a restore
        # left the old tabs in place next to the restored ones. It now asks:
        # Replace closes the open tabs and shows the saved layout, Add keeps
        # them (the old behaviour).
        name = self.sess_name.get_text().strip()
        try:
            data = ZW.load_named_session(self.base, name)
        except Exception as e:
            self.sess_status.set_text("Cannot open: %s" % e)
            return
        want = len(data.get("tabs") or [])
        cur = self.app.nb.get_n_pages()
        m = Gtk.MessageDialog(transient_for=self, modal=True,
                              message_type=Gtk.MessageType.QUESTION,
                              text="Open the saved session '%s'?" % name)
        m.format_secondary_text(
            "It has %d tab(s) and %d tab(s) are open now. Replace closes the "
            "open tabs (their running commands stop) and opens the saved "
            "layout instead. Add keeps them and opens the saved tabs beside "
            "them." % (want, cur))
        m.add_button("Cancel", Gtk.ResponseType.CANCEL)
        m.add_button("Add", Gtk.ResponseType.NO)
        m.add_button("Replace", Gtk.ResponseType.YES)
        m.set_default_response(Gtk.ResponseType.CANCEL)
        r = m.run()
        m.destroy()
        if r == Gtk.ResponseType.CANCEL:
            return
        replace = (r == Gtk.ResponseType.YES)
        try:
            if replace:
                while self.app.nb.get_n_pages() > 0:
                    self.app.nb.set_current_page(0)
                    self.app.nb.remove_page(0)
            n = self.app.open_named(name)
            if replace:
                self.sess_status.set_text(
                    "Replaced %d tab(s) with %d from '%s'." % (cur, n, name))
            else:
                self.sess_status.set_text(
                    "Opened %d tab(s) from '%s'; the %d tab(s) that were open "
                    "stayed." % (n, name, cur))
        except Exception as e:
            self.sess_status.set_text("Cannot open: %s" % e)

    def _sess_del(self, b):
        name = self.sess_name.get_text().strip()
        pth = self._sess_path(name) if name else ""
        if not name or not os.path.exists(pth):
            self.sess_status.set_text("Pick a saved session first.")
            return
        try:
            n = len(ZW.load_named_session(self.base, name).get("tabs") or [])
        except Exception:
            n = 0
        if not ask_yes(self, "Delete the saved session '%s'?" % name,
                       "The saved session '%s' (%d tab(s), %s) is removed. A "
                       "copy is kept as %s.bak."
                       % (name, n, os.path.basename(pth),
                          os.path.basename(pth)), yes="Delete"):
            return
        try:
            shutil.copy2(pth, pth + ".bak")
        except OSError:
            pass
        if ZW.delete_named_session(self.base, name):
            self.sess_status.set_text("Deleted (a .bak copy is kept).")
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
            self.snip_status.set_text("Saved.")
            self._fill_snips()
        except Exception as e:
            self.snip_status.set_text("Not saved: %s" % e)

    def _snip_del(self, b):
        if ZW.delete_snippet(self.base, self.snip_name.get_text().strip()):
            self.snip_status.set_text("Deleted.")
        self._fill_snips()

    def _ask_vars(self, vs):
        """Ask a value for each {{var}}; returns {name: value} or None."""
        d = Gtk.Dialog(title="Snippet values", transient_for=self, flags=Gtk.DialogFlags.MODAL)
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
            self.snip_status.set_text("No terminal to type into.")
            return
        txt = self._snip_body()
        vs = ZW.snippet_vars(txt)
        if vs:
            vals = self._ask_vars(vs)
            if vals is None:
                self.snip_status.set_text("Cancelled.")
                return
            txt = ZW.fill_snippet(txt, vals)
        if enter and not txt.endswith("\n"):
            txt += "\n"
        if not enter:
            txt = txt.rstrip("\n")   # without Enter never run by accident
        leaf.feed_when_ready(txt.encode("utf-8"))
        self.snip_status.set_text("Typed%s." % (" and entered" if enter else " (not run)"))

    def _out_save(self, b):
        page = self.app.current_page()
        leaf = page.focused_leaf() if isinstance(page, TermPage) else None
        scope = ("pane", "tab", "window")[max(0, self.out_scope.get_active())]
        fmt = ("txt", "html")[max(0, self.out_fmt.get_active())]
        if scope == "pane" and not leaf:
            self.out_status.set_text("No terminal.")
            return
        d = Gtk.FileChooserDialog(title="Save output", transient_for=self,
                                  action=Gtk.FileChooserAction.SAVE)
        d.set_current_name("terminal-output." + ("html" if fmt == "html" else "txt"))
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            if os.path.exists(d.get_filename()):
                try:
                    size = os.path.getsize(d.get_filename())
                except OSError:
                    size = 0
                if not ask_yes(self, "Replace %s?" % os.path.basename(d.get_filename()),
                               "%s is already there (%d bytes). Saving writes "
                               "over it and the old file is not kept."
                               % (d.get_filename(), size), yes="Replace"):
                    d.destroy()
                    return
            try:
                n, secs = self.app.save_output_scope(d.get_filename(), scope, leaf, fmt)
                self.out_status.set_text("Saved %d lines (%d pane(s)) to %s" % (n, secs, d.get_filename()))
            except Exception as e:
                self.out_status.set_text("Not saved: %s" % e)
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


class CommandPalette(Gtk.Dialog):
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
                  "system. The interface, the dialogs and the manual are Arabic; "
                  "the text drawn inside the terminal grid still lays out left "
                  "to right.")

AR_ABOUT_TITLE = "عن zterminal"
AR_ABOUT_CLOSE = "إغلاق"
ABOUT_COMMENTS_AR = (
    "تبويبات، تقسيمات، دفاتر تشغيل، وإعدادات كاملة بالواجهة.\n\n"
    "العربي جوه منطقة الطرفية لسه مش مظبوط على النظام العادي. "
    "الواجهة والحوارات والدليل بالعربي، لكن النص اللي بيترسم جوه "
    "شبكة الطرفية لسه بيتعرض من الشمال لليمين.")

class ZTerminalApp(Gtk.Application):
    def __init__(self):
        _CURRENT_APP[0] = self
        super().__init__(application_id="dev.zeyadhossam.zterminal",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.conf = load_conf()
        zs_lang_write(self.conf.get("language", "en"))
        RB.set_lang(self.conf.get("language", "en"))
        self.recorder = RunbookRecorder(app=self)

    def do_activate(self):
        # 0.9.28: the chord handler read this before anything set it,
        # so with a prefix configured the first key raised AttributeError
        self._chord_pending = False
        bi_hooks(self)
        self.win = Gtk.ApplicationWindow(application=self, title="zterminal")
        # 0.9.59: the transparency rules in refresh_chrome are scoped to this
        # class, so the main window keeps its slider and its background image
        # and no dialog inherits them.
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
        hb = Gtk.HeaderBar(title="zterminal", subtitle=BRAND, show_close_button=True)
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
        hbtn("folder-remote", t(self, "Browse remote (SFTP / FTP / FTPS)"),
             lambda b: self._tb_remote())
        hbtn("folder", t(self, "File manager (F4)"),
             lambda b: self.lookup_action("files").activate(None))
        gb = Gtk.MenuButton()
        gb.set_can_focus(False)
        gb.add(Glyph("menu"))
        menu = Gio.Menu()
        themes = Gio.Menu()
        for key, pal in PALETTES.items():
            themes.append(pal["label"], "app.theme::" + key)
        menu.append_submenu(t(self, "Themes"), themes)
        menu.append(t(self, "SSH profiles"), "app.ssh")
        menu.append(t(self, "VMs"), "app.vms")
        menu.append(t(self, "File manager (F4)"), "app.files")
        menu.append(t(self, "Shell settings"), "app.shell-settings")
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
        self.broadcast = False
        self.broadcast_scope = "all"
        self.broadcast_selected = set()
        self._bcast_busy = False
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
                         ("guide-en", self._guide_en)):
            a = Gio.SimpleAction.new(name, None); a.connect("activate", cb); self.add_action(a)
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
                note.set_text("Could not change it: %s" % e)
                return
            note.set_text("Saved: %s. File: %s" % (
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
        row.pack_start(Gtk.Label(label="Hotkey enabled"), False, False, 0)
        box.pack_start(row, False, False, 0)
        kr = Gtk.Box(spacing=8)
        kr.pack_start(Gtk.Label(label="Keys"), False, False, 0)
        keybtn = Gtk.Button()
        keybtn.set_size_request(240, -1)
        kr.pack_start(keybtn, False, False, 0)
        reset = Gtk.Button(label="Reset to default")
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
            keybtn.set_label("Press the new keys..." if st["cap"] else pretty(combo))
            on = getattr(self, "hotkey", None) is not None and self.hotkey.ok
            if not self.conf.get("quake_hotkey_enabled", True):
                status.set_text("Off. The hotkey is not held.")
            elif on:
                status.set_text("Active: %s" % pretty(combo))
            else:
                status.set_text("Not active: %s" % (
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
                status.set_text("Hold Ctrl, Alt or Super together with a key "
                                "(a bare key would be taken from every app).")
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
        d = Gtk.Dialog(title="Settings sync", transient_for=self.win,
                       modal=False)
        d.set_default_size(720, 380)
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        box.set_spacing(8)

        intro = Gtk.Label(xalign=0, wrap=True)
        intro.set_size_request(660, -1)
        intro.set_text(
            "A sync folder keeps this machine's settings in step with another "
            "one: point both machines at the same folder, then push here and "
            "pull there. Nothing is imported until you have seen every setting "
            "it would change, and the current config is copied to a "
            "timestamped backup first.")
        box.pack_start(intro, False, False, 0)

        row = Gtk.Box(spacing=6)
        ent = HintEntry("folder you already sync (Dropbox, git, USB disk)")
        ent.set_text(self.sync_dir())
        ent.set_hexpand(True)
        browse = Gtk.Button(label="Browse...")
        row.pack_start(ent, True, True, 0)
        row.pack_start(browse, False, False, 0)
        box.pack_start(row, False, False, 0)

        warn = Gtk.Label(xalign=0, wrap=True)
        warn.set_size_request(660, -1)
        warn.set_text(
            "Saved SSH passwords are never pushed: the file in this folder "
            "is plain text and is often synced to a cloud or shared. Your "
            "profiles (host, user, key) are pushed, so on the other machine "
            "re-enter any password, or use a key. Pulling never removes a "
            "password saved on that machine.")
        warn.get_style_context().add_class("dim-label")
        box.pack_start(warn, False, False, 0)

        btns = Gtk.Box(spacing=6)
        save_b = Gtk.Button(label="Save folder")
        push_b = Gtk.Button(label="Push my settings")
        pull_b = Gtk.Button(label="Pull from another machine...")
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
                title="Sync folder", transient_for=d,
                action=Gtk.FileChooserAction.SELECT_FOLDER)
            fc.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                           "Use this folder", Gtk.ResponseType.OK)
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
                say("That folder does not exist:\n%s" % path)
                return
            self.conf["sync_folder"] = path
            save_conf(self.conf)
            say("Sync folder saved: %s" % (path or "(none)"))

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

        say("Sync folder: %s" % (self.sync_dir() or "(not set)"))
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
                                  text="No settings found")
            d.format_secondary_text(
                "There is no %s<name>.json in the sync folder yet. Push from "
                "the other machine first." % self.SYNC_PREFIX)
            d.run()
            d.destroy()
            return
        d = Gtk.Dialog(title="Pull settings", transient_for=self.win,
                       modal=True)
        d.set_default_size(760, 540)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                      "Import selected", Gtk.ResponseType.OK)
        box = d.get_content_area()
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(16)
        box.set_spacing(8)
        head = Gtk.Label(xalign=0, wrap=True)
        head.set_size_request(700, -1)
        head.set_text("Pick a machine. The list below shows exactly what its "
                      "settings would change here, and your current config is "
                      "copied to a backup before anything is written.")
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
        for i, title in enumerate(("machine", "written", "version",
                                   "settings it would change")):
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
                pv.get_buffer().set_text(
                    "Nothing to change: this machine already matches.")
                return
            lines = []
            for k, mine, theirs in rows:
                lines.append("%s\n  here:   %s\n  theirs: %s"
                             % (k, json.dumps(mine, ensure_ascii=False),
                                json.dumps(theirs, ensure_ascii=False)))
            pv.get_buffer().set_text(
                "%d setting(s) would change:\n\n%s"
                % (len(rows), "\n\n".join(lines)))

        tree.get_selection().connect("changed", lambda *a: show_preview())
        tree.get_selection().select_path(Gtk.TreePath.new_first())
        show_preview()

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
                                text=("Settings imported" if ok
                                      else "Import failed"))
        lines = [msg]
        if ok and backup:
            lines.append("")
            lines.append("Previous settings kept at:")
        res.format_secondary_text("\n".join(lines))
        if ok and backup:
            res.get_message_area().pack_start(Gtk.Label(label=backup,
                                                        xalign=0,
                                                        selectable=True),
                                              False, False, 0)
        res.run()
        res.destroy()

    # ---------- 0.9.32: updates ----------
    def _update_check(self, *_a):
        import threading
        url = self.conf.get("update_manifest_url", "")
        d = Gtk.MessageDialog(transient_for=self.win, modal=True,
                              message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.CLOSE,
                              text="Updates")
        d.format_secondary_text("Checking the update source...")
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
                d.format_secondary_text(
                    "Cannot check for updates.\n\n%s\n\nInstalled: %s"
                    % (err, cur))
                return False
            import zt_update
            newer = zt_update.is_newer(man["version"], cur)
            if newer:
                verdict = "A new version is ready to install."
            elif man["version"] == cur:
                verdict = "This is the latest version. Nothing is downloaded."
            else:
                verdict = ("The source offers %s, which is older than %s. "
                           "The updater never downgrades, so nothing will "
                           "be installed." % (man["version"], cur))
            d.format_secondary_text(
                "Installed: %s\nAvailable: %s\nsha256: %s\n\n%s"
                % (cur, man["version"], man["sha256"][:16] + "...", verdict))
            if newer:
                d.add_button("Update now", Gtk.ResponseType.OK)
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
                              text="Updating to %s" % man["version"])
        d.format_secondary_text("Downloading and checking the package...")
        d.show_all()

        def work():
            import zt_update
            try:
                path = zt_update.download(man)
                version = zt_update.verify(man, path)
                GLib.idle_add(stage, "Package %s verified. Installing..." %
                              version, path)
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
                d.format_secondary_text(
                    "Updated from %s to %s.\n\nRestart zterminal to run "
                    "the new version: this window is still the old one."
                    % (VERSION, man["version"]))
                return False
            import zt_update as _zu
            why = msg or "installing needs an administrator password"
            the_cmd = cmd if needs_cmd and cmd else _zu.manual_command(path)
            d.destroy()
            self._handoff_dialog(
                "Updating to %s" % man["version"],
                "The package is downloaded and checked, and the sha256 "
                "matches. It waits on one command from you.\n\nWhy it did "
                "not install by itself: %s\n\nRun this in a terminal, then "
                "reopen zterminal:" % why,
                the_cmd,
                "The file stays at %s, so the command keeps working later."
                "\n\nIf apt-get says a dependency is missing or refuses the "
                "file, run this instead:" % path,
                _zu.fallback_command(path))
            return False

        def fail(msg):
            if d.get_visible():
                d.format_secondary_text(
                    "Update stopped before anything was installed.\n\n%s"
                    % msg)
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
                self.activate_action(payload, None)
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
                self.new_tab(["/bin/sh", "-c", build_conn_command(payload)])
        except Exception as e:
            log_crash_line("palette entry failed: %r" % (e,))

    def flash(self, msg, seconds=2.5):
        """Transient header-bar notice: copy/paste confirmations and small
        warnings - visible, never a modal, never silent."""
        try:
            self.hb.set_subtitle(msg)
            GLib.timeout_add(int(seconds * 1000), self._flash_off, msg)
        except Exception as e:
            log_crash_line("flash failed: %r" % (e,))

    def _flash_off(self, msg):
        try:
            if self.hb.get_subtitle() == msg:
                self.hb.set_subtitle(BRAND)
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
        elif n == "ssh-profiles": self._ssh(None, None)
        elif n == "focus-left": self.focus_pane("left")
        elif n == "focus-right": self.focus_pane("right")
        elif n == "focus-up": self.focus_pane("up")
        elif n == "focus-down": self.focus_pane("down")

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
            self.hb.set_subtitle(
                "chord: press the second key (Esc cancels)" if on else BRAND)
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
            self.new_tab(["sudo", "-i", "/bin/sh", "-c",
                          "mkdir -p /root/.config/zeroshell; "
                          "printf %%s %s > /root/.config/zeroshell/language; "
                          "export ZS_LANG=%s; exec %s"
                          % (zl, zl, launcher)])
            title = "root (zeroshell)"
        else:
            self.new_tab(["/bin/sh", "-c",
                          "echo 'zterminal: zeroshell was not found at "
                          "/usr/lib/zeroshell/zeroshell, so this is a plain "
                          "root shell. Install zeroshell and the root tab "
                          "will use it.'; exec sudo -i"])
            title = "root (sudo -i, no zeroshell)"
        page = self.nb.get_nth_page(self.nb.get_n_pages() - 1)
        if page is not None:
            lbl = Gtk.Label(label=title)
            self.nb.set_tab_label(page, lbl)
            lbl.show()

    def new_tab(self, argv=None):
        page = TermPage(self, argv)
        n = self.nb.get_n_pages() + 1
        lbl = Gtk.Label(label=tab_title(self, n))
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
                        leaf.term.feed_child(("color set --session %s %s\n" % (item, val)).encode())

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
                    getattr(self, "fmbody", None)):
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
            in_strip = bool(getattr(self, "_quake", False))
            if self.win.get_visible() and self.win.is_active() and in_strip:
                self.win.hide()           # unmap, never iconify
            else:
                # 0.9.35: the hotkey always summons the drop-down: top edge,
                # full width, above everything, out of the taskbar and pager.
                # present() without the X server time is treated by many
                # window managers as a focus-steal and only flashes a
                # taskbar entry, so the real time is passed.
                self.win.deiconify()
                self.win.show()
                # the press always means the drop-down. A window opened normally is not
                # a strip yet, and the old code only hid it: the hotkey unmapped a full
                # window and quake_apply never ran, so the terminal vanished instead of
                # dropping down. Turning it into the strip on the first press is what
                # every quake terminal does, and the second press hides it.
                self._quake = True
                self.quake_apply()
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
        menu.append(t(self, "VMs"), "app.vms")
        menu.append(t(self, "File manager (F4)"), "app.files")
        for name in self._plugin_action_names:
            menu.append(t(self, "Plugin: ")
                        + self._plugin_cbs.get(name, name),
                        "app." + name)
        menu.append(t(self, "Plugins..."), "app.plugins-dialog")
        menu.append(t(self, "Shell settings"), "app.shell-settings")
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
                        if not passwords:
                            data = {k: ({a: b for a, b in v.items()
                                         if a != "password"}
                                        if isinstance(v, dict) else v)
                                    for k, v in data.items()}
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
            return False, "set a sync folder first"
        d = os.path.dirname(p)
        if not os.path.isdir(d):
            return False, "folder does not exist: %s" % d
        ok, msg = self.export_settings(p, passwords=False)
        if not ok:
            return False, msg
        return True, ("pushed this machine's settings to\n%s\n"
                      "(saved SSH passwords left out)" % p)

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
            if k in self.EXPORT_SKIP:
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
            " treeview.view { background-image: none;"
            " background-color: %(bg)s; color: %(text)s; }"
            " treeview.view:selected { background-color: %(acc)s;"
            " color: %(acfg)s; }"
            " progressbar trough { background-color: %(edge)s; }"
            " progressbar progress { background-color: %(acc)s; }"
            " .zt-task-error { color: %(err)s; }"
            " .zt-task-state { color: %(text)s; }"
            % {"panel": cc["header_bg"], "text": pal["text"],
               "hbg": cc["header_bg"], "hfg": cc["header_fg"],
               "acc": cc["accent"], "acfg": cc["accent_fg"],
               "bg": pal["bg"], "edge": edge, "err": err_col,
               "muted": cc.get("muted") or pal["text"],
               "dim": mix_hex(pal["bg"], pal["text"], 0.45),
               "hover": hover_bg,
               "ph": mix_hex(pal["bg"], pal["text"], 0.62)})
        if self.conf.get("opacity", 100) < 100 or self.conf.get("bg_image"):
            # 0.9.59: this block used the bare "window", "window.background",
            # "scrolledwindow" and "viewport" selectors, and the sheet is added
            # for the whole screen at user priority, so every toplevel on the
            # screen inherited it - every dialog painted its text with nothing
            # behind it (Tasks, VMs, settings). The rules are scoped to the main
            # window by its class now, and dialogs keep their own fill below.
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
        # 0.9.59: a dialog is never transparent, whatever the window opacity or
        # background image is set to. One rule for every dialog in the app, so
        # the scoped transparency above can never reach a dialog again.
        # 0.9.59: the default theme paints every surface the same colour, so a
        # dialog with no window-manager frame read as "no background at all".
        # A dialog gets a slightly raised surface of its own.
        dlg_bg = mix_hex(pal["bg"], pal["text"], 0.08)
        css += (" dialog, dialog.background, .zt-dlg, .zt-dlg.background,"
                " dialog box, dialog grid, .zt-dlg box, .zt-dlg grid {"
                " background-image: none; background-color: %s;"
                " border: 1px solid %s; }"
                " dialog .dialog-vbox, dialog .dialog-action-area,"
                " dialog .dialog-action-box { background-image: none;"
                " background-color: %s; }"
                " dialog scrolledwindow, dialog viewport, dialog textview,"
                " dialog textview text, dialog treeview, dialog treeview.view,"
                " dialog list, dialog grid { background-image: none;"
                " background-color: %s; }"
                % (dlg_bg, edge, dlg_bg, pal["bg"]))
        # 0.9.32: the new stylesheet is loaded before it is attached and the
        # old provider is dropped only afterwards. Attaching an empty provider
        # first made widgets resolve one theme behind the one on screen, which
        # is why button fills lagged and their labels went invisible.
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
        d.add_button("Close", Gtk.ResponseType.CLOSE)
        box = d.get_content_area()
        box.pack_start(Gtk.Label(
            label=loc(self.win.get_application(), "Runbook saved",
                      "تم حفظ الـ Runbook"), xalign=0, margin=10), False, False, 0)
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

        def build(page, leaf, node):
            if node[0] != "split":
                cd(leaf, node[1] if len(node) > 1 else "")
                return
            page.split(Gtk.Orientation.HORIZONTAL if node[1] == "h" else Gtk.Orientation.VERTICAL, leaf=leaf)
            paned = getattr(leaf, "last_paned", None)
            if paned is None:
                return
            if node[2]:
                GLib.idle_add(lambda p=paned, r=node[2], o=node[1]: (
                    p.set_position(int(r * (p.get_allocated_width() if o == "h" else p.get_allocated_height()))) or False))
            c1, c2 = paned.get_child1(), paned.get_child2()
            if isinstance(c1, TermLeaf):
                build(page, c1, node[3])
            if isinstance(c2, TermLeaf):
                build(page, c2, node[4])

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
        try:
            rows = term.get_row_count()
            first = -(term.get_scrollback_lines() or 0)
            got = term.get_text_range(first, 0, rows - 1, -1, None)
            txt, attrs = (got[0], got[1]) if isinstance(got, tuple) and len(got) > 1 else ((got[0] if isinstance(got, tuple) else got) or "", None)
        except Exception:
            txt, attrs = "", None
        if not txt:
            g = term.get_text()
            txt, attrs = (g[0] if isinstance(g, tuple) else (g or "")), None
        return txt or "", attrs

    def pane_output(self, leaf, fmt="txt"):
        """Pane text, escape sequences stripped. fmt html = coloured, escaped."""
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
        h = ['<!doctype html><meta charset="utf-8"><title>zterminal output</title>',
             '<style>body{background:#1e1e1e;color:#ddd;font-family:monospace}pre{white-space:pre-wrap}',
             'h3{color:#7cc;font-family:sans-serif;border-bottom:1px solid #444}</style>']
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
                    sections.append(("%s / pane %d" % (title, k + 1) if len(ls) > 1 else title,
                                     self.pane_output(lf, fmt)))
        data = self._doc(sections, fmt)
        self._write_private(path, data)
        return len(data.splitlines()), len(sections)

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
        # 0.9.51: the language file is written by a separate short connection
        # first; it never blocks and its failure changes nothing here.
        sync_remote_language(p, "ar" if self.conf.get("language", "en") == "ar" else "en")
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
        ar = self.conf.get("language", "en") == "ar"
        d = Gtk.AboutDialog(transient_for=self.win, program_name="zterminal",
                            version=VERSION,
                            comments=ABOUT_COMMENTS_AR if ar else ABOUT_COMMENTS,
                            copyright=BRAND, logo_icon_name="utilities-terminal")
        if ar:
            # 0.9.40: the window around the note follows the language too, so
            # the note is not contradicted by its own dialog. GTK labels the
            # button from the system locale, not from this app's setting.
            d.set_title(AR_ABOUT_TITLE)
            stack = [d]
            while stack:
                w = stack.pop()
                if isinstance(w, Gtk.Button):
                    lbl = (w.get_label() or "").replace("_", "").strip()
                    if lbl in ("Close", "إغلاق"):
                        w.set_label(AR_ABOUT_CLOSE)
                if isinstance(w, Gtk.Container):
                    stack.extend(w.get_children())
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
