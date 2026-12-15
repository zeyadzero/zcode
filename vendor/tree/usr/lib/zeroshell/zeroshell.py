#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
zeroshell - Developed by Eng. Zeyad Hossam
A hybrid interactive shell merging features of bash, zsh, fish and csh.

  bash : pipes, redirects, aliases, functions, scripting (if/for/while), $((arith))
  zsh  : themed prompts (git-aware), AUTO_CD, CORRECT, pushd/popd, setopt
  fish : autosuggestions, syntax highlighting, abbreviations, smart completion
  csh  : history substitution (!!, !$, !n, ^old^new)

Everything lives in this one file - edit anything you want.
"""

import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
# 1.21.210: a shell call costs several Python frames, so nvm's own
# nesting (nvm -> nvm_auto -> nvm_install -> ...) ran past the default
# limit and died with a RecursionError. bash has no such ceiling.
try:
    _zsys.setrecursionlimit(max(_zsys.getrecursionlimit(), 20000))
except Exception:
    pass
import os
import unicodedata
import json
import time
import sys
import re
import glob as globmod
import subprocess
import difflib
import shutil
import getpass
import socket
import contextlib
import io
import fnmatch
import shlex
import select
import signal
import tempfile
import termios

VERSION = "1.21.272"


def _zr_flag_file():
    """1.21.12: the runbook flag (recording.env) of zterminal. When BOTH the
    primary (~/.config) and the fallback (~/.local/share) copy exist the NEWER
    one wins. Primary-first read a stale primary that zterminal could no
    longer rewrite, so every recorded command went to an old log."""
    best = None
    dirs = ["~/.config/zterminal", "~/.local/share/zterminal"]
    # 1.21.19: under sudo, ~ is root's home but zterminal wrote the flag for
    # the CALLING user, so root commands were never recorded. Also consider
    # that user's copies (the newer-mtime rule below still picks one file).
    try:
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            su = os.environ.get("SUDO_USER") or ""
            if su:
                import pwd
                h = pwd.getpwnam(su).pw_dir
                dirs += [os.path.join(h, ".config/zterminal"),
                         os.path.join(h, ".local/share/zterminal")]
    except Exception:
        pass
    for d in dirs:
        f = os.path.expanduser(d + "/recording.env")
        try:
            if os.path.exists(f) and (best is None or
                                      os.path.getmtime(f) > os.path.getmtime(best)):
                best = f
        except OSError:
            pass
    return best

BRAND = "Developed by Eng. Zeyad Hossam"

_ARR_WORD_SEP = "\x1f"
_ARR_NO_WORDS = "\x1e"


# 1.21.223: the fixed contract with zterminal - zeroshell's own environment
# says a notification is already owned here, so a foreign zsh hook that checks
# ZT_NOTIFY_OWN stays silent and the user is never notified twice. Exported, so
# any shell started from this one sees it too.
os.environ["ZT_NOTIFY_OWN"] = "zeroshell"

COLOR_FILE = os.path.expanduser("~/.zeroshell/colors")

# every customizable color in the shell -> default
COLOR_ITEMS = {
    'prompt.user': '#00aaaa', 'prompt.host': '#00aaaa', 'prompt.path': 'yellow',
    'prompt.git': 'magenta', 'prompt.symbol': 'green',
    'prompt.symbol.error': 'red',
    'syntax.command': 'cyan', 'syntax.unknown': 'red',
    'syntax.string': 'green', 'syntax.variable': 'yellow',
    'syntax.operator': 'magenta',
    'autosuggest': 'brightblack',
    'error': 'red',
    'menu.background': '#333333', 'menu.text': '#dddddd',
    'menu.current.background': '#555555',
    'ls.dir': 'blue', 'ls.exec': 'green', 'ls.link': 'cyan',
    'ls.pipe': 'yellow', 'ls.sock': 'magenta', 'ls.archive': 'red',
    'ls.image': 'magenta', 'ls.file': 'white',
    'editor.keyword': 'cyan', 'editor.string': 'green',
    'editor.comment': 'blue', 'editor.number': 'yellow',
}

NAMED_SGR = {'black': 30, 'red': 31, 'green': 32, 'yellow': 33, 'blue': 34,
             'magenta': 35, 'cyan': 36, 'white': 37, 'brightblack': 90,
             'brightred': 91, 'brightgreen': 92, 'brightyellow': 93,
             'brightblue': 94, 'brightmagenta': 95, 'brightcyan': 96,
             'brightwhite': 97}


class BreakLoop(Exception):
    pass


class ContinueLoop(Exception):
    pass


EXTRA_NAMES = {
    'gray': '#808080', 'grey': '#808080', 'darkgray': '#555555', 'darkgrey': '#555555',
    'lightgray': '#c0c0c0', 'lightgrey': '#c0c0c0', 'silver': '#c0c0c0',
    'orange': '#ffa500', 'purple': '#800080', 'pink': '#ffc0cb', 'brown': '#a52a2a',
    'navy': '#000080', 'teal': '#008080', 'lime': '#00ff00', 'maroon': '#800000',
    'olive': '#808000', 'gold': '#ffd700', 'aqua': '#00ffff', 'fuchsia': '#ff00ff',
    'violet': '#ee82ee', 'indigo': '#4b0082', 'beige': '#f5f5dc', 'coral': '#ff7f50',
    'salmon': '#fa8072', 'khaki': '#f0e68c', 'crimson': '#dc143c', 'turquoise': '#40e0d0',
}
ANSI_INDEX = {'black': 0, 'red': 1, 'green': 2, 'yellow': 3, 'blue': 4, 'magenta': 5,
              'cyan': 6, 'white': 7, 'brightblack': 8, 'brightred': 9,
              'brightgreen': 10, 'brightyellow': 11, 'brightblue': 12,
              'brightmagenta': 13, 'brightcyan': 14, 'brightwhite': 15}


def parse_color(spec):
    """'red' -> ('name','red') ; '196' -> ('256',196) ; '#ff5f00', 'ff5f00',
    '#f50' -> ('rgb',(255,95,0)) ; 'orange' etc -> ('rgb',...). None if bad.
    1.21.10: 3-digit hex, hex without '#', quotes and a trailing comment are
    accepted."""
    if not isinstance(spec, str):
        return None
    spec = spec.strip().strip('"\'').strip().lower()
    if ' #' in spec or '\t#' in spec:             # "#333 # dark grey"
        spec = re.split(r'\s+#', spec, 1)[0].strip()
    spec = spec.replace('-', '').replace('_', '')
    if spec in NAMED_SGR:
        return ('name', spec)
    if spec in EXTRA_NAMES:
        h = EXTRA_NAMES[spec]
        return ('rgb', (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)))
    if re.fullmatch(r'\d{1,3}', spec) and int(spec) <= 255:
        return ('256', int(spec))
    m = re.fullmatch(r'#?([0-9a-f]{6})', spec)
    if m:
        h = m.group(1)
        return ('rgb', (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))
    m = re.fullmatch(r'#([0-9a-f]{3})', spec)      # 3 digits need the '#': bare 3 digits are 0-255
    if m:
        h = m.group(1)
        return ('rgb', (int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16)))
    return None


def color_hex(spec, item=None):
    """Resolved '#rrggbb' for contrast maths; the item's theme default when the
    spec is unusable; None when neither parses."""
    p = parse_color(spec)
    if not p and item in COLOR_ITEMS:
        p = parse_color(COLOR_ITEMS[item])
    if not p:
        return None
    if p[0] == 'name':
        return xterm_hex(ANSI_INDEX[p[1]])
    if p[0] == '256':
        return xterm_hex(p[1])
    return '#%02x%02x%02x' % p[1]


def _lum(hexc):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = int(hexc[1:3], 16), int(hexc[3:5], 16), int(hexc[5:7], 16)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def readable_fg(bg, fg, minimum=4.5):
    """Keep fg when it reads on bg; otherwise the better of near-black /
    near-white. Never white-on-white or dark-on-dark."""
    if fg and contrast(bg, fg) >= minimum:
        return fg
    dark, light = '#111111', '#f0f0f0'
    return dark if contrast(bg, dark) >= contrast(bg, light) else light


def menu_palette(colors):
    """ONE resolved palette shared by the completion menu and the bottom
    toolbar (1.21.10): (bg, fg, current_bg, current_fg, meta_fg)."""
    bg = color_hex(colors.get('menu.background'), 'menu.background') or '#333333'
    fg = color_hex(colors.get('menu.text'), 'menu.text') or '#dddddd'
    cbg = color_hex(colors.get('menu.current.background'), 'menu.current.background') or '#555555'
    fg = readable_fg(bg, fg)
    cfg = readable_fg(cbg, fg)
    dark_bg = _lum(bg) < 0.4
    meta = readable_fg(bg, '#aaaaaa' if dark_bg else '#555555')
    return bg, fg, cbg, cfg, meta


_COLOR_WARNED = set()


def report_bad_colors(colors):
    """Say ONCE per item/value that a colour could not be used."""
    for item, spec in sorted(colors.items()):
        if item in COLOR_ITEMS and not parse_color(spec) and (item, spec) not in _COLOR_WARNED:
            _COLOR_WARNED.add((item, spec))
            sys.stderr.write("zeroshell: unknown colour value %r for %s, using the theme default\n"
                             % (spec, item))
            colors[item] = COLOR_ITEMS[item]


def xterm_hex(n):
    base = ['#000000', '#800000', '#008000', '#808000', '#000080', '#800080',
            '#008080', '#c0c0c0', '#808080', '#ff0000', '#00ff00', '#ffff00',
            '#0000ff', '#ff00ff', '#00ffff', '#ffffff']
    if n < 16:
        return base[n]
    if n < 232:
        n -= 16
        r, g, b = n // 36, (n % 36) // 6, n % 6
        conv = lambda v: 55 + v * 40 if v else 0
        return '#%02x%02x%02x' % (conv(r), conv(g), conv(b))
    v = 8 + (n - 232) * 10
    return '#%02x%02x%02x' % (v, v, v)


def color_to_sgr(spec):
    """color spec -> ANSI SGR params for real-terminal output (ls, errors)."""
    p = parse_color(spec)
    if not p:
        return '39'               # 1.21.10: default foreground, not white
    if p[0] == 'name':
        return str(NAMED_SGR[p[1]])
    if p[0] == '256':
        return '38;5;%d' % p[1]
    return '38;2;%d;%d;%d' % p[1]


def _osc7():
    """Emit OSC 7 (current-directory-uri) so host terminals (zterminal,
    GNOME Terminal, etc.) can track the shell's cwd - zterminal's runbook
    recorder uses it for exact Directory lines in zeroshell panes."""
    try:
        host = socket.gethostname()
        cwd = os.getcwd()
        sys.stdout.write('\x1b]7;file://%s%s\x07' % (host, cwd))
        sys.stdout.flush()
    except Exception:
        pass


def _prompt_needs_newline(timeout=0.15):
    """True when the cursor is not in column 0.

    An external command that exits without a trailing newline (printf www,
    echo -n hi, a progress bar) leaves the cursor mid-line; the line editor
    then redraws that row and the output is lost. Ask the terminal where the
    cursor is and start the prompt on a fresh line when it is not at the
    left edge.
    """
    try:
        if not sys.stdout.isatty():
            return False
        import termios as _t
        import select as _sel
        fd = sys.stdin.fileno()
        # 1.21.16: input that was typed or sent ahead (zterminal sends the ssh
        # line of an SSH profile the moment the tab starts) is already waiting
        # on stdin. The probe below reads stdin and throws away everything but
        # the cursor reply, so that line vanished. Leave the input alone.
        if _sel.select([fd], [], [], 0)[0]:
            return False
        old = _t.tcgetattr(fd)
        raw = list(old)
        raw[3] = raw[3] & ~(_t.ICANON | _t.ECHO)
        raw[6] = list(raw[6])
        raw[6][_t.VMIN] = 0
        raw[6][_t.VTIME] = 1
        _t.tcsetattr(fd, _t.TCSADRAIN, raw)
        buf = b""
        try:
            sys.stdout.write("\x1b[6n")
            sys.stdout.flush()
            end = time.time() + timeout
            while time.time() < end and not buf.endswith(b"R"):
                try:
                    chunk = os.read(fd, 32)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
        finally:
            _t.tcsetattr(fd, _t.TCSADRAIN, old)
        m = re.search(rb"\x1b\[(\d+);(\d+)R", buf)
        return bool(m) and int(m.group(2)) != 1
    except Exception:
        return False


def color_to_pt(spec):
    """color spec -> prompt_toolkit style color."""
    p = parse_color(spec)
    if not p:
        return 'ansidefault'      # 1.21.10: never white - the terminal's own colour
    if p[0] == 'name':
        return 'ansi' + p[1]
    if p[0] == '256':
        return xterm_hex(p[1])
    return '#%02x%02x%02x' % p[1]

HIST_FILE = os.path.expanduser("~/.zeroshell_history")

# explain builtin: bilingual command/flag descriptions
def _vwidth(s):
    """Terminal cells a string takes: Arabic/latin 1, combining 0, CJK 2."""
    n = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        if ch in ('\u200e', '\u200f', '\u2066', '\u2069'):
            continue
        n += 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
    return n


# 0470: the run starts at the dashes of an option, not at its first letter;
# otherwise '--exclude' in an Arabic line drew as 'exclude--'.
_LATIN_RUN = re.compile(r'[!*]{0,2}-{0,2}[A-Za-z0-9][A-Za-z0-9_./:%+\-=]*')


def _iso_latin(s):
    """1.21.186: wrap each Latin/digit run in LRI/PDI isolates.

    An Arabic sentence that carries a Latin token reorders that token when the
    terminal applies the bidi algorithm: 'SET1 الأول لطول SET2' drew as
    'الأول لطول SET1' (review/ztr-121185-1921.png). The banner has isolated its
    Latin word since 1.21.35 and never reorders, so the same isolation is
    applied here. The stored text is untouched; only the drawn line changes.
    """
    if not any(c.isdigit() or ('a' <= c.lower() <= 'z') for c in s):
        return s
    out, last = [], 0
    for m in _LATIN_RUN.finditer(s):
        out.append(s[last:m.start()])
        out.append('\u2066' + m.group(0) + '\u2069')
        last = m.end()
    out.append(s[last:])
    return ''.join(out)


def _vwrap(text, width):
    """Break text into lines of at most `width` cells, only at spaces."""
    lines, cur = [], ''
    for wd in [w for w in text.split(' ') if w]:
        cand = wd if not cur else cur + ' ' + wd
        if _vwidth(cand) <= width:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = ''
        if _vwidth(wd) <= width:
            cur = wd
            continue
        for ch in wd:
            if cur and _vwidth(cur + ch) > width:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
    if cur:
        lines.append(cur)
    return lines or ['']


EXPLAIN_DB = {
    'ls': ('بيعرض الملفات والمجلدات الموجودة في المكان الحالي',
           'lists files and folders in a directory'),
    'cd': ('بينقلك لمجلد تاني', 'changes the current directory'),
    'pwd': ('بيطبع مكانك الحالي', 'prints the current directory'),
    'cp': ('بينسخ ملفات أو مجلدات', 'copies files or directories'),
    'mv': ('بينقل أو بيعيد تسمية ملفات', 'moves or renames files'),
    'rm': ('بيمسح ملفات أو مجلدات - مفيش سلة مهملات، الحذف نهائي',
           'deletes files or directories - no trash, deletion is permanent'),
    'mkdir': ('بينشئ مجلد جديد', 'creates a new directory'),
    'rmdir': ('بيمسح مجلد فاضي', 'removes an empty directory'),
    'touch': ('بينشئ ملف فاضي أو بيحدث وقت تعديله',
              'creates an empty file or updates its timestamp'),
    'cat': ('بيطبع محتوى ملف على الشاشة', 'prints file contents'),
    'head': ('بيطبع أول سطور الملف', 'prints the first lines of a file'),
    'tail': ('بيطبع آخر سطور الملف', 'prints the last lines of a file'),
    'grep': ('بيدور على نص جوه الملفات', 'searches for text inside files'),
    'find': ('بيدور على ملفات بالاسم أو النوع أو الحجم',
             'finds files by name, type, size, etc.'),
    'sed': ('محرر نصوص بيشتغل على السطور - غالبًا للاستبدال',
            'stream editor - usually for search and replace'),
    'awk': ('لغة معالجة نصوص بتشتغل بالأعمدة',
            'text-processing language working on columns'),
    'sort': ('بيرتب السطور', 'sorts lines'),
    'uniq': ('بيمسح السطور المكررة المتتالية',
             'drops repeated adjacent lines'),
    'wc': ('بيعد السطور والكلمات والحروف', 'counts lines, words, characters'),
    'echo': ('بيطبع نص', 'prints text'),
    'export': ('بيخلي متغير متاح للبرامج اللي هتشتغل بعد كده',
               'makes a variable available to child processes'),
    'chmod': ('بيغير صلاحيات ملف (قراءة/كتابة/تنفيذ)',
              'changes file permissions (read/write/execute)'),
    'chown': ('بيغير مالك ملف', 'changes file ownership'),
    'ln': ('بينشئ لينك (اختصار) لملف', 'creates a link to a file'),
    'tar': ('بيجمع ملفات في أرشيف أو بيفكه',
            'packs files into an archive or extracts one'),
    'ps': ('بيعرض العمليات الشغالة', 'shows running processes'),
    'kill': ('بيبعت إشارة لعملية - غالبًا لإنهائها',
             'sends a signal to a process - usually to end it'),
    'top': ('بيراقب العمليات والمعالج لايف',
            'live view of processes and CPU usage'),
    'htop': ('أداة مراقبة تفاعلية ألطف من الأمر المدمج',
             'a friendlier interactive version of top'),
    'df': ('بيعرض المساحة الفاضية على الأقراص', 'shows free disk space'),
    'du': ('بيعرض مساحة الملفات والمجلدات', 'shows space used by files'),
    'free': ('بيعرض استهلاك الرام', 'shows memory usage'),
    'man': ('بيفتح دليل الاستخدام الرسمي لأمر',
            'opens the official manual of a command'),
    'ssh': ('بيفتح اتصال آمن بجهاز بعيد',
            'opens a secure connection to a remote machine'),
    'zssh': ('بيفتح ssh ويدخلك على zeroshell في الجهاز البعيد (لو فيه python3)',
             'ssh into a machine and land in zeroshell there (needs python3 remotely)'),
    'scp': ('بينسخ ملفات بين جهازك وجهاز بعيد عبر اتصال مشفر',
            'copies files between machines over ssh'),
    'curl': ('بيتعامل مع الروابط - تحميل وطلبات ويب',
             'talks to URLs - downloads and HTTP requests'),
    'wget': ('بيحمل ملفات من النت', 'downloads files from the web'),
    'ping': ('بيتأكد إن جهاز تاني ردّان على الشبكة',
             'checks whether a host answers on the network'),
    'git': ('نظام إدارة نسخ الكود', 'version control for code'),
    'apt': ('مدير حزم دبيان/أوبونتو - تثبيت وإزالة برامج',
            'Debian/Ubuntu package manager'),
    'dpkg': ('بيتعامل مع حزم دبيان مباشرة', 'low-level .deb package tool'),
    'systemctl': ('بيتحكم في خدمات النظام',
                  'controls system services'),
    'sudo': ('بيشغل الأمر بصلاحيات المدير',
             'runs a command with administrator privileges'),
    'su': ('بيحولك لمستخدم تاني', 'switches to another user'),
    'passwd': ('بيغير الباسورد', 'changes a password'),
    'mount': ('بيربط جهاز/نظام ملفات بمجلد', 'attaches a filesystem'),
    'umount': ('بيفصل نظام ملفات', 'detaches a filesystem'),
    'ip': ('بيدير الشبكات والعناوين', 'manages network interfaces'),
    'ss': ('بيعرض الاتصالات والمنافذ المفتوحة',
           'shows open sockets and ports'),
    'jobs': ('بيعرض مهام الشيل في الخلفية', 'lists background jobs'),
    'fg': ('بيرجع مهمة للمقدمة', 'brings a job to the foreground'),
    'bg': ('بيخلي مهمة تكمل في الخلفية', 'resumes a job in the background'),
    'history': ('بيعرض أوامرك السابقة', 'shows your previous commands'),
    'python3': ('بيشغل مترجم بايثون', 'runs the Python interpreter'),
    'pip': ('مدير حزم بايثون', 'Python package manager'),
    'make': ('بينفذ خطوات البناء من ملف البناء',
             'runs build steps from a Makefile'),
    'docker': ('بيتحكم في الحاويات', 'manages containers'),
    'exit': ('بيقفل الشيل', 'closes the shell'),
    'zero': ('محرر النصوص المدمج في الشيل ده',
             "zeroshell's own text editor"),
    'zeroshell': ('الشيل نفسه', 'this shell itself'),
    'rsync': ('بينسخ ملفات ويزامن مجلدات - محلي أو عبر الشبكة',
              'copies files and syncs directories, local or over the network'),
    'dnf': ('مدير حزم فيدورا - تثبيت وإزالة برامج',
            'Fedora package manager'),
    'pacman': ('مدير حزم أرتش - تثبيت وإزالة برامج',
               'Arch package manager'),
    'npm': ('مدير حزم جافاسكربت', 'JavaScript package manager'),
    # COMMAND-DESC-HELP-FALLBACK: the builtins whose help topic cannot give the
    # popup a sentence. Written by hand, one line each, in both languages.
    'pushd': ('بيحفظ المجلد الحالي في الاستاك وينقلك لمجلد تاني',
           'saves the current directory on the stack and goes to another'),
    'popd': ('بيرجع للمجلد اللي اتخزن في الاستاك',
           'returns to the directory saved on the stack'),
    'dirs': ('بيعرض استاك المجلدات',
           'prints the directory stack'),
    'declare': ('بيعمل متغير أو مصفوفة أو مرجع، وبفلاج الطباعة بيطبع تعريفه',
           'declares a variable, an array or a nameref; -p prints one'),
    'local': ('متغير بيموت مع نهاية الدالة',
           'a variable that ends with the function'),
    'setopt': ('بيشغّل خيار من خيارات الشل',
           'turns a shell option on'),
    'unsetopt': ('بيقفل خيار من خيارات الشل',
           'turns a shell option off'),
    'shopt': ('خيارات بصيغة باش: تشغيل وإطفاء',
           'bash-style shell options: on and off'),
    'help': ('بيعرض الدليل المختصر، أو موضوع واحد بالتفصيل',
           'shows the short guide, or one topic in detail'),
    'whence': ('بيقولهك الاسم ده إيه: اختصار ولا دالة ولا أمر مدمج ولا ملف',
           'says what a name is: alias, function, builtin or file'),
    'getopts': ('بيقرا الفلاجات من باراميترات السطر، نداء لكل فلاج',
           'reads flags from the positional parameters, one call per flag'),
    'complete': ('بيضيف قواعد إكمال لأمر',
           'adds completion rules for a command'),
    'compdef': ('بيسجّل دالة إكمال لأمر',
           'registers a completion function for a command'),
    'uncomplete': ('بيشيل قواعد الإكمال من أمر',
           'removes completion rules from a command'),
    'string': ('أدوات نصوص: الطول والتقسيم والضم والمطابقة',
           'fish-style text tools: length, split, join, match'),
    'color': ('بيعرض أو بيغيّر ألوان الواجهة',
           'lists or sets the colours of the interface'),
    'plugin': ('بيعرض الإضافات ويشغّلها أو يقفلها',
           'lists, enables or disables plugins'),
    'reload': ('بيقرا ملف البداية تاني في الجلسة دي',
           're-reads your startup file in this session'),
    'fish_config': ('شاشة الإعدادات للبرومبت والألوان والخيارات',
           'the settings screen for prompt, colours and options'),
    'vared': ('بيعدّل قيمة متغير في محرر السطر',
           'edits a variable value in the line editor'),
    'setenv': ('بيحط متغير مُصدَّر بصيغة سي شل',
           'sets an exported variable, csh style'),
    'unsetenv': ('بيشيل متغير مُصدَّر',
           'removes an exported variable'),
    'zle': ('أوامر محرر السطر',
           'the line editor commands'),
    'zargs': ('بيشغّل أمر على باراميترات كتير على دفعات',
           'runs a command over many arguments in batches'),
    'zmv': ('بيعيد تسمية أو ينقل ملفات بنمط',
           'renames or moves files by pattern'),
    'typeset': ('زي أمر التعريف: بيعمل متغير',
           'same as declare: declares a variable'),
    'مساعدة': ('المساعدة بالعربي: الدليل كله أو موضوع واحد',
           'the Arabic help: the whole guide, or one topic'),
    '[': ('أمر الشرط بين قوسين، بيتستخدم في لو وحلقة وايل',
           'the condition test in brackets, used by if and while'),
    '[[': ('أمر الشرط بين قوسين مزدوجين، بيدعم المطابقة بالأنماط',
           'the condition test in double brackets, with pattern matching'),
    '.': ('بينفّذ ملف في الشل الحالي زي أمر التحميل',
           'runs a file in this shell, the same as source'),
    ':': ('مايعملش حاجة وينجح دايمًا',
           'does nothing and always succeeds'),
    # COMMAND-DESC-HELP-FALLBACK: the ones the help topic could not cover in one
    # of the two languages, plus two whose Arabic fallback line mixed a Latin
    # token into an Arabic line.
    'hash': ('بيخزّن مسار الأمر عشان يلاقيه بسرعة، وبفلاج بينسى الذاكرة',
           'remembers where a command was found; a flag forgets it'),
    'quit': ('بيقفل الشل',
           'closes the shell'),
    'abbr': ('اختصار بيتبدل بالأمر كله لما السطر يتنفّذ',
           'an abbreviation that expands to the whole command when the line runs'),
    'continue': ('بينط للفة اللي بعدها في الحلقة',
           'jumps to the next iteration of the loop'),
    'explain': ('بيشرح أمر وفلاجاته وأوامره الفرعية',
           'explains a command, its flags and its subcommands'),
    'let': ('بيحسب تعبير حسابي ويحفظ الناتج',
           'evaluates an arithmetic expression and stores the result'),
    'theme': ('بيغيّر شكل البرومبت، والاختيار بيتحفظ للجلسات الجاية',
           'changes the prompt style, and the choice is saved for next sessions'),
    'trap': ('بيسجّل أمر يتنفّذ عند إشارة أو عند خروج الشل',
           'registers a command to run on a signal or when the shell exits'),
    'prompt': ('بيغيّر نمط البرومبت أو الرمز بتاعه',
           'changes the prompt style or its symbol'),
    'return': ('بيخرج من دالة أو من ملف متعمول له بحالة',
           'leaves a function or a sourced file with a status'),
}
# Per-command flag meanings: the same flag means different things on
# different commands, so every entry here is audited per command. Only
# truly universal long flags live in EXPLAIN_GLOBAL_FLAGS.
EXPLAIN_FLAGS = {
    'ls': {
        '-l': ('تفاصيل كل ملف: صلاحيات ومالك وحجم وتاريخ',
               'long format: permissions, owner, size, date'),
        '-a': ('بيشمل الملفات المخفية كمان', 'includes hidden files too'),
        '-h': ('أحجام مقروءة بدل الأرقام الطويلة', 'human-readable sizes (K/M/G)'),
        '-R': ('بيعرض محتوى المجلدات الداخلية كمان',
               'lists subdirectories recursively'),
        '-t': ('ترتيب حسب وقت التعديل - الأحدث الأول',
               'sorts by modification time, newest first'),
        '-r': ('بيعكس الترتيب', 'reverses the sort order'),
        '-S': ('ترتيب حسب الحجم - الأكبر الأول', 'sorts by size, biggest first'),
        '-1': ('ملف واحد في كل سطر', 'one file per line'),
        '-d': ('بيعرض المجلد نفسه مش محتواه',
               'lists the directory itself, not its contents'),
    },
    'cp': {
        '-r': ('بينسخ المجلدات بمحتواها', 'recursive - copies directories with their contents'),
        '-i': ('بيسأل قبل استبدال ملف موجود', 'asks before overwriting'),
        '-v': ('بيعرض كل ملف بيتنسخ', 'shows each file as it is copied'),
        '-p': ('بيحافظ على الصلاحيات والتواريخ', 'preserves permissions and timestamps'),
        '-u': ('بينسخ بس لو المصدر أحدث', 'copies only when the source is newer'),
        '-a': ('نسخة كاملة بالشجرة وكل الخواص محفوظة',
               'archive mode - recursive, keeps all attributes'),
    },
    'mv': {
        '-i': ('بيسأل قبل استبدال ملف موجود', 'asks before overwriting'),
        '-v': ('بيعرض كل نقله', 'shows each move'),
        '-n': ('ميستبدلش ملف موجود أبدًا', 'never overwrites an existing file'),
        '-u': ('بينقل بس لو المصدر أحدث', 'moves only when the source is newer'),
    },
    'rm': {
        '-r': ('بيمسح المجلدات بمحتواها', 'recursive - deletes directories with their contents'),
        '-f': ('بيمسح من غير أي سؤال', 'force - deletes without asking'),
        '-i': ('بيسأل قبل كل ملف', 'asks before every file'),
        '-v': ('بيعرض كل ملف بيتمسح', 'shows each file as it is deleted'),
    },
    'mkdir': {
        '-p': ('بينشئ المجلدات الناقصة في المسار كلها',
               'creates any missing parent directories too'),
    },
    'cat': {
        '-n': ('بيرقم كل السطور', 'numbers every line'),
    },
    'head': {
        '-n': ('عدد السطور من الأول', 'how many lines from the start'),
    },
    'tail': {
        '-n': ('عدد السطور من الآخر', 'how many lines from the end'),
        '-f': ('بيتابع الملف لايف وهو بيكبر',
               'follows the file live as it grows'),
    },
    'grep': {
        '-i': ('بيتجاهل حالة الحروف', 'ignores letter case'),
        '-r': ('بيدور في المجلدات الداخلية كلها', 'searches recursively'),
        '-n': ('بيعرض أرقام السطور', 'shows line numbers'),
        '-v': ('بيعرض السطور اللي مفيهاش النص', 'shows lines that do NOT match'),
        '-c': ('بيعد التطابقات بس', 'only counts the matches'),
        '-l': ('بيعرض أسماء الملفات بس', 'shows only matching file names'),
        '-E': ('تعبيرات منتظمة موسعة', 'extended regular expressions'),
        '-F': ('نص حرفي مش تعبير منتظم', 'literal text, not a regex'),
        '-w': ('الكلمة كاملة بس', 'matches whole words only'),
        '-o': ('بيعرض الجزء المتطابق بس', 'prints only the matched part'),
        '-A': ('سطور بعد كل تطابق', 'lines to show after each match'),
        '-B': ('سطور قبل كل تطابق', 'lines to show before each match'),
        '-C': ('سطور قبل وبعد كل تطابق', 'lines to show around each match'),
    },
    'find': {
        '-name': ('بيدور بالاسم - بيقبل *', 'matches by name, accepts * wildcards'),
        '-iname': ('بالاسم من غير حساسية حروف', 'like -name but ignores case'),
        '-type': ('نوع العنصر: ملف أو مجلد', 'entry type: f file, d directory'),
        '-mtime': ('وقت التعديل بالأيام', 'modification time in days'),
    },
    'chmod': {
        '-R': ('على المجلدات ومحتواها', 'applies to directories and their contents'),
        '-v': ('بيعرض كل تغيير', 'shows each change'),
    },
    'chown': {
        '-R': ('على المجلدات ومحتواها', 'applies to directories and their contents'),
        '-v': ('بيعرض كل تغيير', 'shows each change'),
    },
    'ln': {
        '-s': ('لينك رمزي', 'symbolic (soft) link'),
        '-f': ('بيستبدل لينك موجود', 'overwrites an existing link'),
    },
    'tar': {
        '-c': ('إنشاء أرشيف جديد', 'create a new archive'),
        '-x': ('فك أرشيف', 'extract an archive'),
        '-t': ('عرض محتويات الأرشيف من غير فك', 'list archive contents'),
        '-f': ('اسم ملف الأرشيف', 'the archive file name'),
        '-z': ('ضغط بصيغة جي زيب', 'gzip compression'),
        '-j': ('ضغط بصيغة بي زيب تو', 'bzip2 compression'),
        '-J': ('ضغط بصيغة إكس زد', 'xz compression'),
        '-v': ('بيعرض الملفات أثناء الشغل', 'lists files as it works'),
        '-C': ('يشتغل جوه المجلد المحدد', 'changes to the given directory first'),
    },
    'ps': {
        '-e': ('كل العمليات', 'every process'),
        '-f': ('عرض كامل التفاصيل', 'full-format listing'),
        'a': ('عمليات كل المستخدمين', 'processes of all users'),
        'u': ('عرض بالمستخدم والاستهلاك', 'user-oriented format'),
        'x': ('بيشمل العمليات من غير طرفية', 'includes processes without a terminal'),
    },
    'du': {
        '-h': ('أحجام مقروءة بدل الأرقام الطويلة', 'human-readable sizes (K/M/G)'),
        '-s': ('الإجمالي بس', 'only the total'),
        '-a': ('بيشمل الملفات مش المجلدات بس', 'includes files, not only directories'),
    },
    'df': {
        '-h': ('أحجام مقروءة بدل الأرقام الطويلة', 'human-readable sizes (K/M/G)'),
        '-T': ('بيعرض نوع نظام الملفات', 'shows the filesystem type'),
    },
    'sort': {
        '-n': ('ترتيب رقمي مش أبجدي', 'numeric sort, not alphabetical'),
        '-r': ('بيعكس الترتيب', 'reverses the order'),
        '-u': ('بيمسح السطور المكررة', 'drops duplicate lines'),
        '-k': ('الترتيب بعمود معين', 'sorts by a specific column'),
        '-t': ('فاصل الأعمدة', 'the column separator'),
    },
    'uniq': {
        '-c': ('بيعد كل تكرار', 'counts each occurrence'),
        '-d': ('بيعرض السطور المكررة بس', 'shows only duplicated lines'),
    },
    'wc': {
        '-l': ('عدد السطور بس', 'counts lines only'),
        '-w': ('عدد الكلمات بس', 'counts words only'),
        '-c': ('عدد البايتس بس', 'counts bytes only'),
    },
    'curl': {
        '-o': ('بيحفظ في ملف بالاسم اللي بتحدده', 'saves to a file name you choose'),
        '-O': ('بيحفظ باسم الملف الأصلي', 'saves with the remote file name'),
        '-L': ('بيتبع التحويلات', 'follows redirects'),
        '-s': ('من غير شريط تقدم ولا رسائل', 'silent - no progress meter'),
        '-I': ('بيجيب الهيدرز بس', 'fetches headers only'),
        '-X': ('نوع الطلب: جلب أو إرسال أو غيره', 'the HTTP method: GET, POST...'),
        '-d': ('بيبعت بيانات في جسم الطلب', 'sends data in the request body'),
        '-H': ('بيضيف هيدر للطلب', 'adds a request header'),
    },
    'wget': {
        '-O': ('بيحفظ في ملف بالاسم اللي بتحدده', 'saves to a file name you choose'),
        '-q': ('من غير رسائل', 'quiet - no output'),
        '-c': ('بيكمل تحميل متوقف', 'continues an interrupted download'),
        '-r': ('بيحمل الصفحات المتسلسلة من الموقع', 'downloads linked pages recursively'),
    },
    'kill': {
        '-9': ('إنهاء فوري بالقوة - الإشارة رقم 9', 'force-kill immediately (SIGKILL)'),
        '-l': ('بيعرض أسماء الإشارات', 'lists signal names'),
    },
    'ssh': {
        '-p': ('رقم البورت', 'the port number'),
        '-i': ('ملف مفتاح الدخول', 'the identity (key) file'),
        '-v': ('تفاصيل الاتصال للتشخيص', 'verbose connection log'),
        '-L': ('تحويل بورت محلي', 'local port forwarding'),
        '-N': ('اتصال للتحويل بس من غير أمر', 'forwarding only, no remote command'),
    },
    'scp': {
        '-r': ('بينسخ المجلدات بمحتواها', 'recursive - copies directories with their contents'),
        '-P': ('رقم البورت', 'the port number'),
        '-i': ('ملف مفتاح الدخول', 'the identity (key) file'),
    },
    'ping': {
        '-c': ('عدد المحاولات قبل الوقف', 'stops after this many pings'),
    },
    'sudo': {
        '-i': ('شيل كامل بصلاحيات المدير', 'a full administrator login shell'),
        '-u': ('تشغيل كمستخدم تاني', 'runs as another user'),
    },
    'docker': {
        '-d': ('في الخلفية', 'detached - runs in the background'),
        '-i': ('بيفتح الإدخال للحاوية', 'keeps stdin open'),
        '-t': ('طرفية تفاعلية', 'allocates a terminal'),
        '--name': ('اسم للحاوية', 'a name for the container'),
        '-p': ('ربط بورت الجهاز ببورت الحاوية', 'publishes a port to the host'),
        '-v': ('ربط مجلد أو مساحة تخزين', 'mounts a volume'),
        '-e': ('متغير بيئة للحاوية', 'sets an environment variable'),
        '--rm': ('بيمسح الحاوية بعد ما تقفل', 'deletes the container when it exits'),
    },
    'apt': {
        '-y': ('موافقة تلقائية على كل الأسئلة', 'answers yes to all prompts'),
    },
    'systemctl': {
        '--now': ('يبدأ أو يوقف الخدمة فورًا مع الأمر', 'also starts/stops it right now'),
        '--user': ('خدمة مستخدم مش خدمة نظام', 'a user service, not a system service'),
    },
    'make': {
        '-j': ('بناء متوازي بعدد المهام', 'parallel build with this many jobs'),
    },
    'pip': {
        '-q': ('رسائل أقل', 'less output'),
    },
    'rsync': {
        '-a': ('نسخة كاملة بالشجرة وكل الخواص محفوظة',
               'archive mode - recursive, keeps all attributes'),
        '-v': ('بيعرض كل ملف بيتنسخ', 'shows each file as it is copied'),
        '-z': ('بيضغط البيانات أثناء النقل', 'compresses data during the transfer'),
        '-h': ('أحجام مقروءة بدل الأرقام الطويلة', 'human-readable sizes (K/M/G)'),
        '-P': ('بيعرض التقدم وبيستأنف النقل المتوقف',
               'shows progress and resumes partial transfers'),
        '-n': ('تجربة من غير أي تغيير حقيقي',
               'dry run - shows what would change, changes nothing'),
        '-i': ('ملخص التغيير لكل ملف', 'shows a change summary per file'),
        '-e': ('بيختار أمر النقل البعيد زي ssh',
               'chooses the remote shell, e.g. ssh'),
        '-u': ('بيتخطى الملفات الأحدث في الوجهة',
               'skips files that are newer at the destination'),
        '--delete': ('بيمسح من الوجهة اللي مش موجود في المصدر',
                     'deletes destination files missing from the source'),
        '--exclude': ('بيستبعد نمط من النسخ', 'leaves a pattern out of the copy'),
        '--progress': ('بيعرض نسبة تقدم كل ملف', 'shows per-file progress'),
        '--stats': ('إحصائيات النقل في النهاية',
                    'prints transfer statistics at the end'),
    },
    'git': {
        '-C': ('يشتغل من المجلد المحدد', 'runs as if started in the given directory'),
        '-c': ('إعداد مؤقت لهذا التشغيل بس', 'sets a config value for this run only'),
        '--git-dir': ('مسار مجلد المستودع', 'path to the repository directory'),
        '--work-tree': ('مسار شجرة العمل', 'path to the working tree'),
        '--no-pager': ('كل النتيجة مرة واحدة من غير صفحات',
                       'prints all output at once, no pager'),
    },
    'dnf': {
        '-y': ('موافقة تلقائية على كل الأسئلة', 'answers yes to all prompts'),
        '--assumeyes': ('نفس -y', 'same as -y'),
        '-q': ('من غير رسائل', 'quiet - no output'),
        '-v': ('رسائل أكثر للتشخيص', 'more detailed output for debugging'),
        '--refresh': ('بيحدث بيانات المستودعات قبل الأمر',
                      'refreshes repository metadata first'),
        '--enablerepo': ('بيشغل مستودع معين لهذا الأمر',
                         'enables a repository for this run'),
        '--disablerepo': ('بيقفل مستودع معين لهذا الأمر',
                          'disables a repository for this run'),
        '-x': ('بيستبعد حزمة من العملية', 'excludes a package from the operation'),
    },
    'pacman': {
        '-S': ('مزامنة - تثبيت حزم من المستودعات',
               'sync - installs packages from the repositories'),
        '-R': ('بيشيل حزمة', 'removes a package'),
        '-U': ('تثبيت من ملف حزمة محلي', 'installs from a local package file'),
        '-Q': ('بيستعلم عن الحزم المثبتة', 'queries installed packages'),
        '-y': ('بيحدث قاعدة بيانات الحزم', 'refreshes the package database'),
        '--refresh': ('نفس -y', 'same as -y'),
        '-u': ('بيحدث كل الحزم المثبتة', 'upgrades all installed packages'),
        '--sysupgrade': ('نفس -u', 'same as -u'),
        '-s': ('بيدور في الحزم بالكلمة', 'searches packages by keyword'),
        '-i': ('معلومات عن حزمة', 'shows package information'),
        '--noconfirm': ('من غير أسئلة تأكيد', 'skips confirmation prompts'),
        '--needed': ('بيتخطى الحزم اللي بأحدث نسخة أصلًا',
                     'skips packages already up to date'),
    },
    'npm': {
        '-g': ('تثبيت عام على مستوى الجهاز', 'installs globally, system-wide'),
        '--global': ('نفس -g', 'same as -g'),
        '-D': ('تثبيت كاعتمادية تطوير بس', 'installs as a development-only dependency'),
        '--save-dev': ('نفس -D', 'same as -D'),
        '-y': ('رد نعم على كل أسئلة الإنشاء', 'answers yes to the init questions'),
        '--dry-run': ('تجربة من غير أي تغيير حقيقي',
                      'shows what would happen, changes nothing'),
        '--omit': ('بيستبعد نوع اعتماديات زي dev', 'skips a dependency type, e.g. dev'),
    },
}

# Static bilingual signal table: completing `kill -` offers signal names
# with their effect. -KILL is labelled as the synonym of -9 on purpose.
KILL_SIGNALS = [
    ('-HUP', ('إعادة تحميل الإعدادات غالبًا - أو إنهاء لو الطرفية قفلت',
              'hang up - daemons usually reload config, otherwise the process ends')),
    ('-INT', ('مقاطعة - زي كنترول سي', 'interrupt - same as pressing Ctrl+C')),
    ('-QUIT', ('خروج مع تفريغ الذاكرة', 'quits and dumps core')),
    ('-KILL', ('نفس -9', 'same as -9')),
    ('-TERM', ('إنهاء مهذب - الافتراضي، وممكن العملية تتجاهله',
               'polite termination (default) - the process may ignore it')),
    ('-USR1', ('إشارة مخصصة رقم 1 - معناها من البرنامج نفسه',
               'user-defined signal 1 - the program decides its meaning')),
    ('-USR2', ('إشارة مخصصة رقم 2 - معناها من البرنامج نفسه',
               'user-defined signal 2 - the program decides its meaning')),
    ('-STOP', ('إيقاف مؤقت إجباري - مستحيل يتتجاهل',
               'forced pause - cannot be ignored')),
    ('-TSTP', ('إيقاف مؤقت مهذب - زي كنترول زد',
               'polite pause - same as pressing Ctrl+Z')),
    ('-CONT', ('استكمال عملية متوقفة', 'resumes a paused process')),
    ('-ALRM', ('منبه - بيوصل لما مؤقت العملية يخلص',
               'alarm - delivered when the process timer expires')),
    ('-PIPE', ('العملية كتبت في أنبوبة مقفولة',
               'the process wrote to a closed pipe')),
]
EXPLAIN_GLOBAL_FLAGS = {
    '--help': ('مساعدة الأمر', "the command's own help"),
    '--version': ('نسخة البرنامج', 'the program version'),
}

# Subcommand explanations: explain git push, docker run, ...
EXPLAIN_SUB = {
    'git': {
        'init': ('بينشئ مستودع جيت جديد هنا', 'creates a new repository here'),
        'clone': ('بينزل نسخة من مستودع بعيد', 'downloads a copy of a remote repository'),
        'status': ('بيعرض إيه اللي اتغير', 'shows what changed'),
        'add': ('بيجهز ملفات للكوميت الجاي', 'stages files for the next commit'),
        'commit': ('بيسجل التعديلات كنقطة حفظ', 'records staged changes as a snapshot'),
        'push': ('بيرفع الكوميتات للمستودع البعيد', 'uploads commits to the remote'),
        'pull': ('بيسحب آخر التعديلات ويدمجها', 'fetches and merges remote changes'),
        'fetch': ('بيجيب آخر التعديلات من غير دمج', 'downloads remote changes without merging'),
        'checkout': ('بينقلك لبرانش أو كوميت', 'switches to a branch or commit'),
        'branch': ('بيدير البرانشات: عرض وإنشاء', 'lists or creates branches'),
        'merge': ('بيدمج برانش تاني في الحالي', 'merges another branch into this one'),
        'rebase': ('بينقل كوميتاتك فوق قاعدة جديدة', 'replays your commits onto a new base'),
        'log': ('بيعرض تاريخ الكوميتات', 'shows the commit history'),
        'diff': ('بيعرض الفروق بين النسخ', 'shows changes between versions'),
        'stash': ('بيحفظ تعديلاتك مؤقتًا على جنب', 'parks your changes temporarily'),
    },
    'docker': {
        'ps': ('بيعرض الحاويات الشغالة', 'lists running containers'),
        'images': ('بيعرض الصور المتخزنة محليًا', 'lists local images'),
        'run': ('بينشئ ويشغل حاوية', 'creates and starts a container'),
        'build': ('بيبني صورة من ملف البناء', 'builds an image from a Dockerfile'),
        'exec': ('بينفذ أمر جوه حاوية شغالة', 'runs a command inside a running container'),
        'logs': ('بيعرض لوجز حاوية', "shows a container's logs"),
        'stop': ('بيوقف حاوية', 'stops a container'),
        'start': ('بيشغل حاوية متوقفة', 'starts a stopped container'),
        'pull': ('بينزل صورة من الريجستري', 'downloads an image'),
        'rm': ('بيمسح حاوية', 'removes a container'),
        'rmi': ('بيمسح صورة', 'removes an image'),
    },
    'systemctl': {
        'start': ('بيشغل خدمة', 'starts a service'),
        'stop': ('بيوقف خدمة', 'stops a service'),
        'restart': ('بيعيد تشغيل خدمة', 'restarts a service'),
        'reload': ('بيعيد تحميل الإعدادات من غير وقف', "reloads a service's config without stopping"),
        'status': ('بيعرض حالة خدمة', "shows a service's status"),
        'enable': ('بيخلي الخدمة تشتغل مع الإقلاع', 'starts the service automatically at boot'),
        'disable': ('بيلغي التشغيل التلقائي مع الإقلاع', 'removes the boot-time autostart'),
    },
    'apt': {
        'update': ('بيحدث قايمة الحزم المتاحة', 'refreshes the package index'),
        'upgrade': ('بيرقي الحزم المثبتة', 'upgrades installed packages'),
        'install': ('بيثبت حزمة', 'installs a package'),
        'remove': ('بيمسح حزمة', 'removes a package'),
        'purge': ('بيمسح حزمة بإعداداتها', 'removes a package with its config files'),
        'search': ('بيدور على حزمة', 'searches for a package'),
        'show': ('بيعرض تفاصيل حزمة', 'shows package details'),
        'autoremove': ('بيمسح حزم مبقتش مطلوبة', 'removes no-longer-needed dependencies'),
    },
    'pip': {
        'install': ('بيثبت مكتبة بايثون', 'installs a Python package'),
        'uninstall': ('بيمسح مكتبة', 'removes a package'),
        'list': ('بيعرض المكتبات المثبتة', 'lists installed packages'),
        'freeze': ('بيطبع النسخ المثبتة بصيغة ملف المتطلبات', 'prints pinned versions for requirements.txt'),
        'show': ('بيعرض تفاصيل مكتبة', 'shows package details'),
    },
}
RC_FILE = os.path.expanduser("~/.zeroshellrc")

_LANG_ENV = os.environ.get("ZS_LANG", "").strip().lower()
if _LANG_ENV not in ("ar", "en"):
    _LANG_ENV = ""

# 1.21.48: the terminal's locale is the one language hint that survives sshd
# and sudo. Both drop ZS_LANG, but sshd forwards LANG and LC_* by default
# (SendEnv LANG LC_* on the client, AcceptEnv LANG LC_* on the server), so an
# English terminal talking to a fresh remote zeroshell can say so. It is only
# a hint: the persisted file, ZS_LANG and META_EN all win over it.
_LANG_LOCALE = ""
for _lv in ("LC_ALL", "LC_MESSAGES", "LANG"):
    _ls = os.environ.get(_lv, "").strip().lower()
    if not _ls:
        continue
    _LANG_LOCALE = "ar" if _ls.startswith("ar") else "en"
    break

_ZS_SHARE = os.environ.get("ZS_SHARE", "/usr/share/zeroshell")
_DESC_AR = None
# 1.21.54: appended to an English description that has no Arabic yet
_UNTR_AR = "  [لسه مش مترجم]"


_DESC_TRUNC_TAIL = set("""to with like of and or the in for by from that which is are as at into than then plus over under between within without about via on""".split())


_NO_EN_AR = 1   # 1.21.59: Arabic mode never shows English


def _desc_is_junk(text):
    """1.21.57: True when a description is not a sentence - a cut-off
    fragment, two man-page columns run together, or a bare option spelling.
    Arabic mode must never show those as English with the untranslated
    marker; the row falls back to the neutral Arabic line instead."""
    s = (text or "").strip()
    if len(s) < 4:
        return True
    if re.match(r"^--?[A-Za-z0-9]", s) and " " not in s:
        return True
    w = s.split()
    if len(w) == 1:
        return True
    if re.search(r"\s{2,}", s) and len(s) > 80:
        return True
    if s.endswith((",", ";", ":", "-", "=")):
        return True
    if len(w) <= 2 and not s.endswith("."):
        return True
    if s[0].islower() and len(w) <= 3 and not s.endswith("."):
        return True
    if w[-1].lower().strip(".,;:") in _DESC_TRUNC_TAIL:
        return True
    return False


_DESC_CATALOG = None


_STATE_CELL = re.compile(r"^\[(disabled|enabled|ignored|default|available in[^\]]*)\](.*)$",
                         re.S)
_STATE_AR = {"disabled": "\u0645\u0639\u0637\u0651\u0644",
             "enabled": "\u0645\u0641\u0639\u0651\u0644",
             "ignored": "\u0645\u062a\u062c\u0627\u0647\u064e\u0644",
             "default": "\u0627\u0644\u0627\u0641\u062a\u0631\u0627\u0636\u064a"}


# 0293: the bindings the line editor actually carries. Display and lookup only -
# never applied at startup, because prompt_toolkit already provides them and the
# zeroshell widgets implement a subset. A user binding of the same key wins.
_BINDKEY_DEFAULTS = [
    ("^A", "beginning-of-line"),
    ("^B", "backward-char"),
    ("^D", "delete-char"),
    ("^E", "end-of-line"),
    ("^F", "forward-char"),
    ("^I", "complete-word"),
    ("^K", "kill-line"),
    ("^L", "clear-screen"),
    ("^M", "accept-line"),
    ("^V", "quoted-insert"),
    ("^Y", "yank"),
    ("^[[A", "history-backward"),
    ("^[[B", "history-forward"),
]


def _state_line(text, ar=False):
    """0291: an option-state table cell is information, not a description.

    lto-dump's --help prints one table of states, so a flag's text can be a cell
    like "[disabled] -fmod=". Rendered as-is it reads like a broken sentence.
    Labelled, it says what it is: "State: disabled -fmod=" /
    «\u0627\u0644\u062d\u0627\u0644\u0629: \u0645\u0639\u0637\u0651\u0644 -fmod=». Everything the tool printed after the state
    is kept exactly as printed. Returns "" when the text is not a state cell."""
    m = _STATE_CELL.match((text or "").strip())
    if not m:
        return ""
    state, rest = m.group(1), m.group(2).strip()
    if state.startswith("available in"):
        line = (("\u0627\u0644\u062d\u0627\u0644\u0629: \u0645\u062a\u0627\u062d \u0641\u064a " + state[len("available in "):].strip())
                if ar else ("State: " + state))
    else:
        line = (("\u0627\u0644\u062d\u0627\u0644\u0629: " + _STATE_AR[state]) if ar
                else ("State: " + state))
    return (line + " " + rest) if rest else line


def _desc_catalog():
    """command -> {flag: English text}, shipped as data (1.21.49).

    The descriptions used to exist only as whatever the local machine could
    parse out of man pages and --help, so an ssh session into a server with no
    man pages explained far less than the desktop - the same build, a
    different machine. This is that catalog, shipped."""
    global _DESC_CATALOG
    if _DESC_CATALOG is None:
        d = {}
        try:
            with open(os.path.join(_ZS_SHARE, "desc_catalog.json"),
                      encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                d = raw
        except Exception:
            d = {}
        _DESC_CATALOG = d
    return _DESC_CATALOG


def _split_top(s, sep):
    """Split at the first sep that is not inside quotes: (head, tail)."""
    q = ""
    i = 0
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\" and q == '"':
                i += 2
                continue
            if c == q:
                q = ""
        elif c in "\'\"":
            q = c
        elif c == '(' and sep == '|':
            # HELP-EXTGLOB-HASH: `(a|b)#` is one glob group, and its | is not a
            # pipe. A group followed by # (or ##) is skipped whole; a subshell
            # like `(a | b)` has no # after the brace and still splits.
            _d = 0
            _j = i
            while _j < len(s):
                if s[_j] == '(':
                    _d += 1
                elif s[_j] == ')':
                    _d -= 1
                    if _d == 0:
                        break
                _j += 1
            if _j < len(s) and s[_j + 1:_j + 2] == '#':
                i = _j + 1
                continue
            i += 1
            continue
        elif c == sep:
            return s[:i], s[i + 1:]
        i += 1
    return s, ""


def _split_all_top(s, sep):
    """Every sep-separated piece of s, ignoring separators inside quotes."""
    out = []
    while True:
        head, tail = _split_top(s, sep)
        out.append(head)
        if not tail:
            return out
        s = tail


def _catalog_merge(cmd, subs, opts):
    """Fill what the parse left empty from the shipped catalog."""
    try:
        cat = _desc_catalog()
        if not cat:
            return opts
        rows = cat.get("-".join([cmd] + list(subs or [])))
        if not rows:
            return opts
        have = {f: d for f, d in opts}
        out = []
        for f, d in opts:
            # 0402: the shipped catalog wins for the rows it carries. It is
            # the reviewed text (checked against the man page) and the only
            # text the Arabic cache has a key for; the parse is the fallback.
            if (rows.get(f) or "").strip():
                out.append((f, rows[f]))
            else:
                out.append((f, d))
        for f, d in rows.items():
            if f not in have and (d or "").strip():
                out.append((f, d))
        return out
    except Exception:
        return opts


def _desc_ar():
    """English description text -> Arabic, from the shipped translation
    cache plus the user's between-builds additions. Loaded once."""
    global _DESC_AR
    if _DESC_AR is None:
        d = {}
        for p in (os.path.join(_ZS_SHARE, "desc_ar.json"),
                  os.path.join(os.path.expanduser("~"),
                               ".cache", "zeroshell", "desc_ar.json")):
            try:
                with open(p, encoding="utf-8") as f:
                    d.update(json.load(f))
            except Exception:
                pass
        # a translation recorded against an unnormalised text still matches
        # the normalised text the parser now produces
        for k in list(d):
            nk = _norm_desc(k)
            if nk != k and nk not in d:
                d[nk] = d[k]
        _DESC_AR = d
    return _DESC_AR


# Curated bilingual entries shipped as data. The man/--help parse cannot
# describe every real option (apt, ssh, scp, dpkg ship no per-option text,
# shell builtins have no man page at all), and for a few commands the parse
# returns a union of OTHER programs' flags. desc_extra.json carries those
# descriptions and the list of commands to take from the curated table only.
_NO_PARSE = set()
CMD_DESC = {}
_DESC_EXTRA_LOADED = [False]


def _load_desc_extra():
    """Merge desc_extra.json into the curated tables once, at import, so the
    popup and `explain` read one table and no second engine exists."""
    if _DESC_EXTRA_LOADED[0]:
        return
    _DESC_EXTRA_LOADED[0] = True
    try:
        with open(os.path.join(_ZS_SHARE, "desc_extra.json"),
                  encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return
    for cmd, flags in data.items():
        if cmd.startswith("__"):
            continue
        tgt = EXPLAIN_FLAGS.setdefault(cmd, {})
        for flag, pair in flags.items():
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                tgt.setdefault(flag, (pair[0], pair[1]))
    for cmd, subs in (data.get("__subs__") or {}).items():
        tgt = EXPLAIN_SUB.setdefault(cmd, {})
        for name, pair in subs.items():
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                tgt.setdefault(name, (pair[0], pair[1]))
    for cmd in (data.get("__no_parse__") or []):
        _NO_PARSE.add(cmd)
    for name, pair in (data.get("__cmd__") or {}).items():
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            CMD_DESC[name] = (pair[0], pair[1])
    # 1.21.21: the long tail of command names is described from its owning
    # package's own one-liner (Debian metadata), in both languages, and only
    # where a curated line does not already exist.
    for name, pair in (data.get("__pkg__") or {}).items():
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            CMD_DESC.setdefault(name, (pair[0], pair[1]))


_load_desc_extra()


# Popup meta labels are UI text, not data: they follow the language too.
_META_LABELS = {
    "value": "قيمة", "variable": "متغير", "subcommand": "أمر فرعي",
    "AWS service": "خدمة AWS", "remote": "مستودع بعيد", "ref": "مرجع",
    "namespace": "نيم سبيس", "context": "كونتكست", "release": "ريليز",
    "network": "شبكة", "volume": "فوليوم", "container": "حاوية",
    "image": "صورة", "branch": "برانش", "tag": "تاج", "host": "جهاز",
    "user": "مستخدم", "group": "مجموعة", "unit": "وحدة",
    "service": "خدمة", "pod": "بود", "node": "نود",
    "deployment": "دبلويمنت", "file": "ملف", "directory": "مجلد",
    "uid": "معرف مستخدم", "gid": "معرف مجموعة",
}


def _meta_ar(desc):
    """Translate a known popup meta label; data passes through."""
    if not desc:
        return ""
    if desc in _META_LABELS:
        return _META_LABELS[desc]
    head, _, tail = desc.partition(" ")
    if head in _META_LABELS and tail:
        return _META_LABELS[head] + " " + tail
    return desc

_RX_ALIAS_EQ = None  # built lazily below

def foreign_rc_items(text, dialect):
    """Parse a bash/zsh/fish/csh startup file into (kind, name, value).
    kind is 'alias', 'export' or 'function' (value = one-line definition
    `name() { body; }` for run_script). Only simple, safe forms are
    carried; every other line is skipped silently. The file is never
    executed."""
    import re as _re
    items = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        raw = lines[i]
        i += 1
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if dialect in ("bash", "zsh"):
            m = _re.match(r"^alias\s+([A-Za-z_][\w.-]*)=(['\"]?)(.*)$", line)
            if m:
                name, q, body = m.group(1), m.group(2), m.group(3)
                if q and body.endswith(q):
                    body = body[:-len(q)]
                items.append(("alias", name, body.strip()))
                continue
            m = _re.match(r"^export\s+([A-Za-z_]\w*)=(.*)$", line)
            if not m:
                m = _re.match(r"^([A-Za-z_]\w*)=(\S.*)$", line)
            if m and "$(" not in m.group(2) and "`" not in m.group(2):
                v = m.group(2).strip()
                if len(v) >= 2 and v[0] in "'\"" and v[-1] == v[0]:
                    v = v[1:-1]
                items.append(("export", m.group(1), v))
                continue
            m = _re.match(r"^([A-Za-z_][\w.-]*)\s*\(\)\s*\{(.*)$", line)
            if m:
                name, body = m.group(1), m.group(2)
                depth = line.count("{") - line.count("}")
                while depth > 0 and i < len(lines):
                    nxt = lines[i]
                    i += 1
                    body += "; " + nxt.strip()
                    depth += nxt.count("{") - nxt.count("}")
                body = body.rsplit("}", 1)[0].strip().rstrip(";").strip()
                if name and body:
                    items.append(("function", name, "%s() { %s; }" % (name, body)))
                continue
        elif dialect == "fish":
            m = _re.match(r"^alias\s+([A-Za-z_][\w.-]*)(?:=(['\"]?)(.*)|\s+(.+))$", line)
            if m:
                name = m.group(1)
                if m.group(3) is not None:
                    q, body = m.group(2), m.group(3)
                    if q and body.endswith(q):
                        body = body[:-len(q)]
                else:
                    body = m.group(4)
                    if len(body) >= 2 and body[0] in "'\"" and body[-1] == body[0]:
                        body = body[1:-1]
                items.append(("alias", name, body.strip()))
                continue
            m = _re.match(r"^set\s+-[a-zA-Z]*x[a-zA-Z]*\s+([A-Za-z_]\w*)\s+(.+)$", line)
            if m:
                items.append(("export", m.group(1), m.group(2).strip()))
                continue
            m = _re.match(r"^function\s+([A-Za-z_][\w.-]*)\s*$", line)
            if m:
                name = m.group(1)
                body = []
                while i < len(lines) and lines[i].strip() != "end":
                    body.append(lines[i].strip())
                    i += 1
                i += 1  # the 'end' line
                body = "; ".join(b for b in body if b and not b.startswith("#"))
                if name and body:
                    items.append(("function", name, "%s() { %s; }" % (name, body)))
                continue
        elif dialect == "csh":
            m = _re.match(r"^alias\s+([A-Za-z_][\w.-]*)\s+(.+)$", line)
            if m:
                body = m.group(2).strip()
                if len(body) >= 2 and body[0] in "'\"" and body[-1] == body[0]:
                    body = body[1:-1]
                items.append(("alias", m.group(1), body))
                continue
            m = _re.match(r"^setenv\s+([A-Za-z_]\w*)\s+(.+)$", line)
            if m:
                items.append(("export", m.group(1), m.group(2).strip()))
                continue
    return items


SYS_RC = "/etc/zeroshell/zeroshellrc"
CONF_DIR = os.path.expanduser("~/.config/zeroshell")
USER_PLUGIN_DIR = os.path.expanduser("~/.zeroshell/plugins")
SYS_PLUGIN_DIR = "/usr/lib/zeroshell/plugins"
ENABLED_FILE = os.path.join(CONF_DIR, "enabled_plugins")
FALLBACK_DIR = os.path.expanduser("~/.local/share/zeroshell")


def zs_read_path(primary, fb_name):
    """Existing config file: primary location first, then the fallback."""
    if os.path.exists(primary):
        return primary
    return os.path.join(FALLBACK_DIR, fb_name)


def zs_write_path(primary, fb_name):
    """Writable config path. If the primary dir is unusable (root-owned
    after a sudo run), fall back to ~/.local/share/zeroshell instead of
    failing - same recovery Z Code uses for ~/.zcode."""
    try:
        d = os.path.dirname(primary)
        os.makedirs(d, exist_ok=True)
        if os.access(d, os.W_OK):
            return primary
    except OSError:
        pass
    os.makedirs(FALLBACK_DIR, exist_ok=True)
    return os.path.join(FALLBACK_DIR, fb_name)

class ReturnFunction(BaseException):
    # BaseException, not Exception: a generic `except Exception` on the
    # external-command path must not swallow a function's return.
    """`return N` inside a function: leave the body with status N."""

    def __init__(self, status):
        BaseException.__init__(self)
        self.status = status


# STREAM-ORDER-1: stdout line buffered from the start. A compound's redirects
# move the descriptors, not Python's stream objects, so an unflushed stdout
# would land after anything written to stderr and one file would read out of
# order.
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass


class GlobNoMatch(Exception):
    """SHOPT-FAILGLOB: a glob that matched nothing while failglob is on."""

    def __init__(self, pattern):
        Exception.__init__(self, pattern)
        self.pattern = pattern


class UnboundVariable(Exception):
    def __init__(self, name):
        super().__init__(name)
        self.name = name


# ---------------------------------------------------------------------------
# Lexer: turns a raw line into tokens.
# Token = ('op', value) or ('word', [(text, mode), ...])
# mode: 'lit' (unquoted), 'sq' (single quotes), 'dq' (double quotes),
#       'cmd' ($( ) or backticks - command substitution, expanded later)
# ---------------------------------------------------------------------------

def _scan_param_brace(s, i):
    """s[i] == '$' and s[i+1] == '{': index just past the matching '}'.

    Nested `${...}` counts, and a backslash hides the next character, so a
    quote or a brace inside the body cannot end it early.
    """
    n = len(s)
    j = i + 1
    depth = 0
    while j < n:
        ch = s[j]
        if ch == '\\' and j + 1 < n:
            j += 2
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return n


_ANSI_C_ESC = {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a', 'b': '\b',
               'f': '\f', 'v': '\v', '\\': '\\', "'": "'", '"': '"',
               'e': '\x1b', 'E': '\x1b'}


def _ansi_c_text(body):
    """PARAM-REPL-1: the inside of $'...' as real characters."""
    out = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch != '\\' or i + 1 >= len(body):
            out.append(ch)
            i += 1
            continue
        c = body[i + 1]
        if c in _ANSI_C_ESC:
            out.append(_ANSI_C_ESC[c])
            i += 2
            continue
        if c in ('x', 'u', 'U'):
            width = {'x': 2, 'u': 4, 'U': 8}[c]
            m = re.match(r'[0-9a-fA-F]{1,%d}' % width, body[i + 2:])
            if m:
                out.append(chr(int(m.group(0), 16)))
                i += 2 + len(m.group(0))
                continue
            out.append('\\' + c)
            i += 2
            continue
        if c == '0':
            m = re.match(r'[0-7]{1,3}', body[i + 2:])
            if m:
                out.append(chr(int(m.group(0), 8)))
                i += 2 + len(m.group(0))
                continue
        out.append('\\' + c)
        i += 2
    return ''.join(out)


def lex(s):
    tokens = []
    cur = []
    chunk = ''
    i = 0
    n = len(s)

    def flush_chunk(mode):
        nonlocal chunk
        if chunk:
            cur.append((chunk, mode))
            chunk = ''

    def flush_word():
        nonlocal cur
        if cur:
            tokens.append(('word', cur))
            cur = []

    array_depth = 0     # inside a bash array literal `a=( ... )`
    while i < n:
        c = s[i]
        if c == '$' and i + 1 < n and s[i + 1] == '{':
            # 1.21.216 (BASH-14): a quote inside ${...} is part of the body
            j = _scan_param_brace(s, i)
            chunk += s[i:j]
            i = j
            continue
        if c == '$' and i + 1 < n and s[i + 1] == "'":
            # PARAM-REPL-1: $'...' is ANSI-C quoting - the escapes are the
            # characters and the quotes do not survive.
            flush_chunk('lit')
            j = i + 2
            while j < n and s[j] != "'":
                j += 2 if s[j] == '\\' else 1
            cur.append((_ansi_c_text(s[i + 2:j]), 'sq'))
            i = j + 1
            continue
        if c == "'":
            flush_chunk('lit')
            j = s.find("'", i + 1)
            if j < 0:
                j = n
            cur.append((s[i + 1:j], 'sq'))
            i = j + 1
            continue
        if c == '"':
            flush_chunk('lit')
            i += 1
            buf = ''
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n and s[i + 1] in '"$\\`':
                    # 1.21.216 (BASH-8): `\$` is a literal dollar. Keeping
                    # only the `$` let it expand, and `"a\$b"` printed `a`.
                    buf += ('\\$' if s[i + 1] == '$' else s[i + 1])
                    i += 2
                elif s[i] == '$' and i + 2 < n and s[i + 1] == '(' and s[i + 2] == '(':
                    # arithmetic $((...)) - keep as-is, expand_vars handles it
                    depth = 2
                    j = i + 3
                    while j < n and depth:
                        if s[j] == '(':
                            depth += 1
                        elif s[j] == ')':
                            depth -= 1
                        j += 1
                    buf += s[i:j]
                    i = j
                elif s[i] == '$' and i + 1 < n and s[i + 1] == '{':
                    # 1.21.216 (BASH-14): the body may hold quotes of its own
                    j = _scan_param_brace(s, i)
                    buf += s[i:j]
                    i = j
                elif s[i] == '$' and i + 1 < n and s[i + 1] == '(':
                    # 1.21.260 CMDST-1: inside "..." a command substitution
                    # starts its own quoting, so `"$(echo "a)b")"` ends at the
                    # outer paren and not at the one inside the inner quotes.
                    depth = 1
                    j = i + 2
                    _q = ''
                    while j < n and depth:
                        _ch = s[j]
                        if _q:
                            if _ch == '\\' and j + 1 < n:
                                j += 2
                                continue
                            if _ch == _q:
                                _q = ''
                            j += 1
                            continue
                        if _ch in '"\'':
                            _q = _ch
                            j += 1
                            continue
                        if _ch == '(':
                            depth += 1
                        elif _ch == ')':
                            depth -= 1
                        j += 1
                    buf += s[i:j]
                    i = j
                else:
                    buf += s[i]
                    i += 1
            i += 1  # closing quote
            cur.append((buf, 'dq'))
            continue
        if c == '\\' and i + 1 < n:
            chunk += s[i + 1]
            i += 2
            continue
        if c == '#' and not chunk and not cur:
            # 1.21.42: a '#' that starts a word begins a comment, to the end
            # of the line (bash's rule); inside a word it stays literal.
            j = s.find("\n", i)
            if j < 0:
                break
            i = j + 1
            continue
        if c == '$' and i + 2 < n and s[i + 1] == '(' and s[i + 2] == '(':
            # arithmetic $((...)) - literal, expand_vars handles it
            depth = 2
            j = i + 3
            while j < n and depth:
                if s[j] == '(':
                    depth += 1
                elif s[j] == ')':
                    depth -= 1
                j += 1
            chunk += s[i:j]
            i = j
            continue
        if c == '$' and i + 1 < n and s[i + 1] == '(':
            # 1.21.260 CMDST-1: the end of a command substitution is found with
            # quotes in mind. Counting parens alone ended `$(echo "a)b")` at the
            # paren inside the quotes, so the text came back as `$(echo "a)b`.
            depth = 1
            j = i + 2
            q = ''
            while j < n and depth:
                ch = s[j]
                if q:
                    if ch == '\\' and q == '"' and j + 1 < n:
                        j += 2
                        continue
                    if ch == q:
                        q = ''
                    j += 1
                    continue
                if ch in '"\'':
                    q = ch
                    j += 1
                    continue
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                j += 1
            flush_chunk('lit')
            cur.append((s[i:j], 'cmd'))
            i = j
            continue
        if c == '`':
            j = s.find('`', i + 1)
            if j < 0:
                j = n
            flush_chunk('lit')
            cur.append(('$(%s)' % s[i + 1:j], 'cmd'))
            i = j + 1
            continue
        if c == '(' and not cur and not chunk:
            # HELP-EXTGLOB-HASH: `(a|b)#` at the start of a word is one glob
            # group, not a subshell: consume it whole so its | never becomes a
            # pipe token. A plain `(cmd)` has no # after the brace and falls
            # through to the subshell path below.
            _d = 0
            _j = i
            while _j < n:
                if s[_j] == '(':
                    _d += 1
                elif s[_j] == ')':
                    _d -= 1
                    if _d == 0:
                        break
                _j += 1
            if _j < n and s[_j + 1:_j + 2] == '#':
                _k = _j + 1
                while _k < n and s[_k] == '#':
                    _k += 1
                chunk += s[i:_k]
                i = _k
                continue
        if c == '(' and (cur or chunk or (tokens and tokens[-1][0] == 'word')):
            # 1.21.207: fish runs `(cmd)` as a command substitution, but only
            # where none of the other meanings applies:
            #   a leading `(`          -> bash subshell
            #   `name() {`             -> function definition
            #   `a=( ... )`            -> bash array literal, at every level
            #   `*(Lk+50)`, `(ab)##`   -> zsh glob qualifier
            # 1.21.260 DECLARE-ARRAY-LITERAL-1: only the word being built
            # counts. The old fallback glued the previous token onto it, so in
            # `declare -a ar=(a b)` the text read `-aar=`, the literal was not
            # recognised, and `(a b)` ran as a fish command substitution.
            if chunk:
                word_so_far = ''.join(t for t, _ in cur) + chunk
            else:
                _sofar = cur if cur else (
                    tokens[-1][1] if (tokens and tokens[-1][0] == 'word'
                                      and i and not s[i - 1].isspace()) else [])
                word_so_far = ''.join(t for t, _ in _sofar)
            prev_ch = s[i - 1] if i else ''
            if re.match(r'^[A-Za-z_]\w*\+?=$', word_so_far) and not array_depth:
                array_depth = 1            # `a=(` opens an array literal
            elif array_depth:
                array_depth += 1           # a nested element `( ... )`
            else:
                depth = 1
                j = i + 1
                while j < n and depth:
                    if s[j] == '(':
                        depth += 1
                    elif s[j] == ')':
                        depth -= 1
                    j += 1
                inner = s[i + 1:j - 1] if depth == 0 else ''
                after = s[j:].lstrip()
                after_ch = s[j:j + 1]
                if (prev_ch not in ('*', '?', ']', ')') and inner.strip()
                        and not after.startswith('{')
                        and after_ch not in ('#', '(')):
                    flush_chunk('lit')
                    cur.append((inner, 'fishcmd'))
                    i = j
                    continue
        three = s[i:i + 3]
        two = s[i:i + 2]
        mdup = re.match(r'(?:\d?>&\d|>&\d)', s[i:])
        if mdup:
            flush_chunk('lit'); flush_word()
            tokens.append(('op', mdup.group(0))); i += len(mdup.group(0))
            continue
        if c in '<>' and i + 1 < n and s[i + 1] == '(':
            # process substitution <(cmd) / >(cmd)
            depth = 1
            j = i + 2
            while j < n and depth:
                if s[j] == '(':
                    depth += 1
                elif s[j] == ')':
                    depth -= 1
                j += 1
            flush_chunk('lit')
            cur.append((s[i:j], 'psub'))
            i = j
            continue
        if three == '<<<':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '<<<')); i += 3
            continue
        if three == '<<-':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '<<-')); i += 3
            continue
        if two == '<<':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '<<')); i += 2
            continue
        if three == '2>>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '2>>')); i += 3
            continue
        if two == '>|':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '>|')); i += 2
            continue
        if two in ('>>', '2>', '||', '&&'):
            flush_chunk('lit'); flush_word()
            tokens.append(('op', two)); i += 2
            continue
        if c in '|;<>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', c)); i += 1
            continue
        if c == ')' and array_depth:
            array_depth -= 1
            chunk += c
            i += 1
            continue
        if c == '&' and i + 1 < n and s[i + 1] == '>':
            # REDIR-AMP-1: one operator, not a background `&` and a `>`.
            flush_chunk('lit'); flush_word()
            op = '&>>' if s.startswith('&>>', i) else '&>'
            tokens.append(('op', op))
            i += len(op)
            continue
        if c == '&':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '&')); i += 1
            continue
        if c in ' \t':
            # 1.21.260 DECLARE-ARRAY-LITERAL-1: inside `name=( ... )` a space is
            # part of the word, so `ar=(a b)` arrives as one token instead of
            # `ar=(a` plus `b)`.
            if array_depth:
                chunk += c
                i += 1
                continue
            flush_chunk('lit'); flush_word()
            i += 1
            continue
        chunk += c
        i += 1
    flush_chunk('lit')
    flush_word()
    return tokens


# ---------------------------------------------------------------------------
# The shell
# ---------------------------------------------------------------------------

# bump this whenever the option parser changes: it is part of the on-disk cache
# key, so a new parser re-parses instead of reusing an older parser's rows
_OPT_PARSER_VER = "0375"

_OPT_LINE_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*(?:[ =\[]\S+?\]?)?"
    r"(?:\s*,\s*)?)+)(?:\s{2,}|\t+)(\S.*)?$")
_OPT_ONLY_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*(?:[ =\[]\S+?\]?)?"
    r"(?:\s*,\s*)?)+)\s*$")
_OPT_FLAG_RX = re.compile(r"-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*")


def _flags_in(text):
    """0317: the flag tokens in text that start a word. An argument such as
    "program-file" carries a "-file" that is text, never a row."""
    out = []
    for m in _OPT_FLAG_RX.finditer(text or ""):
        i = m.start()
        if i and (text[i - 1].isalnum() or text[i - 1] in "-_"):
            continue
        out.append(m.group(0))
    return out
# 0356: a line that begins at the left margin with a colon or with a lowercase
# word cannot begin a sentence, so it continues the row above it.
_CONT0_RX = re.compile(r"^(?::\s|[a-z])")
_OPT_COLON_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*"
    r"(?:\s+-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*)*))\s+:\s+(\S.*)$")
_ANSI_RX = re.compile(r"\x1b\[[0-9;:]*[A-Za-z]")
_SENT_END_RX = re.compile(r'[.!?][)"\']?$')
_COLROW_RX = re.compile(
    r"(?<=\s)(?=[.A-Z]{6,}\s)(?=[.A-Z]*\.[.A-Z]*\.)[.A-Z]{6,}"
    r"|-?\d+ \.\. -?\d+\s{2,}")   # _COLROW: ffmpeg option-flag column, or a numeric range column
_NEGATABLE_RX = re.compile(r"(-{1,2})\[no-\]")
_BRACKET_PREFIX_RX = re.compile(r"(-{1,2})\[[A-Za-z][\w-]*-\](?=[A-Za-z])")
_OVERSTRIKE_RX = re.compile(r".\x08")


_GLUED_RX = re.compile(r"\s(-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*(?:=[^\s]+)?)\s+")


def _glued_splits(desc, own=None):
    """Split points in desc that really start a second option row: the text
    before the flag has to end a sentence (or be empty), or the flag has to
    carry its own value ("--private=OPT"), which prose never does. A bare flag
    named inside a sentence ("... to when -x is used. ...") is prose and stays
    put.

    1.21.215 (COMP-4): a token whose option already has a row of its own in the
    same help text is a mention, never a second definition, so it is prose here
    too. Measured over the shipped catalog, 68 of the 74 remaining split tokens
    were exactly that, and the other 6 were hyphen artifacts ("--sub-", "--ies")
    or "same as -R"; every one of them damaged text that was already correct.
    Returns the [text, flag, text, ...] list _GLUED_RX.split used to return,
    or None when nothing splits."""
    parts = []
    pos = 0
    for m in _GLUED_RX.finditer(desc):
        before = desc[pos:m.start()]
        tok = m.group(1)
        if own and tok.split("=", 1)[0].rstrip(".") in own:
            continue
        # 1.21.215: the last five were prose too - a token cut off by a hyphen
        # ("--sub-", from "e.g. --sub- langs all,-live_chat"), a token carrying
        # the sentence's full stop ("--encoding=S."), and a flag introduced by
        # "e.g." ("-R", "--ies").
        if tok.endswith(("-", ".")):
            continue
        if re.search(r"\b(?:e\.g|i\.e)\.\s*$", before):
            continue
        if (before.strip()
                and "=" not in tok
                and not re.search(r"[.!?:;)\]]\s*$", before)):
            continue
        parts.append(before)
        parts.append(m.group(1))
        pos = m.end()
    if not parts:
        return None
    parts.append(desc[pos:])
    return parts




def _dedupe_alias(flag, desc):
    """ZT-75-2: less prints the same option twice, the second time in capitals
    ("--line-numbers  --LINE-NUMBERS  Don't use line numbers."), so a row can
    open with its own flag again. Strip it, in any case, and a dots column that
    came with it. A row that is nothing but dots has no description at all."""
    low = (flag or "").lower()
    d = (desc or "").strip()
    while True:
        m = re.match(r"^(?:[.\s]+(?=-{1,2}[A-Za-z]))?(-{1,2}[A-Za-z][\w.-]*)(?:\s+|$)(.*)$", d)
        if not m or m.group(1).lower() != low:
            break
        d = m.group(2).strip()
    if re.fullmatch(r"[.\s]*", d):
        d = ""
    return (flag, d)


# 0323: an option token whose value ends in a full stop
# ("--print-default-data-file=abbreviations.") is named inside a sentence.
_MENTION_TOKEN_RX = re.compile(r"=[\w./-]+\.$")


def split_glued_options(opts):
    """Split a description that carries a second flag.

    1.21.41: some --help pages put two options on one line
    ('-P, --private=OPT  text -h, --headers  text'). The line parser keeps the
    whole line as the first flag's text, so the second flag shows the first
    flag's description. Split at each flag token and give every flag its own
    text; a flag already seen keeps its first row."""
    out = []
    seen = set()
    # 0410: flags that already have a row of their own in this help text. A row
    # split out of another option's sentence is a mention of them, never their
    # definition, so it may not displace that row (x11vnc -bg).
    own = {f for f, _ in opts}
    for flag, desc in opts:
        last_kept = None
        if desc and _glued_splits(desc, own):
            parts = _glued_splits(desc, own)
            rows = []
            cur_flag, cur_txt = flag, parts[0].strip()
            i = 1
            while i + 1 < len(parts):
                tok, txt = parts[i], parts[i + 1].strip()
                # ZT-75-2: a flag-looking token after "e.g." or "i.e." is the
                # example that belongs to the sentence ("... separated by
                # commas, e.g. --sub-langs "en.*,ja" ..."), not a second row.
                if cur_txt.rstrip().endswith(("e.g.", "i.e.")):
                    cur_txt = (cur_txt + " " + tok + " " + txt).strip()
                    i += 2
                    continue
                # 0323: "--flag=value." is a mention inside a sentence, not a
                # second definition on the line: the full stop after the value
                # is the sentence's, and the words after it belong to the same
                # paragraph, not to this flag.
                if _MENTION_TOKEN_RX.search(tok):
                    cur_txt = (cur_txt + " " + tok + " " + txt).strip()
                    i += 2
                    continue
                rows.append((cur_flag, cur_txt))
                _fs = [f.rstrip(".") for f in
                       _flags_in(tok.split("=", 1)[0])]
                cur_flag = _fs[-1] if _fs else cur_flag
                cur_txt = txt
                i += 2
            rows.append((cur_flag, cur_txt))
            rows = [_dedupe_alias(f, d) for f, d in rows]
            for f, d in rows:
                if f in seen:
                    continue
                if f != flag and f in own:
                    # 0410: a mention, not this flag's row - and the sentence
                    # it came from stays in the paragraph it belongs to
                    if last_kept is not None:
                        out[last_kept] = (out[last_kept][0],
                                          (out[last_kept][1] + " " + tok + " "
                                           + d).strip())
                    continue
                seen.add(f)
                out.append((f, d))
                last_kept = len(out) - 1
            continue
        if flag in seen:
            continue
        seen.add(flag)
        out.append((flag, desc))
    return out


def _join_wrapped(lines, i, desc, start=None, max_joins=40, cap=400):
    """Join deeper-indented continuation lines onto desc (1.21.62).

    A description has to be a whole sentence, never a fragment cut off at the
    first line: both help layouts go through here - the one where the text
    starts beside the flag and the one where the flag stands alone and the
    prose starts on the next line. Stops at a blank line, at the next option
    line, at a section header, or at the cap; at the cap it cuts back to the
    last clause boundary so the sentence ends somewhere that reads."""
    j = i + 1 if start is None else start
    joins = 0
    while (desc and joins < max_joins
           and not _ends_sentence(desc) and j < len(lines)):
        nxt = lines[j]
        # 0356: a description that wraps past the indented block continues at
        # the left margin, sometimes on a line that starts with a colon. That
        # line is this row's prose, not a new row and not the end of the row.
        if (desc and nxt[:1] not in (" ", "\t")
                and _CONT0_RX.match(nxt)
                and not _OPT_LINE_RX.match(nxt)
                and not _OPT_ONLY_RX.match(nxt)
                and not _OPT_COLON_RX.match(nxt)
                and not nxt.rstrip().endswith(":")):
            cont0 = nxt.strip()
            if cont0.startswith(":"):
                # the colon is the wrapped sentence's own colon, written at the
                # margin because the indent block ended: "are" + ":" + " ipc"
                desc += ":" + cont0[1:].rstrip()
                joins += 1
                j += 1
                continue
            if cont0:
                desc += " " + cont0
                joins += 1
                j += 1
                continue
        if (not nxt.strip() or nxt[:1] not in (" ", "\t")
                or _OPT_LINE_RX.match(nxt)
                or _OPT_ONLY_RX.match(nxt)
                or _OPT_COLON_RX.match(nxt)):
            # ZT-75-2: yt-dlp writes its example on a line that starts with an
            # option, so the joiner read it as a new row and the description
            # stopped at "e.g.". When the text already ends at an example
            # marker, that line is the example belonging to this option.
            if (desc.rstrip().endswith(("e.g.", "i.e.")) and nxt.strip()
                    and nxt[:1] in (" ", "\t")):
                desc += " " + nxt.strip()
                joins += 1
                j += 1
                continue
            break
        cont = nxt.strip()
        if cont.endswith(":") and " " not in cont[:-1]:
            break          # a section header, not prose
        if _COLROW_RX.search(cont):
            break          # a table row with its own value column (_COLROW)
        if _BITS_RX.search(cont):
            break          # a value-table row: flag, then its bits column
        desc += " " + cont
        joins += 1
        j += 1
    # ZT-75-2: the cap is the owner's 400 characters and it is enforced on the
    # finished text, whatever that text ends with. A description longer than
    # the cap is cut at the last clause boundary inside the cap, or at the last
    # word boundary when there is no clause boundary there.
    if desc and len(desc) > cap:
        # 0313: a capped row ends with an ellipsis so a reader can tell the
        # sentence goes on. The ellipsis is counted inside the cap.
        _room = cap - 2
        cut = max(desc.rfind("; ", 0, _room), desc.rfind(", ", 0, _room),
                  desc.rfind(". ", 0, _room))
        if cut > 60:
            desc = desc[:cut].rstrip(" ,;.") + " \u2026"
        else:
            cut = desc.rfind(" ", 0, _room)
            if cut > 60:
                desc = desc[:cut].rstrip(" ,;.") + " \u2026"
            else:
                desc = desc[:_room].rstrip(" ,;.") + " \u2026"
    return desc


_BITS_TOKEN = r"(?=[.A-Z]{6,}\s)(?=[.A-Z]*\.[.A-Z]*\.)[.A-Z]{6,}"
_BITS_RX = re.compile(r"(?<=\s)" + _BITS_TOKEN + r"(?=\s)")
_LEAD_RX = re.compile(r"^(?:\]|\[\s*<[^>]*>\s*\]|<[^>]*>|" + _BITS_TOKEN + r")\s*")


def _strip_leading_columns(desc):
    """Drop a leaked type or bits column from the front of a
    description: '-auth_type <int> ED......... HTTP auth type' has to
    read as 'HTTP auth type', never as the column dump."""
    while True:
        m = _LEAD_RX.match(desc or "")
        if not m:
            return desc
        desc = desc[m.end():]


_TRAIL_BITS_TOKEN = r"(?=[.A-Z]*\.[.A-Z]*\.)[.A-Z]{6,}"
_TRAIL_BITS_RX = re.compile(r"\s+(\S+)\s+(-?\d+)\s+" + _TRAIL_BITS_TOKEN + r"\s*$")
_TRAIL_BITS_ONLY_RX = re.compile(r"\s+" + _TRAIL_BITS_TOKEN + r"\s*$")
_TRAIL_VALUE_RX = re.compile(r"(\))\s+[A-Za-z_][\w+.-]*$")


def _strip_trailing_columns(desc):
    """Drop a leaked value-table column from the END of a description.

    '-bug  work around not autodetected encoder bugs (default autodetect)
    autodetect .D.V.......' has to read as 'work around not autodetected
    encoder bugs (default autodetect)'. 1.21.64 stripped these columns from the
    front only, so every ffplay and ffprobe row kept its bits dump."""
    d = desc or ""
    hit = False
    while True:
        n = _TRAIL_BITS_RX.sub("", d)
        if n == d:
            n = _TRAIL_BITS_ONLY_RX.sub("", d)
        if n == d:
            break
        d = n
        hit = True
    if hit:
        # ffplay and ffprobe print the value name after the default clause with
        # no number in front of it: "... (default autodetect) autodetect"
        d = _TRAIL_VALUE_RX.sub(r"\1", d)
    return d


_WRAP_HYPHEN_RX = re.compile(r"(\w)[\u2010\u2011\u00ad]\s+(?=\w)")
_SPACE_RUN_RX = re.compile(r"[ \t]{2,}")


def _norm_desc(text):
    """One space between words, and a word broken at the wrap put back
    together: 'the  proto‐ cols' is 'the protocols'."""
    t = _WRAP_HYPHEN_RX.sub(r"\1", text or "")
    t = _SPACE_RUN_RX.sub(" ", t)
    return t.strip()


# 0316: a long option may carry its argument ("--file=progfile",
# "--dump-variables[=file]"); without the spec the row kept the flag run as
# its description and lost the prose that followed it.
_GLUED_LONG_RX = re.compile(
    r"^(-{2}[A-Za-z][\w.-]*(?:=\S*|\[[^\]]*\])?)(?:\s+(\S.*))?$")





def _ends_sentence(t):
    """A trailing "e.g." or "i.e." is not the end of the sentence: the example
    itself follows on the next line (yt-dlp writes its examples that way), so
    the joiner has to keep going. ZT-75-2."""
    t = (t or "").rstrip()
    if t.endswith(("e.g.", "i.e.")):
        return False
    return bool(_SENT_END_RX.search(t))


_PAIR_CONT = set("""and or but that the a an of with if which such also unless
than as from to in on at by for into over under about between using its their
your this these those is are be been being not no does do did will would can
could may might must should has have had was were when while where whose
whether because so per like via""".split())


def _negation_pair(f1, f2):
    """0410: True when f2 is f1's -no/-n form, or the other way round."""
    a = (f1 or "").lstrip("-").lower()
    b = (f2 or "").lstrip("-").lower()
    if not a or not b or a == b:
        return False
    for x, y in ((a, b), (b, a)):
        if y == "no" + x or y == "n" + x:
            return True
    return False


def _join_pair_continuations(lines):
    """0410: one option's paragraph written across the -X and -noX lines.

    x11vnc lays a paragraph out over the pair ("-add_keysyms  If a Keysym is
    received from a VNC viewer and that" then "-noadd_keysyms  Keysym does not
    exist in the X server, then add the ..."). A row that stops at that line
    break is a fragment and the row under it starts mid-sentence, so both rows
    take the joined paragraph and the lines it wraps onto. A terse pair
    ("-nofoo  disable it" / "-foo  enable it") is complete on each line: it
    fails the continuation test and is left exactly as it is."""
    out = list(lines)
    for i in range(len(out) - 1):
        m1 = _OPT_LINE_RX.match(out[i])
        m2 = _OPT_LINE_RX.match(out[i + 1])
        if not m1 or not m2:
            continue
        t1 = (m1.group(2) or "").strip()
        t2 = (m2.group(2) or "").strip()
        if not t1 or not t2:
            continue
        if not _negation_pair(_flags_in(m1.group(1))[0] if _flags_in(m1.group(1)) else "",
                              _flags_in(m2.group(1))[0] if _flags_in(m2.group(1)) else ""):
            continue
        if t1.rstrip().endswith((".", "!", "?", ")", ":")):
            continue
        last = t1.split()[-1].strip(".,:;()[]").lower()
        if not (last in _PAIR_CONT or (t2[:1].isupper() and len(t1) >= 40)):
            continue
        merged = t1 + " " + t2
        pre1 = out[i][:len(out[i]) - len(m1.group(2))]
        pre2 = out[i + 1][:len(out[i + 1]) - len(m2.group(2))]
        k = i + 2
        while k < len(out) and not _ends_sentence(merged):
            nxt = out[k]
            if (not nxt.strip() or nxt[:1] not in (" ", "\t")
                    or _OPT_LINE_RX.match(nxt) or _OPT_ONLY_RX.match(nxt)
                    or _OPT_COLON_RX.match(nxt)):
                break
            merged += " " + nxt.strip()
            out[k] = ""
            k += 1
        out[i] = pre1 + merged
        out[i + 1] = pre2 + merged
    return out


def parse_option_help(text):
    """Pull (flag, description) pairs out of --help or man page text.
    Handles the common layouts: '-l, --long   description',
    '--color[=WHEN]  description', man pages run through col -b, and
    git-style two-line entries where the description sits indented on
    the next line. ZT-75-2: a row keeps a whole option together - the short
    option, the long option, the argument spec, the description and any example
    that belongs to it."""
    # normalize exotic renderers: gcloud styles help with ANSI SGR codes,
    # aws/man-style help uses backspace overstrike for bold/underline
    text = _ANSI_RX.sub("", text or "")
    # vagrant/bundler-style negatable flags: --[no-]provision -> --provision
    text = _NEGATABLE_RX.sub(r"\1", text)
    # 0412: --[disable-]forceinteg is --forceinteg, one option, one row
    text = _BRACKET_PREFIX_RX.sub(r"\1", text)
    while "\x08" in text:
        text = _OVERSTRIKE_RX.sub("", text)

    opts = []
    seen = {}

    def _add(flagpart, desc):
        desc = _strip_leading_columns(_strip_trailing_columns(_norm_desc(desc)))
        if desc.startswith("= "):
            desc = desc[2:].strip()
        # 0375: poppler and graphviz write "flag : description"; the colon is the
        # layout's separator, never the first character of the sentence.
        if desc.startswith(":"):
            desc = desc[1:].lstrip()
        # ZT-75-2: less and pager put the short and the long option in one flag
        # column ("-B  ........  --auto-buffers", description on the next line),
        # so the long option leaked into the description and every such row read
        # as a fragment. When the flag column carries no long option of its own,
        # a leading long option in the description is a flag of this row. When it
        # does ("-e, --get-title   --print title", where the text is the alias
        # target), the description is left exactly as it is.
        g = _GLUED_LONG_RX.match(desc)
        if g and "--" not in flagpart:
            # a flag-only row ("-C, --copyright", awk) has no prose at all: the
            # long option moves into the flag column and the description is
            # empty rather than a copy of the long option
            _rest = g.group(2)
            flagpart = flagpart + ", " + g.group(1)
            desc = _rest if _rest else ''
        # ZT-75-2: less prints the same option twice, the second time in capitals
        # ("--line-numbers  --LINE-NUMBERS  Don't use line numbers.", "-e  -E ....").
        # When the leading option tokens repeat a flag this row already carries,
        # in any case, they are the flag column again, not prose. A description
        # that is nothing but the dots column of that layout is no description.
        # ZT-75-2: less keeps four aliases in the flag column and the prose
        # on the next line ("-Q  --quiet  --silent  --SILENT" then "Quiet the
        # terminal bell."), so two or more leading option tokens in the text are
        # the flag column again, never prose.
        _run = []
        _r = desc
        while True:
            _r = re.sub(r"^[.\s]+(?=-{1,2}[A-Za-z])", "", _r)
            _m2 = re.match(r"^(-{1,2}[A-Za-z][\w.-]*(?:=\S*)?)(?:\s+|$)(.*)$", _r)
            if not _m2:
                break
            _run.append(_m2.group(1))
            _r = _m2.group(2)
        if _run and _r.strip() and (len(_run) >= 2 or "--" not in flagpart):
            flagpart = flagpart + ", " + ", ".join(_run)
            desc = _r.strip()
        _flags_here = {t.lower() for t in re.findall(r"-{1,2}[A-Za-z][\w.-]*", flagpart)}
        _lead, _rest2 = [], desc
        while True:
            _m = re.match(r"^(-{1,2}[A-Za-z][\w.-]*)(?:\s+|$)(.*)$", _rest2)
            if not _m:
                break
            _lead.append(_m.group(1))
            _rest2 = _m.group(2)
        if _lead and any(t.lower() in _flags_here for t in _lead):
            desc = _rest2
        if re.fullmatch(r"[.\s]*", desc or ''):
            desc = ''
        # stop at '=': dash-words inside an option VALUE
        # (--field-manager='kubectl-client-side-apply') are not flags
        flagpart = flagpart.split("=", 1)[0]
        for f in _flags_in(flagpart):
            f = f.rstrip(".")
            if f in seen:
                # 0330: an earlier mention with no text (a SYNOPSIS line) does
                # not stop the option's own definition from filling the row
                _i = seen[f]
                if not opts[_i][1] and desc:
                    opts[_i] = (f, desc)
                continue
            seen[f] = len(opts)
            opts.append((f, desc))

    lines = (text or "").splitlines()
    lines = _join_pair_continuations(lines)
    _AVCOL_RX = re.compile(
        r"^\s{0,14}(-{1,2}(?=[\w.-]*[A-Za-z])[A-Za-z0-9][\w.-]*)"
        r"(?:\s+<[^>]*>|\s+\[[^\]]*\])?\s+" + _BITS_TOKEN + r"\s+(\S.*)$")
    for i, line in enumerate(lines):
        m = _AVCOL_RX.match(line)                       # _COLROW inline layout
        if m:
            _add(m.group(1), _join_wrapped(lines, i, (m.group(2) or "").strip()))
            continue
        m = _OPT_LINE_RX.match(line)
        if m:
            # 1.21.62: one joiner for both layouts (see _join_wrapped)
            desc = _join_wrapped(lines, i, (m.group(2) or "").strip())
            desc = _strip_leading_columns(desc)
            _add(m.group(1), desc)
            continue
        m = _OPT_COLON_RX.match(line)
        if m:
            _add(m.group(1), (m.group(2) or "").strip())
            continue
        m = _OPT_ONLY_RX.match(line)
        if m:
            desc = ""
            # 0318: objcopy lists the spellings of one option on consecutive
            # tag lines and writes the paragraph once, under the last of them.
            # Every spelling in the run carries that paragraph; none of them is
            # left with no text, and none of them takes the next tag line as
            # its text.
            _tags = _flags_in(m.group(1))
            _j = i + 1
            while _j < len(lines):
                _mj = _OPT_ONLY_RX.match(lines[_j])
                if not _mj:
                    break
                _tags += _flags_in(_mj.group(1))
                _j += 1
            # 0328: perl-pod pages put a blank line between the flag run and
            # the paragraph describing it, and that paragraph is indented LESS
            # than the flags (pod2html). Skip blanks only to something that
            # reads as prose - a shallower, indented, multi-word line that ends
            # with sentence punctuation or continues on the line below. A
            # section header ("Split pane", fzf-tmux) fails that test, and a
            # row with no text stays empty.
            _k = _j
            while _k < len(lines) and not lines[_k].strip():
                _k += 1
            _cand = lines[_k] if _k < len(lines) else ""
            _cont = lines[_k + 1] if _k + 1 < len(lines) else ""
            if (_cand[:1] in (" ", "\t") and len(_cand.split()) > 1
                    and (len(_cand) - len(_cand.lstrip(" \t")))
                    < (len(line) - len(line.lstrip(" \t")))
                    and (_cand.rstrip().endswith((".", ":", ";", ",", "!", "?"))
                         or (_cont.strip() and _cont[:1] in (" ", "\t")
                             and not _OPT_FLAG_RX.match(_cont.lstrip())))):
                _j = _k
            if _j < len(lines):
                nxt = lines[_j]
                if nxt[:1] in (" ", "\t") and nxt.strip() \
                        and not _OPT_FLAG_RX.match(nxt.lstrip()):
                    # 1.21.62: a flag on its own line keeps its whole
                    # paragraph, not just the first line under it
                    desc = _join_wrapped(lines, _j, nxt.strip(), start=_j + 1)
            _add(", ".join(_tags) if len(_tags) > 1 else m.group(1), desc)
    return split_glued_options(opts)


_RUN_TEXT_CAP = 1 << 20          # 1 MiB: no real --help or man page needs more


def _run_text(argv, timeout):
    """Run argv, return combined stdout+stderr as text, never raise.

    1.21.192: the pipe is read in a bounded loop and the child is killed at
    `timeout` or at _RUN_TEXT_CAP bytes. subprocess.run waited for EOF and
    buffered everything, so a tool whose --help never ends (instmodsh loops
    on its own prompt) grew the shell until the kernel killed it. A truncated
    or timed-out run returns "", exactly like the old timeout path."""
    try:
        p = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
            env=dict(os.environ, LC_ALL="C.UTF-8", MANWIDTH="100",
                     MANPAGER="cat", PAGER="cat"))
    except OSError:
        return ""
    chunks = []
    total = 0
    deadline = time.monotonic() + timeout
    timed_out = False
    fd = p.stdout.fileno()
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                timed_out = True
                break
            try:
                ready, _, _ = select.select([fd], [], [], left)
            except OSError:
                break
            if not ready:
                timed_out = True
                break
            data = os.read(fd, 65536)
            if not data:
                break
            chunks.append(data)
            total += len(data)
            if total >= _RUN_TEXT_CAP:
                break
    finally:
        if p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass
        try:
            p.stdout.close()
        except OSError:
            pass
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    if timed_out or total >= _RUN_TEXT_CAP:
        return ""
    return b"".join(chunks).decode("utf-8", "replace")


# subcommand dispatchers whose -h is a short help listing, never an action
# (unlike e.g. shutdown -h, which would halt the machine)
SAFE_DASH_H = {"git", "docker", "kubectl", "npm", "npx", "pip", "pip3",
               "cargo", "go", "gh", "helm", "ffmpeg", "convert", "magick",
               "systemctl", "journalctl", "apt", "apt-get", "snap", "flatpak",
               "ssh", "scp", "sftp", "rsync", "wget", "curl", "tar", "zip",
               "unzip", "vim", "nano", "htop", "tmux", "ansible", "vagrant",
               "terraform", "make", "cmake", "gcc", "g++", "python", "python3",
               "node", "java", "javac", "openssl", "base64", "ffmpeg",
               "ip", "ss", "ping", "dig", "nslookup", "mount", "findmnt",
               "aws", "gcloud", "az", "podman", "buildah", "skopeo", "kind",
               "minikube", "packer", "nginx", "jq", "yq", "docker-compose",
               "podman-compose", "oc", "argocd", "istioctl", "kubeadm",
               "crictl", "nerdctl", "lazydocker", "docker"}


def command_options(cmd, sub=None):
    """Options for cmd (or its subcommand path), from its man page first,
    then --help, then -h / help for known-safe dispatchers, then packed
    usage lines, then bash-completion data. sub may be a string or a list
    of nested subcommand words; when the full path yields nothing the
    shortest prefixes are NOT tried here (the caller drops them).
    Returns [(flag, description)]."""
    subs = [sub] if isinstance(sub, str) else list(sub or [])
    topic = "-".join([cmd] + subs)
    text = ""
    if shutil.which("man"):
        text = _run_text(["man", topic], 4)
    if text and len(text) > 200:
        opts = parse_option_help(text)
        if opts:
            return opts
    argv0 = shutil.which(cmd)
    if not argv0:
        return []
    argv = [argv0] + subs + ["--help"]
    opts = parse_option_help(_run_text(argv, 6))
    if not opts and cmd in SAFE_DASH_H:
        # git-style tools map --help to the man page; with no man page
        # installed, -h still prints the option listing
        opts = parse_option_help(_run_text([argv0] + subs + ["-h"], 6))
    if not opts and cmd in SAFE_DASH_H:
        # aws-style tools answer to a trailing 'help' word
        opts = parse_option_help(_run_text([argv0] + subs + ["help"], 6))
    if cmd == "kubectl" and argv0:
        # kubectl shows global flags (-n/--namespace, --context, ...) only in
        # `kubectl options`, never in --help output (top-level --help lists
        # no flags at all); merge them in at every level
        have = {f for f, _ in opts}
        opts = opts + [(f, d) for f, d in
                       parse_option_help(_run_text([argv0, "options"], 6))
                       if f not in have]
    if not opts:
        opts = packed_usage_options(
            _run_text([argv0] + subs + ["-h"], 6)
            if cmd in SAFE_DASH_H else "")
    if not opts:
        opts = completion_file_options(cmd, subs[-1] if subs else None)
    return opts


_PACKED_RX = re.compile(r"\[-([A-Za-z0-9]{2,})[\] ]")


def packed_usage_options(text):
    """Expand packed usage strings like 'usage: ssh [-46AaCf] [-b addr]'
    into individual -4 -6 -A -a -C -f flags (no descriptions)."""
    opts = []
    seen = set()
    for line in (text or "").splitlines():
        if not line.lstrip().lower().startswith(("usage:", "usage ")):
            continue
        for m in _PACKED_RX.finditer(line):
            for ch in m.group(1):
                flag = "-" + ch
                if flag not in seen:
                    seen.add(flag)
                    opts.append((flag, ""))
    return opts


BC_DIRS = ("/usr/share/bash-completion/completions",
           "/etc/bash_completion.d",
           "/usr/local/share/bash-completion/completions")


def completion_file_options(cmd, sub=None):
    """Last resort: flags named in the command's bash-completion script.
    Never executes anything; long flags come with no description."""
    for d in BC_DIRS:
        for name in ((cmd + "-" + sub) if sub else None, cmd):
            if not name:
                continue
            path = os.path.join(d, name)
            if not os.path.isfile(path):
                continue
            try:
                with open(path, errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            opts = []
            seen = set()
            for flag in sorted(set(_flags_in(text))):
                flag = flag.rstrip(".")
                if flag.startswith("--") and flag not in seen:
                    seen.add(flag)
                    opts.append((flag, ""))
            if opts:
                return opts
    return []

_SUB_SECTION_RX = re.compile(
    r"(?i)^\s*[\w ()&,'/-]*\bcommands?\b[\w ()&,'/-]*:\s*$"
    r"|^\s*[\w ()&,'/-]*\b(?:subcommands|subgroups|command groups|"
    r"services)\b[\w ()&,'/-]*:\s*$")
_SUB_CAPS_RX = re.compile(
    r"^\s{0,6}(?:(?:[A-Z][A-Z &/_-]*)[ \t])?"
    r"(?:COMMANDS?|SUBGROUPS?|SERVICES|GROUPS)\s*$")
_SUB_TITLE_RX = re.compile(
    r"^\s{0,4}[A-Z][\w&'/-]*(?: [\w&'/-]+)* [Cc]ommands\s*$")
_SUB_ARGS_RX = re.compile(
    r"^\s{1,10}([a-z][\w.-]{0,40})(?:\s+[\[A-Z].*)?$")
_GIT_SECTION_RX = re.compile(r"^\S.*\(see also: .+\)\s*$")
_SUB_LINE_RX = re.compile(
    r"^\s{1,10}([a-z][\w.-]{0,40})(?:\s+[A-Z[]\S*)?"
    r"(?:\s{2,}|\s+-\s+|\s+:\s+)(\S.*)$")
_SUB_NAME_ONLY_RX = re.compile(r"^\s{1,10}([a-z][\w.-]{0,40})\s*$")
_SUB_DESC_LINE_RX = re.compile(r"^\s{8,}(\S.*)$")
_AWS_SERVICE_RX = re.compile(r"^\s+o\s+([a-z][\w-]{1,40})\s*$")


def parse_subcommand_help(text):
    """(name, description) pairs from 'Commands:'-style sections of help or
    man text: docker's 'Management Commands:'/'Commands:', kubectl's
    'Basic Commands (Beginner):', helm's 'Available Commands:', az's
    'Subgroups:'/'Commands:' (name : desc layout), gcloud's 'COMMAND
    GROUPS'/'COMMANDS', git -h's lowercase '(see also: ...)' sections,
    aws help's 'AVAILABLE SERVICES' (o name lines)."""
    text = _ANSI_RX.sub("", text or "")
    while "\x08" in text:
        text = _OVERSTRIKE_RX.sub("", text)
    def _add(name, desc):
        if "*" not in name and name not in seen:
            seen.add(name)
            subs.append((name, desc.strip().lstrip(": ").strip()))

    subs = []
    seen = set()
    in_sec = False
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if (_SUB_SECTION_RX.match(line) or _SUB_CAPS_RX.match(line)
                or _SUB_TITLE_RX.match(line) or _GIT_SECTION_RX.match(line)):
            in_sec = True
            continue
        if not in_sec or not line.strip():
            continue            # sections may span blank lines (gcloud)
        if line[:1] not in (" ", "\t"):
            # unindented text ends the section - unless it is a lowercase
            # sub-header with candidate lines right below (git -h's
            # 'grow, mark and tweak your common history')
            nxt = lines[i:i + 2]
            if any(_SUB_LINE_RX.match(l) or _SUB_NAME_ONLY_RX.match(l)
                   for l in nxt if l.strip()):
                continue
            in_sec = False
            continue
        m = _AWS_SERVICE_RX.match(line)
        if m:
            _add(m.group(1), "AWS service")
            continue
        m = _SUB_LINE_RX.match(line)
        if m:
            _add(m.group(1), m.group(2))
            continue
        # gcloud/tmux-man style: name (optionally followed by bracketed
        # args), description on a later deeper-indented line - skipping
        # argument continuations, which never start a capitalized sentence
        m = _SUB_ARGS_RX.match(line)
        if m:
            name = m.group(1)
            if name[-1:] not in ".,":
                j = i
                while j < len(lines):
                    d = _SUB_DESC_LINE_RX.match(lines[j])
                    if not d:
                        break
                    cand = d.group(1).strip()
                    j += 1
                    if cand[:1].isupper() and "[" not in cand[:3]:
                        _add(name, cand)
                        i = j
                        break
    return subs


def parse_usage_subcommands(text, path):
    """Subcommands from packed usage lines when the tool prints no real
    list: 'or: git remote add ...' yields 'add', and GNU-style brace
    objects 'OBJECT := { link | address | ... }' (ip, ss, tc) yield the
    alternatives. path is [cmd, sub, ...] that usage lines must start
    with; a brace list is only used when it belongs to the FIRST
    positional after the path. Generic - no per-tool tables."""
    out = []
    seen = set()

    def add(word):
        if re.fullmatch(r"[a-z][a-z0-9_-]*", word) and word not in seen:
            seen.add(word)
            out.append((word, "subcommand"))

    n = len(path)
    # words that look like values, not subcommands
    NOT_SUB = {"filename", "file", "command", "args", "arg", "options",
               "option", "path", "value", "key", "format"}
    in_brace = False
    for ln in (text or "").splitlines():
        m = re.match(r"^\s*(?:usage:|or:|where)\s+(.*)$", ln, re.I)
        if m:
            words = re.findall(r"\S+", m.group(1))
            if (len(words) > n
                    and [w.lower() for w in words[:n]] == [p.lower() for p in path]):
                # first bare word after the path, skipping [-v | --x] groups
                for w in words[n:]:
                    if re.fullmatch(r"[a-z][a-z0-9_-]*", w):
                        if w not in NOT_SUB:
                            add(w)
                        break
        seg = None
        if ":=" in ln and "{" in ln:
            seg = ln.split("{", 1)[1]
            in_brace = "}" not in ln
        elif in_brace and re.match(r"^\s*[a-z0-9| }-]+$", ln):
            seg = ln
            in_brace = "}" not in ln
        if seg is not None:
            for alt in re.split(r"[|}]", seg):
                alt = alt.strip()
                if alt not in NOT_SUB:
                    add(alt)
    return out


def command_subcommands(cmd, sub=None):
    """Subcommands of cmd (or cmd's subcommand path), from its --help
    output, then -h / help for known-safe dispatchers (git -h lists the
    porcelain commands; aws answers to 'help'), then the man page.
    Generic - no per-tool tables. Returns [(name, description)]."""
    subs = [sub] if isinstance(sub, str) else list(sub or [])
    argv0 = shutil.which(cmd)
    if not argv0:
        return []
    t = _run_text([argv0] + subs + ["--help"], 6)
    opts = parse_subcommand_help(t) or parse_usage_subcommands(t, [cmd] + subs)
    if not opts and cmd in SAFE_DASH_H:
        t = _run_text([argv0] + subs + ["-h"], 6)
        opts = (parse_subcommand_help(t)
                or parse_usage_subcommands(t, [cmd] + subs))
    if not opts and cmd in SAFE_DASH_H:
        t = _run_text([argv0] + subs + ["help"], 6)
        opts = (parse_subcommand_help(t)
                or parse_usage_subcommands(t, [cmd] + subs))
    if opts and cmd == "git" and not subs:
        # git -h lists only the common commands; git help -a adds the rest
        # of the porcelain (checkout, cherry-pick, worktree, ...)
        have = {n for n, _ in opts}
        opts = opts + [(n, d) for n, d in
                       parse_subcommand_help(_run_text([argv0, "help", "-a"], 6))
                       if n not in have]
    if not opts and shutil.which("man"):
        topic = "-".join([cmd] + subs)
        t = _run_text(["man", topic], 4)
        opts = (parse_subcommand_help(t)
                or parse_usage_subcommands(t, [cmd] + subs))
    return opts


def _prov_run(argv, timeout):
    """Run argv, return stdout; '' on any failure (missing tool, timeout)."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout,
                           env=dict(os.environ, LC_ALL="C.UTF-8"))
        return p.stdout or ""
    except Exception:
        return ""


def _git_refs(kinds, timeout):
    fmt = "%(refname:short)%09%(objecttype)"
    out = _prov_run(["git", "for-each-ref", "--format=" + fmt] + kinds, timeout)
    vals = []
    for ln in out.splitlines():
        parts = ln.split("\t")
        if parts and parts[0]:
            vals.append((parts[0], parts[1] if len(parts) > 1 else "ref"))
    return vals


_GIT_BRANCH_SUBS = {"checkout", "switch", "merge", "rebase", "branch",
                    "log", "diff", "show", "reset", "cherry-pick", "restore",
                    "worktree"}
_GIT_REMOTE_SUBS = {"push", "pull", "fetch", "remote"}


def _prov_git(cmd, subs, prev, timeout):
    if cmd != "git" or not subs:
        return None
    if subs[0] in _GIT_REMOTE_SUBS and prev not in ("-d", "-D"):
        if subs[0] == "remote" and len(subs) == 1:
            return None   # `git remote <TAB>`: offer its subcommands instead
        out = _prov_run(["git", "remote"], timeout)
        remotes = [(r, "remote") for r in out.split() if r]
        if subs[0] == "remote":
            return remotes or None
        # push/pull/fetch take <remote> <refspec>: offer both
        return remotes + _git_refs(["refs/heads", "refs/tags"], timeout)
    if subs[0] in _GIT_BRANCH_SUBS or prev in ("-d", "-D", "-m", "-M", "-u"):
        return _git_refs(["refs/heads", "refs/remotes", "refs/tags"], timeout)
    return None


_SYSTEMCTL_VERBS = {"start", "stop", "restart", "reload", "status", "enable",
                    "disable", "mask", "unmask", "is-active", "is-enabled",
                    "cat", "show", "edit", "try-restart", "reload-or-restart"}


def _prov_systemctl(cmd, subs, prev, timeout):
    if cmd != "systemctl":
        return None
    if subs and subs[0] not in _SYSTEMCTL_VERBS:
        return None
    vals = []
    out = _prov_run(["systemctl", "list-unit-files", "--no-legend",
                     "--no-pager", "--plain"], timeout)
    for ln in out.splitlines():
        parts = ln.split(None, 1)
        if parts:
            vals.append((parts[0],
                         parts[1].strip() if len(parts) > 1 else "unit"))
    if not vals:   # no systemd running: still offer loaded units if any
        out = _prov_run(["systemctl", "list-units", "--all", "--no-legend",
                         "--no-pager", "--plain"], timeout)
        for ln in out.splitlines():
            parts = ln.split(None, 4)
            if parts:
                vals.append((parts[0].lstrip("\u25cf* "),
                             parts[-1].strip() if len(parts) > 4 else "unit"))
    return vals or None


def _ssh_config_hosts():
    hosts = []
    try:
        with open(os.path.expanduser("~/.ssh/config")) as f:
            for ln in f:
                ln = ln.strip()
                if ln.lower().startswith("host "):
                    for h in ln.split()[1:]:
                        if not any(c in h for c in "*?!"):
                            hosts.append((h, "ssh config"))
    except OSError:
        pass
    try:
        with open(os.path.expanduser("~/.ssh/known_hosts")) as f:
            for ln in f:
                first = ln.split(" ", 1)[0]
                for h in first.split(","):
                    h = h.strip()
                    if h.startswith("[") and "]:" in h:
                        h = h[1:h.index("]:")]
                    if h and not h.startswith("|") and (h, "known_hosts") not in hosts:
                        hosts.append((h, "known_hosts"))
    except OSError:
        pass
    return hosts


def _prov_ssh(cmd, subs, prev, timeout):
    if cmd not in ("ssh", "scp", "sftp", "ssh-copy-id", "ssh-add"):
        return None
    if cmd == "ssh-add":
        return None
    return _ssh_config_hosts() or None


def _prov_users(cmd, subs, prev, timeout):
    if cmd not in ("chown", "su", "id", "userdel", "usermod", "passwd",
                   "groups", "finger") and prev not in ("-u", "--user"):
        return None
    if prev in ("-G", "--groups"):
        return _group_list()
    vals = []
    try:
        with open("/etc/passwd") as f:
            for ln in f:
                parts = ln.split(":")
                if len(parts) > 2:
                    vals.append((parts[0], "uid " + parts[2]))
    except OSError:
        pass
    return vals or None


def _group_list():
    vals = []
    try:
        with open("/etc/group") as f:
            for ln in f:
                parts = ln.split(":")
                if len(parts) > 2:
                    vals.append((parts[0], "gid " + parts[2]))
    except OSError:
        pass
    return vals


def _prov_groups(cmd, subs, prev, timeout):
    if cmd in ("chgrp", "newgrp", "groupdel") or prev in ("-G", "--groups"):
        return _group_list() or None
    return None


_DOCKER_PS_FMT = "{{.Names}}\t{{.Image}}\t{{.Status}}"
_DOCKER_IMG_FMT = "{{.Repository}}:{{.Tag}}\t{{.Size}}"
_DOCKER_CTR_SUBS = {"start", "stop", "restart", "rm", "logs", "exec",
                    "inspect", "attach", "kill", "pause", "unpause", "top",
                    "diff", "export", "stats", "wait"}
_DOCKER_IMG_SUBS = {"run", "create", "rmi", "tag", "history", "save"}


def _prov_docker(cmd, subs, prev, timeout):
    if cmd != "docker" or not subs:
        return None
    vals = []
    if subs[0] in _DOCKER_CTR_SUBS:
        out = _prov_run(["docker", "ps", "-a", "--format", _DOCKER_PS_FMT],
                        timeout)
        for ln in out.splitlines():
            p = ln.split("\t")
            if p and p[0]:
                vals.append((p[0], p[1] if len(p) > 1 else "container"))
    elif subs[0] in _DOCKER_IMG_SUBS or (subs[0] == "image" and
                                         len(subs) > 1 and
                                         subs[1] in ("rm", "inspect",
                                                     "history", "tag")):
        out = _prov_run(["docker", "images", "--format", _DOCKER_IMG_FMT],
                        timeout)
        for ln in out.splitlines():
            p = ln.split("\t")
            if p and p[0] and "<none>" not in p[0]:
                vals.append((p[0], p[1] if len(p) > 1 else "image"))
    elif subs[0] == "network" and len(subs) > 1 and subs[1] in (
            "rm", "inspect", "connect", "disconnect"):
        out = _prov_run(["docker", "network", "ls", "--format", "{{.Name}}"],
                        timeout)
        vals = [(n, "network") for n in out.split() if n]
    elif subs[0] == "volume" and len(subs) > 1 and subs[1] in ("rm",
                                                                "inspect"):
        out = _prov_run(["docker", "volume", "ls", "--format", "{{.Name}}"],
                        timeout)
        vals = [(n, "volume") for n in out.split() if n]
    return vals or None


def _prov_kubectl(cmd, subs, prev, timeout):
    if cmd != "kubectl":
        return None
    vals = []
    if prev in ("-n", "--namespace"):
        out = _prov_run(["kubectl", "get", "namespaces", "-o", "name"],
                        timeout)
        vals = [(n.split("/", 1)[-1], "namespace") for n in out.split() if n]
    elif subs and subs[0] in ("logs", "exec", "describe", "delete", "port-forward"):
        kind = "pods"
        if subs[0] == "describe" and len(subs) > 1:
            kind = subs[1]
        elif len(subs) > 1 and "/" not in subs[1] and not subs[1].startswith("-"):
            kind = subs[1]
        out = _prov_run(["kubectl", "get", kind, "-o", "name"], timeout)
        vals = [(n.split("/", 1)[-1], kind[:-1] if kind.endswith("s") else kind)
                for n in out.split() if n]
    elif subs and subs[0] == "config" and len(subs) > 1 and subs[1] == "use-context":
        out = _prov_run(["kubectl", "config", "get-contexts", "-o", "name"],
                        timeout)
        vals = [(n, "context") for n in out.split() if n]
    return vals or None


_HELM_REL_SUBS = {"uninstall", "upgrade", "status", "history", "rollback",
                  "test", "get", "package"}


def _prov_helm(cmd, subs, prev, timeout):
    if cmd != "helm" or not subs or subs[0] not in _HELM_REL_SUBS:
        return None
    out = _prov_run(["helm", "list", "-a", "-q"], timeout)
    vals = [(n, "release") for n in out.split() if n]
    return vals or None


_BUILTIN_PROVIDERS = [
    # (name, matcher, per-invocation timeout)
    ("git", _prov_git, 1.0),
    ("systemctl", _prov_systemctl, 1.5),
    ("ssh", _prov_ssh, 0.5),
    ("users", _prov_users, 0.5),
    ("groups", _prov_groups, 0.5),
    ("docker", _prov_docker, 1.0),
    ("kubectl", _prov_kubectl, 1.5),
    ("helm", _prov_helm, 1.5),
]


_RB_MASK = "****"
_RB_Q = r"""(?:"[^"]*"|'[^']*'|[^\s'";|&)]+)"""
_RB_NAME = r"[A-Za-z0-9_.-]*(?:pass(?:word|wd|phrase)?|pwd|token|secret|api[_-]?key|apikey|access[_-]?key|private[_-]?key|credential|auth)[A-Za-z0-9_.-]*"
_RB_SECRET_RULES = [
 (re.compile(r"(?i)([a-z][a-z0-9+.-]*://[^\s:/@'\"]*:)[^\s@'\"/]+(@)"), r"\1" + _RB_MASK + r"\2"),
 (re.compile(r"(?i)((?:proxy-)?authorization\s*[:=]\s*(?:bearer|basic|token|digest)?\s*)[^\s'\"]+"), r"\1" + _RB_MASK),
 (re.compile(r"(?i)((?:x-[a-z-]*(?:key|token|secret|auth)[a-z-]*|cookie|set-cookie)\s*:\s*)[^'\"\n]+"), r"\1" + _RB_MASK),
 (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), r"\1" + _RB_MASK),
 (re.compile(r"((?:^|\s)(?:-u|--user|--proxy-user)(?:\s+|=)[^\s:'\"]+:)" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"(?i)(--[a-z0-9-]*(?:pass(?:word|wd|phrase)?|token|secret|api-?key|access-?key|credential)[a-z0-9-]*(?:=|\s+))" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"(?i)(\b" + _RB_NAME + r"\s*[=:]\s*)" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"(?i)(\bconfigure\s+set\s+" + _RB_NAME + r"\s+)" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"(?i)(\b(?:mysql|mysqldump|mysqladmin|mariadb|mariadb-dump|mysqlimport|mysqlcheck)\b[^|;&\n]*?\s-p)(?!\s)" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"(?i)(\b(?:sshpass|docker\s+login|podman\s+login|htpasswd)\b[^|;&\n]*?\s-p\s*)" + _RB_Q), r"\1" + _RB_MASK),
 (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,})\b"), _RB_MASK),
]

def _rb_mask(text):
    if not isinstance(text, str):
        return text
    for rx, rep in _RB_SECRET_RULES:
        text = rx.sub(rep, text)
    return text




def _zr_key_token(k):
    """One zero key event -> a compact token for the runbook keys log."""
    if isinstance(k, tuple):
        c = k[1] if len(k) > 1 and isinstance(k[1], int) else -1
        return "<Esc+%s>" % (chr(c) if 32 <= c < 127 else "?")
    if not isinstance(k, int):
        return ""
    if 32 <= k < 127:
        return chr(k)
    if k in (10, 13):
        return "<CR>"
    if k == 9:
        return "<Tab>"
    if k == 27:
        return "<Esc>"
    if k in (8, 127, 263):
        return "<BS>"
    if 1 <= k <= 26:
        return "<C-%c>" % (k + 96)
    if k > 255:
        try:
            import curses
            return "<%s>" % curses.keyname(k).decode().replace("KEY_", "")
        except Exception:
            pass
    return "<#%d>" % k

SET_O_TABLE = (
    # bash 5.1's 27 set -o options, in bash's own alphabetical order:
    # (name, short letter or None, default). Defaults are zeroshell's real
    # state: a flag is on here only if the shell actually behaves that way.
    ('allexport', 'a', False),
    ('braceexpand', 'B', True),
    ('emacs', None, True),
    ('errexit', 'e', False),
    ('errtrace', 'E', False),
    ('functrace', 'T', False),
    ('hashall', 'h', True),
    ('histexpand', 'H', True),
    ('history', None, True),
    ('ignoreeof', None, False),
    ('interactive-comments', None, True),
    ('keyword', 'k', False),
    ('monitor', 'm', False),
    ('noclobber', 'C', False),
    ('noexec', 'n', False),
    ('noglob', 'f', False),
    ('nolog', None, False),
    ('notify', 'b', False),
    ('nounset', 'u', False),
    ('onecmd', 't', False),
    ('physical', 'P', False),
    ('pipefail', None, False),
    ('posix', None, False),
    ('privileged', 'p', False),
    ('verbose', 'v', False),
    ('vi', None, False),
    ('xtrace', 'x', False),
)
SET_O_NAMES = tuple(_nm for _nm, _sh, _d in SET_O_TABLE)
SET_O_SHORT = {_sh: _nm for _nm, _sh, _d in SET_O_TABLE if _sh}


# 1.21.210: a child process sees the exported variables only. Until now every
# variable in the shell's table went into every child's environment, because
# os.environ is both the shell's variable store and the environment Python
# hands to a child. That published values the user never exported: they showed
# up in `ps e` and in /proc/<pid>/environ, and a large one made every exec fail
# outright with E2BIG. The store stays os.environ; children now get a filtered
# copy built from this set.
_EXPORTED = set(os.environ.keys())


def _zs_child_env():
    return {k: v for k, v in os.environ.items() if k in _EXPORTED}


_ORIG_POPEN = subprocess.Popen


class _ZsPopen(_ORIG_POPEN):
    """subprocess.Popen that never passes an unexported variable to a child."""

    def __init__(self, *args, **kwargs):
        if kwargs.get('env') is None:
            kwargs['env'] = _zs_child_env()
        _ORIG_POPEN.__init__(self, *args, **kwargs)


subprocess.Popen = _ZsPopen


class ZeroShell:
    def __init__(self, interactive=False):
        self.interactive = interactive
        self.aliases = {
            # colored listing by default (like distro bashrc); user rc can override
            'ls': 'ls --color=auto',
            'dir': 'ls --color=auto -l',
            'grep': 'grep --color=auto',
            'egrep': 'egrep --color=auto',
            'fgrep': 'fgrep --color=auto',
            'diff': 'diff --color=auto',
            'ip': 'ip -color=auto',
        }
        # colored toolchain + pager out of the box; user env can override
        os.environ.setdefault('GCC_COLORS',
            'error=01;31:warning=01;35:note=01;36:caret=01;32:locus=01:quote=01')
        os.environ.setdefault('LESS', '-R')
        os.environ.setdefault('LESS_TERMCAP_mb', '\x1b[1;31m')
        os.environ.setdefault('LESS_TERMCAP_md', '\x1b[1;36m')
        os.environ.setdefault('LESS_TERMCAP_me', '\x1b[0m')
        os.environ.setdefault('LESS_TERMCAP_us', '\x1b[1;32m')
        os.environ.setdefault('LESS_TERMCAP_ue', '\x1b[0m')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        # 1.21.210: installer scripts ask the shell who it is. zeroshell runs
        # bash scripts, so it reports the bash it follows; nvm's install.sh
        # refuses to start without this. The number is the bash version whose
        # behaviour this shell targets, not a claim to be bash itself.
        os.environ.setdefault('BASH_VERSION', '5.2.15')
        self.abbrs = {}
        # 1.21.211 (FISH-3): abbreviations persist between sessions, in this
        # shell's own file, never in fish's config path.
        # 1.21.213: only what the user types persists. A plugin's `abbr -a`
        # lives in this session only, and a name the user erased stays erased
        # even though the plugin offers it again on the next start.
        self._abbr_erased = set()
        self._abbr_user = set()          # names the user owns, the only ones written
        self._abbr_session_only = False
        self._abbr_load()
        self.functions = {}
        self.jobs = []            # list of dicts: {popen, cmdline}
        self.dir_stack = []
        self.last_status = 0
        self.running = True
        # `exit N` ends the shell with N. None until it runs, so main()
        # can tell a script that finished from one that exited.
        self.exit_status = None
        # names marked by `readonly`: a later assignment fails
        self.readonly = set()
        # how deep inside a function body we are, for `return`
        self.func_depth = 0
        # >0 while a command runs where errexit does not apply: an
        # if/while/until condition, or a negated pipeline.
        self.errexit_ctx = 0
        self.positional = []
        self.options = {
            'AUTO_CD': True,
            'AUTO_PUSHD': False,
            'CORRECT': True,
            'HIST_IGNORE_DUPS': True,
            'EXTENDED_GLOB': False,
            'ZSH_ARRAYS': False,      # zsh mode: array subscripts count from 1
            'DANGER_CONFIRM': True,   # confirm before dangerous commands
            'OPTION_COMPLETE': True,  # offer -/-- options as you type them
            'GHOST_COMPLETION': True,  # dim ghost of the first completion after the cursor
            'SSH_ZSSH': True,       # plain `ssh` lands in zeroshell on the remote (via zssh)
            'META_EN': False,       # completion descriptions in English (default Arabic)
        }
        # ZSH-2 / ENV-ZSHVERSION: one switch for zsh behaviour. The default
        # stays bash-compatible, because the corpus and the goal are bash.
        if os.environ.get('ZEROSHELL_MODE', '').lower() == 'zsh':
            self.options['ZSH_ARRAYS'] = True
            os.environ['ZSH_VERSION'] = '5.9'
        self._opt_cache = {}
        self._arg_cache = {}
        self._lang_file_state = [None, ""]
        self.arg_providers = []      # topic -> [(flag, description)]
        self.theme = 'default'
        self.hist_list = []       # in-memory history (csh-style numbering)
        self._path_cache = None
        self._path_cache_key = None
        self._path_cache_at = 0.0
        self._git_cache = (None, None)
        # v1.1: arrays, assoc arrays, function scopes, set flags, traps
        self.arrays = {}          # name -> list
        self.nested = {}          # name -> list of lists (arrays of arrays)
        self.assoc = {}           # name -> dict
        self.scopes = []          # function-local save stack
        self.set_flags = {_nm: _d for _nm, _sh, _d in SET_O_TABLE}
        self.cmd_hash = {}        # bash hash table: name -> [path, hits]
        self._pt_session = None
        self.traps = {}           # 'EXIT'/'ERR'/'INT'/'TERM' -> command line
        self.shell_pgid = None
        self.orig_termios = None
        self._psub_active = False
        self._psub_after = []
        self._psub_tmps = []
        # v1.3: full color customization (see builtin_color)
        self.colors = dict(COLOR_ITEMS)
        self._restyle = None     # set by the interactive loop
        self.load_colors()
        self.apply_ls_colors()
        # v1.4: configurable prompt symbol. ❯ (U+276F) is missing from
        # common mono fonts (shows as a box), so default to » / >.
        self.prompt_symbol = self._load_prompt_symbol()
        # PROMPT-SYMBOL-STYLE: True once the user picked a symbol, by command or
        # by a saved `symbol=` line. A style with its own mark (classic's $,
        # fish's >) then draws the user's symbol instead of its own.
        self.symbol_explicit = False
        self._load_config()
        # v1.4 bash gaps
        self.shopt = {'globstar': False, 'nullglob': False,
                      'dotglob': False, 'nocaseglob': False,
                      # accepted and recorded, no counterpart in this shell
                      # yet: each is its own open row (SHOPT-LASTPIPE,
                      # SHOPT-FAILGLOB, SHOPT-NOCASEMATCH)
                      'lastpipe': False, 'failglob': False,
                      'nocasematch': False}
        self.coprocs = {}
        self.namerefs = {}
        self.named_dirs = {}     # zsh hash -d name=path -> ~name
        self.universal = {}      # fish universal variables (persisted)
        self._load_universal()
        self.compdefs = {}       # programmable completion: cmd -> [words]
        # v1.14: zle -N widgets + bindkey
        self.widgets = {}        # widget name -> shell function name
        self.bindkeys = {}       # keyseq display -> (keys tuple, widget name)
        self._kb = None          # live prompt_toolkit KeyBindings (main sets)
        # v1.16: named keymaps; 'main' is the default active map
        self.keymaps = {'main': self.bindkeys}
        self.keymap = 'main'
        # 0293: defaults shown by bindkey, and the ones -r really unbound
        self.kb_defaults = dict(_BINDKEY_DEFAULTS)
        self.kb_unbound = set()
        self._comp_capture = None  # word list while a completion function runs

    CONFIG_FILE = os.path.expanduser('~/.zeroshell/config')

    def _load_config(self):
        """v1.15: fish_config changes persist: theme and options saved next
        to the prompt symbol in ~/.zeroshell/config."""
        try:
            with open(zs_read_path(self.CONFIG_FILE, 'config')) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('theme='):
                        t = line.split('=', 1)[1].strip()
                        if t in ('default', 'classic', 'fish', 'minimal'):
                            self.theme = t
                    elif line.startswith('opt_'):
                        k, _, v = line[4:].partition('=')
                        if k in self.options:
                            self.options[k] = (v.strip() == 'on')
        except OSError:
            pass

    def save_config(self):
        """Persist prompt symbol + theme + options to ~/.zeroshell/config."""
        try:
            os.makedirs(os.path.dirname(self.CONFIG_FILE), exist_ok=True)
            with open(zs_write_path(self.CONFIG_FILE, 'config'), 'w') as f:
                f.write('# zeroshell config - Developed by Eng. Zeyad Hossam\n')
                f.write('symbol=%s\n' % self.prompt_symbol)
                f.write('theme=%s\n' % self.theme)
                for k in sorted(self.options):
                    f.write('opt_%s=%s\n'
                            % (k, 'on' if self.options[k] else 'off'))
        except OSError as e:
            sys.stderr.write('zeroshell: cannot save config: %s\n' % e)

    @staticmethod
    def locale_is_utf8():
        """LOCALE-UTF8-SPELLING: `C.UTF-8`, `C.utf8`, `en_US.utf8` and
        `C.UTF_8` are all UTF-8. Compare on the letters only, so the spelling
        of the separator and the case never decide it."""
        # CPython can synthesize LC_CTYPE=C.UTF-8 before running this
        # module. Linux exposes the original exec environment independently
        # of that change. Only a caller-supplied LC_CTYPE should override
        # LANG; absent provenance leaves the existing LANG behavior intact.
        raw = os.environ.get('LC_ALL', '')
        if not raw:
            try:
                with open('/proc/self/environ', 'rb') as proc_env:
                    raw = next((os.fsdecode(entry[len(b'LC_CTYPE='):])
                                for entry in proc_env.read().split(b'\0')
                                if entry.startswith(b'LC_CTYPE=')), '')
            except OSError:
                pass
            raw = raw or os.environ.get('LANG', '')
        norm = ''.join(ch for ch in raw.lower() if ch.isalnum())
        return 'utf8' in norm

    def _load_prompt_symbol(self):
        # LOCALE-UTF8-SPELLING: a real UTF-8 locale keeps the » default.
        default = '»' if self.locale_is_utf8() else '>'
        try:
            with open(zs_read_path(self.CONFIG_FILE, 'config')) as f:
                for line in f:
                    if line.startswith('symbol='):
                        self.symbol_explicit = True
                        return line.split('=', 1)[1].strip() or default
        except OSError:
            pass
        return default

    def prompt_arrow(self, style_default):
        """PROMPT-SYMBOL-STYLE: the mark a prompt style draws. A style keeps
        its own mark until the user picks one, and then draws that."""
        if getattr(self, 'symbol_explicit', False):
            return self.prompt_symbol
        return style_default

    def builtin_prompt(self, argv):
        # 1.21.17 (ZT-13): `prompt <style>` accepts the style names the GUI
        # shows, and near-spellings of "symbol" (his "sympl"/"sympol") are
        # treated as the symbol command instead of an "unknown theme" wall.
        if len(argv) >= 2 and argv[1] != 'symbol':
            a = argv[1]
            if a.startswith('sym'):
                if len(argv) >= 3:
                    return self.builtin_prompt(['prompt', 'symbol', argv[2]])
                print('did you mean: prompt symbol <char>  '
                      '(example: prompt symbol >)')
                print('prompt symbol: %s' % self.prompt_symbol)
                return 1
            if a in ('default', 'classic', 'fish', 'minimal'):
                self.theme = a
                self.save_config()
                print('prompt style: %s '
                      '(available: default, classic, fish, minimal)' % a)
                return 0
            sys.stderr.write(
                "zeroshell: prompt: unknown style '%s' "
                "(styles: default, classic, fish, minimal; "
                "change symbol: prompt symbol <char>)\n" % a)
            return 1
        if len(argv) >= 3 and argv[1] == 'symbol':
            sym = argv[2]
            if any(ord(c) > 127 for c in sym) and not self.locale_is_utf8():
                sys.stderr.write(
                    'zeroshell: note: non-ASCII symbol on a non-UTF-8 locale '
                    'may show as a box; consider > or »\n')
            self.prompt_symbol = sym
            # PROMPT-SYMBOL-STYLE: remember that the user chose it, so a style
            # with its own fixed mark draws the user's symbol instead.
            self.symbol_explicit = True
            self.save_config()
            print('prompt symbol is now: %s' % self.prompt_symbol)
            return 0
        print('prompt symbol: %s (green = last command ok, red = failed)'
              % self.prompt_symbol)
        print('change it: prompt symbol <char>')
        return 0

    # ----- colors (v1.3) --------------------------------------------

    def load_colors(self):
        try:
            with open(zs_read_path(COLOR_FILE, 'colors')) as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    parts = line.split(None, 1)
                    if len(parts) == 2 and parse_color(parts[1]):
                        self.colors[parts[0]] = parts[1].strip().lower()
                    elif len(parts) == 2 and parts[0] in COLOR_ITEMS:
                        sys.stderr.write("zeroshell: unknown colour value %r for %s, using the theme default\n"
                                         % (parts[1].strip(), parts[0]))
        except OSError:
            pass

    def save_colors(self):
        try:
            os.makedirs(os.path.dirname(COLOR_FILE), exist_ok=True)
            with open(zs_write_path(COLOR_FILE, 'colors'), 'w') as f:
                f.write('# zeroshell colors - Developed by Eng. Zeyad Hossam\n'
                        '# item color   (name | 0-255 | #rrggbb)\n')
                for item in sorted(self.colors):
                    if self.colors[item] != COLOR_ITEMS.get(item):
                        f.write('%s %s\n' % (item, self.colors[item]))
        except OSError as e:
            sys.stderr.write('zeroshell: cannot save colors: %s\n' % e)

    def ls_colors_map(self):
        m = {'di': 'ls.dir', 'ex': 'ls.exec', 'ln': 'ls.link',
             'pi': 'ls.pipe', 'so': 'ls.sock', 'fi': 'ls.file'}
        out = []
        for key, item in m.items():
            if item in self.colors:
                out.append('%s=%s' % (key, color_to_sgr(self.colors[item])))
        for item, spec in self.colors.items():
            if item.startswith('ls.ext.'):
                out.append('*.%s=%s' % (item[7:], color_to_sgr(spec)))
        # common archive/image globs honoring ls.archive / ls.image
        for ext in ('tar', 'gz', 'zip', 'xz', 'bz2', '7z', 'rar', 'tgz'):
            out.append('*.%s=%s' % (ext, color_to_sgr(self.colors['ls.archive'])))
        for ext in ('jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg', 'webp'):
            out.append('*.%s=%s' % (ext, color_to_sgr(self.colors['ls.image'])))
        return ':'.join(out)

    def apply_ls_colors(self):
        os.environ['LS_COLORS'] = self.ls_colors_map()
        # 1.21.210: LS_COLORS exists for the children (ls, grep), so it is
        # exported; without this the export filter hid it from them.
        _EXPORTED.add('LS_COLORS')

    def builtin_color(self, argv):
        if len(argv) < 2 or argv[1] == 'list':
            print('zeroshell colors (item: sample + value)')
            for item in sorted(self.colors):
                spec = self.colors[item]
                sgr = color_to_sgr(spec)
                print('  \x1b[%sm%-26s\x1b[0m %s' % (sgr, item, spec))
            print('custom extension colors: color set ls.ext.py 212')
            return 0
        if argv[1] == 'reset':
            self.colors = dict(COLOR_ITEMS)
            try:
                os.remove(COLOR_FILE)
            except OSError:
                pass
            self.apply_ls_colors()
            if self._restyle:
                self._restyle()
            print('colors reset to defaults')
            return 0
        if argv[1] == 'set':
            args = argv[2:]
            session_only = args[:1] == ['--session']
            if session_only:
                args = args[1:]
            if len(args) < 2:
                sys.stderr.write('zeroshell: color: usage: color set [--session] <item> <color>\n')
                return 1
            item, spec = args[0], args[1]
            if item not in COLOR_ITEMS and not re.fullmatch(r'ls\.ext\.[\w+-]+', item):
                sys.stderr.write("zeroshell: color: unknown item '%s' (see color list)\n" % item)
                return 1
            if not parse_color(spec):
                sys.stderr.write("zeroshell: color: bad color '%s' - use a name, 0-255, #rgb or #rrggbb\n" % spec)
                return 1
            self.colors[item] = spec.lower()
            if not session_only:
                self.save_colors()
            self.apply_ls_colors()
            if self._restyle:
                self._restyle()
            sgr = color_to_sgr(spec)
            print('\x1b[%sm%s\x1b[0m is now %s %s' % (
                sgr, item, spec,
                '(this session only)' if session_only else '(saved)'))
            return 0
        sys.stderr.write('zeroshell: color: usage: color list | color set <item> <color> | color reset\n')
        return 1

    def _stage_call(self, stdout_dst, err_target, fn):
        """Run in-process work for one pipeline stage with that stage's
        stdout and stderr in place, then put ours back."""
        _saved = {}
        try:
            if stdout_dst is not None:
                sys.stdout.flush()
                _saved[1] = os.dup(1)
                os.dup2(stdout_dst, 1)
            _et = err_target
            if _et is not None and not isinstance(_et, int):
                _et = _et.fileno() if hasattr(_et, 'fileno') else None
            if _et is not None:
                sys.stderr.flush()
                _saved[2] = os.dup(2)
                os.dup2(_et, 2)
            return fn()
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            for _fd, _old in _saved.items():
                os.dup2(_old, _fd)
                os.close(_old)

    def _run_enoexec_file(self, path, args=None):
        """EXEC-ENOEXEC-1: bash interprets a file with no shebang instead of
        failing, because execve answers ENOEXEC. The file's own name becomes
        the error prefix, so a bad line inside it reads `./noexec: line 1: ...`
        the way bash prints it."""
        try:
            with open(path, 'r', errors='replace') as _fh:
                _lines = _fh.read().splitlines()
        except OSError as _e:
            self.ewrite("%s%s: %s\n"
                        % (self._errprefix(), path, _e.strerror or str(_e)))
            return 126
        _prev_name = getattr(self, 'script_name', None)
        _prev_line = getattr(self, 'line_no', 0)
        _prev_depth = getattr(self, '_line_depth', 1)
        # EXEC-ENOEXEC-ARGS-1: bash runs the file as a script with the
        # arguments that were typed, so $#/$1 are the same as for a file
        # with a shebang. This used to drop them, silently.
        _prev_pos = self.positional
        self.positional = list(args or [])
        self.script_name = path
        self.line_no = 0
        # the frame this file's lines run in is one deeper than the caller
        self._line_depth = getattr(self, '_rs_depth', 0) + 1
        try:
            return self.run_script(_lines)
        finally:
            self.script_name = _prev_name
            self.line_no = _prev_line
            self._line_depth = _prev_depth
            self.positional = _prev_pos

    def _errprefix(self):
        """REDIR-ERRMSG-1: bash names the script and the line in its own
        errors. The script path as it was typed, and the physical line of the
        top-level script; `zeroshell: ` for -c and for the prompt."""
        _name = getattr(self, 'script_name', None)
        _line = getattr(self, 'line_no', 0)
        if _name and _line:
            return "%s: line %d: " % (_name, _line)
        return "zeroshell: "

    def ewrite(self, msg):
        """stderr in the user's error color when interactive on a tty.

        ERRMSG-BYPASSES-REDIR-1: this wrote through Python's sys.stderr, which
        stays bound to the fd 2 the process started with. A redirect on the
        command swaps the fd underneath it, so the shell's own message went to
        the terminal and the redirect stayed empty. Write to fd 2 itself, after
        flushing stdout, so the message follows the redirect and keeps its
        place in the order.
        """
        if self.interactive and os.isatty(2):
            msg = '\x1b[%sm%s\x1b[0m' % (color_to_sgr(self.colors.get('error', 'red')), msg)
        try:
            sys.stdout.flush()
        except Exception:
            pass
        try:
            os.write(2, msg.encode('utf-8', 'replace'))
        except OSError:
            pass

    def _redir_stderr(self, redirs):
        """Point fd 2 where this command's stderr redirect says, for one
        message. Returns a saved fd for _redir_stderr_restore, or None when the
        command carries no stderr redirect.

        ERRMSG-BYPASSES-REDIR-1: the redirect is applied to a child through
        Popen, so a message the shell itself writes for this command - a name
        that does not exist - never reached the file or the `2>&1` stream.
        """
        if not redirs:
            return None
        if redirs.get('err_to_orig_out'):
            fd = 1                     # `2>&1`: the command's stderr is fd 1
        else:
            target = self._redir_path(redirs, 'err')
            if target is None:
                return None
            try:
                fd = os.open(os.path.expanduser(str(target)),
                             os.O_WRONLY | os.O_CREAT, 0o644)
            except OSError:
                return None
        try:
            saved = os.dup(2)
        except OSError:
            if fd not in (1, None):
                os.close(fd)
            return None
        try:
            os.dup2(fd, 2)
        except OSError:
            os.close(saved)
            return None
        finally:
            if fd != 1:
                os.close(fd)
        return saved

    @staticmethod
    def _redir_stderr_restore(saved):
        if saved is None:
            return
        try:
            os.dup2(saved, 2)
        finally:
            try:
                os.close(saved)
            except OSError:
                pass

    # ----- expansion -------------------------------------------------

    # ---- shell arithmetic: tokenizer + recursive descent -----------------
    #
    # bash evaluates $(( )) and (( )) with integer arithmetic, its own
    # precedence, assignment operators, pre/post increment and number forms
    # including base#digits. Python's eval can do none of that, so the
    # expression is parsed here instead.

    _ARITH_OPS = (
        '<<=', '>>=', '**=', '++', '--', '**', '<<', '>>', '<=', '>=',
        '==', '!=', '&&', '||', '+=', '-=', '*=', '/=', '%=', '&=', '^=',
        '|=', '(', ')', '[', ']', '?', ':', ',', '=', '+', '-', '*', '/',
        '%', '<', '>', '&', '^', '|', '!', '~',
    )

    def _arith_tokens(self, expr):
        toks = []
        i = 0
        n = len(expr)
        while i < n:
            c = expr[i]
            if c in ' \t\n':
                i += 1
                continue
            if c.isdigit():
                m = re.match(r'([0-9]+)#([0-9A-Za-z@_]+)', expr[i:])
                if m:                                   # base#digits
                    base = int(m.group(1))
                    digits = m.group(2)
                    val = 0
                    for ch in digits:
                        if ch.isdigit():
                            d = int(ch)
                        elif ch.isalpha():
                            d = ord(ch.lower()) - ord('a') + 10
                        elif ch == '@':
                            d = 62
                        else:
                            d = 63
                        val = val * base + d
                    toks.append(('num', val))
                    i += len(m.group(0))
                    continue
                m = re.match(r'0[xX][0-9A-Fa-f]+', expr[i:])
                if m:
                    toks.append(('num', int(m.group(0), 16)))
                    i += len(m.group(0))
                    continue
                m = re.match(r'0[0-7]+', expr[i:])
                if m and len(m.group(0)) > 1:
                    toks.append(('num', int(m.group(0), 8)))
                    i += len(m.group(0))
                    continue
                m = re.match(r'[0-9]+', expr[i:])
                toks.append(('num', int(m.group(0))))
                i += len(m.group(0))
                continue
            if c.isalpha() or c == '_':
                m = re.match(r'[A-Za-z_]\w*', expr[i:])
                name = m.group(0)
                i += len(name)
                idx = None
                if i < n and expr[i] == '[':
                    j = expr.find(']', i)
                    if j > 0:
                        idx = expr[i + 1:j]
                        i = j + 1
                toks.append(('name', (name, idx)))
                continue
            for op in self._ARITH_OPS:
                if expr.startswith(op, i):
                    toks.append(('op', op))
                    i += len(op)
                    break
            else:
                raise ValueError("bad arithmetic token %r" % c)
        return toks

    def _arith_get(self, name, idx):
        if idx is not None:
            return int(self.lookup_var('%s[%s]' % (name, idx)) or 0)
        v = os.environ.get(name, '')
        if name in self.arrays or name in self.assoc:
            return 0
        return int(v) if v and re.fullmatch(r'[+-]?\d+', v) else 0

    def _arith_set(self, name, idx, val):
        if idx is not None:
            os.environ['%s[%s]' % (name, idx)] = str(val)
            if name in self.arrays:
                try:
                    i = int(self.expand_vars(idx))
                    arr = self.arrays[name]
                    while len(arr) <= i:
                        arr.append('')
                    arr[i] = str(val)
                except (ValueError, TypeError):
                    pass
            return
        os.environ[name] = str(val)

    def arith_eval(self, expr):
        """Evaluate a shell arithmetic expression to an int."""
        expr = str(expr)
        # $name and ${name} inside arithmetic are the variable, not a word
        expr = re.sub(r'\$\{([A-Za-z_]\w*)\}', r'\1', expr)
        expr = re.sub(r'\$([A-Za-z_]\w*)', r'\1', expr)
        toks = self._arith_tokens(expr)
        pos = [0]

        def peek():
            return toks[pos[0]] if pos[0] < len(toks) else ('eof', None)

        def take():
            t = peek()
            pos[0] += 1
            return t

        def is_op(*ops):
            t = peek()
            return t[0] == 'op' and t[1] in ops

        def primary():
            kind, val = take()
            if kind == 'num':
                return val
            if kind == 'name':
                name, idx = val
                # postfix ++/-- returns the value before the change
                cur = self._arith_get(name, idx)
                if is_op('++', '--'):
                    op = take()[1]
                    new = cur + (1 if op == '++' else -1)
                    self._arith_set(name, idx, new)
                    return cur
                return cur
            if kind == 'op' and val == '(':
                v = ternary()
                if is_op(')'):
                    take()
                return v
            if kind == 'op' and val in ('+', '-', '!', '~'):
                v = unary()
                if val == '-':
                    return -v
                if val == '!':
                    return 0 if v else 1
                if val == '~':
                    return ~v
                return v
            raise ValueError("bad arithmetic expression")

        def power():
            v = primary()
            if is_op('**'):
                take()
                return v ** unary()
            return v

        def unary():
            if is_op('+', '-', '!', '~'):
                op = take()[1]
                v = unary()
                return {'+': v, '-': -v, '!': (0 if v else 1), '~': ~v}[op]
            if is_op('++', '--'):
                op = take()[1]
                kind, val = take()
                if kind != 'name':
                    raise ValueError("++ needs a variable")
                name, idx = val
                cur = self._arith_get(name, idx) + (1 if op == '++' else -1)
                self._arith_set(name, idx, cur)
                return cur
            return power()

        def mul():
            v = unary()
            while is_op('*', '/', '%'):
                op = take()[1]
                r = unary()
                if op == '*':
                    v = v * r
                elif op == '/':
                    v = 0 if r == 0 else int(v / r) if v * r >= 0 else -int(abs(v) // abs(r))
                else:
                    v = 0 if r == 0 else (abs(v) % abs(r)) * (1 if v >= 0 else -1)
            return v

        def add():
            v = mul()
            while is_op('+', '-'):
                op = take()[1]
                r = mul()
                v = v + r if op == '+' else v - r
            return v

        def shift():
            v = add()
            while is_op('<<', '>>'):
                op = take()[1]
                r = add()
                v = v << r if op == '<<' else v >> r
            return v

        def rel():
            v = shift()
            while is_op('<', '<=', '>', '>='):
                op = take()[1]
                r = shift()
                v = int({'<': v < r, '<=': v <= r, '>': v > r, '>=': v >= r}[op])
            return v

        def eq():
            v = rel()
            while is_op('==', '!='):
                op = take()[1]
                r = rel()
                v = int((v == r) if op == '==' else (v != r))
            return v

        def band():
            v = eq()
            while is_op('&'):
                take()
                v = v & eq()
            return v

        def bxor():
            v = band()
            while is_op('^'):
                take()
                v = v ^ band()
            return v

        def bor():
            v = bxor()
            while is_op('|'):
                take()
                v = v | bxor()
            return v

        def land():
            v = bor()
            while is_op('&&'):
                take()
                r = bor()
                v = int(bool(v) and bool(r))
            return v

        def lor():
            v = land()
            while is_op('||'):
                take()
                r = land()
                v = int(bool(v) or bool(r))
            return v

        def ternary():
            cond = lor()
            if is_op('?'):
                take()
                a = ternary()
                if is_op(':'):
                    take()
                b = ternary()
                return a if cond else b
            return cond

        def assign():
            # assignment is right associative and needs a name on the left
            save = pos[0]
            if peek()[0] == 'name':
                kind, val = peek()
                name, idx = val
                pos[0] += 1
                if is_op('=', '+=', '-=', '*=', '/=', '%=', '&=', '^=', '|=',
                         '<<=', '>>=', '**='):
                    op = take()[1]
                    rhs = assign()
                    cur = self._arith_get(name, idx)
                    if op == '=':
                        new = rhs
                    elif op == '+=':
                        new = cur + rhs
                    elif op == '-=':
                        new = cur - rhs
                    elif op == '*=':
                        new = cur * rhs
                    elif op == '/=':
                        new = 0 if rhs == 0 else int(cur / rhs)
                    elif op == '%=':
                        new = 0 if rhs == 0 else cur % rhs
                    elif op == '&=':
                        new = cur & rhs
                    elif op == '^=':
                        new = cur ^ rhs
                    elif op == '|=':
                        new = cur | rhs
                    elif op == '<<=':
                        new = cur << rhs
                    elif op == '>>=':
                        new = cur >> rhs
                    else:
                        new = cur ** rhs
                    self._arith_set(name, idx, new)
                    return new
                pos[0] = save
            return ternary()

        try:
            val = assign()
            # a trailing comma is a sequence: evaluate and keep the last
            while is_op(','):
                take()
                val = assign()
            return int(val)
        except Exception:
            return 0


    def _zsh_flags(self, flags, operand):
        """zsh ${(flags)operand}: U, L, C, k, v, s<delim>, j<delim>."""
        # HELP-KEYS / HELP-VALUES: (k) the keys and (v) the values, in the
        # order the array was built - zsh does not sort them. For an indexed
        # array (k) is the subscripts, the way zsh answers.
        _kv = None
        if 'k' in flags:
            _kv = 'k'
            flags = flags.replace('k', '', 1)
        elif 'v' in flags:
            _kv = 'v'
            flags = flags.replace('v', '', 1)
        if _kv and operand in self.assoc:
            d = self.assoc[operand]
            vals = [str(x) for x in (list(d.keys()) if _kv == 'k'
                                     else list(d.values()))]
        elif _kv and operand in self.arrays:
            arr = self.arrays[operand]
            vals = ([str(i) for i in range(len(arr))] if _kv == 'k'
                    else list(arr))
        elif _kv:
            v = self.lookup_var(operand) if re.match(r'^[A-Za-z_]\w*$',
                                                     operand) else operand
            vals = [v] if v else []
        elif operand in self.arrays:
            vals = list(self.arrays[operand])
        elif operand in self.nested:
            vals = [' '.join(str(x) for x in row)
                    for row in self.nested[operand]]
        elif re.match(r'^[A-Za-z_]\w*$', operand):
            v = self.lookup_var(operand)
            vals = [v] if v else []
        else:
            vals = [operand]
        sep = ' '
        i = 0
        while i < len(flags):
            ch = flags[i]
            if ch == 'U':
                vals = [v.upper() for v in vals]
                i += 1
            elif ch == 'L':
                vals = [v.lower() for v in vals]
                i += 1
            elif ch == 'C':
                vals = [v[:1].upper() + v[1:].lower() for v in vals]
                i += 1
            elif ch in 'sj':
                rest = flags[i + 1:]
                delim, arg, used = '', '', 0
                if rest:
                    d = rest[0]
                    end = rest.find(d, 1)
                    if end > 0:
                        delim, arg, used = d, rest[1:end], end + 1
                    else:
                        delim, arg, used = d, rest[1:], len(rest)
                if ch == 's':
                    split = []
                    for v in vals:
                        split.extend(v.split(arg) if arg else list(v))
                    vals = split
                else:
                    sep = arg
                i += 1 + used
            else:
                i += 1
        return sep.join(vals)

    def lookup_var(self, name, _depth=0):
        """Returns string value for a $name / ${name} style reference."""
        if _depth < 8 and name in self.namerefs:
            return self.lookup_var(self.namerefs[name], _depth + 1)
        if name == 'LINENO':
            # BASH_SOURCE-LINENO-1 (the LINENO half): the reader already keeps
            # the line it is on for its own error messages.
            return str(getattr(self, 'line_no', 0))
        if name == '?':
            return str(self.last_status)
        if name == '$':
            return str(os.getpid())
        if name == '#':
            return str(len(self.positional))
        if name in ('@', '*'):
            return ' '.join(self.positional)
        if name == '0':
            return 'zeroshell'
        if name == '-':
            # 1.21.210: the option letters, as bash prints them. nvm.sh
            # branches on `${-#*e}` to learn whether errexit is on; with `$-`
            # unknown that test was always true, so `nvm` cleared errexit and
            # called itself again, forever, until Python ran out of stack.
            # bash's own order: a b e f h k m n p t u v x B C E H P T. The
            # order matters: `${-#*e}` strips the shortest prefix ending in
            # e, so `e` has to come before the rest ('ehB' -> 'hB', while
            # 'hBe' would strip the whole string).
            _f = ''
            _order = (('allexport', 'a'), ('errexit', 'e'), ('noglob', 'f'),
                      ('nounset', 'u'), ('xtrace', 'x'))
            for _k, _c in _order:
                if self.set_flags.get(_k):
                    _f += _c
            if self.set_flags.get('hashall', True):
                _f += 'h'
            _f += 'B'
            if self.set_flags.get('noclobber'):
                _f += 'C'
            if self.set_flags.get('pipefail'):
                _f += 'P'
            return _f
        if name.isdigit():
            idx = int(name) - 1
            return self.positional[idx] if 0 <= idx < len(self.positional) else ''
        m2 = re.fullmatch(r'([A-Za-z_]\w*)\[([^\]]*)\]\[([^\]]*)\]', name)
        if m2 and m2.group(1) in self.nested:
            try:
                return self.nested[m2.group(1)][int(m2.group(2))] \
                    [int(m2.group(3))]
            except (ValueError, IndexError):
                return ''
        m = re.fullmatch(r'([A-Za-z_]\w*)\[([^\]]*)\]', name)
        if m:
            base, key = m.group(1), m.group(2)
            if base in self.nested:
                rows = self.nested[base]
                if key in ('@', '*'):
                    return ' '.join(' '.join(r) for r in rows)
                try:
                    return ' '.join(rows[int(key)])
                except (ValueError, IndexError):
                    return ''
            if base in self.assoc:
                return self.assoc[base].get(key, '')
            if base in self.arrays:
                arr = self.arrays[base]
                if key == '@':
                    if not arr:
                        return _ARR_NO_WORDS
                    return _ARR_WORD_SEP.join(arr)
                if key == '*':
                    return ' '.join(arr)
                try:
                    _idx = int(key)
                    if self.options.get('ZSH_ARRAYS'):
                        # ZSH-2: zsh counts array subscripts from 1
                        _idx -= 1
                    return arr[_idx]
                except (ValueError, IndexError):
                    return ''
            return ''
        if name in self.arrays:
            return self.arrays[name][0] if self.arrays[name] else ''
        if name in self.nested:
            rows = self.nested[name]
            return ' '.join(rows[0]) if rows else ''
        if name in os.environ:
            return os.environ[name]
        if self.set_flags.get('nounset'):
            raise UnboundVariable(name)
        return ''

    def _param_expand(self, inner):
        """The inside of ${...}, with bash's operators.

        Handles ${name}, ${!name}, ${#@}, the default/assign/alt/error
        family with and without the colon, prefix and suffix removal,
        replacement, substring and case folding. Falls back to a plain
        lookup for anything else, so ${x[i]} keeps working.
        """
        def word(w):
            # bash expands the word part before using it
            return self.expand_vars(w) if '$' in w else w

        def value(name):
            return self.lookup_var(name)

        def is_set(name):
            # 1.21.210: a positional parameter counts as set when it exists,
            # so `${1-}` keeps its value and does not fall back to the word.
            if name.isdigit():
                _i = int(name) - 1
                return 0 <= _i < len(self.positional)
            return (name in os.environ or name in self.arrays
                    or name in self.assoc or name in self.nested
                    or name in ('?', '$', '#', '@', '*', '0', '-'))

        m = re.fullmatch(r'([A-Za-z_]\w*|\d+|[?@*$#-])(\[[^\]]*\])?', inner)
        if m:
            return value(inner)

        # ${!name}: the value of the variable named by the value
        m = re.fullmatch(r'!([A-Za-z_]\w*)', inner)
        if m:
            return value(value(m.group(1)))

        # ARR-INDEX-1: ${!a[@]} / ${!a[*]} are the array's keys. The indirect
        # case above does not match them, so they fell through to a plain
        # lookup and came out empty.
        m = re.fullmatch(r'!([A-Za-z_]\w*)\[([@*])\]', inner)
        if m:
            name = m.group(1)
            if name in self.assoc:
                return ' '.join(str(k) for k in self.assoc[name])
            return ' '.join(str(i) for i in range(len(self.arrays.get(name, []))))

        # ARR-SLICE-1 / ARR-DEFAULT-1: ${a[@]:off:len} and ${a[*]:-word}. The
        # scalar operators above only match a bare name, so an array subscript
        # made every one of them empty.
        m = re.fullmatch(
            r'([A-Za-z_]\w*)\[([@*])\]:'
            r'(?:(?P<op>[-=+?])(?P<w>.*)|(?P<off>\s*-?\d+)(?::(?P<len>\s*-?\d+))?)',
            inner, re.S)
        if m:
            name, star = m.group(1), m.group(2)
            arr = list(self.arrays.get(name, []))
            op = m.group('op')
            if op:
                set_ = name in self.arrays or name in self.assoc
                empty = (not set_) or (not arr)
                joined = (' '.join(arr) if star == '*'
                          else _ARR_WORD_SEP.join(arr))
                if op == '-':
                    return word(m.group('w')) if empty else joined
                if op == '=':
                    if empty:
                        nv = word(m.group('w'))
                        os.environ[name] = nv
                        return nv
                    return joined
                if op == '+':
                    return '' if empty else word(m.group('w'))
                return joined
            off = int(m.group('off').strip())
            if off < 0:
                off = max(len(arr) + off, 0)
            if m.group('len') is None:
                sel = arr[off:]
            else:
                ln = int(m.group('len').strip())
                sel = arr[off:off + ln] if ln >= 0 else arr[off:len(arr) + ln]
            if not sel:
                return '' if star == '*' else _ARR_NO_WORDS
            return ' '.join(sel) if star == '*' else _ARR_WORD_SEP.join(sel)

        if inner in ('#@', '#*'):
            return str(len(self.positional))

        # ${name:-word} ${name:=word} ${name:+word} ${name:?word} and the
        # no-colon forms
        m = re.fullmatch(r'([A-Za-z_]\w*|\d+|[?@*$#])(:?)([-=+?])(.*)',
                         inner, re.S)
        if m:
            name, colon, op, w = m.group(1), m.group(2), m.group(3), m.group(4)
            set_ = is_set(name)
            try:
                v = value(name)
            except UnboundVariable:
                # set -u does not fire for ${x:-d} / ${x-d} / ${x:+d}
                v, set_ = '', False
            empty = (not set_) or (colon and v == '')
            if op == '-':
                return word(w) if empty else v
            if op == '=':
                if empty:
                    nv = word(w)
                    os.environ[name] = nv
                    return nv
                return v
            if op == '+':
                return '' if empty else word(w)
            # op == '?'
            if empty:
                msg = word(w) or ('parameter null or not set' if colon
                                  else 'parameter not set')
                self.ewrite("zeroshell: %s: %s\n" % (name, msg))
                self.stop_script = True
                self.last_status = 1
            return v

        # ${name#pat} ${name##pat} ${name%pat} ${name%%pat}
        # 1.21.210: a positional parameter takes the same operators, and
        # nvm.sh writes `"${1#v}"` to strip the leading v from a version.
        m = re.fullmatch(r'([A-Za-z_]\w*|\d+|[?@*$#-])(##|#|%%|%)(.*)',
                         inner, re.S)
        if m:
            name, op, pat = m.group(1), m.group(2), m.group(3)
            v = value(name)
            pat = word(pat)
            # 1.21.216 (BASH-13): the quotes around a pattern are quoting, not
            # pattern characters; nvm writes ${P##"${DIR}"/}
            if '"' in pat:
                pat = pat.replace('"', '')
            # 1.21.216 (BASH-15): `\/` is `/`; only a glob character keeps
            # its backslash, so nvm's ${P##"${D}"\/} strips the prefix
            if '\\' in pat:
                pat = re.sub(r'\\(.)',
                             lambda m: m.group(0) if m.group(1) in '*?[]'
                             else m.group(1), pat)
            if op in ('#', '##'):
                rng = range(len(v) + 1)
                if op == '##':
                    rng = reversed(list(rng))
                for i in rng:
                    if fnmatch.fnmatchcase(v[:i], pat):
                        return v[i:]
                return v
            rng = range(len(v), -1, -1)
            if op == '%%':
                rng = range(0, len(v) + 1)
            for i in rng:
                if fnmatch.fnmatchcase(v[i:], pat):
                    return v[:i]
            return v

        # ${name/pat/rep} and ${name//pat/rep}
        m = re.fullmatch(r'([A-Za-z_]\w*)(//?)([^/]*)(?:/(.*))?', inner, re.S)
        if m:
            name, slashes, pat, rep = (m.group(1), m.group(2), m.group(3),
                                       m.group(4))
            v = value(name)
            pat = word(pat)
            rep = word(rep or '')
            if not pat:
                return v
            rx = fnmatch.translate(pat)
            rx = rx[:-2] if rx.endswith('\\Z') else rx   # drop the anchor
            if slashes == '//':
                return re.sub(rx, lambda _m: rep, v)
            return re.sub(rx, lambda _m: rep, v, count=1)

        # ${name:off} and ${name:off:len}
        m = re.fullmatch(r'([A-Za-z_]\w*):\s*(-?\d+)(?::\s*(-?\d+))?', inner)
        if m:
            name, off, ln = m.group(1), int(m.group(2)), m.group(3)
            v = value(name)
            if off < 0:
                off = max(len(v) + off, 0)
            if ln is None:
                return v[off:]
            ln = int(ln)
            if ln < 0:
                return v[off:len(v) + ln]
            return v[off:off + ln]

        # ${name,,} ${name^^} ${name,} ${name^}
        m = re.fullmatch(r'([A-Za-z_]\w*)(,,|\^\^|,|\^)', inner)
        if m:
            name, op = m.group(1), m.group(2)
            v = value(name)
            if op == ',,':
                return v.lower()
            if op == '^^':
                return v.upper()
            if op == ',':
                return v[:1].lower() + v[1:]
            return v[:1].upper() + v[1:]

        return value(inner)

    _ANSI_C = {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a', 'b': '\b',
               'f': '\f', 'v': '\v', '\\': '\\', "'": "'", '"': '"',
               'e': '\x1b', 'E': '\x1b'}

    def _ansi_c_unescape(self, body):
        """PARAM-REPL-1: the inside of $'...'; one rule with the tokenizer."""
        return _ansi_c_text(body)

    def expand_vars(self, text):
        # PARAM-REPL-1: $'...' first, so a pattern or an assignment carries the
        # real characters and not the escape text.
        text = re.sub(r"\$'((?:[^'\\]|\\.)*)'",
                      lambda m: self._ansi_c_unescape(m.group(1)), text, flags=re.S)

        # ${#arr[@]} - array length
        def arrlen(m):
            name = m.group(1)
            if name in self.assoc:
                return str(len(self.assoc[name]))
            if name in self.nested:
                return str(len(self.nested[name]))
            return str(len(self.arrays.get(name, [])))
        text = re.sub(r'\$\{#(\w+)\[[@*]\]\}', arrlen, text)

        # ${#name}: string length of a scalar (bash muscle memory)
        def scalarlen(m):
            name = m.group(1)
            if name in self.assoc:
                return str(len(self.assoc[name]))
            if name in self.nested:
                return str(len(self.nested[name]))
            if name in self.arrays:
                return str(len(self.arrays[name]))
            return str(len(self.lookup_var(name)))
        text = re.sub(r'\$\{#([A-Za-z_]\w*)\}', scalarlen, text)

        def rowlen(m):
            name, idx = m.group(1), m.group(2)
            if name in self.nested:
                try:
                    return str(len(self.nested[name][int(idx)]))
                except (ValueError, IndexError):
                    return '0'
            arr = self.arrays.get(name, [])
            try:
                return str(len(arr[int(idx)]))
            except (ValueError, IndexError):
                return '0'
        text = re.sub(r'\$\{#(\w+)\[(\d+)\]\}', rowlen, text)

        # 1.21.204: zsh parameter flags. They apply to every element of an
        # array, to a scalar, or to a literal word: (U) (L) (C) plus s<d> to
        # split and j<d> to join, left to right as zsh does.
        text = re.sub(r'\$\{\(([^)]*)\)([^{}]*)\}',
                      lambda m: self._zsh_flags(m.group(1), m.group(2).strip()),
                      text)

        # zsh $#name: array length, string length for a scalar. Bare $#
        # below keeps its bash meaning (positional-parameter count).
        def zs_len(m):
            name = m.group(1)
            if name in self.assoc:
                return str(len(self.assoc[name]))
            if name in self.nested:
                return str(len(self.nested[name]))
            if name in self.arrays:
                return str(len(self.arrays[name]))
            return str(len(self.lookup_var(name)))
        text = re.sub(r'\$#([A-Za-z_]\w*)', zs_len, text)

        prev = None
        while prev != text:
            prev = text
            text = re.sub(r'\$\(\((.+?)\)\)',
                          lambda m: str(self.arith_eval(m.group(1))), text)

        def var(m):
            name = m.group(1)
            return self.lookup_var(name)
        # variable names are [A-Za-z_]\w*; ? @ * $ # are single-char specials,
        # never part of a longer name (so $x$y is two variables, not one)
        text = self._subst_params(text)
        text = re.sub(r'\$([A-Za-z_]\w*|\d+|[?$#@*-])', var, text)
        # 1.21.221 (BASH-4): put back the dollars a `${...}` value carried.
        text = text.replace('\x02', '$')
        return text

    def _inline_paren_groups(self, line):
        """Turn `&& ( ... )` into a generated function that runs in a subshell.

        1.21.216 (BASH-16): `true && ( printf 'x\\n' )` used to run `(` as a
        command and throw the group away.
        """
        out = []
        i = 0
        n = len(line)
        while i < n:
            j = -1
            for k in (line.find('&&', i), line.find('||', i)):
                if k >= 0 and (j < 0 or k < j):
                    j = k
            if j < 0:
                out.append(line[i:])
                break
            out.append(line[i:j + 2])
            k = j + 2
            while k < n and line[k] in ' \t':
                k += 1
            if k >= n or line[k] != '(' or line.startswith('(', k + 1):
                i = j + 2
                continue
            depth = 0
            m = k
            quote = ''
            while m < n:
                ch = line[m]
                if quote:
                    if ch == '\\':
                        m += 2
                        continue
                    if ch == quote:
                        quote = ''
                elif ch in '\'"':
                    quote = ch
                elif ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        break
                m += 1
            if m >= n:
                i = j + 2
                continue
            body = line[k + 1:m]
            name = '_zs_sg_%d' % len(self.functions)
            self.functions[name] = [body]
            if not hasattr(self, 'subshell_funcs'):
                self.subshell_funcs = set()
            self.subshell_funcs.add(name)
            out.append(' ' + name)
            i = m + 1
        return ''.join(out)

    def _subst_params(self, text):
        """Expand ${...} left to right, balancing nested braces.

        1.21.216 (BASH-12): `[^{}]*` skipped the outer expansion whenever the
        pattern itself held one (`"${P##"${D}"/}"`) and expanded the inner one
        instead, so the whole thing came out literal.
        """
        out = []
        i = 0
        n = len(text)
        while i < n:
            j = text.find('${', i)
            if j < 0:
                out.append(text[i:])
                break
            out.append(text[i:j])
            k = j + 2
            depth = 1
            while k < n and depth:
                if text.startswith('${', k):
                    depth += 1
                    k += 2
                    continue
                if text[k] == '}':
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            if k >= n:
                out.append(text[j:])
                break
            # 1.21.221 (BASH-4): a dollar that arrives inside the value is
            # literal text, not a second expansion. Hold it out of the
            # `$name` pass that runs after this one.
            out.append(self._param_expand(text[j + 2:k]).replace('$', '\x02'))
            i = k + 1
        return ''.join(out)

    def _match_paren(self, s, i):
        """1.21.223 (CMDST-1): index of the ) closing the ( at s[i], quote aware, or -1."""
        depth = 0
        n = len(s)
        q = None
        while i < n:
            c = s[i]
            if q:
                if c == chr(92) and q == chr(34):
                    i += 2
                    continue
                if c == q:
                    q = None
                i += 1
                continue
            if c in (chr(34), chr(39), chr(96)):
                q = c
                i += 1
                continue
            if c == chr(92):
                i += 2
                continue
            if c == chr(40):
                depth += 1
            elif c == chr(41):
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return -1

    def _subst_scan(self, s):
        """Replace command and arithmetic substitutions, quote aware."""
        out = []
        i, n = 0, len(s)
        while i < n:
            if s.startswith(chr(36)+chr(40)+chr(40), i):
                end = s.find(chr(41)+chr(41), i)
                if end < 0:
                    out.append(s[i:])
                    break
                _inner = self._subst_scan(s[i + 3:end])
                _inner = self.expand_vars(_inner)
                out.append(str(self.arith_eval(_inner)))
                i = end + 2
                continue
            if s.startswith(chr(36)+chr(40), i):
                end = self._match_paren(s, i + 1)
                if end < 0:
                    out.append(s[i:])
                    break
                out.append(self.cmd_subst(s[i + 2:end]))
                i = end + 1
                continue
            out.append(s[i])
            i += 1
        return "".join(out)

    def _expand_dq(self, text):
        """Expand a double-quoted string in one pass (1.21.223 HEREDOC-Q-1).

        Every substitution output is replaced by an inert token before
        expand_vars runs over the text, and the outputs are put back after.
        The output is never input to expand_vars, which is what bash does;
        expanding the rewritten text instead re-expanded it, so a quoted
        here-doc body inside `$( )` had its `$HOME` expanded after the fact.
        """
        subs = []
        cur = []

        def hold(val):
            subs.append(val)
            cur.append(chr(5) + str(len(subs) - 1) + chr(5))

        i, n = 0, len(text)
        while i < n:
            if text.startswith(chr(92) + "$", i):
                cur.append(chr(1))
                i += 2
                continue
            if text.startswith("$((", i):
                end = text.find("))", i)
                if end >= 0:
                    hold(str(self.arith_eval(self._expand_dq(text[i + 3:end]))))
                    i = end + 2
                    continue
            if text.startswith("$(", i):
                end = self._match_paren(text, i + 1)
                if end >= 0:
                    hold(self.cmd_subst(text[i + 2:end]))
                    i = end + 1
                    continue
            if text[i] == chr(96):
                end = text.find(chr(96), i + 1)
                if end >= 0:
                    hold(self.cmd_subst(text[i + 1:end]))
                    i = end + 1
                    continue
            cur.append(text[i])
            i += 1
        res = self.expand_vars("".join(cur))
        for k in range(len(subs) - 1, -1, -1):
            res = res.replace(chr(5) + str(k) + chr(5), subs[k])
        return res.replace(chr(1), "$")

    def expand_text(self, s):
        """here-doc body expansion: $var ${var} $(cmd) `cmd` $((arith))."""
        prev = None
        while prev != s:
            prev = s
            s = re.sub(r'\$\(\((.+?)\)\)',
                       lambda m: str(self.arith_eval(m.group(1))), s)
        s = self._subst_scan(s)
        s = re.sub(r'`([^`]*)`', lambda m: self.cmd_subst(m.group(1)), s)
        return self.expand_vars(s)

    def cmd_subst(self, code):
        """Capture $(...) output. Builtins write to sys.stdout and external
        commands write to fd 1, so point BOTH at one temp file: fd 1 is
        dup2'd onto it and sys.stdout becomes a write-through wrapper of
        the same fd. Every write lands at the same file offset in order,
        so mixed builtin/external interleaving is preserved."""
        try:
            sys.stdout.flush()
            tmp = tempfile.TemporaryFile()
            saved = os.dup(1)
            old = sys.stdout
            os.dup2(tmp.fileno(), 1)
            sys.stdout = io.TextIOWrapper(os.fdopen(os.dup(1), 'wb',
                                                    buffering=0),
                                          encoding='utf-8', errors='replace',
                                          write_through=True)
            try:
                _cs_child = None
                try:
                    _cs_child = os.fork()
                except OSError:
                    _cs_child = None
                if _cs_child == 0:
                    # child: run the substitution; nothing it changes leaks out
                    self._enter_subshell()
                    _st = 1
                    try:
                        # 1.21.210: a command substitution may hold several
                        # lines (`X="$(\n cmd \n)"`). Running the text as one
                        # line made the leading newline a command of its own.
                        if '\n' in code.strip('\n'):
                            self.run_script(code.splitlines())
                        else:
                            self.run_line(code)
                        _st = self.exit_status if self.exit_status is not None \
                            else self.last_status
                        sys.stdout.flush()
                    except SystemExit as _e:
                        _st = _e.code if isinstance(_e.code, int) else 1
                    except BaseException:
                        _st = 1
                    self._leave_subshell(_st)
                elif _cs_child is not None:
                    _, _wst = os.waitpid(_cs_child, 0)
                    self.cmd_subst_status = _wst >> 8
                    self.last_status = _wst >> 8
                else:
                    if '\n' in code.strip('\n'):
                        self.run_script(code.splitlines())
                    else:
                        self.run_line(code)
                sys.stdout.flush()
            finally:
                os.dup2(saved, 1)
                os.close(saved)
                sys.stdout = old
            tmp.seek(0)
            out = tmp.read().decode('utf-8', 'replace')
            tmp.close()
            # 1.21.28: bash strips the trailing newlines and keeps the rest;
            # an unquoted substitution is split on IFS later, which includes
            # the newline, so `echo $x` still prints one line.
            return out.rstrip('\n')
        except Exception:
            return ''

    def _expand_chunks(self, pieces):
        """Expand a word into (text, splittable) chunks + glob/brace flags.

        splittable marks text produced by an unquoted expansion ($var,
        $(...), backticks): IFS field splitting applies to it, like bash.
        Quoted and literal chunks never split."""
        chunks = []
        do_glob = False
        do_brace = False
        for text, mode in pieces:
            if mode == 'sq':
                chunks.append((text, False))
            elif mode == 'dq':
                # 1.21.223 (HEREDOC-Q-1): one pass, literals expanded and
                # substitution output appended opaque.
                chunks.append((self._expand_dq(text), False))
            elif mode == 'cmd':
                chunks.append((self.cmd_subst(text[2:-1]), True))
            elif mode == 'psub':
                chunks.append((self.proc_subst(text), False))
            elif mode == 'fishcmd':
                # 1.21.207: fish splits the output on newlines into separate
                # arguments, so `echo (printf "x\ny")` prints two words.
                out = self.cmd_subst(text).replace('\n', ' ')
                chunks.append((out, True))
            else:
                if re.search(r'[*?[]', text) and self._valid_glob(text):
                    do_glob = True
                elif self.options.get('EXTENDED_GLOB') and re.search(
                        r'#|~|^\^', text):
                    do_glob = True
                if re.search(r'\{[^{}]*[,..][^{}]*\}', text):
                    do_brace = True
                t = self.expand_vars(text)
                # zsh =cmd expansion: =ls -> /usr/bin/ls
                if not chunks and t.startswith('=') and len(t) > 1:
                    full = shutil.which(t[1:])
                    if full:
                        t = full
                # only expansions introduce IFS characters into an
                # unquoted token; pure literal text never splits
                chunks.append((t, ('$' in text or '`' in text)))
        return chunks, do_glob, do_brace

    def _tilde_join(self, chunks):
        out = ''.join(t for t, _ in chunks)
        if out.startswith('~'):
            tm = re.match(r'^~([^/]*)(/.*)?$', out)
            if tm and tm.group(1) in self.named_dirs:
                out = self.named_dirs[tm.group(1)] + (tm.group(2) or '')
            else:
                out = os.path.expanduser(out)
        return out

    def expand_word(self, pieces):
        """-> (value, do_glob, do_brace) - single word, no field splitting
        (assignment RHS, case patterns, etc.)."""
        chunks, do_glob, do_brace = self._expand_chunks(pieces)
        val = self._tilde_join(chunks)
        return val.replace(_ARR_WORD_SEP, ' ').replace(_ARR_NO_WORDS, ''), do_glob, do_brace

    def expand_word_split(self, pieces):
        """-> (fields, do_glob, do_brace): expand + IFS field splitting of
        unquoted expansion results, exactly like bash: IFS-whitespace runs
        collapse and are ignored at the edges; each non-whitespace IFS char
        delimits a field (adjacent ones yield empty fields: a::b with IFS=:
        gives a, "", b); a trailing delimiter emits nothing; literal and
        quoted text never splits. Zero fields means the word vanishes."""
        chunks, do_glob, do_brace = self._expand_chunks(pieces)
        if not any(can for _, can in chunks):
            joined = self._tilde_join(chunks)
            # 1.21.227 (ARR-1): a wholly quoted word never reaches the field
            # splitter below, so the array word separator has to be honoured
            # here too - this early return is where `echo "${arr[@]}"` leaked
            # the marker before.
            if _ARR_WORD_SEP in joined or _ARR_NO_WORDS in joined:
                if joined.replace(_ARR_NO_WORDS, '') == '':
                    return [], do_glob, do_brace
                fields = [p.replace(_ARR_NO_WORDS, '')
                          for p in joined.split(_ARR_WORD_SEP)]
                return fields, do_glob, do_brace
            return [joined], do_glob, do_brace
        # tilde handling touches only the start of the joined word
        ifs = os.environ.get('IFS')
        if ifs is None:
            ifs = ' \t\n'
        ifs_ws = set(c for c in ifs if c in ' \t\n')
        ifs_nws = set(ifs) - ifs_ws
        fields = []
        cur = ['']
        pend = [None]   # None | 'ws' | 'nws' (uncommitted separator)

        def normal_char(c):
            if pend[0] == 'ws' and (cur[0] != '' or fields):
                fields.append(cur[0])
                cur[0] = ''
            pend[0] = None
            cur[0] = cur[0] + c

        def feed(text):
            for c in text:
                if c == _ARR_WORD_SEP:
                    fields.append(cur[0]); cur[0] = ''; pend[0] = None
                elif c == _ARR_NO_WORDS:
                    continue
                elif c in ifs_ws:
                    if pend[0] is None:
                        pend[0] = 'ws'
                elif c in ifs_nws:
                    fields.append(cur[0])
                    cur[0] = ''
                    pend[0] = 'nws'
                else:
                    normal_char(c)

        first = True
        for text, can in chunks:
            if first:
                text = self._tilde_join([(text, can)]) if text.startswith('~') \
                    else text
                first = False
            if can:
                feed(text)
            else:
                for piece_i, piece in enumerate(text.split(_ARR_WORD_SEP)):
                    if piece_i:
                        fields.append(cur[0]); cur[0] = ''
                    for c in piece:
                        if c != _ARR_NO_WORDS:
                            normal_char(c)
        if pend[0] == 'ws' and (cur[0] != '' or fields):
            fields.append(cur[0])
            cur[0] = ''
        if cur[0] != '':
            fields.append(cur[0])
        return fields, do_glob, do_brace

    def proc_subst(self, text):
        """<(cmd) -> temp file with cmd output (available now).
        >(cmd) -> temp file; cmd runs on its contents after the command."""
        inner = text[2:-1]
        fd, path = tempfile.mkstemp(prefix='zeroshell-psub-')
        if text.startswith('<('):
            # capture both sys.stdout (builtins) and the real fd 1 (externals)
            sys.stdout.flush()
            old_fd = os.dup(1)
            old_out = sys.stdout
            os.dup2(fd, 1)
            os.close(fd)
            tmp_out = io.TextIOWrapper(os.fdopen(os.dup(1), 'wb'))
            sys.stdout = tmp_out
            try:
                self.run_line(inner)
                sys.stdout.flush()
            finally:
                sys.stdout = old_out
                try:
                    tmp_out.close()
                except Exception:
                    pass
                os.dup2(old_fd, 1)
                os.close(old_fd)
            self._psub_tmps.append(path)
        else:
            os.close(fd)
            self._psub_after.append((path, inner))
        return path

    def brace_expand(self, s):
        m = re.search(r'\{([^{}]+)\}', s)
        if not m:
            return [s]
        body = m.group(1)
        vals = None
        if ',' not in body and '..' in body:
            parts = body.split('..')
            try:
                start, end = parts[0], parts[1]
                step = abs(int(parts[2])) if len(parts) > 2 else 1
                if re.fullmatch(r'-?\d+', start) and re.fullmatch(r'-?\d+', end):
                    a, b = int(start), int(end)
                    width = max(len(start.lstrip('-')), len(end.lstrip('-'))) \
                        if (start.startswith('0') or end.startswith('0')) else 0
                    rng = range(a, b + 1, step) if a <= b else range(a, b - 1, -step)
                    vals = [('%0*d' % (width, i)) if width else str(i) for i in rng]
                elif len(start) == 1 and len(end) == 1 and start.isalpha() and end.isalpha():
                    a, b = ord(start), ord(end)
                    rng = range(a, b + 1, step) if a <= b else range(a, b - 1, -step)
                    vals = [chr(i) for i in rng]
            except (ValueError, TypeError):
                vals = None
        if vals is None:
            vals = body.split(',') if ',' in body else [m.group(0)]
        out = []
        for v in vals:
            out.extend(self.brace_expand(s[:m.start()] + v + s[m.end():]))
        return out

    def glob_qualify(self, pattern):
        """zsh glob qualifiers: *(.) files, *(/) dirs, *(@) links, *(x) exec,
        *(r/w) readable/writable, size *(L+50) *(Lk-2) *(Lm1), time
        *(m-1) *(mh+2) *(mm-30), owner *(u:name:) *(u1000).
        Returns (base_pattern, filter_fn|None)."""
        m = re.match(r'^(.*)\(([^()]*)\)$', pattern)
        if not m or not re.fullmatch(r'[./@xrwLmacu:0-9+\-kmghsdwA-Za-z_]*',
                                     m.group(2)):
            return pattern, None
        spec = m.group(2)
        if not re.search(r'[./@xrwLmacu]', spec):
            return pattern, None
        checks = []
        rest = spec
        for unit, sense, num in re.findall(r'L([kmg])?([+\-]?)(\d+)', spec):
            size = int(num) * {'': 1, 'k': 1024, 'm': 1024**2,
                               'g': 1024**3}[unit]
            checks.append(('L', sense, size))
        rest = re.sub(r'L[kmg]?[+\-]?\d+', '', rest)
        for kind, unit, sense, num in re.findall(
                r'([amc])([smhdw])?([+\-]?)(\d+)', spec):
            secs = int(num) * {'s': 1, 'm': 60, 'h': 3600, '': 86400,
                               'd': 86400, 'w': 7 * 86400}[unit]
            checks.append((kind, sense, secs))
        rest = re.sub(r'[amc][smhdw]?[+\-]?\d+', '', rest)
        for name in re.findall(r'u:([^:]+):', spec):
            checks.append(('uname', None, name))
        for uid in re.findall(r'(?<!:)u(\d+)', spec):
            checks.append(('uid', None, int(uid)))
        rest = re.sub(r'u:[^:]+:|(?<!:)u\d+', '', rest)
        for flag in re.findall(r'[./@xrw]', rest):
            checks.append(flag)
        if not checks:
            return pattern, None

        def keep(p):
            try:
                st = os.lstat(p)
            except OSError:
                return False
            for c in checks:
                if c == '.' and not os.path.isfile(p):
                    return False
                if c == '/' and not os.path.isdir(p):
                    return False
                if c == '@' and not os.path.islink(p):
                    return False
                if c == 'x' and not os.access(p, os.X_OK):
                    return False
                if c == 'r' and not os.access(p, os.R_OK):
                    return False
                if c == 'w' and not os.access(p, os.W_OK):
                    return False
                if isinstance(c, tuple):
                    kind, sense, val = c
                    if kind == 'L':
                        actual = st.st_size
                        if sense == '+' and not actual > val:
                            return False
                        if sense == '-' and not actual < val:
                            return False
                        if sense == '' and not actual == val:
                            return False
                    elif kind in 'amc':
                        ts = {'a': st.st_atime, 'm': st.st_mtime,
                              'c': st.st_ctime}[kind]
                        age = time.time() - ts
                        if sense == '+' and not age > val:
                            return False
                        if sense == '-' and not age < val:
                            return False
                        if sense == '' and not abs(age - val) < 43200:
                            return False
                    elif kind == 'uid':
                        if st.st_uid != val:
                            return False
                    elif kind == 'uname':
                        import pwd
                        try:
                            if pwd.getpwuid(st.st_uid).pw_name != val:
                                return False
                        except KeyError:
                            return False
            return True
        return m.group(1), keep

    @staticmethod
    def _valid_glob(pat):
        """bash rule: an unclosed [ makes the word a literal, not a pattern."""
        i = 0
        while i < len(pat):
            if pat[i] == '[':
                j = i + 1
                if j < len(pat) and pat[j] == '!':
                    j += 1
                if j < len(pat) and pat[j] == ']':
                    j += 1
                while j < len(pat) and pat[j] != ']':
                    j += 1
                if j >= len(pat):
                    return False
                i = j
            i += 1
        return True

    def expand_argv(self, words):
        """words: list of word-token piece lists -> final argv (field
        splitting + brace + globbing)"""
        argv = []
        # 2026-12-10: inside [[ ... ]] there is no filename expansion and no
        # brace expansion - the right-hand side of == is a pattern, and bash
        # leaves it alone. Before this, `[[ abc == a* ]]` in a directory with
        # files starting with "a" expanded a* to those names and compared
        # against the first of them, so the condition came out false.
        _in_cond = bool(words) and words[0] == [('[[', 'lit')]
        # SPLIT-GLUE-1: an assignment word never field-splits, but only in
        # assignment position: before the command name, or as an argument of
        # an assignment builtin. `printf '<%s>' x=$x` with x='a b' is two
        # arguments in bash, and treating it as an assignment here kept it
        # one word.
        _assign_builtin = bool(words) and words[0] and words[0][0][0] in (
            'alias', 'declare', 'export', 'local', 'readonly', 'typeset')
        _assign_pos = True
        for pieces in words:
            # "$@" is one word per positional parameter, not one joined word.
            # "$*" stays a single word (space joined) and is handled below.
            if len(pieces) == 1 and pieces[0][0] in ('$@', '${@}'):
                argv.extend(self.positional)
                continue
            # assignment words (name=..., name[i]=...) never field-split
            _is_assign = bool(
                (_assign_pos or _assign_builtin) and pieces
                and pieces[0][1] not in ('sq', 'dq', 'cmd', 'psub')
                and re.match(r'^[A-Za-z_]\w*(\[[^\]]*\])?=', pieces[0][0]))
            if _is_assign:
                val, do_glob, do_brace = self.expand_word(pieces)
                vals0 = [val]
            else:
                _assign_pos = False
                vals0, do_glob, do_brace = self.expand_word_split(pieces)
            if _in_cond:
                do_glob = False
                do_brace = False
            for val in vals0:
                vals = self.brace_expand(val) if do_brace else [val]
                for v in vals:
                    if do_glob:
                        matches = self.do_glob(v)
                        if matches:
                            argv.extend(matches)
                            continue
                        if self.shopt.get('failglob'):
                            # SHOPT-FAILGLOB: bash makes this an error and
                            # never runs the command
                            raise GlobNoMatch(v)
                        if self.shopt.get('nullglob'):
                            continue
                    argv.append(v)
        return argv

    @staticmethod
    def _extglob_comp_re(comp):
        """One EXTENDED_GLOB path component (#/## groups) -> compiled regex."""
        out = ''
        i = 0
        while i < len(comp):
            c = comp[i]
            if c == '(':
                j = comp.find(')', i)
                tail = comp[j + 1:j + 3] if j != -1 else ''
                if j != -1 and tail.startswith('#'):
                    inner = '|'.join(
                        fnmatch.translate(p)[:-2] for p in comp[i + 1:j].split('|'))
                    out += '(?:%s)%s' % (inner, '+' if tail == '##' else '*')
                    i = j + 1 + len(tail)
                    continue
                out += re.escape(c)
                i += 1
            elif c == '#' and out:
                if comp[i + 1:i + 2] == '#':
                    out += '+'
                    i += 2
                else:
                    out += '*'
                    i += 1
            elif c == '*':
                out += '.*'
                i += 1
            elif c == '?':
                out += '.'
                i += 1
            elif c == '[':
                j = comp.find(']', i + 1)
                if j == -1:
                    out += re.escape(c)
                    i += 1
                else:
                    out += comp[i:j + 1]
                    i = j + 1
            else:
                out += re.escape(c)
                i += 1
        return re.compile(out)

    def _extglob_match(self, base):
        """EXTENDED_GLOB matching: ^comp negation, x#/x## repeats,
        pat1~pat2 exclusion. Returns sorted match list."""
        excl = None
        if '~' in base[1:]:
            base, exclpat = base.split('~', 1)
            excl = re.compile(fnmatch.translate(exclpat))
        comps = base.split('/')
        special = [c.startswith('^') or '#' in c for c in comps]
        sup = '/'.join('*' if s else c for s, c in zip(special, comps))
        recursive = '**' in sup
        cands = sorted(globmod.glob(sup, recursive=recursive))
        comp_res = []
        for s, c in zip(special, comps):
            if not s:
                comp_res.append(None)
            elif c.startswith('^'):
                comp_res.append(('neg', self._extglob_comp_re(c[1:])))
            else:
                comp_res.append(('pos', self._extglob_comp_re(c)))
        out = []
        for p in cands:
            pc = p.split('/')
            if len(pc) != len(comps):
                continue            # recursive ** with special comps: skip
            ok = True
            for ent, text in zip(comp_res, pc):
                if ent is None:
                    continue
                kind, cre = ent
                hit = cre.fullmatch(text) is not None
                if (kind == 'neg' and hit) or (kind == 'pos' and not hit):
                    ok = False
                    break
            if ok and not (excl and excl.fullmatch(p)):
                out.append(p)
        return out

    def do_glob(self, pattern):
        """Glob honoring globstar/dotglob/nocaseglob + zsh qualifiers."""
        base, qual = self.glob_qualify(pattern)
        if not self.shopt.get('globstar', True):
            base = base.replace('**', '*')
        if self.options.get('EXTENDED_GLOB') and re.search(
                r'(^|/)\^|#|[^/]~', base):
            matches = self._extglob_match(base)
            if qual:
                matches = [m for m in matches if qual(m)]
            return matches
        recursive = '**' in base
        if self.shopt.get('nocaseglob'):
            matches = self._ci_glob(base)
        else:
            matches = sorted(globmod.glob(base, recursive=recursive))
        if self.shopt.get('dotglob'):
            d, b = os.path.split(base)
            if b and not b.startswith('.') and '**' not in b:
                extra = globmod.glob(os.path.join(d or '.', '.' + b),
                                     recursive=recursive)
                matches = sorted(set(matches) | set(extra))
        if qual:
            matches = [m for m in matches if qual(m)]
        return matches

    def _ci_glob(self, base):
        """Case-insensitive glob (nocaseglob)."""
        d, b = os.path.split(base)
        d = d or '.'
        pat = re.compile(fnmatch.translate(b), re.IGNORECASE)
        try:
            names = os.listdir(d)
        except OSError:
            return []
        out = [os.path.join(d, n) for n in names if pat.match(n)]
        if '**' in base:      # recursive fallback: walk everything
            for root, dirs, files in os.walk(d):
                for n in dirs + files:
                    if pat.match(n):
                        out.append(os.path.join(root, n))
        return sorted(set(out))

    # ----- csh-style history substitution ----------------------------


    _HIST_MOD_RE = re.compile(
        r':(?:(g?)s([/:^|#])((?:\\.|(?!\2).)*)\2((?:\\.|(?!\2).)*)\2'
        r'|([htreqx&]))')

    def _hist_words(self, line):
        return line.split()

    def _hist_designator(self, line, des):
        """words of a history line by bash's designators: word 0 is the
        command, so `!:1` is the first argument."""
        w = self._hist_words(line)
        if not w:
            return None
        if des == '*':
            return ' '.join(w[1:])
        if des == '^':
            return w[1] if len(w) > 1 else ''
        if des == '$':
            return w[-1]
        m = re.match(r'^(\d+)(?:-(\d*))?(\*)?$', des)
        if not m:
            return None
        a = int(m.group(1))
        if m.group(3):
            idx = list(range(a, len(w)))
        elif m.group(2) is not None:
            b = int(m.group(2)) if m.group(2) else a
            idx = list(range(a, b + 1))
        else:
            idx = [a]
        parts = [w[k] for k in idx if 0 <= k < len(w)]
        return ' '.join(parts)

    def _hist_sub(self, text, old, new, glob):
        if not old:
            return text
        return text.replace(old, new) if glob else text.replace(old, new, 1)

    def _hist_mod(self, text, letter):
        if letter == 'h':
            return os.path.dirname(text) or '.'
        if letter == 't':
            return os.path.basename(text)
        if letter == 'r':
            return os.path.splitext(text)[0]
        if letter == 'e':
            return os.path.splitext(text)[1]
        if letter == 'q':
            return "'" + text.replace("'", "'\\''") + "'"
        if letter == 'x':
            return ' '.join("'%s'" % w.replace("'", "'\\''")
                            for w in self._hist_words(text))
        return text

    def history_expand(self, line):
        # bash expands history only in an interactive shell; a script's
        # `!` is literal text. (${!x} is the indirect expansion, not an
        # event, so the scan skips a `!` that follows `${`.)
        if not self.interactive:
            return line
        # 1.21.219 (HIST-1): bash needs `set -H` on as well. nvm.sh turns it
        # off with `set +H` when it finds an interactive shell; a shell that
        # ignores that keeps expanding the `!d` in its sed scripts.
        if not self.set_flags.get('histexpand', True):
            return line

        def event_line(ev):
            if not self.hist_list:
                return None
            if ev in ('', '!'):
                return self.hist_list[-1]
            if ev == '$':
                parts = self.hist_list[-1].split()
                return parts[-1] if parts else ''
            if ev == '^':
                parts = self.hist_list[-1].split()
                return parts[1] if len(parts) > 1 else ''
            if ev.isdigit():
                idx = int(ev) - 1
                return self.hist_list[idx] if 0 <= idx < len(self.hist_list) else None
            for h in reversed(self.hist_list):
                if h.startswith(ev):
                    return h
            return None

        out = []
        i = 0
        n = len(line)
        in_sq = False
        changed = False
        while i < n:
            c = line[i]
            if c == "'":
                in_sq = not in_sq
                out.append(c)
                i += 1
                continue
            if (not in_sq and c == '!' and i + 1 < n
                    and line[i + 1] not in ' \t='
                    and not (i >= 2 and line[i - 2:i] == '${')):
                m = re.match(r'!([!$^]|\d+|[A-Za-z_][\w./-]*)?', line[i:])
                if m:
                    ev = m.group(1) or ''
                    used = m.end()
                    rest = line[i + used:]
                    if ev == '' and not (rest.startswith('*')
                                         or rest.startswith(':')):
                        out.append(c)
                        i += 1
                        continue
                    rep = event_line(ev)
                    if rep is None:
                        sys.stderr.write("zeroshell: event not found: %s\n" % m.group(0))
                        return None
                    # 1.21.203: a word designator and modifiers can follow the
                    # event: !*, !:1, !:1-2, !$:t, !!:s/a/b/, !!:gs/a/b/
                    dm = re.match(r':?([*^$]|\d+(?:-\d*)?\*?)', rest)
                    if dm:
                        d = self._hist_designator(rep, dm.group(1))
                        if d is not None:
                            rep = d
                            used += dm.end()
                            rest = line[i + used:]
                    while True:
                        mm = self._HIST_MOD_RE.match(rest)
                        if not mm:
                            break
                        if mm.group(5):
                            rep = self._hist_mod(rep, mm.group(5))
                        else:
                            delim = mm.group(2)
                            old = mm.group(3).replace('\\' + delim, delim)
                            new = mm.group(4).replace('\\' + delim, delim)
                            rep = self._hist_sub(rep, old, new, bool(mm.group(1)))
                        used += mm.end()
                        rest = line[i + used:]
                    out.append(rep)
                    changed = True
                    i += used
                    continue
            out.append(c)
            i += 1
        line = ''.join(out)

        # ^old^new quick substitution
        m = re.match(r'^\^([^\^]+)\^([^\^]*)\^?$', line)
        if m and self.hist_list:
            prev = self.hist_list[-1]
            if m.group(1) in prev:
                line = prev.replace(m.group(1), m.group(2), 1)
                changed = True
            else:
                sys.stderr.write("zeroshell: substitution failed\n")
                return None
        if changed and self.interactive:
            print(line)
        return line

    # ----- fish-style abbreviations -----------------------------------

    def _abbr_path(self):
        """$XDG_CONFIG_HOME/zeroshell/abbr, defaulting to ~/.config/zeroshell/abbr."""
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(
            os.path.expanduser('~'), '.config')
        return os.path.join(base, 'zeroshell', 'abbr')

    def _abbr_load(self):
        """Read name<TAB>body lines. A missing file is not an error."""
        try:
            with open(self._abbr_path(), 'r', encoding='utf-8') as f:
                for ln in f:
                    ln = ln.rstrip('\n')
                    if not ln or ln.startswith('#'):
                        continue
                    # `!name` is a name the user erased. The plugin that
                    # offers it will run again on the next start, so the
                    # erase has to be remembered, not just applied once.
                    if ln.startswith('!'):
                        if ln[1:].strip():
                            self._abbr_erased.add(ln[1:].strip())
                        continue
                    if '\t' in ln:
                        k, v = ln.split('\t', 1)
                    elif '=' in ln:
                        k, v = ln.split('=', 1)
                    else:
                        continue
                    if k:
                        self.abbrs[k] = v
                        self._abbr_user.add(k)
        except (OSError, UnicodeDecodeError):
            pass

    def _abbr_save(self):
        path = self._abbr_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write('# zeroshell abbreviations: name<TAB>body\n')
                f.write('# !name is a name the user erased; it stays erased\n')
                for k in sorted(self._abbr_erased):
                    f.write('!%s\n' % k)
                # 1.21.214: only the user's own names are written. The table
                # also holds whatever the plugins added this session, and a
                # save used to write those too, which is exactly the bug the
                # owner found in 1.21.212.
                for k in sorted(self._abbr_user & set(self.abbrs)):
                    f.write('%s\t%s\n' % (k, self.abbrs[k]))
            os.replace(tmp, path)
            return True
        except OSError as e:
            sys.stderr.write('zeroshell: abbr: %s\n' % e)
            return False

    def abbr_expand(self, line):
        stripped = line.lstrip()
        if not stripped:
            return line
        first = stripped.split(None, 1)[0]
        if first in self.abbrs:
            rest = stripped[len(first):]
            line = line[:len(line) - len(stripped)] + self.abbrs[first] + rest
        return line

    # ----- parsing a line into pipelines ------------------------------

    _COMPOUND_OPENERS = frozenset(('while', 'for', 'if', 'until', 'case',
                                   'select', '{', '('))
    _COMPOUND_CLOSERS = frozenset(('done', 'fi', 'esac', '}', ')'))
    _PIPE_COMPOUND_OPENERS = frozenset(('while', 'for', 'if', 'until', 'case',
                                        'select', '{'))

    def parse_line(self, tokens):
        """Returns list of (connector, pipeline, background).
        pipeline = list of (words, redirects). connector in {';','&&','||'}.
        redirects = dict with keys in,out,err,append_out,append_err"""
        seqs = []
        connector = ';'
        pipeline = []
        words = []
        redirs = {}
        background = False
        in_cond = False   # inside [[ ... ]]: && || are operands, not connectors
        i = 0
        n = len(tokens)

        def close_simple():
            nonlocal words, redirs
            if words or redirs:
                pipeline.append((words, redirs))
            words = []
            redirs = {}

        def close_pipeline():
            nonlocal pipeline
            close_simple()
            if pipeline:
                seqs.append([connector, pipeline, False])
            pipeline = []

        while i < n:
            kind, val = tokens[i]
            # 1.21.202: a compound command that opens a pipeline stage owns
            # every token up to its closer, so `;` inside it does not split
            # the line: `echo x | while c; do B; done` is one stage.
            if kind == 'word' and not words:
                raw0 = ''.join(t for t, _ in val).strip()
                if raw0 in self._PIPE_COMPOUND_OPENERS:
                    j, depth, prev_op = i, 0, ''
                    collected = []
                    while j < n:
                        k2, v2 = tokens[j]
                        if k2 == 'word':
                            r2 = ''.join(t for t, _ in v2).strip()
                            if r2 in self._COMPOUND_OPENERS:
                                depth += 1
                            elif r2 in self._COMPOUND_CLOSERS and prev_op == ';':
                                depth -= 1
                            prev_op = ''
                            collected.append(v2)
                        else:
                            prev_op = v2
                            collected.append([(v2, 'lit')])
                        j += 1
                        if depth <= 0:
                            break
                    if depth == 0:
                        words = collected
                        i = j
                        continue
            # 1.21.220 (PIPE-SUB-1): a `( ... )` stage owns its own `;`, `&`
            # and `|`; the parens decide where it ends. Without this,
            # `( echo one; echo two ) | wc -l` split on the `;` inside the
            # parentheses and ran `( echo one` as a command, and a redirect
            # after the `)` never reached the group. Closing on paren depth
            # alone, not on a `;` before the closer, is what a subshell needs.
            if kind == 'word' and not words and ''.join(
                    t for t, _ in val).strip().startswith('('):
                j, pdepth, collected = i, 0, []
                while j < n:
                    k2, v2 = tokens[j]
                    if k2 == 'word':
                        r2 = ''.join(t for t, _ in v2).strip()
                        # 1.21.223 (PAREN-GLUE-1): the lexer hands `(echo` and
                        # `1)` as single words, so counting only tokens that
                        # are exactly `(`/`)` missed the group entirely and
                        # `1)` reached tail as an argument. Count the
                        # parentheses inside each token.
                        pdepth += r2.count('(') - r2.count(')')
                        collected.append(v2)
                    else:
                        collected.append([(v2, 'lit')])
                    j += 1
                    if pdepth == 0:
                        break
                if pdepth == 0:
                    words = collected
                    i = j
                    continue
            if kind == 'word' and not words and val == [('[[', 'lit')]:
                in_cond = True
            if in_cond:
                if kind == 'word':
                    words.append(val)
                    if val == [(']]', 'lit')]:
                        in_cond = False
                elif kind == 'op':
                    words.append([(val, 'lit')])
                i += 1
                continue
            if kind == 'op':
                if val in ('<<', '<<-'):
                    if i + 1 < n and tokens[i + 1][0] == 'word':
                        redirs['heredoc_tag'] = self.expand_word(tokens[i + 1][1])[0]
                        i += 2
                        continue
                elif val == '<<<':
                    if i + 1 < n and tokens[i + 1][0] == 'word':
                        redirs['herestring'] = self.expand_word(tokens[i + 1][1])[0]
                        redirs.setdefault('_raw', {})['herestring'] = tokens[i + 1][1]
                        i += 2
                        continue
                if val in ('2>&1', '>&2', '1>&2'):
                    if val == '2>&1':
                        # left to right: with no output redirect seen yet,
                        # stderr follows the ORIGINAL stdout, so a `> file`
                        # later on the line does not drag it along
                        if 'out' in redirs or 'append_out' in redirs:
                            redirs['err_to_out'] = True
                        else:
                            redirs['err_to_orig_out'] = True
                    else:
                        redirs['out_to_err'] = True
                    i += 1
                    continue
                if val == '>|':
                    if i + 1 < n and tokens[i + 1][0] == 'word':
                        redirs['out'] = self.expand_word(tokens[i + 1][1])[0]
                        redirs.setdefault('_raw', {})['out'] = tokens[i + 1][1]
                        redirs['clobber'] = True
                        i += 2
                        continue
                if val in ('&>', '&>>'):
                    # REDIR-AMP-1: stdout to the file, stderr follows stdout.
                    # Setting `out` and `err` to the same path would open the
                    # file twice, and the second open truncates the first.
                    if i + 1 < n and tokens[i + 1][0] == 'word':
                        target = self.expand_word(tokens[i + 1][1])[0]
                        key = 'append_out' if val == '&>>' else 'out'
                        redirs[key] = target
                        redirs['err_to_out'] = True
                        redirs.setdefault('_raw', {})[key] = tokens[i + 1][1]
                        i += 2
                        continue
                if val in ('>', '>>', '2>', '2>>', '<'):
                    if i + 1 < n and tokens[i + 1][0] == 'word':
                        target = self.expand_word(tokens[i + 1][1])[0]
                        if val == '>':
                            redirs['out'] = target
                        elif val == '>>':
                            redirs['append_out'] = target
                        elif val == '2>':
                            redirs['err'] = target
                        elif val == '2>>':
                            redirs['append_err'] = target
                        elif val == '<':
                            redirs['in'] = target
                        redirs.setdefault('_raw', {})[{
                            '>': 'out', '>>': 'append_out', '2>': 'err',
                            '2>>': 'append_err', '<': 'in'}[val]] = tokens[i + 1][1]
                        i += 2
                        continue
                elif val == '|':
                    close_simple()
                elif val in ('&&', '||', ';'):
                    close_pipeline()
                    connector = val
                elif val == '&':
                    # '&' is a separator: previous pipeline goes to background
                    close_pipeline()
                    if seqs:
                        seqs[-1][2] = True
                    connector = ';'
                    background = False
                i += 1
                continue
            words.append(val)
            i += 1
        close_pipeline()
        return seqs

    # ----- builtins ----------------------------------------------------

    def builtin_cd(self, argv):
        target = argv[1] if len(argv) > 1 else os.path.expanduser('~')
        if target == '-':
            target = os.environ.get('OLDPWD', os.path.expanduser('~'))
            print(target)
        target = os.path.expanduser(target)
        try:
            old = os.getcwd()
            if self.options.get('AUTO_PUSHD') and old != target:
                self.dir_stack.append(old)
            os.chdir(target)
            os.environ['OLDPWD'] = old
            os.environ['PWD'] = os.getcwd()
            return 0
        except OSError as e:
            sys.stderr.write("zeroshell: cd: %s\n" % (e.strerror or str(e)))
            return 1

    def builtin_pushd(self, argv):
        # DIRS-STACK-PRINT: bash prints the stack after a pushd that worked,
        # and leaves the stack untouched when the directory is no good.
        self.dir_stack.append(os.getcwd())
        rc = self.builtin_cd(argv)
        if rc != 0:
            self.dir_stack.pop()
            return rc
        self.builtin_dirs(['dirs'])
        return 0

    def builtin_popd(self, argv):
        if not self.dir_stack:
            sys.stderr.write("zeroshell: popd: directory stack empty\n")
            return 1
        rc = self.builtin_cd(['cd', self.dir_stack.pop()])
        if rc == 0:
            self.builtin_dirs(['dirs'])
        return rc

    def builtin_dirs(self, argv):
        print(' '.join([os.getcwd()] + self.dir_stack))
        return 0

    def builtin_umask(self, argv):
        """1.21.210: umask was missing entirely (`type umask` said not found)."""
        if len(argv) == 1:
            cur = os.umask(0)
            os.umask(cur)
            print('%04o' % cur)
            return 0
        if argv[1] == '-S':
            cur = os.umask(0)
            os.umask(cur)
            bits = [(cur >> s) & 7 for s in (6, 3, 0)]
            names = ('u', 'g', 'o')
            out = []
            for who, b in zip(names, bits):
                perms = (('r' if not b & 4 else '') + ('w' if not b & 2 else '')
                         + ('x' if not b & 1 else ''))
                out.append('%s=%s' % (who, perms))
            print(','.join(out))
            return 0
        try:
            os.umask(int(argv[1], 8))
        except ValueError:
            sys.stderr.write("umask: %s: octal number out of range\n" % argv[1])
            return 1
        return 0

    def builtin_times(self, argv):
        """1.21.210: times was missing entirely."""
        try:
            import resource as _res
        except ImportError:
            return 0
        rows = []
        for who in (_res.RUSAGE_SELF, _res.RUSAGE_CHILDREN):
            u = _res.getrusage(who)
            rows.append('%dm%.3fs %dm%.3fs' % (int(u.ru_utime // 60),
                                               u.ru_utime % 60,
                                               int(u.ru_stime // 60),
                                               u.ru_stime % 60))
        sys.stdout.write(rows[0] + '\n' + rows[1] + '\n')
        return 0

    def builtin_ulimit(self, argv):
        """1.21.210: ulimit was missing entirely. -n open files and -c core
        size are the two a script actually asks for."""
        try:
            import resource as _res
        except ImportError:
            return 0
        which = 'f'
        val = None
        i = 1
        while i < len(argv):
            a = argv[i]
            if a.startswith('-') and len(a) == 2:
                which = a[1]
                i += 1
                continue
            val = a
            i += 1
        res = {'n': _res.RLIMIT_NOFILE, 'c': _res.RLIMIT_CORE,
               'f': _res.RLIMIT_FSIZE, 's': _res.RLIMIT_STACK}.get(which)
        if res is None:
            sys.stderr.write("ulimit: -%s: unsupported\n" % which)
            return 1
        soft, hard = _res.getrlimit(res)
        if val is None:
            if soft == _res.RLIM_INFINITY:
                print('unlimited')
            elif which == 'f':
                print(soft // 512)
            else:
                print(soft)
            return 0
        if val == 'unlimited':
            new = _res.RLIM_INFINITY
        else:
            try:
                new = int(val)
            except ValueError:
                sys.stderr.write("ulimit: %s: invalid number\n" % val)
                return 1
            if which == 'f':
                new *= 512
        try:
            _res.setrlimit(res, (new, hard))
        except (ValueError, OSError) as e:
            sys.stderr.write("ulimit: %s\n" % e)
            return 1
        return 0

    def builtin_exec(self, argv):
        """1.21.210: exec was missing entirely. With a command it replaces the
        shell; with none it succeeds and keeps any redirects already applied."""
        if len(argv) == 1:
            return 0
        prog = argv[1]
        args = argv[1:]
        path = prog if os.sep in prog else shutil.which(prog)
        if not path:
            sys.stderr.write("zeroshell: exec: %s: not found\n" % prog)
            return 127
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        try:
            os.execve(path, args, _zs_child_env())
        except OSError as e:
            sys.stderr.write("zeroshell: exec: %s\n" % e)
            return 126

    def builtin_printf(self, argv):
        """1.21.210: printf runs in the shell. It used to exec /usr/bin/printf,
        and a single argument past Linux's 128 KiB MAX_ARG_STRLEN then failed
        with E2BIG: the shell died where bash prints the value. It is a builtin
        in every shell for this reason, and `command printf` inside a script is
        the most common command there is."""
        args = argv[1:]
        out_var = None
        # 1.21.216 (BASH-19): `--` ends the options; it is not the format
        if args and args[0] == '--':
            args = args[1:]
        if len(args) >= 2 and args[0] == '-v':
            out_var = args[1]
            args = args[2:]
        if not args:
            sys.stderr.write("printf: usage: printf format [arguments]\n")
            return 2
        fmt = args[0]
        vals = list(args[1:])
        rc = 0

        def unescape(s, do_percent=False):
            res = []
            i = 0
            n = len(s)
            while i < n:
                c = s[i]
                if c == '\\' and i + 1 < n:
                    d = s[i + 1]
                    simple = {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a',
                              'b': '\b', 'f': '\f', 'v': '\v', '\\': '\\',
                              '"': '"', "'": "'", 'e': '\x1b'}
                    if d in simple:
                        res.append(simple[d])
                        i += 2
                        continue
                    if d == '0':
                        m = re.match(r'[0-7]{1,3}', s[i + 2:])
                        if m:
                            res.append(chr(int(m.group(0), 8)))
                            i += 2 + len(m.group(0))
                            continue
                        res.append('\0')
                        i += 2
                        continue
                    if d == 'x':
                        m = re.match(r'[0-9A-Fa-f]{1,2}', s[i + 2:])
                        if m:
                            res.append(chr(int(m.group(0), 16)))
                            i += 2 + len(m.group(0))
                            continue
                    res.append(c)
                    i += 1
                    continue
                res.append(c)
                i += 1
            return ''.join(res)

        def unescape_one(s, i):
            """One backslash escape at s[i]: (text, characters consumed).

            1.21.216 (BASH-20): `\\033` is one escape, not `\\0` plus `33`.
            """
            n = len(s)
            if i + 1 >= n:
                return '\\', 1
            d = s[i + 1]
            simple = {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a',
                      'b': '\b', 'f': '\f', 'v': '\v', '\\': '\\',
                      '"': '"', "'": "'", 'e': '\x1b'}
            if d in simple:
                return simple[d], 2
            if d in '01234567':
                m = re.match(r'[0-7]{1,3}', s[i + 1:])
                return chr(int(m.group(0), 8) & 0xFF), 1 + len(m.group(0))
            if d == 'x':
                m = re.match(r'[0-9A-Fa-f]{1,2}', s[i + 2:])
                if m:
                    return chr(int(m.group(0), 16)), 2 + len(m.group(0))
            if d in 'uU':
                width = 4 if d == 'u' else 8
                m = re.match(r'[0-9A-Fa-f]{1,%d}' % width, s[i + 2:])
                if m:
                    try:
                        return chr(int(m.group(0), 16)), 2 + len(m.group(0))
                    except ValueError:
                        pass
            return '\\', 1

        def one_pass(fmt, vals):
            nonlocal rc
            out = []
            i = 0
            n = len(fmt)
            vi = 0
            while i < n:
                c = fmt[i]
                if c == '\\' and i + 1 < n:
                    piece, used = unescape_one(fmt, i)
                    out.append(piece)
                    i += used
                    continue
                if c != '%':
                    out.append(c)
                    i += 1
                    continue
                m = re.match(r'%([-+ 0#]*)(\d*)(?:\.(\d+))?'
                             r'([sdioxXucbqfeEgGF%])', fmt[i:])
                if not m:
                    out.append(c)
                    i += 1
                    continue
                flags, width, prec, conv = m.group(1), m.group(2), m.group(3), m.group(4)
                i += m.end()
                if conv == '%':
                    out.append('%')
                    continue
                if vi >= len(vals):
                    arg = ''
                else:
                    arg = vals[vi]
                    vi += 1
                if conv in 'dioxX':
                    try:
                        num = int(arg, 0) if isinstance(arg, str) else int(arg)
                    except (TypeError, ValueError):
                        sys.stderr.write("printf: %s: invalid number\n" % arg)
                        num = 0
                        rc = 1
                    if conv == 'd':
                        txt = str(num)
                    elif conv == 'i':
                        txt = str(num)
                    elif conv == 'o':
                        txt = '%o' % num
                    elif conv == 'x':
                        txt = '%x' % num
                    else:
                        txt = '%X' % num
                    if '+' in flags and num >= 0:
                        txt = '+' + txt
                elif conv in 'fFeEgG':
                    try:
                        num = float(arg)
                    except (TypeError, ValueError):
                        sys.stderr.write("printf: %s: invalid number\n" % arg)
                        num = 0.0
                        rc = 1
                    _p = 6 if prec is None else int(prec)
                    _c = {'f': 'f', 'F': 'F', 'e': 'e', 'E': 'E',
                          'g': 'g', 'G': 'G'}[conv]
                    txt = ('%.' + str(_p) + _c) % num
                elif conv == 'c':
                    txt = str(arg)[:1]
                elif conv == 'b':
                    txt = unescape(str(arg))
                elif conv == 'q':
                    # bash's %q escapes with backslashes rather than quoting
                    a = str(arg)
                    if not a:
                        txt = "''"
                    else:
                        _safe = set('abcdefghijklmnopqrstuvwxyz'
                                    'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
                                    '0123456789-_./:+,=@%^')
                        txt = ''.join(ch if ch in _safe else '\\' + ch
                                      for ch in a)
                else:
                    txt = str(arg)
                    if prec is not None:
                        txt = txt[:int(prec)]
                if width:
                    w = int(width)
                    if '-' in flags:
                        txt = txt.ljust(w)
                    elif '0' in flags and conv in 'dioxXfFeEgG':
                        txt = txt.rjust(w, '0')
                    else:
                        txt = txt.rjust(w)
                out.append(txt)
            return ''.join(out), vi

        result = ''
        if not vals:
            result = one_pass(fmt, [])[0]
        else:
            remaining = vals
            while True:
                chunk, used = one_pass(fmt, remaining)
                result += chunk
                if not used or used >= len(remaining):
                    break
                remaining = remaining[used:]
        if out_var is not None:
            os.environ[out_var] = result
            return rc
        sys.stdout.write(result)
        # 1.21.210: a builtin that writes into a pipe must flush, or the next
        # stage waits forever for output that is still in Python's buffer.
        try:
            sys.stdout.flush()
        except (BrokenPipeError, ValueError):
            pass
        return rc

    def builtin_echo(self, argv):
        args = argv[1:]
        newline = True
        interpret = False
        while args and args[0] in ('-n', '-e', '-E'):
            if args[0] == '-n':
                newline = False
            if args[0] == '-e':
                interpret = True
            args = args[1:]
        text = ' '.join(args)
        if interpret:
            text = text.encode().decode('unicode_escape')
        sys.stdout.write(text + ('\n' if newline else ''))
        # 1.21.260 PIPE-STREAM-ORDER-1: with stdout on a pipe its writes are
        # buffered and stderr's are not, so `{ echo o; echo e >&2; } 2>&1 | cat`
        # printed e first. bash keeps the order the commands wrote them.
        try:
            if not sys.stdout.isatty():
                sys.stdout.flush()
        except Exception:
            pass
        return 0

    def builtin_exit(self, argv):
        """exit [N] - end the shell with status N.

        No argument keeps the status of the last command. A non-numeric
        argument is an error that still exits, with 2. More than one
        argument is an error that does NOT exit, with 1.
        """
        args = argv[1:]
        if len(args) > 1:
            # measured: bash -c 'exit 1 2; echo after' prints the error and
            # leaves with 1, so the shell does end here
            self.ewrite("zeroshell: exit: too many arguments\n")
            self.exit_status = 1
            self.running = False
            self.last_status = 1
            return 1
        if args:
            a = args[0].strip()
            if not re.fullmatch(r'[+-]?\d+', a):
                self.ewrite("zeroshell: exit: %s: numeric argument required\n"
                            % a)
                self.exit_status = 2
            else:
                self.exit_status = int(a) & 0xFF
        else:
            self.exit_status = self.last_status & 0xFF
        self.running = False
        self.last_status = self.exit_status
        return self.exit_status

    def builtin_export(self, argv):
        # 1.21.210: `export` is what puts a name into a child's environment,
        # and `export -n` takes it back out without unsetting the variable.
        _drop = False
        for a in argv[1:]:
            if a in ('-n', '--unexport'):
                _drop = True
                continue
            if a == '-p':
                for k in sorted(_EXPORTED):
                    print("export %s=%s" % (k, os.environ.get(k, '')))
                continue
            if '=' in a:
                k, v = a.split('=', 1)
                os.environ[k] = v
                if _drop:
                    _EXPORTED.discard(k)
                else:
                    _EXPORTED.add(k)
            else:
                os.environ.setdefault(a, '')
                if _drop:
                    _EXPORTED.discard(a)
                else:
                    _EXPORTED.add(a)
        return 0

    def builtin_unset(self, argv):
        # 1.21.260 UNSET-ARRAY-INDEX-1: unset reached only os.environ, so
        # `unset arr` left the array standing and `unset arr[1]` did nothing at
        # all. bash removes one element for the indexed form (renumbering the
        # rest) and the whole name for the plain form.
        if '-f' in argv[1:]:
            for a in argv[1:]:
                if not a.startswith('-'):
                    self.functions.pop(a, None)
            return 0
        for a in argv[1:]:
            if a.startswith('-'):
                continue
            m = re.match(r'^([A-Za-z_]\w*)\[(.*)\]$', a)
            if m:
                k, idx = m.group(1), m.group(2)
                if k in self.assoc:
                    self.assoc[k].pop(self.expand_argv([idx])[0]
                                      if idx else idx, None)
                elif k in self.arrays:
                    arr = self.arrays[k]
                    try:
                        i = int(self.arith_eval(idx)) if idx else None
                    except Exception:
                        i = None
                    if i is not None:
                        if i < 0:
                            i += len(arr)
                        if 0 <= i < len(arr):
                            del arr[i]
                continue
            os.environ.pop(a, None)
            _EXPORTED.discard(a)
            self.arrays.pop(a, None)
            self.assoc.pop(a, None)
            self.nested.pop(a, None)
            self.namerefs.pop(a, None)
            if hasattr(self, 'intvars'):
                self.intvars.discard(a)
        return 0

    def builtin_alias(self, argv):
        if len(argv) == 1:
            for k, v in sorted(self.aliases.items()):
                print("alias %s='%s'" % (k, v))
            return 0
        for a in argv[1:]:
            if '=' in a:
                k, v = a.split('=', 1)
                self.aliases[k] = v
                # ABBR-SHADOWS-ALIAS-1: an abbreviation expands the first word
                # when the line runs, before this table is read, so the alias
                # would be silently dead. The precedence stays fish's; the
                # silence does not.
                if k in self.abbrs:
                    sys.stderr.write(
                        "zeroshell: '%s' is an abbreviation, so this alias will "
                        "not run. Remove it with: abbr -e %s\n" % (k, k))
            elif a in self.aliases:
                print("alias %s='%s'" % (a, self.aliases[a]))
            else:
                sys.stderr.write("zeroshell: alias: %s: not found\n" % a)
                return 1
        return 0

    def builtin_unalias(self, argv):
        # UNALIAS-NOTFOUND: bash fails on a name it does not have, so a script
        # that removes an alias it expects cannot go on believing it did.
        names = argv[1:]
        if names and names[0] == '-a':
            self.aliases.clear()
            return 0
        status = 0
        for a in names:
            if a in self.aliases:
                self.aliases.pop(a, None)
            else:
                self.ewrite('zeroshell: unalias: %s: not found\n' % a)
                status = 1
        return status

    def _abbr_add(self, name, body):
        """Add one abbreviation.

        Typed at the prompt it persists and it lifts an earlier erase. Added
        while a plugin loads it stays in this session and never reaches the
        user's file; a name the user erased is not brought back by it."""
        if self._abbr_session_only:
            if name in self._abbr_erased:
                return 0
            self.abbrs[name] = body
            return 0
        self.abbrs[name] = body
        # ABBR-SHADOWS-ALIAS-1, the other way round: the abbreviation wins at
        # the prompt, so say it now rather than let the alias look broken.
        if name in self.aliases:
            sys.stderr.write(
                "zeroshell: '%s' is an alias, and this abbreviation will run "
                "instead of it. Remove the alias with: unalias %s\n" % (name, name))
        self._abbr_user.add(name)
        self._abbr_erased.discard(name)
        return 0 if self._abbr_save() else 1

    def _abbr_erase(self, name):
        """Erase one abbreviation and remember the erase, so a plugin that
        offers it again on the next start does not bring it back."""
        self.abbrs.pop(name, None)
        self._abbr_user.discard(name)
        if self._abbr_session_only:
            return 0
        self._abbr_erased.add(name)
        return 0 if self._abbr_save() else 1

    def builtin_abbr(self, argv):
        """fish-style abbreviations, kept between sessions (FISH-3).

        abbr                       list
        abbr -a|--add NAME BODY    add (BODY may be several words)
        abbr -e|--erase NAME       remove
        abbr NAME=BODY             add the short way
        """
        args = argv[1:]
        if not args or args[0] in ('-s', '--show', '-l', '--list'):
            names = args[1:]
            if names:
                missing = [n for n in names if n not in self.abbrs]
                if missing:
                    sys.stderr.write('zeroshell: abbr: %s: no such '
                                     'abbreviation\n' % missing[0])
                    return 1
                for k in names:
                    print("abbr %s='%s'" % (k, self.abbrs[k]))
                return 0
            for k, v in sorted(self.abbrs.items()):
                print("abbr %s='%s'" % (k, v))
            return 0
        if args[0] in ('-a', '--add'):
            if len(args) < 3:
                sys.stderr.write('zeroshell: abbr: -a needs a name and a body\n')
                return 1
            return self._abbr_add(args[1], ' '.join(args[2:]))
        if args[0] in ('-e', '--erase'):
            if len(args) < 2:
                sys.stderr.write('zeroshell: abbr: -e needs a name\n')
                return 1
            return self._abbr_erase(args[1])
        if args[0] in ('-h', '--help'):
            print(self.builtin_abbr.__doc__.strip())
            return 0
        changed = False
        rc = 0
        for a in args:
            if '=' in a:
                k, v = a.split('=', 1)
                rc = self._abbr_add(k, v)
                changed = True
        if changed:
            return rc
        # `abbr NAME` with no '=' shows that one abbreviation (fish's
        # `abbr --show NAME`), so a name is never mistaken for an option.
        if all('=' not in a for a in args):
            missing = [a for a in args if a not in self.abbrs]
            if missing:
                sys.stderr.write('zeroshell: abbr: %s: no such abbreviation\n'
                                 % missing[0])
                return 1
            for a in args:
                print("abbr %s='%s'" % (a, self.abbrs[a]))
            return 0
        sys.stderr.write('zeroshell: abbr: %s: no such option\n' % args[0])
        return 1

    # ----- atuin-like history search (Ctrl+R) ---------------------------

    def _history_items(self):
        """History commands, most recent first, deduped keeping the latest.

        The history file is fish-style: command lines carry a leading '+'
        and '# ...' lines are timestamps - both are stripped here.
        """
        try:
            with open(HIST_FILE) as f:
                raw = [l.rstrip('\n') for l in f]
        except OSError:
            raw = []
        old = []
        for l in raw:
            l = l.strip()
            if not l or l.startswith('#'):
                continue
            if l.startswith('+'):
                l = l[1:].strip()
            if l:
                old.append(l)
        combined = old + self.hist_list
        seen = set()
        out = []
        for h in reversed(combined):
            if h not in seen:
                seen.add(h)
                out.append(h)
        return out

    @staticmethod
    def fuzzy_score(q, s):
        """Subsequence match score; None when q is not a subsequence of s."""
        if not q:
            return 0
        q = q.lower()
        sl = s.lower()
        pos = 0
        score = 0
        last = -2
        for ch in q:
            i = sl.find(ch, pos)
            if i < 0:
                return None
            score += (i - pos)
            if i == last + 1:
                score -= 2            # consecutive bonus
            if i == 0 or sl[i - 1] in ' /_-':
                score -= 3            # word-start bonus
            last = i
            pos = i + 1
        return score

    def _match_items(self, q, items):
        """Substring matches first (by position then length), then fuzzy
        subsequence matches by score."""
        if not q:
            return list(items)
        ql = q.lower()
        subs = []
        fuzzy = []
        for i, s in enumerate(items):
            idx = s.lower().find(ql)
            if idx >= 0:
                subs.append((idx, len(s), i, s))
                continue
            sc = self.fuzzy_score(q, s)
            if sc is not None:
                fuzzy.append((sc, i, s))
        subs.sort()
        fuzzy.sort()
        return ([t[3] for t in subs] + [t[2] for t in fuzzy])

    def fuzzy_history_pick(self, items):
        """Full-screen fuzzy history picker; returns the chosen command."""
        import curses

        def _app(stdscr):
            try:
                curses.use_default_colors()
            except curses.error:
                pass
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            q = ''
            sel = 0

            def cleanrow(text, w_):
                clean = ''.join(c if (c.isprintable() and c != '\t')
                                else ' ' for c in text)
                if len(clean) > w_ - 1:
                    clean = clean[:max(0, w_ - 4)] + '...'
                return clean

            def put(y, text, attr=0):
                h_, w_ = stdscr.getmaxyx()
                try:
                    stdscr.addnstr(y, 0, cleanrow(text, w_), w_ - 1, attr)
                    stdscr.clrtoeol()
                except curses.error:
                    pass

            while True:
                h, w = stdscr.getmaxyx()
                matches = self._match_items(q, items)
                shown = matches[:max(1, h - 4)]
                sel = max(0, min(sel, len(shown) - 1))
                stdscr.erase()
                put(0, 'zeroshell history - type to filter, arrows move, '
                    'Enter picks, ESC cancels', curses.A_BOLD)
                put(1, '> ' + q)
                put(2, '%d/%d commands' % (len(matches), len(items)),
                    curses.A_DIM)
                for row, s in enumerate(shown):
                    if row == sel:
                        try:
                            # full-width bar so no stale text survives
                            stdscr.addnstr(3 + row, 0,
                                           cleanrow(s, w).ljust(w - 1),
                                           w - 1, curses.A_REVERSE)
                        except curses.error:
                            pass
                    else:
                        put(3 + row, s)
                try:
                    stdscr.move(1, 2 + len(q))
                except curses.error:
                    pass
                stdscr.refresh()
                try:
                    k = stdscr.get_wch()
                except curses.error:
                    return None
                if k == '\x1b':
                    return None
                if k in ('\n', '\r', curses.KEY_ENTER):
                    return shown[sel] if shown else None
                if k in (curses.KEY_UP, '\x10'):
                    sel -= 1
                elif k in (curses.KEY_DOWN, '\x0e'):
                    sel += 1
                elif k in ('\x7f', '\b', curses.KEY_BACKSPACE):
                    q = q[:-1]
                elif isinstance(k, str) and k.isprintable():
                    q += k
        try:
            return curses.wrapper(_app)
        except Exception:
            return None

    # ----- dangerous command confirmation --------------------------------

    DANGER_PATTERNS = [
        (r'\brm\s+(-[\w-]*[rf][\w-]*\s+)+(/\*|/|~|~/\*)\s*$',
         'recursive delete of a critical path'),
        (r'\brm\s+(-[\w-]*[rf][\w-]*\s+)+(\.|\*)\s*$',
         'recursive delete with a wildcard'),
        (r'\bmkfs(\.\w+)?\b', 'formats a filesystem - data loss'),
        (r'\bdd\b.*\bof=/dev/', 'raw write to a device'),
        (r'>\s*/dev/sd[a-z]', 'overwrite a disk device'),
        (r':\(\)\s*\{\s*:\|:\s*&\s*\}\s*;', 'fork bomb'),
        (r'\bchmod\s+(-\w+\s+)*-R\s+(777|666|000)\s+/', 'recursive chmod on a system path'),
        (r'\bchown\s+(-\w+\s+)*-R\s+.*\s+/\s*$', 'recursive chown on /'),
        (r'\b(shred|wipefs)\b', 'secure erase'),
        (r'\b(curl|wget)\b[^|;]*\|\s*(sudo\s+)?(ba|z|fi|a)?sh\b',
         'pipes a remote script straight into a shell'),
    ]

    def danger_check(self, line):
        """Why this line is dangerous, or None. Interactive use only."""
        if not self.options.get('DANGER_CONFIRM', True):
            return None
        for rx, why in self.DANGER_PATTERNS:
            if re.search(rx, line):
                return why
        return None

    # ----- explain builtin (Arabic/English) ------------------------------

    def builtin_explain(self, argv):
        # 1.21.20: follows the interface language (lang ar|en), one language
        # at a time; -e / -a force one for this call only
        lang = 0 if self._lang() == 'ar' else 1  # 0 = Arabic, 1 = English
        args = list(argv[1:])
        if args and args[0] in ('-e', '--en', '--english'):
            lang = 1
            args = args[1:]
        elif args and args[0] in ('-a', '--ar', '--arabic'):
            lang = 0
            args = args[1:]
        if not args:
            if lang == 1:
                print('usage: explain [-e|-a] command [flags...]')
            else:
                print('استخدام:')
                print('  explain [-e|-a] COMMAND [flags...]')
            return 1

        def arline(indent, text):
            # Right-align Arabic lines to the terminal edge: RTL text is
            # anchored from its right end, so left-padding keeps every
            # Arabic line ending in one consistent column.
            # 1.21.154: wrap here, at word boundaries and in visual cells.
            # The pane used to wrap a long row itself, at a cell boundary,
            # which cut a word in half and drew the rest from the wrong
            # edge (review/zs-bidi-zoom2.png: LRI/PDI and RLM made it
            # worse). Wrapping here means the pane never has to.
            try:
                w = os.get_terminal_size().columns
            except (OSError, ValueError):
                w = 80
            avail = max(20, w - indent - 2)
            for chunk in _vwrap(_iso_latin(text), avail):
                line = ' ' * indent + chunk
                pad = w - _vwidth(line) - 1
                print(' ' * max(0, pad) + line if pad > 0 else line)

        def enline(indent, text):
            # 1.21.155: same rule as arline, left-aligned: wrap here so the
            # pane never breaks a word at a cell boundary.
            try:
                w = os.get_terminal_size().columns
            except (OSError, ValueError):
                w = 80
            for chunk in _vwrap(text, max(20, w - indent - 2)):
                print(' ' * indent + chunk)

        def say(flag, desc):
            # one language per visual line: latin token alone, Arabic on its
            # own line, so bidi can never break the layout.
            if lang == 1:
                print('  %s:' % flag)
                enline(6, desc[1])
            else:
                print('  %s' % flag)
                arline(6, desc[0])

        line = ' '.join(args)
        for seg in line.split('|'):
            seg = seg.strip()
            if not seg:
                continue
            words = seg.split()
            cmd = words[0]
            if cmd == 'sudo' and len(words) > 1:
                if lang == 1:
                    print('sudo: runs what follows as administrator')
                else:
                    print('sudo')
                    arline(2, 'ملحوظة: بيشغل اللي بعده بصلاحيات المدير')
                words = words[1:]
                cmd = words[0]
            info = self.command_desc_pair(cmd)
            if info:
                if lang == 1:
                    print('* %s: %s' % (cmd, info[1]))
                else:
                    print('* %s' % cmd)
                    arline(2, info[0])
            elif not any(w.startswith('-') for w in words[1:]):
                # 1.21.195: asking about a flag means the flag is the answer.
                # The old line said "not in the database yet" and then the next
                # line described the flag from its man page - one screen cannot
                # say both (owner, on the 1.21.194 frame).
                if lang == 1:
                    print('* %s: not in the database yet' % cmd)
                else:
                    print('* %s' % cmd)
                    arline(2, 'مش موجود في قاعدة البيانات لسه')
                print('  man %s' % cmd)
            rest = words[1:]
            sub = None
            try:
                subs = dict(self.command_subcommands(cmd, lang=lang))
            except Exception:
                subs = dict(EXPLAIN_SUB.get(cmd, {}))
            if rest and not rest[0].startswith('-') and rest[0] in subs:
                sub = rest.pop(0)
                text = subs[sub]
                if lang == 1:
                    print('  %s: %s' % (sub, text))
                else:
                    print('  %s' % sub)
                    arline(6, text)
            cmd_flags = EXPLAIN_FLAGS.get(cmd, {})
            flags = []
            for flag in rest:
                if not flag.startswith('-'):
                    continue
                flags.append(flag)
            try:
                popup = dict(self.command_options(cmd, lang=lang))
            except Exception:
                popup = {}
            if sub:
                # a subcommand carries its own options (git commit --author):
                # ask the subcommand first, then fall back to the parent
                try:
                    for k, v in self.command_options(
                            cmd, [sub], lang=lang):
                        popup.setdefault(k, v)
                except Exception:
                    pass
            # 1.21.181: expand combined short flags (-la -> -l -a) only when
            # the whole token is unknown everywhere and every letter it would
            # split into is a known flag. A single-dash long option such as
            # ImageMagick's -window is one flag, not a bundle of -w -i -n -d.
            expanded = []
            for flag in flags:
                if (flag.startswith('-') and not flag.startswith('--')
                        and len(flag) > 2
                        and flag not in cmd_flags
                        and flag not in EXPLAIN_GLOBAL_FLAGS
                        and flag not in popup):
                    parts = ['-' + ch for ch in flag[1:]]
                    if all(p in cmd_flags or p in EXPLAIN_GLOBAL_FLAGS
                           or p in popup for p in parts):
                        expanded.extend(parts)
                        continue
                expanded.append(flag)
            flags = expanded
            for flag in flags:
                desc = cmd_flags.get(flag) or EXPLAIN_GLOBAL_FLAGS.get(flag)
                if desc:
                    say(flag, desc)
                    continue
                # 1.21.21: the popup's own lookup, in explain's language -
                # curated table, the tool's man/--help text, the shipped
                # Arabic cache, and the never-bare placeholder.
                text = popup.get(flag, '')
                if not text:
                    print('  %s' % flag)
                    print('  man %s' % cmd)
                    continue
                if lang == 1:
                    print('  %s:' % flag)
                    enline(6, text)
                else:
                    print('  %s' % flag)
                    arline(6, text)
        return 0

    def _read_history_file(self):
        """Chronological history, including multi-line FileHistory entries."""
        entries = []
        parts = []
        damaged = False
        try:
            with open(HIST_FILE, 'rb') as f:
                for raw in f:
                    try:
                        line = raw.decode('utf-8').rstrip('\r\n')
                    except UnicodeDecodeError:
                        damaged = True
                        line = raw.decode('utf-8', errors='replace').rstrip('\r\n')
                    if line.startswith('+'):
                        parts.append(line[1:])
                        continue
                    if parts:
                        entries.append('\n'.join(parts))
                        parts = []
                    if line.strip() and not line.startswith('#'):
                        entries.append(line)  # old plain-line history
        except FileNotFoundError:
            pass  # a new profile has no saved history
        except OSError as e:
            self.ewrite('zeroshell: history: cannot read saved history: %s\n' % e.strerror)
            damaged = True
        else:
            if damaged:
                self.ewrite('zeroshell: history: invalid UTF-8 replaced in displayed entries\n')
        if parts:
            entries.append('\n'.join(parts))
        return entries, damaged

    def builtin_history(self, argv):
        args = argv[1:]
        if len(args) > 1 or (args and not re.fullmatch(r'[0-9]+', args[0])):
            self.ewrite('usage: history [N]\n')
            return 2
        entries, damaged = self._read_history_file()
        # PromptSession already appends accepted commands to FileHistory.
        # Only basic mode has an in-memory tail not represented in that file.
        if not getattr(self, '_prompt_writes_history', False):
            entries.extend(self.hist_list)
        start = 0
        if args:
            digits = args[0].lstrip('0') or '0'
            limit = int(digits) if len(digits) <= len(str(len(entries))) else len(entries)
            start = max(0, len(entries) - limit)
        for i, command in enumerate(entries[start:], start + 1):
            print("%5d  %s" % (i, command.replace('\n', '\n       ')))
        return int(damaged)

    def builtin_setopt(self, argv, value):
        for a in argv[1:]:
            key = a.upper()
            if key in self.options:
                self.options[key] = value
                if key == 'ZSH_ARRAYS':
                    # ENV-ZSHVERSION: the version is set only while the mode is
                    # on, so a bash installer never sees a zsh shell
                    if value:
                        os.environ['ZSH_VERSION'] = '5.9'
                    else:
                        os.environ.pop('ZSH_VERSION', None)
            else:
                sys.stderr.write("zeroshell: unknown option: %s\n" % a)
                return 1
        return 0

    def builtin_setopt_list(self, argv):
        for k, v in sorted(self.options.items()):
            print("%-20s %s" % (k, 'on' if v else 'off'))
        return 0

    def builtin_test(self, argv):
        args = argv[1:]
        if argv[0] == '[':
            if args and args[-1] == ']':
                args = args[:-1]
        if not args:
            return 1
        if len(args) == 1:
            return 0 if args[0] else 1
        if args[0] == '!':
            return 0 if self.builtin_test(['test'] + args[1:]) else 1
        if len(args) == 2:
            op, v = args
            tests = {
                '-f': os.path.isfile, '-d': os.path.isdir, '-e': os.path.exists,
                '-s': lambda p: os.path.isfile(p) and os.path.getsize(p) > 0,
                '-r': lambda p: os.access(p, os.R_OK),
                '-w': lambda p: os.access(p, os.W_OK),
                '-x': lambda p: os.access(p, os.X_OK),
                '-z': lambda s: len(s) == 0, '-n': lambda s: len(s) > 0,
            }
            if op in tests:
                try:
                    return 0 if tests[op](v) else 1
                except OSError:
                    return 1
            return 1
        if len(args) == 3:
            a, op, b = args
            if op in ('=', '=='):
                return 0 if a == b else 1
            if op == '!=':
                return 0 if a != b else 1
            num = {'-eq': lambda x, y: x == y, '-ne': lambda x, y: x != y,
                   '-lt': lambda x, y: x < y, '-le': lambda x, y: x <= y,
                   '-gt': lambda x, y: x > y, '-ge': lambda x, y: x >= y}
            if op in num:
                try:
                    return 0 if num[op](int(a), int(b)) else 1
                except (ValueError, TypeError):
                    return 2
        return 1

    def builtin_jobs(self, argv):
        self.reap_jobs()
        for i, j in enumerate(self.jobs, 1):
            state = 'stopped' if j.get('stopped') else 'running'
            print("[%d] %-8s %s" % (i, state, j['cmdline']))
        return 0

    def builtin_bg(self, argv):
        self.reap_jobs()
        if len(argv) > 2:
            self.ewrite("zeroshell: bg: usage: bg [%job]\n")
            return 1
        if len(argv) == 1:
            job = next((j for j in reversed(self.jobs) if j.get('stopped')), None)
            if job is None:
                self.ewrite("zeroshell: bg: no current stopped job\n")
                return 1
        else:
            m = re.fullmatch(r'%?([1-9][0-9]*)', argv[1])
            if not m or int(m[1]) > len(self.jobs):
                self.ewrite("zeroshell: bg: %s: no such job\n" % argv[1])
                return 1
            job = self.jobs[int(m[1]) - 1]
            if not job.get('stopped'):
                self.ewrite("zeroshell: bg: job is already running\n")
                return 1
        proc = job['popen']
        try:
            os.killpg(job.get('pgid', proc.pid), signal.SIGCONT)
        except OSError as e:
            self.ewrite("zeroshell: bg: %s\n" % e)
            return 1
        proc.returncode = None
        job['stopped'] = False
        print('[%d] %s &' % (self.jobs.index(job) + 1, job['cmdline']))
        return 0

    @staticmethod
    def _setup_background_child():
        os.setpgid(0, 0)
        for sig in (signal.SIGTSTP, signal.SIGINT, signal.SIGQUIT,
                    signal.SIGTTIN, signal.SIGTTOU):
            signal.signal(sig, signal.SIG_DFL)

    def builtin_fg(self, argv):
        self.reap_jobs()
        if not self.jobs:
            sys.stderr.write("zeroshell: fg: no current job\n")
            return 1
        idx = -1
        if len(argv) > 1:
            m = re.match(r'%?(\d+)', argv[1])
            if m:
                idx = int(m.group(1)) - 1
        try:
            job = self.jobs[idx]
        except IndexError:
            sys.stderr.write("zeroshell: fg: no such job\n")
            return 1
        print(job['cmdline'])
        pgid = job.get('pgid', job['popen'].pid)
        handed = False
        if self.interactive and sys.stdin.isatty():
            try:
                if job.get('termios') is not None:
                    termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN,
                                      job['termios'])
                os.tcsetpgrp(sys.stdin.fileno(), pgid)
                os.killpg(pgid, signal.SIGCONT)
                job['stopped'] = False
                handed = True
                while True:
                    try:
                        _, wstatus = os.waitpid(job['popen'].pid, os.WUNTRACED)
                    except KeyboardInterrupt:
                        try:
                            os.killpg(pgid, signal.SIGINT)
                        except OSError:
                            pass
                        _, wstatus = os.waitpid(job['popen'].pid, 0)
                    break
                os.tcsetpgrp(sys.stdin.fileno(), self.shell_pgid or os.getpgrp())
                if os.WIFSTOPPED(wstatus):
                    print('[%d] Stopped  %s' % (self.jobs.index(job) + 1, job['cmdline']))
                    job['stopped'] = True
                    return 148
                job['popen'].returncode = os.waitstatus_to_exitcode(wstatus)
            except OSError:
                handed = False
        if not handed:
            try:
                job['popen'].wait()
            except KeyboardInterrupt:
                pass
        self.jobs.remove(job)
        rc = job['popen'].returncode or 0
        self.last_status = 128 - rc if rc < 0 else rc
        return self.last_status

    def builtin_kill(self, argv):
        # kill %N kills a job's process group; anything else goes to /bin/kill
        sig = signal.SIGTERM
        targets = []
        for a in argv[1:]:
            if a.startswith('-') and a[1:].isdigit():
                sig = int(a[1:])
            elif a.lstrip('-').isupper() and a.startswith('-'):
                sig = getattr(signal, 'SIG' + a[1:], signal.SIGTERM)
            elif a.startswith('%') and a[1:].isdigit():
                n = int(a[1:])
                if 1 <= n <= len(self.jobs):
                    targets.append(('pgid', self.jobs[n - 1].get(
                        'pgid', self.jobs[n - 1]['popen'].pid)))
                else:
                    sys.stderr.write("zeroshell: kill: %s: no such job\n" % a)
                    return 1
            elif a.isdigit():
                targets.append(('pid', int(a)))
        if not targets:
            sys.stderr.write("zeroshell: kill: usage: kill [-SIG] %job|pid ...\n")
            return 1
        for kind, num in targets:
            try:
                if kind == 'pgid':
                    os.killpg(num, sig)
                else:
                    os.kill(num, sig)
            except OSError as e:
                sys.stderr.write("zeroshell: kill: (%d): %s\n" % (num, e.strerror))
                return 1
        return 0

    def builtin_wait(self, argv):
        for j in list(self.jobs):
            try:
                j['popen'].wait()
            except KeyboardInterrupt:
                pass
            self.jobs.remove(j)
        return 0

    def builtin_theme(self, argv):
        if len(argv) > 1:
            if argv[1] not in ('default', 'classic', 'fish', 'minimal'):
                sys.stderr.write("zeroshell: theme: unknown theme '%s' "
                                 "(available: default, classic, fish, minimal)\n" % argv[1])
                if argv[1].startswith('sym'):
                    sys.stderr.write('zeroshell: the prompt symbol is changed '
                                     'with: prompt symbol <char>\n')
                return 1
            self.theme = argv[1]
            self.save_config()
        print("theme: %s (available: default, classic, fish, minimal)" % self.theme)
        return 0

    def builtin_help(self, argv):
        if len(argv) >= 2:
            topic = argv[1].lower()
            topic = BUILTIN_HELP_TOPIC.get(topic, topic)
            text = HELP_TOPICS_EN.get(topic)
            if text:
                print(text)
                return 0
            # 1.21.260 HELP-UNKNOWN-STATUS-1: a topic that does not exist fails,
            # the way bash's help does, so a script can test for it.
            print("zeroshell: no help topic '%s'" % argv[1])
            print('topics: ' + '  '.join(sorted(HELP_TOPICS_EN)))
            print("or type 'help' for the full overview")
            return 1
        print(HELP_TEXT)
        return 0

    def builtin_help_ar(self, argv):
        if len(argv) >= 2:
            key = argv[1]
            mapped = BUILTIN_HELP_TOPIC.get(key.lower())
            text = (HELP_TOPICS_AR.get(key) or HELP_TOPICS_AR.get(key.lower())
                    or (HELP_TOPICS_AR.get(mapped) if mapped else None))
            if text:
                _ar_out(text)
            else:
                _ar_out('مفيش موضوع مساعدة بالاسم ده: ' + key
                        + '\nالمواضيع المتاحة: '
                        + '، '.join(sorted(HELP_TOPICS_AR_ORDER))
                        + '\nأو اكتب: مساعدة   للشرح الكامل')
            return 0
        _ar_out(HELP_TEXT_AR)
        return 0

    def builtin_source(self, argv):
        if len(argv) < 2:
            return 1
        path = os.path.expanduser(argv[1])
        old_pos = self.positional
        self.positional = argv[2:]
        # RETURN-IN-SOURCE-1: a `return` in a sourced file leaves that file
        # and keeps its status, the way bash does. Before this the call was an
        # error and the file carried on past it, so nvm.sh's own guard
        # (`nvm: unable to detect $NVM_DIR` then `return 1`) did not stop the
        # file and the rest of it ran with no arguments.
        self.sourcing = getattr(self, 'sourcing', 0) + 1
        # BASH_SOURCE-LINENO-1: bash tells a sourced file where it is.
        # nvm.sh derives NVM_DIR from `${BASH_SOURCE-}`, and with it empty the
        # shell took nvm's own "unable to detect $NVM_DIR" branch.
        _bs_old = os.environ.get('BASH_SOURCE')
        _bs_arr = self.arrays.get('BASH_SOURCE')
        os.environ['BASH_SOURCE'] = path
        self.arrays['BASH_SOURCE'] = [path]
        _bs_nest = self.nested.get('BASH_SOURCE')
        self.nested['BASH_SOURCE'] = [path]
        st = 0
        try:
            with open(path) as f:
                try:
                    self.run_script(f.read().splitlines())
                except ReturnFunction as _ret:
                    st = _ret.status
                    self.last_status = st
        except OSError as e:
            sys.stderr.write("zeroshell: source: %s\n" % e)
            self.positional = old_pos
            self.sourcing -= 1
            return 1
        finally:
            self.sourcing -= 1
            if _bs_old is None:
                os.environ.pop('BASH_SOURCE', None)
            else:
                os.environ['BASH_SOURCE'] = _bs_old
            if _bs_arr is None:
                self.arrays.pop('BASH_SOURCE', None)
            else:
                self.arrays['BASH_SOURCE'] = _bs_arr
            if _bs_nest is None:
                self.nested.pop('BASH_SOURCE', None)
            else:
                self.nested['BASH_SOURCE'] = _bs_nest
        self.positional = old_pos
        return st

    # ----- plugins ---------------------------------------------------

    def plugin_dirs(self):
        # 1.21.15: a copy of the shell run from anywhere finds a plugin that
        # sits beside it, not only the two fixed install directories.
        dirs = [USER_PLUGIN_DIR, SYS_PLUGIN_DIR]
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            for d in (os.path.join(here, "plugins"), here):
                if d not in dirs:
                    dirs.append(d)
        except Exception:
            pass
        return dirs

    def plugin_files(self):
        """name -> path across all plugin dirs (user dir wins)."""
        found = {}
        for d in reversed(self.plugin_dirs()):
            try:
                for f in sorted(os.listdir(d)):
                    if f.endswith(('.zsh', '.zeroshell', '.sh')):
                        found[os.path.splitext(f)[0]] = os.path.join(d, f)
            except OSError:
                continue
        return found

    def enabled_plugins(self):
        try:
            with open(zs_read_path(ENABLED_FILE, 'enabled_plugins')) as f:
                return [l.strip() for l in f if l.strip() and not l.startswith('#')]
        except OSError:
            return []

    def save_enabled(self, names):
        try:
            os.makedirs(CONF_DIR, exist_ok=True)
            with open(zs_write_path(ENABLED_FILE, 'enabled_plugins'), 'w') as f:
                f.write('\n'.join(names) + ('\n' if names else ''))
        except OSError as e:
            sys.stderr.write("zeroshell: plugin: %s\n" % e)

    def plugin_meta(self, path):
        meta = {'name': os.path.splitext(os.path.basename(path))[0],
                'description': '', 'version': ''}
        try:
            with open(path) as f:
                for line in f:
                    m = re.match(r'#\s*(name|description|version)\s*:\s*(.+)', line)
                    if m:
                        meta[m.group(1)] = m.group(2).strip()
                    if not line.startswith('#'):
                        break
        except OSError:
            pass
        return meta

    def load_plugins(self):
        files = self.plugin_files()
        for name in self.enabled_plugins():
            path = files.get(name)
            if not path:
                continue
            try:
                with open(path) as f:
                    _was = self._abbr_session_only
                    self._abbr_session_only = True
                    try:
                        self.run_script(f.read().splitlines())
                    finally:
                        self._abbr_session_only = _was
            except OSError:
                pass

    def builtin_plugin(self, argv):
        args = argv[1:]
        files = self.plugin_files()
        enabled = self.enabled_plugins()
        if not args or args[0] == 'list':
            print("plugins (dir: %s , system: %s)" % (USER_PLUGIN_DIR, SYS_PLUGIN_DIR))
            for name, path in sorted(files.items()):
                meta = self.plugin_meta(path)
                state = 'enabled ' if name in enabled else 'disabled'
                desc = (' - ' + meta['description']) if meta['description'] else ''
                print("  %-16s [%s]%s" % (name, state, desc))
            return 0
        cmd = args[0]
        if cmd == 'info' and len(args) > 1:
            path = files.get(args[1])
            if not path:
                sys.stderr.write("zeroshell: plugin: not found: %s\n" % args[1])
                return 1
            meta = self.plugin_meta(path)
            print("name: %s\nversion: %s\ndescription: %s\npath: %s\nstate: %s"
                  % (meta['name'], meta['version'] or '-', meta['description'] or '-',
                     path, 'enabled' if args[1] in enabled else 'disabled'))
            return 0
        if cmd == 'enable' and len(args) > 1:
            if args[1] not in files:
                sys.stderr.write("zeroshell: plugin: not found: %s\n" % args[1])
                return 1
            if args[1] not in enabled:
                enabled.append(args[1])
                self.save_enabled(enabled)
            try:
                with open(files[args[1]]) as f:
                    _was = self._abbr_session_only
                    self._abbr_session_only = True
                    try:
                        self.run_script(f.read().splitlines())
                    finally:
                        self._abbr_session_only = _was
            except OSError:
                pass
            print("zeroshell: plugin enabled: %s" % args[1])
            return 0
        if cmd == 'disable' and len(args) > 1:
            if args[1] in enabled:
                enabled.remove(args[1])
                self.save_enabled(enabled)
            print("zeroshell: plugin disabled: %s (takes full effect after restart)" % args[1])
            return 0
        if cmd == 'install' and len(args) > 1:
            src = os.path.expanduser(args[1])
            if not os.path.isfile(src):
                sys.stderr.write("zeroshell: plugin: no such file: %s\n" % src)
                return 1
            try:
                os.makedirs(USER_PLUGIN_DIR, exist_ok=True)
                dst = os.path.join(USER_PLUGIN_DIR, os.path.basename(src))
                shutil.copyfile(src, dst)
                print("zeroshell: plugin installed: %s (enable with: plugin enable %s)"
                      % (dst, os.path.splitext(os.path.basename(src))[0]))
                return 0
            except OSError as e:
                sys.stderr.write("zeroshell: plugin: %s\n" % e)
                return 1
        if cmd == 'remove' and len(args) > 1:
            name = args[1]
            path = files.get(name)
            if not path:
                sys.stderr.write("zeroshell: plugin: not found: %s\n" % name)
                return 1
            if path.startswith(SYS_PLUGIN_DIR):
                sys.stderr.write("zeroshell: plugin: %s is bundled; disable it instead of removing\n" % name)
                return 1
            if name in enabled:
                enabled.remove(name)
                self.save_enabled(enabled)
            try:
                os.remove(path)
                print("zeroshell: plugin removed: %s" % name)
                return 0
            except OSError as e:
                sys.stderr.write("zeroshell: plugin: %s\n" % e)
                return 1
        sys.stderr.write("usage: plugin list | info NAME | enable NAME | disable NAME | install FILE | remove NAME\n")
        return 1

    def builtin_eval(self, argv):
        """eval: join the arguments and run them as shell input."""
        text = ' '.join(argv[1:])
        if not text.strip():
            return 0
        self.run_script([text])
        return self.last_status

    def builtin_readonly(self, argv):
        """readonly [name[=value]]: a variable later assignment may not
        change. bash fails the assignment with status 1."""
        for a in argv[1:]:
            if a.startswith('-'):
                continue
            if '=' in a:
                k, v = a.split('=', 1)
                os.environ[k] = v
                self.readonly.add(k)
            elif a:
                os.environ.setdefault(a, '')
                self.readonly.add(a)
        return 0

    def builtin_shift(self, argv):
        """shift [n]: drop the first n positional parameters."""
        n = 1
        if len(argv) > 1:
            try:
                n = int(argv[1])
            except ValueError:
                self.ewrite("zeroshell: shift: %s: numeric argument required\n"
                            % argv[1])
                return 1
        if n < 0 or n > len(self.positional):
            return 1
        del self.positional[:n]
        return 0

    def builtin_return(self, argv):
        """return [n]: leave the current function with status n."""
        st = self.last_status
        if len(argv) > 1:
            try:
                st = int(argv[1]) & 0xFF
            except ValueError:
                self.ewrite("zeroshell: return: %s: numeric argument required\n"
                            % argv[1])
                st = 2
        if not getattr(self, 'func_depth', 0) and not getattr(self, 'sourcing', 0):
            self.ewrite("zeroshell: return: can only `return' from a function "
                        "or sourced script\n")
            # bash answers 2 here, not 1: `( return 9 ); echo $?` prints 2.
            return 2
        raise ReturnFunction(st)

    def builtin_command(self, argv):
        """command -v NAME / command -V NAME: how the shell would find NAME.
        command NAME ...: run NAME skipping functions and aliases."""
        args = argv[1:]
        if args and args[0] in ('-v', '-V'):
            verbose = args[0] == '-V'
            st = 0
            for name in args[1:]:
                if name in self.builtins() or name in self.functions:
                    print(name)
                elif name in self.aliases and not verbose:
                    print("alias %s='%s'" % (name, self.aliases[name]))
                else:
                    path = shutil.which(name)
                    if path:
                        print(path)
                    else:
                        st = 1
            return st
        if args and args[0] == '-p':
            # command -p NAME: run NAME with the default PATH
            rest = args[1:]
            if not rest:
                return 0
            return self.run_simple(rest, {})
        if not args:
            return 0
        return self.run_simple(args, {})

    _TYPE_KEYWORDS = frozenset((
        'if', 'then', 'else', 'elif', 'fi', 'for', 'while', 'until', 'do',
        'done', 'case', 'esac', 'function', 'select', 'in', 'time', '{',
        '}', '!', '[[', ']]'))

    def builtin_type(self, argv):
        # 1.21.219 (BASH-11): bash's flags. Before this, `-a` and `-t` were
        # read as names: `type -a nvm_ls` printed `type: -a: not found` and
        # then answered as if the flag had never been given.
        all_flag = t_flag = p_flag = big_p = f_flag = False
        names = []
        for a in argv[1:]:
            if a.startswith('-') and len(a) > 1 and a != '-':
                for ch in a[1:]:
                    if ch == 'a':
                        all_flag = True
                    elif ch == 't':
                        t_flag = True
                    elif ch == 'p':
                        p_flag = True
                    elif ch == 'P':
                        big_p = True
                    elif ch in ('v', 'a'):
                        # WHENCE-V: the verbose form both shells accept; the
                        # default output here is already the verbose one.
                        pass
                    elif ch == 'f':
                        f_flag = True
                    else:
                        sys.stderr.write(
                            "zeroshell: type: %s: invalid option\n" % a)
                        return 2
            else:
                names.append(a)
        status = 0

        def kinds(name):
            """the shell kinds a name has, then every file it names on PATH"""
            out = []
            if not f_flag:
                if name in self.aliases:
                    out.append('alias')
                if name in self._TYPE_KEYWORDS:
                    out.append('keyword')
                if name in self.functions:
                    out.append('function')
                if name in self.builtins():
                    out.append('builtin')
            paths = []
            for d in os.environ.get('PATH', '').split(os.pathsep):
                if not d:
                    continue
                p = os.path.join(d, name)
                if os.path.isfile(p) and os.access(p, os.X_OK):
                    # 1.21.260 TYPE-A-WORDING-1: the same path string twice is
                    # one line. bash still lists /usr/bin/echo and /bin/echo
                    # separately when PATH has both, so this is not realpath.
                    if p not in paths:
                        paths.append(p)
            return out, paths

        def say(name, kind):
            if kind == 'alias':
                print("%s is an alias for %s" % (name, self.aliases[name]))
            elif kind == 'keyword':
                print("%s is a shell keyword" % name)
            elif kind == 'function':
                # 1.21.225 (CORPUS-1): bash says "nvm is a function"; a script that
                # greps `type` output sees the difference.
                print("%s is a function" % name)
                # TYPE-1: bash prints the definition after that first line. The
                # body is already in self.functions; print it the way bash
                # formats it, one indent level of four spaces under the brace.
                _body = self.functions.get(name) or []
                _lines = []
                for _raw in _body:
                    _lines.extend(str(_raw).splitlines())
                while _lines and not _lines[0].strip():
                    _lines.pop(0)
                while _lines and not _lines[-1].strip():
                    _lines.pop()
                _ind = min((len(_l) - len(_l.lstrip()) for _l in _lines if _l.strip()),
                           default=0)
                # bash prints one statement per line and ends every statement
                # but the last with a semicolon, so a one-line body comes out
                # as several lines and a body written without semicolons comes
                # out with them. Split on ; outside quotes to match.
                _stmts = []
                for _l in _lines:
                    _cur = ''
                    _q = None
                    for _ch in _l[_ind:].rstrip():
                        if _q:
                            _cur += _ch
                            if _ch == _q:
                                _q = None
                        elif _ch in ('"', "'"):
                            _q = _ch
                            _cur += _ch
                        elif _ch == ';':
                            if _cur.strip():
                                _stmts.append(_cur.strip())
                            _cur = ''
                        else:
                            _cur += _ch
                    if _cur.strip():
                        _stmts.append(_cur.strip())
                print("%s () " % name)
                print("{ ")
                _out = self._type_body_lines(_stmts)
                for _i, (_ind, _txt, _nosemi) in enumerate(_out):
                    _tail = '' if (_nosemi or _i + 1 == len(_out)) else ';'
                    print("    " * (_ind + 1) + _txt + _tail)
                print("}")
            else:
                # 1.21.260 TYPE-A-WORDING-1: bash and zsh both say "shell
                # builtin", and a script greps for that phrase.
                print("%s is a shell builtin" % name)

        for name in names:
            words, paths = kinds(name)
            if t_flag:
                if words:
                    print(words[0])
                elif paths:
                    print('file')
                else:
                    status = 1
                continue
            if p_flag or big_p:
                if paths:
                    print(paths[0])
                else:
                    status = 1
                continue
            if all_flag:
                shown = False
                for k in words:
                    say(name, k)
                    shown = True
                for p in paths:
                    print("%s is %s" % (name, p))
                    shown = True
                if not shown:
                    sys.stderr.write("zeroshell: type: %s: not found\n" % name)
                    status = 1
                continue
            if words:
                say(name, words[0])
            elif paths:
                print("%s is %s" % (name, paths[0]))
            else:
                sys.stderr.write("zeroshell: type: %s: not found\n" % name)
                status = 1
        return status

    # ----- v1.1 builtins: [[ ]], set, trap, getopts, declare, local ----------

    def builtin_cond(self, argv):
        args = argv[1:]
        if args and args[-1] == ']]':
            args = args[:-1]
        return 0 if self.eval_cond(args) else 1

    def eval_cond(self, args):
        def split_top(a, op):
            parts, cur = [], []
            for x in a:
                if x == op:
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(x)
            parts.append(cur)
            return parts
        for grp in split_top(args, '||'):
            if all(self._cond_atom(p) for p in split_top(grp, '&&') if p):
                return True
        return False

    def _cond_atom(self, args):
        if not args:
            return False
        if args[0] == '!':
            return not self._cond_atom(args[1:])
        if args[0] == '(' and args[-1] == ')':
            return self.eval_cond(args[1:-1])
        if len(args) == 1:
            return bool(args[0])
        if len(args) == 2:
            op, v = args
            unary = {
                '-f': os.path.isfile, '-d': os.path.isdir, '-e': os.path.exists,
                '-s': lambda p: os.path.isfile(p) and os.path.getsize(p) > 0,
                '-r': lambda p: os.access(p, os.R_OK),
                '-w': lambda p: os.access(p, os.W_OK),
                '-x': lambda p: os.access(p, os.X_OK),
                '-z': lambda s: not s, '-n': lambda s: bool(s),
                '-v': lambda n: n in os.environ,
            }
            if op in unary:
                try:
                    return bool(unary[op](v))
                except OSError:
                    return False
            return False
        if len(args) == 3:
            a, op, b = args
            if op in ('==', '='):
                return self._pat_eq(a, b)
            if op == '!=':
                return not self._pat_eq(a, b)
            if op == '=~':
                try:
                    return re.search(b, a) is not None
                except re.error:
                    return False
            if op == '<':
                return a < b
            if op == '>':
                return a > b
            num = {'-eq': lambda x, y: x == y, '-ne': lambda x, y: x != y,
                   '-lt': lambda x, y: x < y, '-le': lambda x, y: x <= y,
                   '-gt': lambda x, y: x > y, '-ge': lambda x, y: x >= y}
            if op in num:
                try:
                    return num[op](int(a), int(b))
                except (ValueError, TypeError):
                    return False
        return False

    def _flush_out(self):
        """Flush buffered builtin output before a child writes to the fd.

        1.21.25: `echo one; /bin/echo two; echo three` printed two, one, three
        because the builtin's bytes sat in Python's buffer while the child
        wrote straight to the descriptor. The reader typed one first, so one
        goes first.
        """
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.flush()
            except Exception:
                pass

    def noclobber_refuses(self, path):
        """set -o noclobber: a truncating > may not replace an existing file.

        bash refuses an existing regular file (a symlink to one included) and
        allows character devices such as /dev/null. The message and status are
        bash's; the command itself does not run.
        """
        if not self.set_flags.get('noclobber'):
            return False
        if os.path.isfile(path):
            sys.stderr.write('zeroshell: %s: cannot overwrite existing file\n'
                             % path)
            self.last_status = 1
            return True
        return False

    def _set_o(self, name, on):
        """Set one set -o flag by its bash name; vi/emacs move the editor."""
        self.set_flags[name] = bool(on)
        if name in ('vi', 'emacs'):
            self.set_edit_mode('vi' if (name == 'vi') == bool(on) else 'emacs')

    def _hash_note(self, name):
        """bash's hash table: remember where an external command was found."""
        if not self.set_flags.get('hashall') or not name or os.sep in name:
            return
        ent = self.cmd_hash.get(name)
        if ent is None:
            pth = shutil.which(name)
            if pth is None:
                return
            self.cmd_hash[name] = [pth, 1]
        else:
            ent[1] += 1

    def builtin_set(self, argv):
        args = argv[1:]
        # FISH-SET-E-1: `set -e NAME` and `set -u NAME` are the fish forms and
        # mean "remove the variable". The line-level handler reads them that
        # way when the line starts with `set`, but a `set` in the middle of a
        # line arrives here, where `-e` became bash's errexit and NAME became a
        # positional parameter - so the same command did two different things
        # depending on where it sat on the line. Read them the same way here.
        if (len(args) == 2 and args[0] in ('-e', '-u')
                and re.fullmatch(r'[A-Za-z_]\w*', args[1])):
            name = args[1]
            os.environ.pop(name, None)
            _EXPORTED.discard(name)
            self.arrays.pop(name, None)
            self.assoc.pop(name, None)
            self.nested.pop(name, None)
            self.universal.pop(name, None)
            self._save_universal()
            return 0
        # SET-FORM-POSITION-1: the csh form `set name = value` is read by the
        # line-level handler when it starts the line, and arrived here as
        # `set name = value` - three words that look like bash positional
        # parameters - when it sat after a `;`. Read it the same way here.
        if (len(args) >= 3 and args[1] == '='
                and re.fullmatch(r'[A-Za-z_]\w*', args[0])):
            os.environ[args[0]] = ' '.join(args[2:])
            return 0
        if not args:
            # bare `set` keeps 1.21.22's reusable listing (bash's `set +o`)
            for name in SET_O_NAMES:
                print('set %so %s' % ('-' if self.set_flags.get(name) else '+', name))
            return 0
        if len(args) == 1 and args[0] in ('-o', '+o'):
            if args[0] == '+o':
                for name in SET_O_NAMES:
                    print('set %so %s' % ('-' if self.set_flags.get(name) else '+', name))
                return 0
            # 1.21.23: bash's table - 27 names, name padded to 15, then a tab
            for name in SET_O_NAMES:
                print('%-15s\t%s' % (name, 'on' if self.set_flags.get(name) else 'off'))
            return 0
        i = 0
        while i < len(args):
            a = args[i]
            if a == '--' or (a and a[0] not in '-+'):
                # bash: set -- a b c / set a b c assign the positional params
                rest = args[i + 1:] if a == '--' else args[i:]
                self.positional = rest
                return 0
            sign = a[0] == '-'
            body = a[1:]
            if body == '':
                # bash: `set -` turns off -v and -x
                self._set_o('verbose', False)
                self._set_o('xtrace', False)
                i += 1
                continue
            if body in ('o', 'O'):
                if i + 1 >= len(args):
                    sys.stderr.write('zeroshell: set: %s: option name expected\n' % a)
                    return 2
                name = args[i + 1]
                if name not in SET_O_NAMES:
                    sys.stderr.write('zeroshell: set: %s: invalid option name\n' % name)
                    return 2
                self._set_o(name, sign)
                i += 2
                continue
            for ch in body:
                nm = SET_O_SHORT.get(ch)
                if nm is None:
                    sys.stderr.write('zeroshell: set: %s: invalid option\n' % ch)
                    return 2
                self._set_o(nm, sign)
            i += 1
        return 0
    def builtin_trap(self, argv):
        args = argv[1:]
        if not args:
            for k, v in self.traps.items():
                print("trap -- '%s' %s" % (v, k))
            return 0
        if args[0] == '-l':
            print('EXIT ERR INT TERM HUP QUIT USR1 USR2 ALRM')
            return 0
        if len(args) >= 2:
            cmd = args[0]
            for s in args[1:]:
                self.traps[s.upper().replace('SIG', '')] = cmd
            return 0
        sys.stderr.write("usage: trap 'command' SIGNAL [SIGNAL...]\n")
        return 1

    def fire_trap(self, name):
        cmd = self.traps.get(name)
        if cmd:
            try:
                self.run_line(cmd)
            except Exception:
                pass

    def _enter_subshell(self):
        """TRAP-EXIT-SUBSHELL: bash resets traps in a subshell, so only a trap
        set inside it runs when it ends. The child inherits the parent's table
        through fork; clearing it here is what makes that true."""
        self.traps = {}

    def _leave_subshell(self, st):
        """End a forked subshell: run an EXIT trap registered inside it, then
        exit with the status the body produced (bash keeps that status even
        when the trap itself succeeds; a trap that calls exit sets a new one)."""
        st = st if isinstance(st, int) else 1
        self.last_status = st
        _prev_exit = self.exit_status
        try:
            self.fire_trap('EXIT')
        except SystemExit as e:
            st = e.code if isinstance(e.code, int) else 1
        except BaseException:
            pass
        if self.exit_status is not None and self.exit_status != _prev_exit:
            st = self.exit_status
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(st & 0xFF)

    def builtin_getopts(self, argv):
        if len(argv) < 3:
            sys.stderr.write("usage: getopts optstring name [args]\n")
            return 2
        optstring, varname = argv[1], argv[2]
        args = argv[3:] if len(argv) > 3 else self.positional
        try:
            optind = int(os.environ.get('OPTIND', '1'))
        except ValueError:
            optind = 1
        if optind - 1 >= len(args):
            return 1
        cur = args[optind - 1]
        if cur == '--':
            os.environ['OPTIND'] = str(optind + 1)
            return 1
        if not cur.startswith('-') or cur == '-':
            return 1
        opt = cur[1:2]
        rest = cur[2:]
        os.environ['OPTIND'] = str(optind + 1)
        pos = optstring.find(opt)
        if pos < 0:
            os.environ[varname] = '?'
            return 0
        if pos + 1 < len(optstring) and optstring[pos + 1] == ':':
            if rest:
                os.environ['OPTARG'] = rest
            elif optind < len(args):
                os.environ['OPTARG'] = args[optind]
                os.environ['OPTIND'] = str(optind + 1)
            else:
                os.environ[varname] = ':'
                return 0
        os.environ[varname] = opt
        return 0

    def _assign_literal_tokens(self, name, chars, assoc=False, append=False):
        """1.21.260 ARRAY-LITERAL-QUOTED-1: build the elements from the raw
        token, not from the expanded text, so `ar=("a b" c)` keeps two
        elements. A quoted chunk is one element whatever spaces it holds."""
        parts = [p for p in chars]
        if parts and parts[0][1] == 'lit':
            m = re.match(r'^[A-Za-z_]\w*\+?=\(', parts[0][0])
            if m:
                rest = parts[0][0][m.end():]
                parts = ([(rest, 'lit')] if rest else []) + parts[1:]
        if parts and parts[-1][1] == 'lit' and parts[-1][0].endswith(')'):
            rest = parts[-1][0][:-1]
            parts = parts[:-1] + ([(rest, 'lit')] if rest else [])
        elems, cur = [], []

        def _flush():
            if cur:
                elems.append(list(cur))
                del cur[:]

        for text, md in parts:
            if md in ('dq', 'sq'):
                cur.append((text, md))
                continue
            for piece in re.split(r'(\s+)', text):
                if not piece:
                    continue
                if piece.isspace():
                    _flush()
                else:
                    cur.append((piece, 'lit'))
        _flush()
        words = [self.expand_word(e)[0] for e in elems if e]
        if assoc:
            d = self.assoc.setdefault(name, {})
            if not append:
                d.clear()
            for item in words:
                m = re.match(r'^\[(.*)\]=(.*)$', item)
                if m:
                    d[m.group(1)] = m.group(2)
            self.arrays.pop(name, None)
            return 0
        arr = self.arrays.setdefault(name, [])
        if not append:
            arr.clear()
        arr.extend(words)
        self.assoc.pop(name, None)
        return 0

    def _assign_literal(self, name, inner, assoc=False, append=False):
        """1.21.260 DECLARE-ARRAY-LITERAL-1: `declare -a x=(a b)`,
        `declare x=(1 2)` and `local l=(1 2)` assign the array the way
        `x=(a b)` on its own line already did. The words inside the parens are
        lexed and expanded like a command line, so quoting works."""
        words = [w[1] for w in lex(inner) if w[0] == 'word']
        if assoc:
            d = self.assoc.setdefault(name, {})
            if not append:
                d.clear()
            for w in words:
                item = self.expand_word(w)[0]
                m = re.match(r'^\[(.*)\]=(.*)$', item)
                if m:
                    d[m.group(1)] = m.group(2)
            self.arrays.pop(name, None)
            return 0
        vals = [self.expand_word(w)[0] for w in words]
        arr = self.arrays.setdefault(name, [])
        if not append:
            arr.clear()
        arr.extend(vals)
        self.assoc.pop(name, None)
        return 0

    def builtin_declare(self, argv):
        args = argv[1:]
        # DECLARE-P-OUTPUT: -p prints, it never declares. Falling through to
        # the branches below created the name it was asked to print.
        print_flag = any(a.startswith('-') and not a.startswith('--') and 'p' in a[1:]
                         for a in args)
        assoc_flag = '-A' in args
        array_flag = '-a' in args
        names = [a for a in args if not a.startswith('-')]
        if print_flag:
            return self._declare_print(names)
        int_flag = any(a.startswith('-') and not a.startswith('--') and 'i' in a[1:]
                       for a in args)
        if int_flag:
            if not hasattr(self, 'intvars'):
                self.intvars = set()
            for n in names:
                self.intvars.add(n.partition('=')[0])
        if '-n' in args:                      # nameref: declare -n ref=target
            for n in names:
                k, _, v = n.partition('=')
                if v:
                    self.namerefs[k] = v
                elif k in self.namerefs:
                    print('declare -n %s=%s' % (k, self.namerefs[k]))
            return 0
        for n in names:
            k, _, v = n.partition('=')
            if k.endswith('+'):
                k = k[:-1]
                _app = True
            else:
                _app = False
            if v.startswith('(') and v.endswith(')'):
                self._assign_literal(k, v[1:-1], assoc=assoc_flag, append=_app)
                continue
            if assoc_flag:
                self.assoc.setdefault(k, {})
            elif array_flag:
                self.arrays.setdefault(k, [])
            elif v:
                if k in getattr(self, 'intvars', ()):
                    v = str(self.arith_eval(v))
                os.environ[k] = v
            else:
                os.environ.setdefault(k, '0' if k in getattr(self, 'intvars', ()) else '')
        return 0

    def _declare_quote(self, value):
        """One value as bash prints it inside double quotes."""
        out = []
        for ch in str(value):
            out.append('\\' + ch if ch in '\\"$`' else ch)
        return '"%s"' % ''.join(out)

    def _declare_line(self, name):
        """bash's `declare -p NAME` line for one variable, or None when the
        name is not set. An array of arrays is a zeroshell extension, so its
        rows print joined inside their own brackets."""
        if name in self.assoc:
            items = ' '.join('[%s]=%s' % (k, self._declare_quote(v))
                             for k, v in self.assoc[name].items())
            return 'declare -A %s=(%s)' % (name, items + ' ' if items else '')
        if name in self.nested:
            items = ' '.join('[%d]=%s' % (i, self._declare_quote(' '.join(row)))
                             for i, row in enumerate(self.nested[name]))
            return 'declare -a %s=(%s)' % (name, items)
        if name in self.arrays:
            items = ' '.join('[%d]=%s' % (i, self._declare_quote(v))
                             for i, v in enumerate(self.arrays[name]))
            return 'declare -a %s=(%s)' % (name, items)
        if name in self.namerefs:
            return 'declare -n %s=%s' % (name, self._declare_quote(self.namerefs[name]))
        if name in os.environ:
            flags = ''
            if name in getattr(self, 'intvars', ()):
                flags += 'i'
            if name in _EXPORTED:
                flags += 'x'
            return 'declare -%s %s=%s' % (flags or '-', name,
                                          self._declare_quote(os.environ[name]))
        return None

    def _declare_print(self, names):
        """`declare -p [name...]`: one line per variable. A name that is not
        set is an error and sets the status, like bash, and nothing is
        created. With no names every variable is printed."""
        if not names:
            seen = set()
            for name in (list(os.environ) + list(self.arrays) + list(self.nested)
                         + list(self.assoc) + list(self.namerefs)):
                if name in seen:
                    continue
                seen.add(name)
                line = self._declare_line(name)
                if line:
                    print(line)
            return 0
        rc = 0
        for name in names:
            line = self._declare_line(name)
            if line is None:
                self.ewrite("zeroshell: declare: %s: not found\n" % name)
                rc = 1
            else:
                print(line)
        return rc

    def builtin_local(self, argv):
        if not self.scopes:
            sys.stderr.write("zeroshell: local: can only be used in a function\n")
            return 1
        for a in argv[1:]:
            k, _, v = a.partition('=')
            append = k.endswith('+')
            if append:
                k = k[:-1]
            self.scopes[-1].append(('env', k, os.environ.get(k)))
            # the array is saved even when the name is new, so a `local a=(...)`
            # inside a function leaves nothing behind when the function returns
            self.scopes[-1].append(
                ('array', k, list(self.arrays[k]) if k in self.arrays else None))
            if k in self.assoc:
                self.scopes[-1].append(('assoc', k, dict(self.assoc[k])))
            if v.startswith('(') and v.endswith(')'):
                self._assign_literal(k, v[1:-1], append=append)
            else:
                os.environ[k] = v
        return 0

    def builtin_let(self, argv):
        """1.21.22: bash's let assigns.

        1.21.21 evaluated the expression and threw the value away, so
        `let x=2+3` left x empty and every script that used it read a silent
        empty variable. Each argument is now evaluated in order and an
        assignment writes its name; the exit status is bash's: 0 when the last
        expression is not zero, 1 when it is."""
        args = argv[1:]
        if not args:
            sys.stderr.write('zeroshell: let: expression expected\n')
            return 1
        status = 1
        for a in args:
            status = self._let_one(a)
        return status

    def _let_get(self, name):
        """The integer a let expression starts from: the variable's value, 0
        when it is unset or not a number."""
        v = os.environ.get(name, '0').strip()
        return int(v) if re.fullmatch(r'-?\d+', v) else 0

    def _let_one(self, text):
        """One let expression: an assignment (x=, x+=, x-=, x*=, x/=, x%=,
        x++, ++x, x--, --x) or a bare arithmetic expression. Returns the
        status bash gives that expression."""
        e = text.strip()
        m = re.fullmatch(r'([A-Za-z_]\w*)\s*(\+\+|--)', e)
        if m:
            name, op = m.group(1), m.group(2)
            val = self._let_get(name) + (1 if op == '++' else -1)
            os.environ[name] = str(val)
            return 0 if val else 1
        m = re.fullmatch(r'(\+\+|--)\s*([A-Za-z_]\w*)', e)
        if m:
            op, name = m.group(1), m.group(2)
            val = self._let_get(name) + (1 if op == '++' else -1)
            os.environ[name] = str(val)
            return 0 if val else 1
        m = re.fullmatch(r'([A-Za-z_]\w*)\s*(\+=|-=|\*=|/=|%=|=)\s*(.+)', e)
        if m:
            name, op, rhs = m.group(1), m.group(2), m.group(3)
            val = self.arith_eval(rhs)
            if op != '=':
                cur = self._let_get(name)
                if op == '+=':
                    val = cur + val
                elif op == '-=':
                    val = cur - val
                elif op == '*=':
                    val = cur * val
                elif op == '/=':
                    val = cur // val if val else 0
                elif op == '%=':
                    val = cur % val if val else 0
            os.environ[name] = str(val)
            return 0 if val else 1
        val = self.arith_eval(e)
        return 0 if val else 1

    def builtin_print(self, argv):
        # PRINT-FLAGS: read every flag before the text, so `print -r "a\tb"`
        # prints the text and not the flag.
        args = argv[1:]
        newline = True
        interpret = False
        while args and args[0] in ('-n', '-r', '-e', '--'):
            if args[0] == '--':
                args = args[1:]
                break
            if args[0] == '-n':
                newline = False
            elif args[0] == '-r':
                interpret = False
            elif args[0] == '-e':
                interpret = True
            args = args[1:]
        if args and args[0] == '-p':      # zsh: print -p -> write to coproc
            if len(args) < 2 or args[1] not in self.coprocs:
                sys.stderr.write('zeroshell: print: -p: no such coproc\n')
                return 1
            try:
                self.coprocs[args[1]].stdin.write(' '.join(args[2:]) + '\n')
                self.coprocs[args[1]].stdin.flush()
            except (BrokenPipeError, OSError, ValueError):
                sys.stderr.write('zeroshell: print: -p: coproc closed\n')
                return 1
            return 0
        text = ' '.join(args)
        if interpret:
            text = text.encode().decode('unicode_escape')
        sys.stdout.write(text + ('\n' if newline else ''))
        # 1.21.260 PIPE-STREAM-ORDER-1: with stdout on a pipe its writes are
        # buffered and stderr's are not, so `{ echo o; echo e >&2; } 2>&1 | cat`
        # printed e first. bash keeps the order the commands wrote them.
        try:
            if not sys.stdout.isatty():
                sys.stdout.flush()
        except Exception:
            pass
        return 0

    def builtin_read(self, argv):
        args = argv[1:]
        prompt = ''
        silent = False
        nchars = None
        nexact = None
        # 1.21.14: bash's options. -p used to mean "read from a coproc" only, so
        # the standard "read -p 'name? ' n" answered "no such coproc". -p is the
        # prompt now unless the argument really is an open coproc.
        while args and args[0].startswith('-') and len(args[0]) > 1:
            opt = args[0]
            if opt == '-p':
                # 1.21.223 (READ-P-1): bash's prompt flag, always. The coproc
                # form used to share it and was chosen only when a coproc of
                # that name happened to exist, so a dead coproc turned a coproc
                # read into a prompt and a read from stdin, with no error.
                prompt = args[1] if len(args) > 1 else ''
                args = args[2:]
                continue
            if opt == '-c':
                # the coproc form, on its own flag: read -c COPROC NAME
                if len(args) < 3:
                    self.ewrite('zeroshell: read: -c needs a coproc name and a '
                                'variable: read -c COPROC NAME\n')
                    return 2
                if args[1] not in self.coprocs:
                    self.ewrite('zeroshell: read: no coproc named %s\n'
                                % args[1])
                    return 1
                line = self.coprocs[args[1]].stdout.readline()
                if line == '':
                    return 1
                os.environ[args[2]] = line.rstrip('\n')
                return 0
            if opt == '-s':
                silent = True
                args = args[1:]
                continue
            if opt == '-r':
                args = args[1:]
                continue
            if opt == '-n':
                if len(args) > 1 and args[1].isdigit():
                    nchars = int(args[1])
                    args = args[2:]
                    continue
                break
            if opt == '-N':
                # READ-N-EOF-1: -N was not an option at all, so `read -N 5 x`
                # took -N as the variable name, read a line and threw it away.
                if len(args) > 1 and args[1].isdigit():
                    nexact = int(args[1])
                    args = args[2:]
                    continue
                break
            if opt in ('--', '-'):
                args = args[1:]
                break
            break        # an unknown option: treat it as the variable name
        names = args if args else ['REPLY']
        var = names[0]
        # READ-P-STREAM: bash writes the prompt to standard error, and only
        # when the input is a terminal, so a script that captures its own
        # output never captures the prompt.
        if prompt and sys.stdin.isatty():
            self.ewrite(prompt)
            sys.stderr.flush()
        fd = None
        saved = None
        try:
            if (silent or nchars or nexact) and sys.stdin.isatty():
                import termios
                fd = sys.stdin.fileno()
                saved = termios.tcgetattr(fd)
                new = list(saved)
                new[3] = new[3] & ~termios.ECHO
                if nchars or nexact:
                    new[3] = new[3] & ~termios.ICANON
                    new[6] = list(new[6])
                    new[6][termios.VMIN] = 1
                    new[6][termios.VTIME] = 0
                termios.tcsetattr(fd, termios.TCSADRAIN, new)
        except Exception:
            fd = None
            saved = None
        _nexact_text = None
        _nexact_eof = False
        try:
            if nchars or nexact:
                _want = nexact if nexact is not None else nchars
                buf = ''
                _at_eof = False
                while len(buf) < _want:
                    try:
                        ch = os.read(sys.stdin.fileno(), 1).decode('utf-8', 'replace')
                    except (OSError, ValueError):
                        ch = sys.stdin.read(1)
                    if not ch:
                        _at_eof = True
                        break
                    # -N counts a newline as a character; -n stops at one
                    if nexact is None and ch in ('\n', '\r'):
                        break
                    buf += ch
                if nexact is not None:
                    _nexact_text = buf
                    _nexact_eof = _at_eof
                    line = ''
                elif _at_eof:
                    # READ-N-EOF-1: bash assigns what it did read and still
                    # reports failure, so the last chunk is kept and a
                    # `while read -n` loop stops instead of spinning.
                    self._read_assign(names, buf)
                    return 1
                else:
                    line = buf + '\n'
            else:
                line = sys.stdin.readline()
        finally:
            if fd is not None and saved is not None:
                try:
                    import termios
                    termios.tcsetattr(fd, termios.TCSADRAIN, saved)
                except Exception:
                    pass
        if silent and prompt:
            sys.stdout.write('\n')
            sys.stdout.flush()
        if _nexact_text is not None:
            # bash assigns -N's characters whole to the first name: no IFS
            # split, no trimming, newlines kept as they were read
            for _nm in names:
                os.environ[_nm] = ''
            os.environ[names[0]] = _nexact_text
            return 1 if _nexact_eof else 0
        if line == '':
            return 1
        # 1.21.223 (READ-EOF-1): bash assigns the partial line and still
        # reports failure when the input ends without a newline, so a
        # `while read` loop skips the unterminated tail instead of running an
        # extra pass over it.
        _no_eol = not line.endswith('\n')
        self._read_assign(names, line.rstrip('\n'))
        return 1 if _no_eol else 0

    def _read_assign(self, names, text):
        """bash's read: split on IFS into the names, the last name takes the
        rest of the line (leading/trailing IFS whitespace trimmed). One name
        keeps the line, IFS whitespace trimmed at both ends."""
        ifs = os.environ.get('IFS')
        if ifs is None:
            ifs = ' \t\n'
        ws = set(c for c in ifs if c in ' \t\n')
        nws = set(ifs) - ws
        fields = []
        i, n = 0, len(text)
        k = len(names)
        while i < n and text[i] in ws:
            i += 1
        while len(fields) < k - 1 and i < n:
            j = i
            while j < n and text[j] not in ws and text[j] not in nws:
                j += 1
            fields.append(text[i:j])
            i = j
            while i < n and text[i] in ws:
                i += 1
            if i < n and text[i] in nws:
                i += 1
                while i < n and text[i] in ws:
                    i += 1
        rest = text[i:]
        end = len(rest)
        while end > 0 and rest[end - 1] in ws:
            end -= 1
        rest = rest[:end]
        if len(fields) == k - 1:
            fields.append(rest)
        while len(fields) < k:
            fields.append('')
        for nm, val in zip(names, fields):
            os.environ[nm] = val

    def _coproc_block(self, name, body):
        """coproc [NAME] { body }: run the body in a child zeroshell."""
        body = body.strip()
        if not body:
            sys.stderr.write('zeroshell: coproc: empty block\n')
            return 1
        try:
            p = subprocess.Popen([sys.executable, '-B', os.path.abspath(__file__),
                                  '-c', body],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1,
                                 env=dict(os.environ, PYTHONUNBUFFERED='1'))
        except OSError as e:
            self.ewrite('zeroshell: coproc: %s\n' % e)
            return 1
        self.coprocs[name] = p
        os.environ[name + '_PID'] = str(p.pid)
        return 0

    def builtin_coproc(self, argv):
        args = argv[1:]
        name = 'COPROC'
        if len(args) >= 2 and re.fullmatch(r'[A-Za-z_]\w*', args[0]):
            name, args = args[0], args[1:]
        if args and args[0] == '{':
            args = args[1:]
            if args and args[-1].rstrip(';') == '}':
                args = args[:-1]
        if not args:
            sys.stderr.write('zeroshell: coproc: usage: coproc [NAME] command ...\n')
            return 1
        try:
            p = subprocess.Popen(args, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
        except (FileNotFoundError, PermissionError) as e:
            self.ewrite('zeroshell: coproc: %s\n' % e)
            return 1
        self.coprocs[name] = p
        os.environ[name + '_PID'] = str(p.pid)
        return 0

    # HELP-SHOPT-EXTGLOB: bash spellings with a real switch behind them, so
    # `shopt -s extglob` and `setopt extended_glob` are one setting.
    SHOPT_ALIAS = {'extglob': ('option', 'EXTENDED_GLOB'),
                   'autocd': ('option', 'AUTO_CD')}
    # bash names whose behaviour is always on here; accepting them is honest
    SHOPT_ALWAYS = ('histappend', 'expand_aliases', 'checkhash', 'cmdhist',
                    'promptvars', 'sourcepath', 'xpg_echo')

    def _shopt_get(self, name):
        if name in self.SHOPT_ALIAS:
            kind, key = self.SHOPT_ALIAS[name]
            return bool(self.options.get(key))
        return bool(self.shopt.get(name))

    def builtin_shopt(self, argv):
        args = argv[1:]
        # 1.21.260 SHOPT-P-SINGLE-1: `shopt -p NAME` prints that one option, as
        # bash does, and its status says whether it is on.
        if args and args[0] == '-p' and len(args) > 1:
            rc = 0
            for name in args[1:]:
                if (name in self.SHOPT_ALIAS or name in self.shopt
                        or name in self.SHOPT_ALWAYS):
                    on = self._shopt_get(name)
                    print('shopt %s %s' % ('-s' if on else '-u', name))
                    if not on:
                        rc = 1
                else:
                    sys.stderr.write(
                        'zeroshell: shopt: %s: invalid option name\n' % name)
                    rc = 1
            return rc
        if not args or args[0] == '-p':
            names = sorted(list(self.shopt) + list(self.SHOPT_ALIAS))
            for k in names:
                print('shopt %s %s' % ('-s' if self._shopt_get(k) else '-u', k))
            return 0
        if args[0] not in ('-s', '-u'):
            # bash query form: `shopt extglob` prints the state and returns 0
            # when it is on, 1 when it is off
            rc = 0
            for name in args:
                if name in self.SHOPT_ALIAS or name in self.shopt \
                        or name in self.SHOPT_ALWAYS:
                    on = self._shopt_get(name)
                    print('%-15s\t%s' % (name, 'on' if on else 'off'))
                    if not on:
                        rc = 1
                else:
                    sys.stderr.write(
                        'zeroshell: shopt: %s: invalid option name\n' % name)
                    rc = 1
            return rc
        mode = args[0] == '-s'
        rc = 0
        for name in args[1:]:
            if name in self.SHOPT_ALIAS:
                kind, key = self.SHOPT_ALIAS[name]
                self.options[key] = mode
            elif name in self.shopt:
                self.shopt[name] = mode
                if name == 'lastpipe':
                    # SHOPT-LASTPIPE is real now; the note stays only for a
                    # name that would otherwise look accepted and do nothing.
                    pass
            elif name in self.SHOPT_ALWAYS:
                pass      # always-on behaviour in zeroshell
            else:
                sys.stderr.write('zeroshell: shopt: %s: invalid option name\n' % name)
                rc = 1
        return rc

    def builtin_break(self, argv):
        # BREAK-OUTSIDE-LOOP: with no loop around it bash warns and carries on
        # with status 0; raising BreakLoop here printed a traceback instead.
        if getattr(self, '_loop_depth', 0) <= 0:
            self.ewrite("zeroshell: break: only meaningful in a `for', "
                        "`while', or `until' loop\n")
            return 0
        raise BreakLoop()

    def builtin_continue(self, argv):
        if getattr(self, '_loop_depth', 0) <= 0:
            self.ewrite("zeroshell: continue: only meaningful in a `for', "
                        "`while', or `until' loop\n")
            return 0
        raise ContinueLoop()

    def builtin_setenv(self, argv):
        if len(argv) >= 3:
            os.environ[argv[1]] = argv[2]
        return 0


    def _zr_log_path(self):
        """Active runbook log: (path, env-dict-or-None). None when no
        recorder is on. Remote zssh sessions use ZR_REMOTE_LOG; a local
        zeroshell inside zterminal reads the recorder's recording.env."""
        try:
            rl = os.environ.get("ZR_REMOTE_LOG")
            if rl:
                return rl, None
            flag = _zr_flag_file()
            if not flag:
                return None, None
            env = {}
            with open(flag) as f:
                for ln in f:
                    if "=" in ln:
                        k, v = ln.rstrip("\n").split("=", 1)
                        env[k] = v
            log = env.get("ZR_LOG")
            return (log, env) if log else (None, None)
        except Exception:
            return None, None

    def _zr_zero_record(self, target, old_txt, t0, argv,
                        keys_log=None, watch=None):
        """Runbook rows for a zero session: one TUI row always, plus an
        edit row (counts + masked unified diff + bilingual explanation)
        when the target file actually changed. Same format as zterminal's
        runbook_engine log_tui/append_edit so one build renders both."""
        try:
            log, env = self._zr_log_path()
            if not log:
                return
            if env is None:
                env = {}
            t1 = time.time()
            tab = os.environ.get("ZTERM_TAB_ID", "") or env.get("ZR_TAB_ID", "")
            row = {"type": "tui", "t": t0, "end": t1,
                   "dur": round(t1 - t0, 2), "prog": "zero",
                   "argv": [_rb_mask(a) for a in argv[1:]],
                   "cwd": _rb_mask(os.getcwd()), "tab": tab}
            if keys_log:
                row["keys"] = _rb_mask("".join(keys_log))[-4000:]
            rows = [row]
            if target:
                new_txt = None
                try:
                    with open(target, "rb") as f:
                        data = f.read(262145)
                    if len(data) <= 262144:
                        new_txt = data.decode("utf-8", "replace")
                except OSError:
                    new_txt = None
                if new_txt is not None and new_txt != (old_txt or ""):
                    o = (old_txt or "").splitlines()
                    n = new_txt.splitlines()
                    added = removed = 0
                    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
                            None, o, n, autojunk=False).get_opcodes():
                        if tag == "insert":
                            added += j2 - j1
                        elif tag == "delete":
                            removed += i2 - i1
                        elif tag == "replace":
                            added += j2 - j1
                            removed += i2 - i1
                    diff = "\n".join(difflib.unified_diff(
                        o, n, lineterm="", n=2))[:8000]
                    base = os.path.basename(target)
                    new_file = not old_txt
                    if new_file:
                        en = ("Created '%s' with %d line%s."
                              % (base, added, "s" if added != 1 else ""))
                        ar = ("\u0623\u0646\u0634\u0623 '%s' "
                              "\u0628\u0640 %d \u0633\u0637\u0631."
                              % (base, added))
                    else:
                        en = ("Edited '%s': added %d, removed %d."
                              % (base, added, removed))
                        ar = ("\u0639\u062f\u0651\u0644 '%s': "
                              "\u0623\u0636\u0627\u0641 %d\u060c "
                              "\u062d\u0630\u0641 %d."
                              % (base, added, removed))
                    rows.append({
                        "type": "edit", "path": _rb_mask(target),
                        "t": t1, "added": added, "removed": removed,
                        "diff": _rb_mask(diff), "tab": tab,
                        "explain": {"new_file": new_file, "en": en,
                                    "ar": ar, "points": []}})
            for wpath, wold in (watch or {}).items():
                if wpath == target:
                    continue
                try:
                    wnew = None
                    with open(wpath, "rb") as f:
                        _d = f.read(262145)
                    if len(_d) <= 262144:
                        wnew = _d.decode("utf-8", "replace")
                except OSError:
                    wnew = None
                if wnew is None or wnew == (wold or ""):
                    continue
                o = (wold or "").splitlines()
                n = wnew.splitlines()
                added = removed = 0
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
                        None, o, n, autojunk=False).get_opcodes():
                    if tag == "insert":
                        added += j2 - j1
                    elif tag == "delete":
                        removed += i2 - i1
                    elif tag == "replace":
                        added += j2 - j1
                        removed += i2 - i1
                wdiff = "\n".join(difflib.unified_diff(
                    o, n, lineterm="", n=2))[:8000]
                wbase = os.path.basename(wpath)
                wnew_file = not wold
                if wnew_file:
                    wen = ("Created '%s' with %d line%s."
                           % (wbase, added, "s" if added != 1 else ""))
                    war = ("\u0623\u0646\u0634\u0623 '%s' "
                           "\u0628\u0640 %d \u0633\u0637\u0631."
                           % (wbase, added))
                else:
                    wen = ("Edited '%s': added %d, removed %d."
                           % (wbase, added, removed))
                    war = ("\u0639\u062f\u0651\u0644 '%s': "
                           "\u0623\u0636\u0627\u0641 %d\u060c "
                           "\u062d\u0630\u0641 %d."
                           % (wbase, added, removed))
                rows.append({
                    "type": "edit", "path": _rb_mask(wpath),
                    "t": time.time(), "added": added, "removed": removed,
                    "diff": _rb_mask(wdiff), "tab": tab,
                    "explain": {"new_file": wnew_file, "en": wen,
                                "ar": war, "points": []}})
            with open(log, "a") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            try:
                os.chmod(log, 0o600)
            except OSError:
                pass
        except Exception:
            pass
    def builtin_zero(self, argv):
        """zero text editor (nano-easy + vim-power) - runs in-process."""
        target = None
        for a in argv[1:]:
            if a and not a.startswith("-"):
                target = a if os.path.isabs(a) else os.path.join(
                    os.getcwd(), a)
                break
        old_txt = None
        if target:
            try:
                with open(target, "rb") as f:
                    data = f.read(262145)
                if len(data) <= 262144:
                    old_txt = data.decode("utf-8", "replace")
            except OSError:
                old_txt = ""
        _t0 = time.time()
        try:
            d = os.path.dirname(os.path.abspath(__file__))
            if d not in sys.path:
                sys.path.insert(0, d)
            import importlib
            if 'zero' in sys.modules:
                importlib.reload(sys.modules['zero'])
            import zero as zero_mod
            _keys_log = []
            _watch = {}
            _rk = getattr(zero_mod.ZeroEditor, "read_key", None)
            _ob = getattr(zero_mod.ZeroEditor, "open_buffer", None)
            if _rk is not None:
                def _rk_rec(_ed, _orig=_rk):
                    k = _orig(_ed)
                    try:
                        if len(_keys_log) < 4000:
                            tok = _zr_key_token(k)
                            if tok:
                                _keys_log.append(tok)
                    except Exception:
                        pass
                    return k
                zero_mod.ZeroEditor.read_key = _rk_rec
            if _ob is not None:
                def _ob_rec(_ed, path, _orig=_ob):
                    try:
                        p = path if os.path.isabs(path) else os.path.join(
                            os.getcwd(), path)
                        if p not in _watch:
                            try:
                                with open(p, "rb") as _f:
                                    _d = _f.read(262145)
                                _watch[p] = (_d.decode("utf-8", "replace")
                                             if len(_d) <= 262144 else None)
                            except OSError:
                                _watch[p] = ""
                    except Exception:
                        pass
                    return _orig(_ed, path)
                zero_mod.ZeroEditor.open_buffer = _ob_rec
            try:
                rc = zero_mod.main(argv[1:]) or 0
            finally:
                if _rk is not None:
                    zero_mod.ZeroEditor.read_key = _rk
                if _ob is not None:
                    zero_mod.ZeroEditor.open_buffer = _ob
            self._zr_zero_record(target, old_txt, _t0, argv,
                                 keys_log=_keys_log, watch=_watch)
            return rc
        except Exception as e:
            sys.stderr.write("zero: %s\n" % e)
            return 1

    def builtins(self):
        return {
            'cd': self.builtin_cd, 'pushd': self.builtin_pushd,
            'popd': self.builtin_popd, 'dirs': self.builtin_dirs,
            'pwd': lambda a: (print(os.getcwd()), 0)[1],
            'echo': self.builtin_echo, 'export': self.builtin_export,
            'printf': self.builtin_printf,
            'umask': self.builtin_umask, 'times': self.builtin_times,
            'ulimit': self.builtin_ulimit, 'exec': self.builtin_exec,
            'unset': self.builtin_unset, 'alias': self.builtin_alias,
            'unalias': self.builtin_unalias, 'abbr': self.builtin_abbr,
            'history': self.builtin_history, 'source': self.builtin_source,
            'explain': self.builtin_explain,
            'rehash': lambda a: (self.rehash(), print('command cache cleared'), 0)[2],
            '.': self.builtin_source, 'true': lambda a: 0,
            'false': lambda a: 1, 'test': self.builtin_test,
            '[': self.builtin_test, 'jobs': self.builtin_jobs,
            'fg': self.builtin_fg, 'bg': self.builtin_bg,
            'kill': self.builtin_kill,
            'wait': self.builtin_wait,
            'setopt': lambda a: self.builtin_setopt(a, True) if len(a) > 1 else self.builtin_setopt_list(a),
            'unsetopt': lambda a: self.builtin_setopt(a, False),
            'theme': self.builtin_theme, 'help': self.builtin_help,
            'lang': self.builtin_lang,
            'مساعدة': self.builtin_help_ar,
            'type': self.builtin_type, 'which': self.builtin_type,
            'clear': lambda a: (os.system('clear'), 0)[1],
            'reload': lambda a: self.load_rc(),
            'plugin': self.builtin_plugin,
            'exit': lambda a: (setattr(self, 'running', False), 0)[1],
            'quit': lambda a: (setattr(self, 'running', False), 0)[1],
            '[[': self.builtin_cond, 'set': self.builtin_set,
            'trap': self.builtin_trap, 'getopts': self.builtin_getopts,
            'declare': self.builtin_declare, 'typeset': self.builtin_declare,
            'local': self.builtin_local, 'let': self.builtin_let,
            'print': self.builtin_print, 'whence': self.builtin_type,
            'setenv': self.builtin_setenv, 'unsetenv': self.builtin_unset,
            '__arith__': lambda a: 0 if self.arith_eval(' '.join(a[1:])) != 0 else 1,
            'zero': self.builtin_zero,
            'color': self.builtin_color,
            'prompt': self.builtin_prompt,
            'shopt': self.builtin_shopt,
            'hash': self.builtin_hash,
            'zargs': self.builtin_zargs,
            'zmv': self.builtin_zmv,
            'vared': self.builtin_vared,
            'compdef': self.builtin_compdef,
            'compadd': self.builtin_compadd,
            'complete': self.builtin_complete,
            'uncomplete': self.builtin_uncomplete,
            'zle': self.builtin_zle,
            'bindkey': self.builtin_bindkey,
            'string': self.builtin_string,
            'fish_config': self.builtin_fish_config,
            'coproc': self.builtin_coproc,
            'break': self.builtin_break, 'continue': self.builtin_continue,
            'read': self.builtin_read,
            ':': lambda a: 0,
            'eval': self.builtin_eval,
            'readonly': self.builtin_readonly,
            'shift': self.builtin_shift,
            'return': self.builtin_return,
            'command': self.builtin_command,
        }

    # ----- execution ---------------------------------------------------

    def reap_jobs(self):
        for j in list(self.jobs):
            p = j['popen']
            if p.returncode is None:
                try:
                    wpid, wstatus = os.waitpid(p.pid, os.WNOHANG | os.WUNTRACED | os.WCONTINUED)
                except ChildProcessError:
                    continue
                if wpid == 0:
                    continue
                if os.WIFSTOPPED(wstatus):
                    j['stopped'] = True
                    continue
                if os.WIFCONTINUED(wstatus):
                    j['stopped'] = False
                    continue
                p.returncode = os.waitstatus_to_exitcode(wstatus)
            rc = p.returncode
            print("[%d] done(%d)  %s" % (self.jobs.index(j) + 1,
                   128 - rc if rc < 0 else rc, j['cmdline']))
            self.jobs.remove(j)

    def is_builtin(self, name):
        return name in self.builtins()

    def run_builtin_capture(self, argv):
        b = self.builtins().get(argv[0])
        if b is None:
            if argv[0] in ('exit', 'quit'):
                self.running = False
                return 0
            return 127
        # v1.11.4: BUILTIN --help / -h shows the builtin's help topic page.
        # Interactive only: scripts keep exact argument semantics.
        if self.interactive and len(argv) >= 2 and argv[1] in ('--help', '-h'):
            topic = BUILTIN_HELP_TOPIC.get(argv[0])
            if topic:
                print(HELP_TOPICS_EN[topic])
                return 0
        try:
            return b(argv) or 0
        except (BreakLoop, ContinueLoop):
            raise
        except Exception as e:
            sys.stderr.write("zeroshell: %s: %s\n" % (argv[0], e))
            return 1

    def set_edit_mode(self, mode):
        """vi or emacs line editing (set -o vi / set -o emacs / bindkey -v / -e)."""
        self.set_flags['vi'] = (mode == 'vi')
        self.set_flags['emacs'] = (mode != 'vi')
        sess = getattr(self, '_pt_session', None)
        if sess is not None:
            from prompt_toolkit.enums import EditingMode
            sess.app.editing_mode = EditingMode.VI if mode == 'vi' else EditingMode.EMACS

    def builtin_zargs(self, argv):
        """zsh zargs: zargs [-n N] [-i] [-r] [-l N] [--] args... -- cmd [args]"""
        args = argv[1:]
        per, repl, norun, token = 0, False, False, '{}'
        marker = '--'      # -e changes the end-of-inputs marker, not the end-of-options one
        exit255 = False    # -x: stop as soon as a run exits 255 (or is killed)
        i = 0
        while i < len(args) and args[i].startswith('-') and args[i] != '--':
            o = args[i]
            if o == '-n' and i + 1 < len(args):
                per = int(args[i + 1]); i += 1
            elif o == '-l' and i + 1 < len(args):
                per = int(args[i + 1]); i += 1
            elif o == '-L' and i + 1 < len(args):
                per = int(args[i + 1]); i += 1
            elif o == '-i':
                repl = True
            elif o == '-I':
                repl = True
                if i + 1 < len(args):
                    token = args[i + 1]; i += 1
            elif o == '-e':
                # zargs -e.. : the marker is attached to the option; a bare -e disables it
                if len(o) > 2:
                    marker = o[2:]
                elif i + 1 < len(args) and not args[i + 1].startswith('-'):
                    marker = args[i + 1]; i += 1
                else:
                    marker = None
            elif o == '-r':
                norun = True
            elif o == '-x':
                exit255 = True
            elif o == '-P':
                # -P is documented for zsh's zargs and is not implemented here: running the
                # batches in parallel changes what a failing run means, so it is refused
                # loudly rather than half-done (row 362).
                sys.stderr.write("zargs: -P (parallel) is not implemented in this shell\n")
                return 1
            else:
                sys.stderr.write("zargs: unknown option: %s\n" % o); return 1
            i += 1
        rest = args[i:]
        if rest and rest[0] == '--':
            rest = rest[1:]
        if marker and marker in rest:
            k = rest.index(marker)
            items, cmd = rest[:k], rest[k + 1:]
        else:
            items, cmd = rest, ['echo']
        if not cmd:
            cmd = ['echo']
        if not items and norun:
            return 0
        rc = 0
        if repl:
            for it in items:
                full = [c.replace(token, it) for c in cmd]
                rc = self.run_simple(full, {}) or rc
                if exit255 and rc == 255:
                    return rc
            return rc
        chunks = [items[j:j + per] for j in range(0, len(items), per)] if per else [items]
        for ch in chunks:
            rc = self.run_simple(cmd + ch, {}) or rc
            if exit255 and rc == 255:
                return rc
        return rc

    def builtin_zmv(self, argv):
        """zsh zmv: zmv [-n] [-v] [-f] [-W] [-C] [-L] 'src(pattern)' 'dst$1'"""
        import fnmatch
        args = argv[1:]
        dry = verbose = force = wild = copy = link = False
        while args and args[0].startswith('-') and len(args[0]) > 1:
            for ch in args[0][1:]:
                if ch == 'n': dry = True
                elif ch == 'v': verbose = True
                elif ch == 'f': force = True
                elif ch == 'W': wild = True
                elif ch == 'C': copy = True
                elif ch == 'L': link = True
                elif ch == 'i': pass
                else:
                    sys.stderr.write("zmv: unknown option: -%s\n" % ch); return 1
            args = args[1:]
        if len(args) != 2:
            sys.stderr.write("usage: zmv [-nvfWCL] 'pattern' 'replacement'   e.g. zmv '(*).txt' '$1.md'   or   zmv -W '*.txt' '*.md'\n")
            return 1
        pat, rep_ = args
        def g2r(g):
            out = ''
            i = 0
            while i < len(g):
                c = g[i]
                if c == '*': out += '[^/]*'
                elif c == '?': out += '[^/]'
                elif c == '[':
                    j = g.find(']', i + 1)
                    if j < 0: out += '\\['
                    else:
                        out += g[i:j + 1]; i = j
                else: out += re.escape(c)
                i += 1
            return out
        if wild:
            # every wildcard becomes a captured group
            parts = re.split(r'(\*|\?|\[[^\]]*\])', pat)
            rx = ''
            globpat = ''
            for part in parts:
                if re.fullmatch(r'\*|\?|\[[^\]]*\]', part or 'x') and part:
                    rx += '(' + g2r(part) + ')'
                else:
                    rx += re.escape(part)
                globpat += part
            rep2 = re.sub(r'\*', lambda m: '\0', rep_)  # placeholder, replaced below
            n = [0]
            def starsub(m):
                n[0] += 1
                return '${%d}' % n[0]
            rep_ = re.sub(r'\*|\?', starsub, rep_)
        else:
            rx = ''
            globpat = ''
            i = 0
            while i < len(pat):
                c = pat[i]
                if c == '(':
                    j = pat.find(')', i)
                    if j < 0:
                        sys.stderr.write("zmv: unmatched ( in pattern\n"); return 1
                    inner = pat[i + 1:j]
                    rx += '(' + g2r(inner) + ')'
                    globpat += inner
                    i = j + 1
                    continue
                if c in '*?[':
                    j = i
                    if c == '[':
                        j = pat.find(']', i)
                        j = i if j < 0 else j
                    rx += g2r(pat[i:j + 1]); globpat += pat[i:j + 1]; i = j + 1
                    continue
                rx += re.escape(c); globpat += c; i += 1
        import glob as _glob
        files = sorted(_glob.glob(globpat))
        cre = re.compile('^' + rx + '$')
        moves = []
        for f in files:
            m = cre.match(f)
            if not m:
                continue
            dst = re.sub(r'\$\{(\d+)\}|\$(\d)', lambda mm: m.group(int(mm.group(1) or mm.group(2))) if int(mm.group(1) or mm.group(2)) <= len(m.groups()) else '', rep_)
            if dst != f:
                moves.append((f, dst))
        if not moves:
            sys.stderr.write("zmv: no matches\n"); return 1
        dsts = [d for _, d in moves]
        if len(set(dsts)) != len(dsts):
            sys.stderr.write("zmv: error: two files would get the same name, nothing moved\n"); return 1
        if not force:
            for f, d in moves:
                if os.path.lexists(d) and d not in [x for x, _ in moves]:
                    sys.stderr.write("zmv: %s exists, use -f to overwrite (nothing moved)\n" % d); return 1
        for f, d in moves:
            if dry or verbose:
                print("%s %s -> %s" % ('cp' if copy else 'ln -s' if link else 'mv', f, d))
            if dry:
                continue
            dd = os.path.dirname(d)
            if dd and not os.path.isdir(dd):
                os.makedirs(dd, exist_ok=True)
            if copy: shutil.copy2(f, d)
            elif link: os.symlink(os.path.abspath(f), d)
            else: os.rename(f, d)
        return 0

    def split_prefix_env(self, words):
        """bash/zsh/fish `VAR=val VAR2=val2 cmd args`: leading unquoted
        assignment words followed by a command apply to that command only.
        Returns (words_without_assignments, [(name, value)])."""
        n = 0
        for w in words:
            if not (w and w[0][1] not in ('sq', 'dq', 'cmd', 'psub')
                    and re.match(r'^[A-Za-z_]\w*=', w[0][0])
                    and not w[0][0].split('=', 1)[1].startswith('(')):
                break
            n += 1
        if n == 0 or n >= len(words):
            return words, []
        pairs = []
        for w in words[:n]:
            k = w[0][0].split('=', 1)[0]
            val = self.expand_word(w)[0]
            pairs.append((k, val.split('=', 1)[1] if '=' in val else ''))
        return words[n:], pairs

    def push_prefix_env(self, pairs):
        # 1.21.210: `FOO=1 cmd` exports FOO for that one command. The value
        # goes into the export set for the duration and the name is taken back
        # out afterwards unless it was already exported.
        saved = [(k, os.environ.get(k), k in _EXPORTED) for k, _ in pairs]
        for k, v in pairs:
            os.environ[k] = v
            _EXPORTED.add(k)
        return saved

    def pop_prefix_env(self, saved):
        for k, old, was_exported in reversed(saved):
            if old is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = old
            if not was_exported:
                _EXPORTED.discard(k)

    def run_simple(self, argv, redirs):
        # 1.21.43: a '!' word inverts the status of the rest of the command,
        # so `x=1; ! [ $x -eq 2 ]` works, not only a line that starts with it
        if argv and argv[0] == '!':
            st = self.run_simple(argv[1:], redirs)
            st = 1 if st == 0 else 0
            self.last_status = st
            return st
        """Single command (builtin or external), no pipeline."""
        if not argv:
            return 0
        if len(argv) == 1 and re.fullmatch(r'[A-Za-z_]\w*=.*', argv[0], re.S):
            k, v = argv[0].split('=', 1)
            if k in getattr(self, 'readonly', ()):
                self.ewrite("zeroshell: %s: readonly variable\n" % k)
                # bash: a readonly assignment in a non-interactive shell is
                # fatal, not just a failed command
                self.last_status = 1
                self.stop_script = True
                return 1
            seen = set()                       # nameref: write through
            while k in self.namerefs and k not in seen:
                seen.add(k)
                k = self.namerefs[k]
            if k in getattr(self, 'intvars', ()):
                v = str(self.arith_eval(v))
            os.environ[k] = v
            _cst = getattr(self, 'cmd_subst_status', 0)
            self.cmd_subst_status = 0
            return _cst
        self.cmd_subst_status = 0
        if argv[0] in ('exit', 'quit') and (len(argv) < 2
                                            or argv[1] not in ('--help', '-h')):
            return self.builtin_exit(argv)
        # assoc/array element assignment: name[key]=value
        mn = re.fullmatch(r'([A-Za-z_]\w*)\[(\d+)\]\[(\d+)\]=(.*)',
                          argv[0], re.S) if len(argv) == 1 else None
        if mn:
            rows = self.nested.setdefault(mn.group(1), [])
            r, c = int(mn.group(2)), int(mn.group(3))
            while len(rows) <= r:
                rows.append([])
            row = rows[r]
            while len(row) <= c:
                row.append('')
            row[c] = mn.group(4)
            return 0
        m = re.fullmatch(r'([A-Za-z_]\w*)\[([^\]]*)\]=(.*)', argv[0], re.S) if len(argv) == 1 else None
        if m:
            base, key, val = m.group(1), m.group(2), m.group(3)
            if base in self.assoc:
                self.assoc[base][key] = val
            else:
                arr = self.arrays.setdefault(base, [])
                try:
                    idx = int(key)
                    while len(arr) <= idx:
                        arr.append('')
                    arr[idx] = val
                except ValueError:
                    self.assoc[base] = dict(enumerate(arr))
                    del self.arrays[base]
                    self.assoc[base][key] = val
            return 0
        if argv[0] in getattr(self, 'subshell_funcs', ()) \
                and argv[0] in self.functions:
            # 1.21.216 (BASH-16): `&& ( ... )` is a subshell, not a plain group
            self.last_status = self.run_script_in_subshell(self.functions[argv[0]])
            return self.last_status
        fin, fout, ferr = None, None, None
        opened = []
        try:
            if 'in' in redirs:
                fin = open(self._redir_path(redirs, 'in'), 'r')
                opened.append(fin)
            if 'out' in redirs:
                if not redirs.get('clobber') and self.noclobber_refuses(redirs['out']):
                    for f in opened:
                        f.close()
                    return 1
                fout = open(self._redir_path(redirs, 'out'), 'w', buffering=1)
                opened.append(fout)
            if 'append_out' in redirs:
                fout = open(self._redir_path(redirs, 'append_out'), 'a', buffering=1)
                opened.append(fout)
            if 'err' in redirs:
                ferr = open(self._redir_path(redirs, 'err'), 'w', buffering=1)
                opened.append(ferr)
            if 'append_err' in redirs:
                ferr = open(self._redir_path(redirs, 'append_err'), 'a', buffering=1)
                opened.append(ferr)
        except OSError as e:
            # REDIR-ERRMSG-1: the script, the line and the target, the way bash
            # names them, instead of a Python errno repr
            sys.stderr.write("%s%s: %s\n"
                             % (self._errprefix(),
                                getattr(e, 'filename', '') or '',
                                e.strerror or str(e)))
            for f in opened:
                f.close()
            return 1

        if redirs.get('out_to_err') and fout is None:
            fout = ferr if ferr is not None else sys.stderr
        if redirs.get('err_to_orig_out') and ferr is None:
            ferr = sys.stdout
        elif redirs.get('err_to_out') and ferr is None:
            ferr = fout if fout is not None else sys.stdout
        if argv[0] in self.functions:
            old = self.positional
            self.positional = argv[1:]
            self.scopes.append([])
            self.func_depth = getattr(self, 'func_depth', 0) + 1
            # 1.21.216 (BASH-21): a redirection on the call belongs to the
            # function's own output. nvm_err is `nvm_echo >&2 "$@"`, and
            # dropping the redirect put its text on stdout.
            _fo, _fe, _fi = sys.stdout, sys.stderr, sys.stdin
            if fout:
                sys.stdout = fout
            if ferr:
                sys.stderr = ferr
            if fin:
                sys.stdin = fin
            try:
                self.run_script(self.functions[argv[0]])
            except ReturnFunction as _ret:
                self.last_status = _ret.status
            finally:
                sys.stdout, sys.stderr, sys.stdin = _fo, _fe, _fi
                self.func_depth -= 1
            sc = self.scopes.pop()
            for kind, name, oldval in reversed(sc):
                if kind == 'env':
                    if oldval is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = oldval
                elif kind == 'array':
                    if oldval is None:
                        self.arrays.pop(name, None)
                    else:
                        self.arrays[name] = list(oldval)
                elif kind == 'assoc':
                    if oldval is None:
                        self.assoc.pop(name, None)
                    else:
                        self.assoc[name] = dict(oldval)
            self.positional = old
            return self.last_status

        if self.is_builtin(argv[0]):
            old_out, old_err, old_in = sys.stdout, sys.stderr, sys.stdin
            if fout:
                sys.stdout = fout
            if ferr:
                sys.stderr = ferr
            if fin:
                sys.stdin = fin
            try:
                rc = self.run_builtin_capture(argv)
            finally:
                sys.stdout, sys.stderr, sys.stdin = old_out, old_err, old_in
            for f in opened:
                f.close()
            return rc

        argv = self.sudo_shell_argv(argv)
        self._hash_note(argv[0])
        self._flush_out()
        try:
            use_tty = self.interactive and sys.stdin.isatty() and fout is None
            if use_tty:
                # real job control: child gets its own process group and the
                # terminal; Ctrl-Z stops it back into the jobs table
                try:
                    if self.orig_termios is not None:
                        # Restore the saved tty mode, but always keep ONLCR:
                        # without it a child's bare \n staircases the screen
                        # (happens when the shell itself was started from a
                        # raw tty, e.g. some mux/ssh setups).
                        _attrs = list(self.orig_termios)
                        _attrs[1] = _attrs[1] | termios.ONLCR
                        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN,
                                          _attrs)
                except (termios.error, OSError):
                    pass

                def _child_setup():
                    os.setpgid(0, 0)
                    for _s in (signal.SIGTSTP, signal.SIGINT, signal.SIGQUIT,
                               signal.SIGTTIN, signal.SIGTTOU, signal.SIGCHLD):
                        signal.signal(_s, signal.SIG_DFL)
                p = subprocess.Popen(argv, stdin=fin, stdout=fout, stderr=ferr,
                                     preexec_fn=_child_setup)
                try:
                    os.tcsetpgrp(sys.stdin.fileno(), p.pid)
                except OSError:
                    pass
                wstatus = None
                while True:
                    try:
                        _, wstatus = os.waitpid(p.pid, os.WUNTRACED)
                        break
                    except KeyboardInterrupt:
                        try:
                            os.killpg(p.pid, signal.SIGINT)
                        except OSError:
                            pass
                        _, wstatus = os.waitpid(p.pid, 0)
                        break
                job_term = None
                try:
                    job_term = termios.tcgetattr(sys.stdin.fileno())
                    os.tcsetpgrp(sys.stdin.fileno(), self.shell_pgid or os.getpgrp())
                except OSError:
                    pass
                if wstatus is not None and os.WIFSTOPPED(wstatus):
                    self.jobs.append({'popen': p, 'cmdline': ' '.join(argv),
                                      'pgid': p.pid, 'stopped': True,
                                      'termios': job_term})
                    print('[%d] Stopped  %s' % (len(self.jobs), ' '.join(argv)))
                    rc = 148
                elif wstatus is not None and os.WIFEXITED(wstatus):
                    rc = os.WEXITSTATUS(wstatus)
                elif wstatus is not None:
                    rc = 128 + os.WTERMSIG(wstatus)
                else:
                    rc = p.wait()
                if wstatus is None or not os.WIFSTOPPED(wstatus):
                    p.returncode = rc
            else:
                p = subprocess.Popen(argv, stdin=fin, stdout=fout, stderr=ferr)
                rc = p.wait()
        except FileNotFoundError:
            _saved = self._redir_stderr(redirs)
            try:
                rc = self.command_not_found(argv[0])
            finally:
                self._redir_stderr_restore(_saved)
            if isinstance(rc, tuple):
                argv[0] = rc[1]
                try:
                    p = subprocess.Popen(argv, stdin=fin, stdout=fout, stderr=ferr)
                    rc = p.wait()
                except FileNotFoundError:
                    rc = 127
        except PermissionError:
            # execvp reports EACCES when an unsearchable PATH dir hid the
            # lookup: if nothing runnable by this name exists, it is really
            # command-not-found, not a permission problem
            if os.sep not in argv[0] and shutil.which(argv[0]) is None:
                _saved = self._redir_stderr(redirs)
                try:
                    rc2 = self.command_not_found(argv[0])
                finally:
                    self._redir_stderr_restore(_saved)
                if isinstance(rc2, tuple):
                    argv[0] = rc2[1]
                    try:
                        p = subprocess.Popen(argv, stdin=fin, stdout=fout, stderr=ferr)
                        rc = p.wait()
                    except (FileNotFoundError, PermissionError):
                        rc = 127
                else:
                    rc = rc2
            else:
                self.ewrite("%s%s: Permission denied\n" % (self._errprefix(), argv[0]))
                rc = 126
        except OSError as e:
            # EXEC-ENOEXEC-1: a file with no shebang is a shell script to bash
            if getattr(e, 'errno', None) == 8:
                rc = self._run_enoexec_file(argv[0], argv[1:])
            else:
                sys.stderr.write("%s%s: %s\n"
                                 % (self._errprefix(), argv[0],
                                    e.strerror or str(e)))
                rc = 126
        except KeyboardInterrupt:
            rc = 130
        finally:
            for f in opened:
                f.close()
        return rc

    def sudo_shell_argv(self, argv):
        """1.21.18: `sudo -i` / `sudo -s` with no command -> start zeroshell
        as root instead of root's bash."""
        try:
            if not argv or os.path.basename(argv[0]) != 'sudo' or len(argv) < 2:
                return argv
            rest = argv[1:]
            flags, i, login = [], 0, False
            while i < len(rest):
                a = rest[i]
                if a in ('-i', '--login', '-s', '--shell'):
                    login = True
                    flags.append('-i' if a in ('-i', '--login') else '-s')
                elif a in ('-H', '-E'):
                    flags.append(a)
                elif a in ('-u', '--user') and i + 1 < len(rest):
                    flags += ['-u', rest[i + 1]]
                    i += 1
                elif a == 'su' and rest[i + 1:] in ([], ['-'], ['-l'],
                                                    ['--login']):
                    # 1.21.19: `sudo su` is the classic route to a root
                    # shell; without this it landed in root's bash.
                    login = True
                    flags.append('-s' if rest[i + 1:] == [] else '-i')
                    break
                else:
                    return argv              # a real command follows
                i += 1
            if not login:
                return argv
            launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    'zeroshell')
            if not os.access(launcher, os.X_OK):
                launcher = shutil.which('zeroshell') or ''
            if not launcher:
                self.ewrite("zeroshell: could not find its launcher, so "
                            "root gets plain bash / مش لاقي ملف تشغيل zeroshell "
                            "فهتدخل root على bash\n")
                return argv
            return [argv[0]] + flags + [launcher]
        except Exception:
            return argv

    def command_not_found(self, name):
        if name in ('exit', 'quit', 'logout'):
            self.running = False
            return 0
        if self.options.get('CORRECT'):
            cmds = self.path_commands()
            close = difflib.get_close_matches(name, cmds, n=1, cutoff=0.7)
            if close:
                # 1.21.15: CORRECT no longer asks a question. The y/n
                # prompt read the tty behind prompt_toolkit's back (the line
                # editor owns the terminal), so the answer was swallowed and
                # the keystrokes were lost; nesting a second PromptSession
                # there did not take the answer either. It now prints the
                # suggestion and returns 127, so no keystroke is ever eaten
                # and nothing waits on an answer. Rerun the corrected name
                # yourself, or turn CORRECT off with unsetopt CORRECT.
                self.ewrite("%s%s: command not found (did you mean %s?)\n"
                            % (self._errprefix(), name, close[0]))
                return 127
        # 1.21.223 (STDERR-COLOR-1): ewrite colours this on a tty by itself.
        # Wrapping it here put escape codes in a pipe as well, where bash
        # writes plain text.
        self.ewrite("%s%s: command not found\n" % (self._errprefix(), name))
        return 127

    def _redir_path(self, redirs, key):
        """1.21.223 (REDIR-QVAR-1): the target expanded where it is used."""
        raw = (redirs.get('_raw') or {}).get(key)
        if raw is None:
            return redirs.get(key)
        return self.expand_word(raw)[0]

    def run_pipeline(self, pipeline, background=False):
        saved_all = []
        try:
            newp = []
            for words, redirs in pipeline:
                if words and not (len(pipeline) == 1 and not background):
                    pass
                words2, pre = self.split_prefix_env(words) if words else (words, [])
                if pre:
                    # applies to this command only; for a single command we
                    # restore right after, for pipeline stages after the run
                    saved_all.append(self.push_prefix_env(pre))
                newp.append((words2, redirs))
            return self._run_pipeline(newp, background)
        finally:
            for sv in reversed(saved_all):
                self.pop_prefix_env(sv)


    _COMPOUND_STAGE_RE = re.compile(r'^\s*(?:while|for|if|until|case|select)\b'
                                    r'|^\s*[{(]')

    def _stage_text(self, words):
        """raw text of one pipeline stage, with quotes put back"""
        parts = []
        for w in words:
            s = ''
            for t, md in w:
                if md == 'dq':
                    s += '"%s"' % t
                elif md == 'sq':
                    s += "'%s'" % t
                else:
                    s += t
            parts.append(s)
        return ' '.join(parts)

    def _is_compound_stage(self, words):
        text = self._stage_text(words)
        if self._COMPOUND_STAGE_RE.match(text):
            return True
        # 1.21.210: a user function used as a pipeline stage is this shell's
        # code, not a program on PATH. nvm's install.sh pipes
        # `nvm_install_dir | command sed ...`, and Popen used to look for a
        # program called nvm_install_dir (permission denied, empty value).
        parts = text.strip().split()
        return bool(parts) and parts[0] in self.functions

    def _run_compound_stage(self, words, stdin_src, stdout_dst, err_target):
        """Run a compound stage in a forked child with the pipe on fd 0/1.

        Returns the child pid; the caller waits for it with the other stages
        so a full pipe buffer cannot deadlock the pipeline."""
        text = self._stage_text(words)
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        pid = os.fork()
        if pid == 0:
            # A pipeline's forked stage cannot break the parent's loop.
            self._enter_subshell()
            self._loop_depth = 0
            try:
                if isinstance(stdin_src, int):
                    os.dup2(stdin_src, 0)
                elif (stdin_src is not None and stdin_src is not sys.stdin
                      and hasattr(stdin_src, 'fileno')):
                    # 1.21.223 (PIPE-SUB-1): `( wc -l ) < file` hands the
                    # stage an opened file, not a descriptor; without this the
                    # group read the terminal and printed 0.
                    try:
                        os.dup2(stdin_src.fileno(), 0)
                    except (OSError, ValueError):
                        pass
                if isinstance(stdout_dst, int):
                    os.dup2(stdout_dst, 1)
                elif stdout_dst is not None:
                    os.dup2(stdout_dst.fileno(), 1)
                if err_target is not None:
                    os.dup2(err_target.fileno(), 2)
                # 1.21.210: the fork keeps Python's sys.stdout pointing at the
                # fd 1 it wrapped before the dup2, so a builtin run in here
                # (printf, echo) wrote to the parent's destination and the
                # pipeline stage after it got nothing. Rebind the streams to
                # the descriptors this child now owns.
                try:
                    sys.stdout = io.TextIOWrapper(os.fdopen(os.dup(1), 'wb'),
                                                  write_through=True)
                except Exception:
                    pass
                # 1.21.223: this child already owns the pipe or the file on
                # fd 0/1. Routing the same text to the pipeline loop again
                # forked another child with the same text, forever: that was
                # the fork bomb dmesg recorded as an OOM kill of python3.
                self._in_compound_stage = True
                _depth = getattr(self, '_compound_depth', 0) + 1
                self._compound_depth = _depth
                if _depth > 8:
                    try:
                        sys.stderr.write(
                            'zeroshell: compound stage nested more than 8 deep,'
                            ' refusing to run it again: %s\n'
                            % text.strip()[:120])
                        sys.stderr.flush()
                    except Exception:
                        pass
                    os._exit(1)
                try:
                    sys.stdin = io.TextIOWrapper(os.fdopen(os.dup(0), 'rb'))
                except Exception:
                    pass
                st = self._run_line_inner(text, None)
            except BaseException:
                st = 1
            self._leave_subshell(st)
        return pid

    def _run_pipeline(self, pipeline, background=False):
        # 1.21.223 (PIPE-SUB-1): a single stage that is a `( ... )` group is
        # this shell's code, not a program called `(`. The pipeline loop below
        # already knows that; the one-stage fast path ran it as a command, so
        # `( printf "r\n" ) > /dev/null` printed `(: command not found` and
        # the redirect never reached the group. Such a stage takes the loop.
        if len(pipeline) == 1 and not background and not (
                pipeline[0][0]
                and self._stage_text(pipeline[0][0]).lstrip().startswith('(')):
            words, redirs = pipeline[0]
            # array assignment: name=(a b c) / name+=(a b c) / name=()
            if words:
                raw0 = ''.join(t for t, _ in words[0])
                am = re.match(r'^([A-Za-z_]\w*)(\+?)=\(', raw0)
                if am:
                    name, append = am.group(1), am.group(2) == '+'
                    # nested array literal: m=( (1 2 3) (4 5 6) )
                    raw_all = ' '.join(
                        ''.join((('"%s"' % t) if md == 'dq' else
                                 ("'%s'" % t) if md == 'sq' else t)
                                for t, md in w) for w in words)
                    inner = raw_all[am.end():].rstrip()
                    if inner.endswith(')'):
                        inner = inner[:-1]
                    if inner.lstrip().startswith('('):
                        rows = []
                        for g in re.findall(r'\(([^()]*)\)', inner):
                            gwords = [w[1] for w in lex(g) if w[0] == 'word']
                            rows.append(self.expand_argv(gwords))
                        nr = self.nested.setdefault(name, [])
                        if not append:
                            nr.clear()
                        nr.extend(rows)
                        self.arrays.pop(name, None)
                        return 0
                    vals = None
                    if len(words) == 1:
                        v = self.expand_word(words[0])[0]
                        if v.endswith(')'):
                            # 1.21.260 ARRAY-LITERAL-QUOTED-1: the token still
                            # knows which part was quoted, so build the elements
                            # from it instead of from the expanded text.
                            return self._assign_literal_tokens(
                                name, words[0], append=append)
                    else:
                        firstv = self.expand_word(words[0])[0]
                        lastv = self.expand_word(words[-1])[0]
                        if lastv.endswith(')'):
                            vals = [firstv[am.end():]]
                            vals += [self.expand_word(w)[0] for w in words[1:-1]]
                            vals.append(lastv[:-1])
                            vals = [v for v in vals if v != '']
                    if vals is not None:
                        arr = self.arrays.setdefault(name, [])
                        if not append:
                            arr.clear()
                        arr.extend(vals)
                        return 0
            # 1.21.260 ARRAY-LITERAL-QUOTED-1: `declare -a x=("a b" c)` and
            # `local x=("a b" c)` reach the builtin as expanded text, where the
            # quote boundaries are gone. Assign the literal here from the raw
            # token and hand the builtin the rest of its arguments.
            if words:
                _w0 = ''.join(t for t, _ in words[0])
                if _w0 in ('declare', 'local', 'typeset'):
                    _assoc = any(''.join(t for t, _ in w) == '-A' for w in words[1:])
                    _kept, _lits = [words[0]], []
                    for _w in words[1:]:
                        _raw = ''.join(t for t, _ in _w)
                        if re.match(r'^[A-Za-z_]\w*\+?=\(', _raw) and _raw.endswith(')'):
                            _lits.append(_w)
                        else:
                            _kept.append(_w)
                    if _lits:
                        words = _kept
                        for _w in _lits:
                            _nm = re.match(r'^([A-Za-z_]\w*)(\+?)=\(',
                                           ''.join(t for t, _ in _w))
                            _name = _nm.group(1)
                            _app = _nm.group(2) == '+'
                            if _w0 == 'local' and getattr(self, 'scopes', None):
                                self.scopes[-1].append(
                                    ('env', _name, os.environ.get(_name)))
                                self.scopes[-1].append(
                                    ('array', _name,
                                     list(self.arrays[_name])
                                     if _name in self.arrays else None))
                            self._assign_literal_tokens(_name, _w,
                                                        assoc=_assoc,
                                                        append=_app)
            argv = self.expand_argv(words)
            if not argv:
                return 0
            self._trace_text = ' '.join(self._trace_word(w) for w in argv)
            argv = self.apply_alias(argv)
            if self.set_flags.get('xtrace'):
                sys.stderr.write('+ %s\n' % (self._trace_text,))
            if self.options.get('AUTO_CD') and len(argv) == 1 \
                    and os.path.isdir(argv[0]) and not self.is_builtin(argv[0]) \
                    and not shutil.which(argv[0]):
                return self.builtin_cd(['cd', argv[0]])
            return self.run_simple(argv, redirs)

        # multi-stage pipeline (or background single command)
        cmdline = ' | '.join(' '.join(self._trace_word(x) for x in self.expand_argv(w))
                             for w, _ in pipeline)
        self._trace_text = cmdline              # TRACE-EXPAND-1
        if self.set_flags.get('xtrace'):
            sys.stderr.write('+ %s\n' % (cmdline,))
        procs = []
        compound_pids = []
        prev_read = None
        statuses = []
        for idx, (words, redirs) in enumerate(pipeline):
            argv = self.expand_argv(words)
            if not argv:
                continue
            argv = self.apply_alias(argv)
            last = idx == len(pipeline) - 1

            self._flush_out()
            out_target = None
            err_target = None
            opened = []
            try:
                if 'out' in redirs:
                    if not redirs.get('clobber') and self.noclobber_refuses(redirs['out']):
                        for f in opened:
                            f.close()
                        return 1
                    out_target = open(self._redir_path(redirs, 'out'), 'w', buffering=1); opened.append(out_target)
                if 'append_out' in redirs:
                    out_target = open(self._redir_path(redirs, 'append_out'), 'a', buffering=1); opened.append(out_target)
                if 'err' in redirs:
                    err_target = open(self._redir_path(redirs, 'err'), 'w', buffering=1); opened.append(err_target)
                if 'append_err' in redirs:
                    err_target = open(self._redir_path(redirs, 'append_err'), 'a', buffering=1); opened.append(err_target)
                if redirs.get('out_to_err') and out_target is None:
                    out_target = err_target if err_target is not None else sys.stderr
                if redirs.get('err_to_orig_out') and err_target is None:
                    err_target = sys.stdout
                elif redirs.get('err_to_out') and err_target is None:
                    err_target = out_target if out_target is not None else sys.stdout
                in_target = None
                if 'in' in redirs:
                    in_target = open(self._redir_path(redirs, 'in'), 'r'); opened.append(in_target)
            except OSError as e:
                sys.stderr.write("%s%s: %s\n"
                                 % (self._errprefix(),
                                    getattr(e, 'filename', '') or '',
                                    e.strerror or str(e)))
                for f in opened:
                    f.close()
                return 1

            stdin_src = in_target if in_target is not None else prev_read
            next_read = None
            w_fd = None
            if not last and out_target is None:
                r, w = os.pipe()
                w_fd = w
                next_read = r

            # 1.21.216 (BASH-11): the command name may arrive through a
            # variable (`NVM_COMMAND="nvm_ls node"; ${NVM_COMMAND} | ...`),
            # so the expanded argv[0] decides too, not only the raw token.
            if self._is_compound_stage(words) or (argv and argv[0] in self.functions):
                # 1.21.202: `... | while read v; do ...; done` is a stage of
                # this shell, not a program called `while`. The child gets the
                # pipe on fd 0/1; the wait happens with the other stages below.
                statuses.append(None)
                cpid = self._run_compound_stage(
                    words, stdin_src,
                    out_target if out_target is not None else w_fd,
                    err_target)
                compound_pids.append((len(statuses) - 1, cpid))
                if background:
                    _, cst = os.waitpid(cpid, 0)
                    statuses[-1] = cst >> 8
            elif self.is_builtin(argv[0]):
                # SHOPT-LASTPIPE: bash runs the last stage in a subshell, so a
                # `read` there sets nothing in this shell. Snapshot the shell's
                # variables around the stage and put them back: the same result
                # as a subshell, and safe in an interactive session where a
                # fork would not be. With `shopt -s lastpipe` the stage keeps
                # its effects, which is what bash does with the option on.
                _lps = None
                if last and not self.shopt.get('lastpipe'):
                    _lps = (dict(os.environ), dict(self.arrays),
                            dict(self.assoc), dict(self.nested),
                            dict(self.functions), dict(self.shopt),
                            dict(self.options))
                old_out, old_err, old_in = sys.stdout, sys.stderr, sys.stdin
                saved_fd = None
                tmp_out = None
                _bp_tmp = None
                if out_target is not None:
                    sys.stdout = out_target
                elif w_fd is not None:
                    # 1.21.210: a builtin runs to completion before the next
                    # stage starts, so a live pipe deadlocks as soon as its
                    # output passes the 64 KiB pipe buffer: printf with a big
                    # argument into `wc -c` hung forever. Spool to a file and
                    # hand the next stage that file instead.
                    _bp_fd, _bp_tmp = tempfile.mkstemp(prefix='zs-bp-')
                    os.close(_bp_fd)
                    tmp_out = open(_bp_tmp, 'w')
                    sys.stdout = tmp_out
                if err_target is not None:
                    sys.stderr = err_target
                if isinstance(stdin_src, int):
                    sys.stdin = io.TextIOWrapper(os.fdopen(os.dup(stdin_src), 'rb'))
                try:
                    rc = self.run_builtin_capture(argv)
                    sys.stdout.flush()
                finally:
                    sys.stdout, sys.stderr, sys.stdin = old_out, old_err, old_in
                    if _lps is not None:
                        (os.environ, self.arrays, self.assoc, self.nested,
                         self.functions, self.shopt, self.options) = (
                            dict(_lps[0]), dict(_lps[1]), dict(_lps[2]),
                            dict(_lps[3]), dict(_lps[4]), dict(_lps[5]),
                            dict(_lps[6]))
                    if tmp_out is not None:
                        try:
                            tmp_out.close()
                        except Exception:
                            pass
                    if _bp_tmp is not None:
                        if w_fd is not None:
                            try:
                                os.close(w_fd)
                            except OSError:
                                pass
                            w_fd = None
                        if next_read is not None:
                            try:
                                os.close(next_read)
                            except OSError:
                                pass
                        try:
                            # the next stage wants a file descriptor, not a
                            # Python file object
                            # the loop tail hands next_read to the following
                            # stage as its prev_read, so put it there
                            next_read = os.open(_bp_tmp, os.O_RDONLY)
                            os.unlink(_bp_tmp)
                        except OSError:
                            prev_read = None
                    if saved_fd is not None:
                        os.dup2(saved_fd, 1)
                        os.close(saved_fd)
                    if w_fd is not None:
                        os.close(w_fd)
                statuses.append(rc)
            else:
                stdout_dst = out_target if out_target is not None else w_fd
                try:
                    p = subprocess.Popen(
                        argv,
                        stdin=stdin_src if stdin_src is not None else None,
                        stdout=stdout_dst if stdout_dst is not None else None,
                        stderr=err_target,
                        preexec_fn=self._setup_background_child if background else None,
                    )
                    procs.append(p)
                except FileNotFoundError:
                    rc = self._stage_call(stdout_dst, err_target,
                                          lambda: self.command_not_found(argv[0]))
                    statuses.append(rc if isinstance(rc, int) else 127)
                    if w_fd is not None:
                        os.close(w_fd)
                        w_fd = None
                except PermissionError:
                    # PERM-VS-NOTFOUND-1: execvp answers EACCES when an
                    # unsearchable PATH directory hid the lookup, so a name
                    # with nothing runnable behind it is really not-found
                    if os.sep not in argv[0] and shutil.which(argv[0]) is None:
                        rc = self._stage_call(stdout_dst, err_target,
                                              lambda: self.command_not_found(argv[0]))
                        statuses.append(rc if isinstance(rc, int) else 127)
                    else:
                        sys.stderr.write("%s%s: Permission denied\n"
                                         % (self._errprefix(), argv[0]))
                        statuses.append(126)
                    if w_fd is not None:
                        os.close(w_fd)
                        w_fd = None
                except OSError as e:
                    if getattr(e, 'errno', None) == 8:
                        # EXEC-ENOEXEC-PIPE-1: the fallback is this process
                        # running the file, so give it the stage's streams
                        statuses.append(
                            self._stage_call(stdout_dst, err_target,
                                             lambda: self._run_enoexec_file(argv[0], argv[1:])))
                    else:
                        sys.stderr.write("%s%s: %s\n"
                                         % (self._errprefix(), argv[0],
                                            e.strerror or str(e)))
                        statuses.append(126)
                    if w_fd is not None:
                        os.close(w_fd)
                        w_fd = None

            if w_fd is not None:
                try:
                    os.close(w_fd)
                except OSError:
                    pass
            if prev_read is not None:
                try:
                    os.close(prev_read)
                except OSError:
                    pass
            prev_read = next_read
            for f in opened:
                f.close()

        if background:
            if procs:
                self.jobs.append({'popen': procs[-1], 'cmdline': cmdline,
                                  'procs': procs, 'pgid': procs[0].pid,
                                  'stopped': False})
                print("[%d] %d" % (len(self.jobs), procs[-1].pid))
                return 0
            return statuses[-1] if statuses else 0

        for pos, cpid in compound_pids:
            if statuses[pos] is not None:
                continue
            try:
                _, cst = os.waitpid(cpid, 0)
                statuses[pos] = cst >> 8
            except (OSError, ChildProcessError):
                statuses[pos] = 1
        for p in procs:
            try:
                p.wait()
            except KeyboardInterrupt:
                p.terminate()
        statuses.extend(p.returncode or 0 for p in procs)
        if self.set_flags.get('pipefail'):
            for s in reversed(statuses):
                if s != 0:
                    return s
            return 0
        return statuses[-1] if statuses else 0

    _SSH_OPTS_WITH_VAL = {"-p", "-i", "-l", "-J", "-L", "-R", "-D", "-o",
                          "-F", "-b", "-c", "-m", "-S", "-w", "-W", "-I", "-E"}
    _SSH_NONINTERACTIVE = {"-N", "-T", "-f", "-O", "-G", "-M"}

    def _zsshify(self, argv):
        """v1.21.1: plain `ssh [opts] user@host` (interactive login, no remote
        command) runs through zssh when it is installed, so the remote side
        lands in zeroshell. `ssh host ls`, `ssh -N`, `command ssh` and a
        missing zssh keep the real ssh. Toggle: opt SSH_ZSSH (default on)."""
        if not self.options.get('SSH_ZSSH', True):
            return argv
        args = argv[1:]
        if not args:
            return argv
        i, dest = 0, None
        while i < len(args):
            a = args[i]
            if a == "--":
                i += 1
                break
            if a.startswith("-") and len(a) > 1:
                flag = a[:2]
                if flag in self._SSH_NONINTERACTIVE:
                    return argv
                if flag in self._SSH_OPTS_WITH_VAL:
                    i += 1 if len(a) > 2 else 2
                    continue
                i += 1
                continue
            dest = a
            break
        if dest is None or i + 1 < len(args):
            return argv          # no host, or a remote command follows
        import shutil as _sh
        if not _sh.which("zssh"):
            return argv
        return ["zssh"] + argv[1:]

    def apply_alias(self, argv):
        if argv and argv[0] == "command":
            # 1.21.210: `command -v NAME` asks the shell how it would find
            # NAME; stripping `command` ran a program called `-v`. nvm's
            # install.sh tests for npm that way.
            if len(argv) > 1 and argv[1] in ('-v', '-V', '-p', '--'):
                return argv
            return argv[1:]           # `command ssh` = the real binary
        if argv and argv[0] == "ssh" and getattr(self, "interactive", True):
            argv = self._zsshify(argv)
        seen = set()
        while argv and argv[0] in self.aliases and argv[0] not in seen:
            seen.add(argv[0])
            expansion = self.aliases[argv[0]].split()
            argv = expansion + argv[1:]
        return argv

    def run_line(self, line, heredocs=None, prompt=False):
        # 1.21.219 (HIST-1): history expansion is scoped to the line typed at
        # the prompt. _rli_prompt carries that down through the recursion
        # inside one typed line; run_script() clears it for anything that came
        # from a file, an eval or a function body.
        _prev_prompt = getattr(self, '_rli_prompt', False)
        self._rli_prompt = prompt
        top = not self._psub_active
        if top:
            self._psub_active = True
            self._psub_after = []
            self._psub_tmps = []
        try:
            return self._run_line_inner(line, heredocs)
        except RecursionError:
            # RUNNER-DEPTH-1: the same safety belt at the Python level, so a
            # shape the runner's own count does not see still answers with a
            # message instead of a crash.
            sys.stderr.write('zeroshell: recursion limit: the line nested too '
                             'deep to run\n')
            self.last_status = 2
            return 2
        except GlobNoMatch as e:
            # SHOPT-FAILGLOB: the line fails and the command does not run
            sys.stderr.write("zeroshell: no match: %s\n" % e.pattern)
            self.last_status = 1
            return 1
        except UnboundVariable as e:
            sys.stderr.write("zeroshell: %s: unbound variable\n" % e.name)
            self.last_status = 1
            # 2026-12-10: bash ends a non-interactive shell here (set -u);
            # the script runner checks this and stops. A single line from
            # the prompt still only fails with 1.
            self._unbound_hit = True
            return 1
        finally:
            self._rli_prompt = _prev_prompt
            if top:
                for path, cmd in self._psub_after:
                    try:
                        self._run_line_inner('%s < %s' % (cmd, path), None)
                    except Exception:
                        pass
                for p in self._psub_tmps + [p for p, _ in self._psub_after]:
                    try:
                        os.unlink(p)
                    except OSError:
                        pass
                self._psub_after = []
                self._psub_tmps = []
                self._psub_active = False

    def _split_group(self, line):
        """('brace'|'subshell', inner, rest) when the line starts with a
        group or a subshell, else None. Depth is tracked over brackets and
        quotes so a quoted bracket does not close the group early.
        1.21.44: path A stage 2."""
        if not line or line[0] not in "{(":
            return None
        if line.startswith("((") or line.startswith("( ("):
            return None          # (( )) is the arithmetic command, not a group
        opener = line[0]
        closer = "}" if opener == "{" else ")"
        depth = 0
        quote = None
        i = 0
        while i < len(line):
            c = line[i]
            if quote:
                if c == "\\" and quote == '"':
                    i += 2
                    continue
                if c == quote:
                    quote = None
                i += 1
                continue
            if c in "\"'":
                quote = c
                i += 1
                continue
            if c in "({":
                depth += 1
            elif c in ")}":
                depth -= 1
                if depth == 0:
                    if c != closer:
                        return None
                    inner = line[1:i].strip()
                    while inner.endswith(";"):
                        inner = inner[:-1].rstrip()
                    rest = line[i + 1:].strip()
                    if rest.startswith(";"):
                        rest = rest[1:].strip()
                    return ("brace" if opener == "{" else "subshell",
                            inner, rest)
            i += 1
        return None

    def run_in_subshell(self, text):
        """Run a line in a child process and return its exit status, so a
        cd, a variable or an exit inside `( ... )` cannot leak out."""
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        pid = os.fork()
        if pid == 0:
            # A same-line subshell has the same loop boundary as a script group.
            self._enter_subshell()
            self._loop_depth = 0
            try:
                st = self._run_line_inner(text, None)
            except SystemExit as e:
                st = e.code if isinstance(e.code, int) else 1
            except ReturnFunction as _ret:
                # RETURN-IN-SUBSHELL-1: `( return 9 )` inside a function ends
                # the subshell with 9, the way bash does. The generic arm
                # below turned every one of these into 1.
                st = _ret.status
            except BaseException:
                st = 1
            self._leave_subshell(st)
        _, status = os.waitpid(pid, 0)
        return status >> 8

    def run_script_in_subshell(self, lines):
        """Run lines in a child process through the script path, so blocks and
        case statements inside them are still gathered."""
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        pid = os.fork()
        if pid == 0:
            # BREAK-OUTSIDE-LOOP: a subshell is a fresh context, so a break in
            # it is the "no loop here" case even when its parent is in a loop.
            self._enter_subshell()
            self._loop_depth = 0
            try:
                st = self.run_script(lines)
            except SystemExit as e:
                st = e.code if isinstance(e.code, int) else 1
            except ReturnFunction as _ret:
                st = _ret.status
            except BaseException:
                st = 1
            self._leave_subshell(st)
        _, status = os.waitpid(pid, 0)
        return status >> 8

    def _top_level_cut(self, text):
        """1.21.223 (PAREN-GLUE-1): index of the first `&&`, `||` or `;` that
        is outside quotes and outside every `( )` or `{ }` group, else
        len(text). `! ( a && b )` is one pipeline, so the `&&` inside the
        group is not where the negated part ends."""
        masked = self._mask_quotes(text)
        depth = 0
        i = 0
        n = len(masked)
        while i < n:
            c = masked[i]
            if c in '({':
                depth += 1
            elif c in ')}':
                depth = depth - 1 if depth else 0
            elif depth == 0 and (masked.startswith('&&', i)
                                 or masked.startswith('||', i) or c == ';'):
                return i
            i += 1
        return n

    def _skip_operand(self, text, want):
        """Index of the next top-level `&&` (want='and') or `||` (want='or')
        or `;`, else len(text)."""
        masked = self._mask_quotes(text)
        depth = 0
        i = 0
        n = len(masked)
        while i < n:
            c = masked[i]
            if c in '({':
                depth += 1
            elif c in ')}':
                depth = depth - 1 if depth else 0
            elif depth == 0:
                if c == ';':
                    return i
                if masked.startswith('&&', i) and want == 'and':
                    return i
                if masked.startswith('||', i) and want == 'or':
                    return i
            i += 1
        return n

    def _run_and_or_tail(self, text, st, heredocs=None):
        """1.21.223 (PAREN-GLUE-1): carry a status into the rest of an and-or
        list, so `! ( true ) && echo C || echo D` runs the `||` branch the way
        bash does. Without this the negated status ended the list."""
        while True:
            text = text.strip()
            if not text:
                return st
            if text.startswith('&&'):
                text = text[2:].strip()
                if st != 0:
                    text = text[self._skip_operand(text, 'or'):]
                    continue
            elif text.startswith('||'):
                text = text[2:].strip()
                if st == 0:
                    text = text[self._skip_operand(text, 'and'):]
                    continue
            elif text.startswith(';'):
                text = text[1:].strip()
                if not text:
                    return st
                return self._run_line_inner(text, heredocs)
            else:
                return self._run_line_inner(text, heredocs)
            cut = self._top_level_cut(text)
            st = self._run_line_inner(text[:cut], heredocs)
            text = text[cut:]

    # INLINE-FN-1: the brace that ends a one-line function body is the one
    # that matches the brace after the name, found by depth. A greedy `.*\}`
    # ended the body at the last brace on the line, so `p(){ echo p; }; q(){`
    # became the first body; and because a `;` inside the body reached the
    # mid-line compound handoff first, `g(){ echo hi; for a in 1 2; do ...`
    # ran the prefix as a command and then executed the loop at top level.
    _FN_DEF_RE = re.compile(r'^\s*(?:function\s+)?([A-Za-z_][\w.:+-]*)\s*'
                            r'\(\s*\)\s*\{')

    def _split_fn_def(self, line):
        """(name, body, rest) for a complete one-line definition, else None.

        rest is whatever follows the closing brace (`; g`, `&& g`). None when
        the brace never closes on this line, so a multi-line definition keeps
        going to the block gatherer.
        """
        m = self._FN_DEF_RE.match(line)
        if not m:
            return None
        masked = self._mask_quotes(line)
        if len(masked) != len(line):
            masked = line
        start = masked.find('{', m.end() - 1)
        if start < 0:
            return None
        depth = 0
        for i in range(start, len(masked)):
            ch = masked[i]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return m.group(1), line[start + 1:i], line[i + 1:].strip()
        return None

    def _fmt_time(self, sec):
        """bash's default TIMEFORMAT: `0m0.002s`."""
        if sec < 0:
            sec = 0.0
        m = int(sec) // 60
        return '%dm%d.%03ds' % (m, int(sec) % 60, int(round((sec - int(sec)) * 1000)) % 1000)

    def _run_time_word(self, rest):
        """TIME-1: `time` is a reserved word, not a command.

        It runs the rest of the line in this shell, keeps its exit status, and
        prints real, user and sys on stderr the way bash does. Before this the
        word reached the command lookup, which answered `time: command not
        found` and lost the line.
        """
        import resource
        import time as _time
        sys.stdout.flush()
        sys.stderr.flush()
        _t0 = _time.monotonic()
        _u0 = resource.getrusage(resource.RUSAGE_SELF)
        _c0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        if rest:
            self.run_line(rest)
        _rc = self.last_status
        _wall = _time.monotonic() - _t0
        _u1 = resource.getrusage(resource.RUSAGE_SELF)
        _c1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        _user = ((_u1.ru_utime - _u0.ru_utime)
                 + (_c1.ru_utime - _c0.ru_utime))
        _sys = ((_u1.ru_stime - _u0.ru_stime)
                + (_c1.ru_stime - _c0.ru_stime))
        sys.stdout.flush()
        sys.stderr.write('real\t%s\nuser\t%s\nsys\t%s\n'
                         % (self._fmt_time(_wall), self._fmt_time(_user),
                            self._fmt_time(_sys)))
        sys.stderr.flush()
        self.last_status = _rc
        return _rc

    def _run_line_inner(self, line, heredocs=None):
        # RUNNER-DEPTH-1: the same safety belt as run_script, one level down.
        # A line that hands itself back inside this method does not pass
        # through run_script, so it used to walk the C stack to SIGSEGV.
        self._rli_depth = getattr(self, '_rli_depth', 0) + 1
        if self._rli_depth > 64:
            self._rli_depth -= 1
            sys.stderr.write('zeroshell: recursion limit: the line nested too '
                             'deep to run\n')
            self.last_status = 2
            return 2
        try:
            return self._run_line_inner_body(line, heredocs)
        finally:
            self._rli_depth -= 1

    def _run_line_inner_body(self, line, heredocs=None):
        # SELECT-IN-PIPELINE-1: `select` is dispatched by the script reader,
        # so a stage of a pipeline - which comes through this line reader -
        # never reached it and the name fell through to the command lookup
        # (`select: command not found`). Hand the line to the script reader,
        # which owns the select reader; it does not come back here for it.
        if re.match(r'^select\s+\w+', line):
            return self.run_script([line])
        # TIME-1: `time` is a reserved word, so it is read before any command
        # lookup. It has to be the whole first word: `times`, `timeout` and
        # `t=1` are untouched.
        _mtw = re.match(r'^time(?:\s+(.*))?$', line.strip(), re.S)
        if _mtw:
            return self._run_time_word((_mtw.group(1) or '').strip())
        # BRACE-TOKEN-ERROR-1: bash refuses `} }` and `{ | cat` before it runs
        # anything, and the whole line is refused, pipe stages included. This
        # has to sit above the group-tail split, because that split is what
        # used to run the `}` half of `{ } | }` as a command after the error.
        _bad = self._brace_token_error(line)
        if _bad is not None:
            sys.stderr.write("zeroshell: syntax error near unexpected token "
                             "`%s'\n" % _bad)
            self.last_status = 2
            return 2
        if line.strip().startswith('@'):
            # CSH-ARITH-TRACEBACK-1: the whole line used to go to the
            # arithmetic parser, so `@ n = 3 + 4; echo $n` fed the closing
            # semicolon to it and died with a Python traceback. The statement
            # ends at the first top-level `;` and the rest of the line runs.
            _aline = line.strip()
            _acut = self._top_level_cut(self._mask_quotes(_aline))
            _atail = ''
            if _acut and _acut > 0:
                _atail = _aline[_acut + 1:].strip()
                _aline = _aline[:_acut].strip()
            _ast = self.run_csh_arith(_aline)
            if _atail:
                return self._run_line_inner(_atail, heredocs)
            return _ast
        line = line.strip()
        if not line or line.startswith('#'):
            return 0
        # CSH-SETENV-THEN-ARITH-1: an `@` statement that is not first on the
        # line never reached the csh arithmetic handler above, so
        # `setenv E val; @ n = 3 + 4` set the variable and left `n` empty.
        # Cut before it and hand it back, so the handler sees a line that
        # starts with `@`.
        _am = re.search(r';\s*(?=@\s)', self._mask_quotes(line))
        if _am:
            _ahead = line[:_am.start()].strip()
            _atail = line[_am.end():].strip()
            if _ahead and _atail:
                self._run_line_inner(_ahead, heredocs)
                return self._run_line_inner(_atail, heredocs)
        # NEG-BRACE-AFTER-1: `echo hi; ! { true; }` ran `!` as a command name
        # and answered 127, because the statement split further down cut the
        # line inside the group and handed `!` a plain argv. A negated
        # compound that is not first on the line is cut off here and handed
        # back on its own, so the `^!\s+` handler below sees a line that
        # starts with the `!` and takes the group whole. Lines that already
        # start with `!` are untouched: this only fires on a `;` before it.
        _nm = re.search(r';\s*(?=(?:!\s+)+(?:\{|if\b|for\b|while\b|until\b|case\b|select\b))',
                        self._mask_quotes(line))
        if _nm:
            _nhead = line[:_nm.start()].strip()
            _ntail = line[_nm.end():].strip()
            if _nhead and _ntail:
                self._run_line_inner(_nhead, heredocs)
                return self._run_line_inner(_ntail, heredocs)
        # 1.21.260 CASE-NESTED-ONELINE-1: a case that opens and closes on this
        # one line runs whole, from a script or from the prompt, through the
        # same reader. Anything before it on the line runs first, so
        # `v=...; case "$v" in ... esac` is not split at the inner `;;`.
        _mc = re.search(r'(?:^|;)\s*(case\s.+?\s+in\s+.+?\s*esac)\s*$', line, re.S)
        if _mc:
            _prefix = line[:_mc.start()].strip().strip(';').strip()
            if _prefix:
                self._run_line_inner(_prefix, heredocs)
            self._run_case_core([_mc.group(1)], 1, _mc.group(1))
            return self.last_status
        # 1.21.44: `{ ...; }` runs in this shell, `( ... )` in a child, so
        # cd and variables set inside a subshell do not leak out.
        grp = self._split_group(line)
        # 1.21.219 (PIPE-SUB-1): a `( ... )` on the left of a pipe is a
        # pipeline stage, not a group with a stray tail. The group path ran
        # the subshell on the terminal and then ran `| cmd` as a line of its
        # own, so `( printf b ) | wc -l` printed b and then 0. Leaving the
        # group unclaimed sends the whole line to the pipeline path, where
        # _is_compound_stage already runs a stage that starts with `(` in a
        # forked child with the pipe on fd 0/1.
        # 1.21.223 (PIPE-SUB-1): a pipe or a redirection after the `)` belongs
        # to the same command. The pipeline path hands the group the pipe or
        # the file as a stage; the group path ran the subshell on the terminal
        # and then ran the redirect as a line of its own, so
        # `( printf "r\n" ) > /dev/null` printed r.
        if grp and line.startswith('(') and not getattr(
                self, '_in_compound_stage', False) and (
                grp[2].lstrip().startswith('|')
                or re.match(r'^(?:<|>|[12]?>>?|&>)', grp[2].lstrip())):
            grp = None
        if grp:
            kind, inner, rest = grp
            # 1.21.211 (REPL-HD-1): `{ cmd ; } < file`, `{ cmd ; } << EOF` and
            # `{ cmd ; } | next` typed at the prompt are one command with a
            # tail, not a group followed by a stray redirect. The old split ran
            # the group on the terminal and then ran `<< EOF` as a line of its
            # own, so cat read the tty (SIGTTIN, "[1] Stopped cat"). A here-doc
            # body the REPL already read is written to a temp file and the tail
            # becomes `< path`.
            if kind == "brace" and rest and re.match(
                    r'^(?:<|>|&>|\||[12]?>>?)', rest):
                # STREAM-ORDER-1: the redirect tail is the redirect only.
                # Everything after the first top-level `;` is the next command
                # on the line and runs after the group; before this the whole
                # rest went into the tail and those commands never ran.
                _mrest = self._mask_quotes(rest)
                _cut = self._top_level_cut(_mrest)
                if _cut is None or _cut < 0:
                    _cut = len(rest)
                _after_group = rest[_cut:].strip()
                _tail = rest[:_cut].strip()
                _tmp = None
                _hm = re.search(r'<<-?\s*[\'\"]?(\w+)[\'\"]?', _tail)
                if _hm and heredocs and _hm.group(1) in heredocs:
                    _fd, _tmp = tempfile.mkstemp(prefix='zeroshell-hd-')
                    with os.fdopen(_fd, 'w') as _f:
                        _f.write(heredocs[_hm.group(1)])
                    _tail = (_tail[:_hm.start()] + '< ' + _tmp
                             + _tail[_hm.end():]).strip()
                _pm = re.match(r'^(.*?)\|\s*(.+)$', _tail)
                _pipe = _pm.group(2).strip() if _pm else ''
                _redir = _pm.group(1).strip() if _pm else _tail
                try:
                    self._run_group_tail('{ ' + inner + ' ; }', _redir, _pipe)
                finally:
                    if _tmp:
                        try:
                            os.unlink(_tmp)
                        except OSError:
                            pass
                if _after_group:
                    return self._run_line_inner(
                        _after_group.lstrip(';').strip(), heredocs)
                return self.last_status
            if kind == "brace":
                st = self._run_line_inner(inner, heredocs) if inner else 0
            elif '\n' in inner:
                # 1.21.260 TRAP-EXIT-MULTILINE-1: a subshell body that came in
                # on more than one line runs through the script path in the
                # child, so each line is a command and a block inside it still
                # gathers.
                st = self.run_script_in_subshell(inner.splitlines())
            else:
                st = self.run_in_subshell(inner)
            self.last_status = st
            if rest:
                st = self._run_line_inner(rest, heredocs)
            return st
        # 1.21.43: `!` inverts the status of the command or pipeline that
        # follows it, up to the next ';'. `! ! cmd` inverts twice. Handled
        # here so it works in front of a pipeline, a condition, or a single
        # command alike.
        # 1.21.210: `!` negates the pipeline that follows it, not the whole
        # and-or list. The old pattern took everything up to the next `;`,
        # so `! t && printf X` ran `t && printf X` and inverted the result:
        # X printed and the status came out right, which is why the line
        # looked correct while the branch had already run. nvm's
        # `if ! nvm_has "curl" && ! nvm_has "wget"` took that path and told
        # the user curl was missing. The list now continues with the negated
        # status, so && and || decide on the negated value.
        if re.match(r'^!\s+', line):
            # COMPOUND-POS-1: a compound right after `!` is the whole negated
            # part, closers and inner `;` included. Cutting at the first
            # top-level `;` split `! while false; do :; done` inside the loop.
            # `! ! cmd` negates twice: strip every leading `!` first, so the
            # compound check sees the real first word.
            _body = line.strip()
            _neg = 0
            while True:
                _mm = re.match(r'^!\s+', _body)
                if not _mm:
                    break
                _neg += 1
                _body = _body[_mm.end():].strip()
            _end = None
            if re.match(r'^(if|for|while|until|case|select)\b', _body):
                _end = self._compound_end(_body)
            elif _body.startswith('{'):
                _d = 0
                for _i, _c in enumerate(self._mask_quotes(_body)):
                    if _c == '{':
                        _d += 1
                    elif _c == '}':
                        _d -= 1
                        if _d == 0:
                            _end = _i + 1
                            break
            if _end is not None:
                seg = _body[:_end]
                rest = _body[_end:].strip()
            else:
                cut = self._top_level_cut(_body)
                seg = _body[:cut].strip()
                rest = _body[cut:].strip()
            st = self._run_line_inner(seg, heredocs)
            if _neg % 2:
                st = 1 if st == 0 else 0
            self.last_status = st
            if rest:
                st = self._run_and_or_tail(rest, st, heredocs)
            return st
        # one-line function definition typed at the prompt: f() { cmds; }
        if re.match(r'^[A-Za-z_]\w*\s*\(\s*\)\s*\{.*\}\s*(;.*)?$', line):
            self.run_script([line])
            return self.last_status
        # complete one-line compound commands typed at the prompt
        if re.match(r'^(if|for|while|until)\b', line):
            if self._compound_end(line) is not None:
                self.run_script([line])
                return self.last_status
        elif re.search(r';\s*(if|for|while|until|case|select)\b',
                       self._mask_quotes(line)):
            # compound command starting mid-line: n=3; while c; do ..; done
            # NEST-LOOP-IN-COMPOUND-1: a `; for` inside a command
            # substitution is not a handoff. Handing `echo $( { ...; for ...
            # } )` back to run_script sent the same line round for ever, which
            # ended in a stack overflow instead of an answer.
            _mc2 = re.search(r';\s*(if|for|while|until|case|select)\b',
                             self._mask_quotes(line))
            _pre = line[:_mc2.start()] if _mc2 else ''
            if self._cmdsubst_depth(_pre) <= 0 and self._paren_balance(_pre) <= 0:
                self.run_script([line])
                return self.last_status
        # 1.21.223 (COMPOUND-POS-1): a brace group after `;` in a list runs in
        # this shell, the same as one at the start of a line. `_split_group`
        # owns that; the list is split at the `;` that opens the group and the
        # group goes back through this method.
        if not getattr(self, '_in_brace_list', False):
            _brm = re.search(r';\s*\{', self._mask_quotes(line))
            if _brm and line[:_brm.start()].strip():
                _pref = line[:_brm.start()].strip()
                _rest = line[_brm.start() + 1:].strip()
                self._in_brace_list = True
                try:
                    self._run_line_inner(_pref, heredocs)
                    return self._run_line_inner(_rest, heredocs)
                finally:
                    self._in_brace_list = False

        # 1.21.219 (HIST-1): only the typed line is expanded and only it goes
        # into the history list; bash does neither for text that came from a
        # file, an eval or a function body.
        if getattr(self, '_rli_prompt', False):
            expanded = self.history_expand(line)
            if expanded is None:
                return 1
            line = self.abbr_expand(expanded)
            if line.strip():
                if not (self.options.get('HIST_IGNORE_DUPS') and self.hist_list
                        and self.hist_list[-1] == line.strip()):
                    self.hist_list.append(line.strip())
        else:
            line = self.abbr_expand(line)

        # SET-ARG-SWALLOW-1: the csh and fish `set` handlers below read the
        # whole line, so a trailing `; command` used to be eaten by the set:
        # `set foo; echo AFTER` printed nothing and exited 0. The set statement
        # is cut off at the first top-level `;` and handled on its own, then the
        # rest of the line runs, so `set -gx FOO bar; echo "$FOO"` keeps the
        # fish meaning of the set and still runs the echo.
        if re.match(r'\s*set\s', line):
            _scut = self._top_level_cut(self._mask_quotes(line))
            if _scut and 0 < _scut < len(line) - 1:
                _shead = line[:_scut].strip()
                _stail = line[_scut + 1:].strip()
                if _shead and _stail and _shead != line:
                    self._run_line_inner(_shead, heredocs)
                    return self._run_line_inner(_stail, heredocs)
        _multi = False
        # csh-style variable set: set var = value
        m = None if _multi else re.match(r'^set\s+([A-Za-z_]\w*)\s+=\s+(.*)$', line)
        if m:
            os.environ[m.group(1)] = self.expand_vars(m.group(2).strip())
            return 0

        # fish-style set: set [-U] var value... | set -e var | set var
        m = None if _multi else re.match(r'^set\s+(-[Ugxue]+\s+)?([A-Za-z_]\w*)\s*(.*)$', line)
        if m and m.group(3) and not m.group(3).startswith('='):
            flag, name, rest = m.group(1), m.group(2), m.group(3)
            if flag and 'u' in flag:
                # fish: set -u NAME unsets, the same as set -e NAME
                os.environ.pop(name, None)
                self.universal.pop(name, None)
                self._save_universal()
                return 0
            val = self.expand_vars(rest.strip())
            os.environ[name] = val
            if flag and 'U' in flag:
                self.universal[name] = val
                self._save_universal()
            return 0
        m = None if _multi else re.match(r'^set\s+-[Ugxe]*u[Ugxe]*\s+([A-Za-z_]\w*)\s*$', line)
        if m:
            # fish: set -u NAME unsets, the same as set -e NAME
            os.environ.pop(m.group(1), None)
            self.universal.pop(m.group(1), None)
            self._save_universal()
            return 0
        m = None if _multi else re.match(r'^set\s+-e\s+([A-Za-z_]\w*)$', line)
        if m:
            os.environ.pop(m.group(1), None)
            self.universal.pop(m.group(1), None)
            self._save_universal()
            return 0
        m = None if _multi else re.match(r'^set\s+(-[Ugxue]+\s+)?([A-Za-z_]\w*)\s*$', line)
        if m and ' ' in line.strip():
            name = m.group(2)
            print('%s=%s' % (name, os.environ.get(name, '')))
            return 0

        # bash arithmetic command: (( expr )) - rewrite as a builtin call so
        # it works mid-chain too: (( x > 1 )) && echo big
        line = re.sub(r'(?<!\$)\(\((.+?)\)\)', r"__arith__ '\1'", line)

        # coproc [NAME] { body }: keep the whole block, `;` inside it is part of it
        m = re.match(r'^coproc(?:\s+([A-Za-z_]\w*))?\s*\{(.*)\}\s*$', line, re.S)
        if m:
            return self._coproc_block(m.group(1) or 'COPROC', m.group(2))
        # one-line function definition: name() { ... }   (_FN_NAME)
        line = re.sub(r'^function\s+([A-Za-z_][\w.:+-]*)\s*(?:\(\s*\))?\s*\{',
                      r'\1() {', line)
        _fd = self._split_fn_def(line)
        if _fd:
            _fn, _fbody, _frest = _fd
            body = _fbody.strip().rstrip(';')
            self.functions[_fn] = [body] if body else []
            _tail = _frest.lstrip(';').strip()
            if _tail and not _frest[:1] in '&|':
                return self.run_line(_tail)
            if _tail:
                return 0 if _frest[:1] == '&' else self.run_line(_tail.lstrip('&|').strip())
            return 0

        # 1.21.216 (BASH-4): a one-line brace group after `&&` or `||`. The
        # `{` reached the tokenizer as a word and ran as a command, so the
        # branch never ran. nvm.sh:1221 writes
        # `if [ ... ] && { ...; }; then` inside the `{ ... } &` blocks of
        # `nvm ls`. The group becomes a generated function and the line keeps
        # its tail.
        if '&&' in line or '||' in line:
            line = self._inline_paren_groups(line)

            def _inline_group(m):
                _name = '_zs_ig_%d' % len(self.functions)
                self.functions[_name] = [m.group(2).strip()]
                return m.group(1) + ' ' + _name
            _ig_atom = r'(?:\$\{[^{}]*\}|[^{}])'
            line = re.sub(r'(&&|\|\|)\s*\{(' + _ig_atom + r'*)\}', _inline_group, line)

        tokens = lex(line)
        seqs = self.parse_line(tokens)
        heredoc_tmps = []
        status = self.last_status
        for _ei, entry in enumerate(seqs):
            connector, pipeline, background = entry[0], entry[1], entry[2]
            if connector == '&&' and self.last_status != 0:
                continue
            if connector == '||' and self.last_status == 0:
                continue
            for words, redirs in pipeline:
                if 'heredoc_tag' in redirs:
                    tag = redirs.pop('heredoc_tag')
                    body = (heredocs or {}).get(tag, '')
                    fd, path = tempfile.mkstemp(prefix='zeroshell-heredoc-')
                    with os.fdopen(fd, 'w') as f:
                        f.write(body)
                    redirs['in'] = path
                    heredoc_tmps.append(path)
                if 'herestring' in redirs:
                    content = self._redir_path(redirs, 'herestring') + '\n'
                    redirs.pop('herestring', None)
                    fd, path = tempfile.mkstemp(prefix='zeroshell-herestr-')
                    with os.fdopen(fd, 'w') as f:
                        f.write(content)
                    redirs['in'] = path
                    heredoc_tmps.append(path)
            # TRACE-EXPAND-1: a compound header is traced here, before it
            # runs; its body commands are traced by the runner as each one
            # executes, and a simple command is traced by the runner too, so
            # the trace comes before that command's output, as bash does.
            _trace_on = self.set_flags.get('xtrace')
            if _trace_on and re.match(r'^(for|while|until|if|case|select)\b', line):
                sys.stderr.write('+ %s\n' % (line,))
            self._trace_text = None
            status = self.run_pipeline(pipeline, background)
            self.last_status = status
            # set -e: a failing command ends the script, unless it is the
            # left half of a && / || chain, is backgrounded, or runs where
            # errexit does not apply (a condition, a negated pipeline)
            if not self.running or getattr(self, 'stop_script', False):
                # exit ran, or ${x:?} fired: the rest of this line must not run
                self.stop_script = True
                break
            nxt = seqs[_ei + 1][0] if _ei + 1 < len(seqs) else None
            if (status != 0 and self.set_flags.get('errexit')
                    and self.errexit_ctx == 0 and not background
                    and nxt not in ('&&', '||')):
                self.stop_script = True
                break
        for p in heredoc_tmps:
            try:
                os.unlink(p)
            except OSError:
                pass
        self.last_status = status
        return status

    # ----- script execution with blocks --------------------------------

    def _pat_eq(self, value, pat):
        """`==` and case matching, honouring shopt -s nocasematch."""
        ci = bool(self.shopt.get('nocasematch'))
        if re.search(r'[*?[]', pat):
            if ci:
                return fnmatch.fnmatchcase(value.lower(), pat.lower())
            return fnmatch.fnmatchcase(value, pat)
        if ci:
            return value.lower() == pat.lower()
        return value == pat

    def run_cond(self, text):
        """Run a condition with errexit suspended (bash: `if false`)."""
        self.errexit_ctx += 1
        try:
            return self.run_line(text)
        finally:
            self.errexit_ctx -= 1

    def run_script(self, lines):
        # a fresh top-level script starts with a clean stop flag; nested
        # calls (function bodies, block bodies) must not clear it
        if getattr(self, '_rs_depth', 0) == 0:
            self.stop_script = False
        # 1.21.219 (HIST-1): text from a file, an eval or a function body is
        # never history-expanded, the way bash never expands it either.
        _prev_prompt = getattr(self, '_rli_prompt', False)
        self._rli_prompt = False
        # RUNNER-DEPTH-1: a safety belt, not a fix. A command that re-enters
        # the script runner (a function that calls itself, or a line that
        # hands itself back) used to walk the C stack until the process died
        # with SIGSEGV. The limit is reported the way bash reports its own
        # nesting limit, so a runaway script fails with a message instead of
        # killing the shell. 64 is deep enough for a real recursive function
        # and shallow enough that the Python stack under it cannot blow.
        if getattr(self, '_rs_depth', 0) >= 64:
            sys.stderr.write('zeroshell: recursion limit: nested script calls '
                             'went more than 64 deep\n')
            self.last_status = 2
            return 2
        self._rs_depth = getattr(self, '_rs_depth', 0) + 1
        try:
            return self._run_script_body(lines)
        finally:
            self._rs_depth -= 1
            self._rli_prompt = _prev_prompt

    @staticmethod
    def _open_quote(text):
        """1.21.210: 'sq' or 'dq' when a quoted string is still open at the
        end of text, else None. Used to keep a multi-line quoted argument in
        one piece, the way bash does. A $(...) or $(...) inside double quotes
        is skipped as a unit, because its own quotes do not close the outer
        one (`INFO="$(which "${C}")"` is one string)."""
        def skip_parens(s, i):
            depth = 0
            n = len(s)
            while i < n:
                ch = s[i]
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        return i + 1
                i += 1
            # 1.21.216 (BASH-4): -1 means the `)` is not on this text yet.
            # Callers must not treat the rest of the text as consumed.
            return -1

        q = None
        i = 0
        n = len(text)
        while i < n:
            c = text[i]
            if q == 'sq':
                if c == "'":
                    q = None
                i += 1
                continue
            if c == '\\':
                i += 2
                continue
            if c == '$' and i + 1 < n and text[i + 1] == '(':
                _end = skip_parens(text, i + 1)
                # 1.21.216 (BASH-4): the `)` is on a later line, so the
                # `$(` must not swallow the quotes that follow it here.
                i = _end if _end >= 0 else i + 1
                continue
            if q == 'dq':
                if c == '"':
                    q = None
                i += 1
                continue
            if c == "'":
                q = 'sq'
            elif c == '"':
                q = 'dq'
            elif c == '#' and (i == 0 or text[i - 1].isspace()):
                break
            i += 1
        return q

    @staticmethod
    def _odd_backslash(text):
        """True when text ends with an odd number of backslashes, so the last
        one escapes the newline that follows it."""
        return (len(text) - len(text.rstrip('\\'))) % 2 == 1

    def _paren_balance(self, text):
        """Bare `(` minus `)` outside quotes."""
        masked = self._mask_quotes(text)
        return masked.count('(') - masked.count(')')

    @staticmethod
    def _cmdsubst_depth(text):
        """How many `$(` are still open at the end of text.

        Inside a substitution the content is shell code, so a quote does not
        shield its parens: `$( ... sed -e " ... " )` closes on the `)` even
        though a double quote was opened inside it. Counting `)` only outside
        quotes left the depth stuck at 1, which is what glued the line after
        nvm.sh's substitution onto the command before it."""
        depth = 0
        q = None
        i = 0
        n = len(text)
        while i < n:
            c = text[i]
            if c == '\\':
                i += 2
                continue
            if depth > 0:
                if c == '$' and i + 1 < n and text[i + 1] == '(':
                    depth += 1
                    i += 2
                    continue
                if c == '(':
                    depth += 1
                elif c == ')':
                    depth -= 1
                i += 1
                continue
            if q == 'sq':
                if c == "'":
                    q = None
                i += 1
                continue
            if c == "'" or c == '"':
                q = c
                i += 1
                continue
            if c == '#' and (i == 0 or text[i - 1].isspace()):
                break
            if c == '$' and i + 1 < n and text[i + 1] == '(':
                depth += 1
                i += 2
                continue
            i += 1
        return depth

    def _still_open(self, buf):
        """Why the next line belongs to this command, or None when it does not.
        Every continuation rule of bash's reader that spans lines is answered
        here, from one buffer."""
        q = self._open_quote(buf)
        if q is not None:
            if q == 'dq' and self._odd_backslash(buf):
                return 'bs'
            return 'quote'
        if self._cmdsubst_depth(buf) > 0:
            return 'bs' if self._odd_backslash(buf) else 'subst'
        _t = buf.strip()
        # a bare `(` block is NOT joined here: its body is gathered by the
        # block gatherer, which runs it in a child. Joining it into one line
        # swallowed the whole case/for/if structure around it, and nvm.sh
        # then ran `esac`, `else` and `fi` as commands.
        # 1.21.260: a `( ... )` typed at the prompt continues until it closes,
        # the same rule the script reader applies. Without this the REPL ran
        # the first line as a command and the rest as lines of their own, so
        # the interactive shell still hit the compound-depth guard on
        # `( trap ... EXIT` after the script path was fixed.
        if _t.startswith('(') and not _t.startswith('((') \
                and self._paren_balance(buf) > 0:
            return 'paren'
        if re.match(r'^[A-Za-z_]\w*\+?=\(', _t) and self._paren_balance(buf) > 0:
            return 'array'
        # 1.21.216 (BASH-17): `if ... && (` on one line continues until the
        # group closes, so the header arrives whole
        if re.search(r'(?:\|\||&&)\s*\(', _t) and self._paren_balance(buf) > 0:
            return 'paren-after-op'
        if re.search(r'(?:\|\||&&|\|)\s*$', _t):
            return 'op'
        if self._odd_backslash(buf):
            return 'bs'
        return None

    def _join_script_lines(self, lines):
        """1.21.216 (BASH-4): one buffer, no pop, no glue.

        The old joiner kept `pending` and also appended to `joined` and popped
        it back (`joined.pop() + _l`) when a continuation crossed a line that
        closed a quote, so the next line was glued onto an older command with
        no separator and `_cont` stayed set across lines. nvm.sh:1504 - a
        `$( )` holding a multi-line double-quoted sed script whose closing
        quote is followed by a `\\` - is exactly that shape.
        """
        out = []
        buf = ''
        sep = ''
        for raw in lines:
            if not buf:
                # a comment is a comment to the end of its line, so a `|` or a
                # `\\` at the end of one continues nothing
                if raw.lstrip().startswith('#'):
                    out.append(raw)
                    continue
                buf = raw
            elif sep:
                buf = buf + sep + raw
            else:
                buf = buf + raw
            state = self._still_open(buf)
            if state is None:
                out.append(buf)
                buf = ''
                sep = ''
                continue
            if state == 'bs':
                # the backslash escapes the newline: both go away
                buf = buf[:-1]
                sep = ''
                continue
            sep = ' ' if state in ('op', 'array') else '\n'
        if buf:
            out.append(buf)
        return out

    def _paren_balance(self, text):
        """How many `(` are still open at the end of text, with quoted text
        masked out. 1.21.260 TRAP-EXIT-MULTILINE-1."""
        masked = self._mask_quotes(text)
        depth = 0
        for ch in masked:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth = depth - 1 if depth else 0
        return depth

    def _run_script_body(self, lines):
        # tolerate pasted input: an entry may hold several physical lines
        lines = [s for l in lines for s in str(l).split('\n')]
        # 1.21.210: join a backslash-newline continuation before anything
        # looks at the line. nvm's install.sh continues a command with `\` and
        # ends the continuation with `|| {`, and splitting it ran the tail as
        # its own command, so `${INSTALL_DIR}` was empty and the group body
        # ran outside the group.
        lines = self._join_script_lines(lines)
        i = 0
        while i < len(lines):
            # a compound (if/for/while/case) returns to this loop directly,
            # so the stop flag is checked here and not only after run_line
            if not self.running or getattr(self, 'stop_script', False):
                break
            line = self._strip_comment(lines[i].strip())
            i += 1
            if ((getattr(self, '_rs_depth', 0) == getattr(self, '_line_depth', 1)
                    and getattr(self, 'script_name', None))
                    or getattr(self, 'sourcing', 0)):
                # BASH_SOURCE-LINENO-1: a sourced file counts its own lines
                # too, so LINENO means something inside it.
                self.line_no = i
            if not line or line.startswith('#'):
                continue
            # SIBLING-FUNC-DEF-1: `h; k() { ... }` - a function definition after
            # a `;` on the same line - is a definition, not a command. The
            # reader only looks for one at the start of a line, so the head
            # ran and the definition came out as `k(): command not found`.
            _fm = re.search(r';\s*(?=[A-Za-z_][\w.:+-]*\s*\(\s*\)\s*\{)',
                            self._mask_quotes(line))
            if _fm and line[:_fm.start()].strip():
                lines.insert(i, line[_fm.end():].strip())
                line = line[:_fm.start()].strip()

            # 1.21.260 TRAP-EXIT-MULTILINE-1: a subshell that opens with a
            # command on the same line as the paren and continues on later
            # lines was run as that one unbalanced line, which the pipeline
            # path forked and re-ran until the depth guard refused it. Gather
            # to the matching `)` first, the way the block readers do.
            if (line.startswith('(') and not line.startswith('((')
                    and self._paren_balance(line) > 0):
                _buf = [lines[i - 1]]
                while i < len(lines) and self._paren_balance('\n'.join(_buf)) > 0:
                    _buf.append(lines[i])
                    i += 1
                line = '\n'.join(_buf).strip()
            # 1.21.260 CASE-NESTED-ONELINE-1: a case that opens and closes on
            # this one line runs whole. The splitters below cut at the first
            # inner `;; esac`, which left the outer header without its tail and
            # ran `;; esac` as a command of its own.
            _mc = re.search(r'(?:^|;)\s*(case\s.+?\s+in\s+.+?\s*esac)\s*$', line, re.S)
            if _mc:
                _prefix = line[:_mc.start()].strip().strip(';').strip()
                if _prefix:
                    self._run_line_inner(_prefix, None)
                self._run_case_core([_mc.group(1)], 1, _mc.group(1))
                continue
            # 1.21.52: redirect / pipe after a one-line { }, if..fi, case..esac
            _mb = re.search(r';\s*\{\s', self._mask_quotes(line))
            if _mb and not re.match(r'^(\{\s|if\b|for\b|while\b|until\b|case\b|select\b)', line) \
                    and self._group_tail(line[_mb.start() + 1:].strip()):
                self.run_line(line[:_mb.start()])
                lines.insert(i, line[_mb.start() + 1:].strip())
                continue
            if re.match(r'^(\{\s|if\b|case\b|for\b|while\b|until\b)', line):
                _gr = self._group_tail(line)
                if _gr:
                    _head, _tail, _pipe, _rest = _gr
                    if _rest:
                        lines.insert(i, _rest)
                    # 1.21.210: `{ cmd; } | while read -r L; do` opens a
                    # compound on the pipe and the body is on the lines that
                    # follow. Passing the pipe through alone ran `while`,
                    # `do` and `done` as commands of their own.
                    if _pipe and re.match(
                            r'(if|for|while|until|case|select)\b', _pipe):
                        _pop = re.match(r'(if|for|while|until|case|select)\b',
                                        _pipe).group(1)
                        _pcl = {'if': 'fi', 'case': 'esac'}.get(_pop, 'done')
                        _pblk = [_pipe]
                        _pd = (len(re.findall(r'\b%s\b' % _pop, _pipe))
                               - len(re.findall(r'\b%s\b' % _pcl, _pipe)))
                        while i < len(lines) and _pd > 0:
                            _pl = lines[i]
                            i += 1
                            _pblk.append(_pl.strip())
                            _pd += (len(re.findall(r'\b%s\b' % _pop, _pl))
                                    - len(re.findall(r'\b%s\b' % _pcl, _pl)))
                        _pipe = '; '.join(_x for _x in _pblk if _x)
                    # 1.21.211 (BRACE-2): `{ cat ; } << EOF` carries a
                    # here-doc on the closing brace of a one-line group. The
                    # body lives on the lines after it, and nothing gathered
                    # it, so the group ran with no input.
                    _hd_tag = self._heredoc_tag(_tail) if _tail else None
                    if _hd_tag:
                        _hd_body = []
                        while i < len(lines):
                            _hl = lines[i]
                            i += 1
                            if _hl.strip() == _hd_tag:
                                break
                            _hd_body.append(_hl)
                        _hfd, _hpath = tempfile.mkstemp(prefix='zeroshell-grp-hd-')
                        with os.fdopen(_hfd, 'w') as _hf:
                            _hf.write('\n'.join(_hd_body) + '\n')
                        _tail = re.sub(r'<<-?\s*[\'\"]?' + re.escape(_hd_tag)
                                       + r'[\'\"]?', '< ' + _hpath, _tail)
                        self._grp_tmp_paths = getattr(self, '_grp_tmp_paths', [])
                        self._grp_tmp_paths.append(_hpath)
                    self._run_group_tail(_head, _tail, _pipe)
                    continue

            # INLINE-FN-1: a one-line function definition is one unit, and it
            # is recognised here, before the mid-line compound handoff below
            # can cut it at a `;` inside its own body.
            _fd = self._split_fn_def(line)
            if _fd:
                _fn, _fbody, _frest = _fd
                self.functions[_fn] = [_fbody.strip()] if _fbody.strip() else []
                if _frest:
                    if _frest[0] in '&|':
                        # the definition itself succeeds, so `&& g` runs and
                        # `|| g` does not; `true` carries that status.
                        lines.insert(i, 'true ' + _frest)
                    else:
                        lines.insert(i, _frest.lstrip(';').strip())
                continue

            # 1.21.210: a compound that starts after a pipe and spans lines.
            # `printf x | while read v; do` ... `done` is one pipeline whose
            # last stage is a loop; in a script the loop's lines were run as
            # top-level commands (`while: command not found`). The block is
            # collected to its closer and run as one line, which is how bash
            # parses it. Interactive input never hit this because the line
            # editor hands over the whole block at once.
            _pc = re.search(r'(?<!\|)\|(?!\|)\s*'
                            r'(if|for|while|until|case|select)\b',
                            self._mask_quotes(line))
            # 1.21.210: a line that opens a brace group with content after the
            # `{` and leaves the group open belongs to the group gatherer below.
            # A `| while` inside that group is part of the group body, not a
            # pipeline whose head is this line: matching here threw away the
            # group head and the here-doc on its closer.
            if _pc and not re.match(r'^(if|for|while|until|case|select)\b', line) \
                    and not (line.startswith('{')
                             and self._brace_delta(self._mask_quotes(line)) > 0):
                _op = _pc.group(1)
                _closer = {'if': 'fi', 'for': 'done', 'while': 'done',
                           'until': 'done', 'case': 'esac',
                           'select': 'done'}[_op]
                _depth = 0
                _blk = []
                _closed = False
                while i <= len(lines):
                    _cur_l = lines[i - 1] if _blk == [] else lines[i - 1]
                    _blk.append(_cur_l)
                    _m2 = self._mask_quotes(' '.join(_blk))
                    _depth = 0
                    for _w in re.findall(r'\b(?:%s|%s)\b' % (_op, _closer), _m2):
                        _depth += 1 if _w == _op else -1
                    if _depth <= 0 and len(_blk) > 1:
                        _closed = True
                        break
                    if i >= len(lines):
                        break
                    i += 1
                if _closed:
                    self.run_line('; '.join(x.strip() for x in _blk))
                    continue
                i = i - len(_blk) + 1
            # compound command starting mid-line: n=3; while c; do ..; done
            if not re.match(r'^(if|for|while|until|case|select)\b', line):
                masked = self._mask_quotes(line)
                mm = re.search(
                    r'(?P<conn>;|&&|\|\|)\s*'
                    r'(?P<op>if|for|while|until|case|select)\b', masked)
                # NEST-LOOP-IN-COMPOUND-1: a compound inside an open brace
                # group or subshell is part of that group, not a handoff.
                # Handing `{ echo a; for ...` off ran `{ echo a` as a
                # command and the `}` closed nothing, so the commands before
                # the loop were lost and `{`/`}` reported "command not found".
                if mm:
                    _pm = self._mask_quotes(line[:mm.start()])
                    if self._brace_delta(_pm) > 0 or self._paren_balance(_pm) > 0:
                        mm = None
                if mm:
                    # 1.21.223 (PAREN-GLUE-1): `&&` and `||` hand off the
                    # same way `;` does. nvm's `TARBALL=... && if ! ( ... )`
                    # never reached the block path because only `;` was
                    # recognised, so `if` ran as a command.
                    _pref = line[:mm.start()]
                    _st = (self.run_line(_pref) if _pref.strip()
                           else self.last_status)
                    _conn = mm.group('conn') or mm.group('conn2')
                    _go = (_conn == ';' or (_conn == '&&' and _st == 0)
                           or (_conn == '||' and _st != 0))
                    _kind = mm.group('op') or '{'
                    _comp = line[mm.start('op') if mm.group('op')
                                 else mm.start('brace'):].strip()
                    if _go:
                        lines.insert(i, _comp)
                    else:
                        # bash never runs the compound, so its body must not
                        # run as top-level lines either.
                        _cl = {'if': 'fi', 'for': 'done', 'while': 'done',
                               'until': 'done', 'case': 'esac',
                               'select': 'done', '{': '}'}[_kind]
                        _op = _kind
                        _mk = self._mask_quotes(_comp)
                        _d = (len(re.findall(r'\b%s\b' % _op, _mk))
                              - len(re.findall(r'\b%s\b' % _cl, _mk)))
                        while _d > 0 and i < len(lines):
                            _m3 = self._mask_quotes(lines[i])
                            i += 1
                            _d += (len(re.findall(r'\b%s\b' % _op, _m3))
                                   - len(re.findall(r'\b%s\b' % _cl, _m3)))
                    continue
            else:
                # trailing commands after a complete compound: if ..; fi; echo x
                end = self._compound_end(line)
                if end is not None and line[:end].rstrip().endswith('done'):
                    # 1.21.51: a redirect after `done` belongs to the loop
                    _rm = re.match(
                        r'(?:\s+(?:[12&]?>>?\s*[^\s;]+|2>&1))+',
                        self._mask_quotes(line)[end:])
                    if _rm:
                        end += _rm.end()
                if end is not None and line[end:].strip():
                    # 1.21.228 (REDIR-QVAR-2): a redirect or a pipe after the
                    # closer belongs to the compound - `done < "$f"` - so it
                    # stays on the line and the block runner attaches it.
                    # Splitting it off here ran the target as a command.
                    _rest = line[end:].strip()
                    if not re.match(r'^(?:<|>|&>|>\||\|(?!\|))', _rest):
                        lines.insert(i, _rest)
                        line = line[:end].strip()

            m = re.match(r'^coproc(?:\s+([A-Za-z_]\w*))?\s*\{(.*)\}\s*$', line)
            if m and m.group(2).strip():
                self.last_status = self._coproc_block(m.group(1) or 'COPROC', m.group(2))
                continue
            # `function NAME { ... }` / `function NAME() { ... }` -> `NAME() { ... }`
            line = re.sub(r'^function\s+([A-Za-z_][\w.:+-]*)\s*(?:\(\s*\))?\s*\{',
                          r'\1() {', line)
            # INLINE-FN-1: a complete one-line definition was already taken
            # by _split_fn_def at the top of the loop; what reaches here has a
            # body that closes on a later line.

            # 1.21.210: a group that opens at the END of a line, after `||`,
            # `&&` or `;`: `command git ... || {` with the body on the lines
            # that follow. nvm's install.sh writes its error paths this way,
            # and the body used to run as separate top-level commands (so a
            # `local` from the enclosing function was gone and `exit 2` left
            # the group). The body becomes a function and the head calls it.
            _gopen = re.match(r'^(.*(?:\|\||&&|;))\s*\{\s*$',
                              self._mask_quotes(line))
            # 1.21.216 (BASH-9): a subshell that opens on a line of its own.
            # The scan ignores a case arm's closing paren, which is what made
            # the first attempt close early inside nvm.sh.
            if line.strip() == '(':
                _pi0 = i
                _pdepth = 1
                _pcase = 0
                _pbody = []
                _pclosed = False
                while i < len(lines):
                    _praw = lines[i]
                    i += 1
                    _pm = self._mask_quotes(_praw.strip())
                    if re.match(r'case\b', _pm):
                        _pcase += 1
                    elif re.match(r'esac\b', _pm):
                        _pcase -= 1
                        if _pcase < 0:
                            _pcase = 0
                    _pcount = _pm
                    if _pcase > 0:
                        _arm = re.match(r'\(?[^()]*\)', _pm)
                        if _arm:
                            _pcount = _pm[_arm.end():]
                    _pdepth += _pcount.count('(') - _pcount.count(')')
                    if _pdepth <= 0:
                        _pclosed = True
                        break
                    _pbody.append(_praw)
                if _pclosed:
                    self.last_status = self.run_script_in_subshell(_pbody)
                    continue
                i = _pi0

            if _gopen and not re.match(r'^\{\s*(?:#.*)?$', line):
                body = []
                depth = 1
                closed = False
                _hd = None
                _closer = ''
                i0 = i
                while i < len(lines):
                    raw = lines[i]
                    i += 1
                    l = raw.strip()
                    if _hd is not None:
                        if l == _hd:
                            _hd = None
                        body.append(raw)
                        continue
                    _tag = self._heredoc_tag(l)
                    if _tag and '\n' in raw:
                        # CMDSUB-HEREDOC-1: the body and the terminator were
                        # glued into this one line, so nothing is pending and
                        # the body is text, not code.
                        _masked_raw = self._mask_heredoc_body(raw, _tag)
                        if _masked_raw is not raw:
                            _tag = None
                            l = _masked_raw.strip()
                    # 1.21.210: count brace tokens, not line shapes. A group
                    # closed by `}; then` on a line that also carries the body
                    # tail still closes, and a `|| {` still opens, so the
                    # depth stays true through nvm.sh's whole file. Reading
                    # only whole-line `}` left nvm_install_latest_npm's `|| {`
                    # open, and the file's outer group then never closed: `{`
                    # and `}` both ran as commands.
                    _bd = self._brace_delta(l)
                    if depth + _bd <= 0:
                        closed = True
                        _closer = raw
                        break
                    depth += _bd
                    # the line that starts a here-doc is code, not body:
                    # nvm.sh writes `done; } << EOF`, and its `}` closes the
                    # group. Only the lines after it are text.
                    if _tag:
                        _hd = _tag
                    body.append(raw)
                if closed:
                    i = self._heredoc_tail(lines, i, body)
                    name = '_zs_group_%d' % i0
                    self.functions[name] = body
                    # 1.21.216 (BASH-4): whatever follows the closing brace on
                    # its line belongs to the construct that opened the group,
                    # not to the group. nvm.sh:821 closes with `}; then`, and
                    # running `; then` with the group made `if` and `then`
                    # commands of their own, so the if fell apart and its body
                    # ran at top level. The tail goes back on the head line and
                    # the head is re-dispatched, so the block gatherer sees
                    # `if ... && _zs_group_N ; then` and collects the body.
                    _tail = ''
                    _cut = _closer.rstrip().rfind('}')
                    if _cut >= 0:
                        _tail = _closer.rstrip()[_cut + 1:].strip()
                    lines.insert(i, (line[:_gopen.end(1)] + ' ' + name
                                     + ((' ' + _tail) if _tail else '')))
                    continue
                i = i0

            # 1.21.208: a brace group that opens on its own line, optionally
            # with a comment on it: `{ # note` ... `}`. nvm's install.sh opens
            # with exactly that, and the group used to run `{` as a command
            # (`{: command not found`) and then `}` as another one.
            m = re.match(r'^\{\s*(?:#.*)?$', line)
            if m:
                body = []
                depth = 1
                closed = False
                _hd = None
                i0 = i
                while i < len(lines):
                    raw = lines[i]
                    i += 1
                    l = raw.strip()
                    if _hd is not None:
                        if l == _hd:
                            _hd = None
                        body.append(raw)
                        continue
                    _tag = self._heredoc_tag(l)
                    if _tag and '\n' in raw:
                        # CMDSUB-HEREDOC-1: the body and the terminator were
                        # glued into this one line, so nothing is pending and
                        # the body is text, not code.
                        _masked_raw = self._mask_heredoc_body(raw, _tag)
                        if _masked_raw is not raw:
                            _tag = None
                            l = _masked_raw.strip()
                    # 1.21.210: count brace tokens, not line shapes. A group
                    # closed by `}; then` on a line that also carries the body
                    # tail still closes, and a `|| {` still opens, so the
                    # depth stays true through nvm.sh's whole file. Reading
                    # only whole-line `}` left nvm_install_latest_npm's `|| {`
                    # open, and the file's outer group then never closed: `{`
                    # and `}` both ran as commands.
                    _bd = self._brace_delta(l)
                    if depth + _bd <= 0:
                        closed = True
                        _closer = raw
                        break
                    depth += _bd
                    # the line that starts a here-doc is code, not body:
                    # nvm.sh writes `done; } << EOF`, and its `}` closes the
                    # group. Only the lines after it are text.
                    if _tag:
                        _hd = _tag
                    body.append(raw)
                if closed:
                    i = self._heredoc_tail(lines, i, body)
                    # BRACE-TAIL-AFTER-CLOSE-1: whatever follows the closing
                    # brace on its own line is a command of its own, not part
                    # of the group. The whole line used to be dropped, so
                    # `}; echo "after=$?"` ran the group and never the echo.
                    # The tail runs after the body, so `$?` is the group's
                    # status, and `&&` / `||` decide whether it runs at all.
                    _ctail = ''
                    _cstrip = (_closer or '').rstrip()
                    _ccut = self._mask_quotes(_cstrip).rfind('}')
                    if _ccut >= 0:
                        _ctail = _cstrip[_ccut + 1:].strip()
                    # BRACE-TAIL-AFTER-CLOSE-1: a redirect on the closer
                    # belongs to the group, not to what follows it. `} > f`
                    # used to leave the group's output on the terminal and
                    # then run `> f` as a statement of its own.
                    _cred = ''
                    _mr = re.match(r'^((?:[12&]?(?:>>?|<<?-?|<)\s*[^\s;|]+'
                                   r'|2>&1)(?:\s*;|\s+|$))+', _ctail)
                    if _mr:
                        _cred = _ctail[:_mr.end()].strip()
                        _ctail = _ctail[_mr.end():].strip().lstrip(';').strip()
                    # the body runs in this shell, like bash's group
                    _csaved = {}
                    try:
                        if _cred:
                            _csaved = self._apply_fd_redirect(_cred)
                        self.run_script(body)
                    finally:
                        # the body's output has to reach the file before fd 1
                        # goes back, or it lands on the terminal afterwards
                        try:
                            sys.stdout.flush()
                            sys.stderr.flush()
                        except Exception:
                            pass
                        if _csaved:
                            self._restore_fds(_csaved)
                    if _ctail:
                        _cond = True
                        if _ctail.startswith('&&'):
                            _cond = self.last_status == 0
                            _ctail = _ctail[2:].strip()
                        elif _ctail.startswith('||'):
                            _cond = self.last_status != 0
                            _ctail = _ctail[2:].strip()
                        else:
                            _ctail = _ctail.lstrip(';').strip()
                        if _cond and _ctail:
                            self.run_line(_ctail)
                    continue
                if i >= len(lines):
                    _tok = self._brace_token_error(line)
                    if _tok is not None:
                        sys.stderr.write('zeroshell: syntax error near '
                                         'unexpected token `%s\'\n' % _tok)
                        self.last_status = 2
                        self.stop_script = True
                        break
                    # UNBALANCED-BRACE-SPIN-1: a bare `{` with nothing after
                    # it. bash reports the end of the file and stops; running
                    # `{` as a command instead printed `{: command not found`
                    # and answered 127.
                    sys.stderr.write('zeroshell: syntax error: unexpected '
                                     'end of file\n')
                    self.last_status = 2
                    self.stop_script = True
                    break
                i = i0        # not a group after all: let run_line see it

            # 1.21.210: a group that opens mid-line with content after the
            # `{` and closes further down. nvm.sh writes
            # `{ awk '...' file | while read; do ...; done; } << EOF` inside a
            # function and neither gatherer above fires (the line does not end
            # with `{`, and it is not a bare `{`), so `{`, `while`, `}` and
            # every line of the here-doc ran as commands of their own. Braces
            # inside a quoted string are text, and the awk program spans lines,
            # so the quote state is carried across the lines gathered here.
            if line.startswith('{') and line[1:].strip() \
                    and not re.match(r'^\{\s*(?:#.*)?$', line) \
                    and not re.match(r'^[A-Za-z_][\w.:+-]*\s*\(\s*\)', line):
                _acc = line
                _q = self._open_quote(_acc)
                # 1.21.210: an open quote on the `{` line (an awk program that
                # spans lines) used to zero the depth, so the group was never
                # gathered and its body ran line by line.
                _depth = self._brace_delta(self._mask_quotes(_acc))
                if _depth > 0:
                    _body = []
                    _closed = False
                    _tail = ''
                    _first = line[1:].strip()
                    while i < len(lines):
                        _raw = lines[i]
                        i += 1
                        _qprev = _q
                        _acc += '\n' + _raw
                        _q = self._open_quote(_acc)
                        # 1.21.210: braces inside a quoted string are text,
                        # counted per line with the quote state carried in. The
                        # `}` that closes an awk program sits inside that
                        # program's quotes and used to end the group early, so
                        # the group's here-doc body and its `| while` tail ran
                        # as commands of their own.
                        _depth += self._brace_delta_in(_raw, _qprev)
                        if _q is None and _depth <= 0:
                            _l = _raw.strip()
                            _cut = _l.rstrip().rfind('}')
                            _pre = _l[:_cut].strip()
                            if _pre:
                                _body.append(_pre)
                            _tail = _l[_cut + 1:].strip()
                            _closed = True
                            break
                        _body.append(_raw)
                    if not _closed and i >= len(lines):
                        _tok = self._brace_token_error(line)
                        if _tok is not None:
                            sys.stderr.write('zeroshell: syntax error near '
                                             'unexpected token `%s\'\n' % _tok)
                            self.last_status = 2
                            self.stop_script = True
                            break
                        # UNBALANCED-BRACE-SPIN-1: the group opens and the
                        # input ends before it closes. This used to reset i to
                        # the same line and gather it again, for ever: `-c
                        # '{ {'` printed `{: command not found` until it was
                        # killed. bash answers with a syntax error and status
                        # 2, so answer the same way.
                        sys.stderr.write('zeroshell: syntax error: unexpected '
                                         'end of file\n')
                        self.last_status = 2
                        self.stop_script = True
                        break
                    if _closed:
                        _name = '_zs_group_%d' % (i - 1)
                        _tag = self._heredoc_tag(_tail) if _tail else None
                        if _tag:
                            _hbody = []
                            while i < len(lines):
                                _hl = lines[i]
                                i += 1
                                if _hl.strip() == _tag:
                                    break
                                _hbody.append(_hl)
                            _fd, _path = tempfile.mkstemp(prefix='zeroshell-grp-')
                            with os.fdopen(_fd, 'w') as _f:
                                _f.write('\n'.join(_hbody) + '\n')
                            _tail = re.sub(r'<<-?\s*[\'\"]?' + re.escape(_tag)
                                           + r'[\'\"]?', '< ' + _path, _tail)
                            _grp_tmp.append(_path)
                        if _first:
                            _body.insert(0, _first)
                        self.functions[_name] = _body
                        self.run_line(_name + (' ' + _tail if _tail else ''))
                        continue
                    i = i - len(_body) - 1
            # multi-line function definition: name() { ... }
            m = re.match(r'^([A-Za-z_][\w.:+-]*)\s*\(\s*\)\s*(\{)?\s*$', line)
            if m:
                name = m.group(1)
                if not m.group(2):
                    if i < len(lines) and lines[i].strip() == '{':
                        i += 1
                    else:
                        self.run_line(line)
                        continue
                body = []
                depth = 1
                while i < len(lines):
                    l = lines[i].strip()
                    i += 1
                    # 1.21.210: every brace token on the line counts, not
                    # only one that fills the whole line. nvm.sh opens with
                    # `if [ x ] || {` and a backslash continuation glues the
                    # body to `}; then`, so the closer sat mid-line, the
                    # depth never came back, and nvm_install_latest_npm
                    # swallowed the 53 lines after it - nvm_tree_contains_path
                    # among them, which is why nvm called a command that was
                    # never defined.
                    _bd = self._brace_delta(l)
                    if depth + _bd <= 0:
                        break
                    depth += _bd
                    body.append(lines[i - 1])
                self.functions[name] = body
                continue

            m = re.match(r'^function\s+([A-Za-z_]\w*)\s*$', line)
            if m:
                body, i = self._csh_gather(lines, i, r'^function\b', 'end')
                self.functions[m.group(1)] = body
                continue
            if re.match(r'^foreach\b', line):
                i = self.run_csh_foreach(lines, i, line)
                continue
            # `while (( expr ))` is bash arithmetic, not the csh `while (`
            if re.match(r'^while\s*\((?!\()', line):
                i = self.run_csh_while(lines, i, line)
                continue
            if re.match(r'^switch\b', line):
                i = self.run_csh_switch(lines, i, line)
                continue
            if re.match(r'^if\b', line):
                i = self.run_if(lines, i, line)
                continue
            if re.match(r'^case\b', line):
                i = self.run_case(lines, i, line)
                continue
            if re.match(r'^select\b', line):
                i = self.run_select(lines, i, line)
                continue
            if re.match(r'^(for|while|until)\b', line):
                i = self.run_loop(lines, i, line)
                continue
            # here-docs: gather bodies from the following lines
            heredocs = None
            _grp_tmp = []
            _inline_hd = []
            hd = list(re.finditer(r'<<(-?)\s*[\'\"]?(\w+)[\'\"]?', line))
            if hd and '<<<' not in line:
                heredocs = {}
                for m in hd:
                    tag, strip = m.group(2), m.group(1) == '-'
                    # 1.21.223 (HEREDOC-CS-1): `quoted` belongs to this tag and
                    # is read by the inline branch below, which runs before the
                    # following-lines branch that used to be the only place it
                    # was set. Unset, the shell raised UnboundLocalError on
                    # `$( ... << EOF ... EOF )` and the substitution came back
                    # empty - which is how nvm lost a version that exists.
                    quoted = ("'" in m.group(0)) or ('"' in m.group(0))
                    # 1.21.210: the body may already be inside this line.
                    # nvm.sh writes a here-doc inside a command substitution
                    # inside double quotes, and the joiner glues the whole
                    # thing into one logical line, so there are no following
                    # lines to gather: the body and the terminator are right
                    # here. The body goes to a temp file and the here-doc
                    # becomes an input redirect, which is what bash hands the
                    # command anyway. Without this the terminator never came
                    # and the rest of the function ran as commands.
                    _rest = line[m.end():]
                    _tm = re.search(r'(?m)^[ \t]*' + re.escape(tag) + r'[ \t]*$',
                                    _rest)
                    if _tm:
                        _btxt = _rest[1:_tm.start()] if _rest.startswith('\n') \
                            else _rest[:_tm.start()]
                        if not quoted:
                            _btxt = self.expand_text(_btxt)
                        _fd, _path = tempfile.mkstemp(prefix='zeroshell-hd-')
                        with os.fdopen(_fd, 'w') as _f:
                            _f.write(_btxt + '\n')
                        line = (line[:m.start()] + '< ' + _path
                                + _rest[_tm.end():])
                        _inline_hd.append(_path)
                        continue
                    quoted = ('\'' in m.group(0)) or ('"' in m.group(0))
                    body = []
                    while i < len(lines):
                        l = lines[i]
                        i += 1
                        if l.strip() == tag:
                            break
                        l = l.lstrip('\t') if strip else l
                        body.append(l if quoted else self.expand_text(l))
                    heredocs[tag] = '\n'.join(body) + '\n'
            status = self.run_line(line, heredocs)
            for _p in _grp_tmp:
                try:
                    os.unlink(_p)
                except OSError:
                    pass
            _grp_tmp = []
            for _p in _inline_hd:
                try:
                    os.unlink(_p)
                except OSError:
                    pass
            _inline_hd = []
            if status != 0:
                self.fire_trap('ERR')
                if self.set_flags.get('errexit'):
                    self.stop_script = True
                if getattr(self, '_unbound_hit', False) and self.set_flags.get('nounset'):
                    self._unbound_hit = False
                    self.stop_script = True
            if not self.running or getattr(self, 'stop_script', False):
                break
        # 2026-12-10: the script's exit status is the last command's status.
        # Without this the loop fell off the end and returned None, so a
        # script that set -e and aborted on a failing command still exited 0.
        return self.last_status

    @staticmethod
    def _unquote_pattern(s):
        """1.21.210: the case subject and each pattern are words: quoting comes
        off before matching, so `case "$m" in use)` matches when m is use.

        1.21.216 (BASH-9): quoting can cover part of a pattern, not only the
        whole of it. nvm.sh writes `case "${LINK}" in '/'*)`, and keeping the
        quotes in the pattern meant `/'*` never matched `/tmp`, so every
        linked package took the wrong arm. A quoted glob character is literal,
        so it is turned into a one-character class."""
        s = s.strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
            return s[1:-1]
        out = []
        q = None
        i = 0
        while i < len(s):
            c = s[i]
            if q:
                if c == q:
                    q = None
                elif c in '*?':
                    out.append('[' + c + ']')
                elif c == '[':
                    out.append('[[]')
                else:
                    out.append(c)
                i += 1
                continue
            if c in ('"', "'"):
                q = c
                i += 1
                continue
            if c == '\\' and i + 1 < len(s):
                _n = s[i + 1]
                out.append('[' + _n + ']' if _n in '*?' else
                           ('[[]' if _n == '[' else _n))
                i += 2
                continue
            out.append(c)
            i += 1
        return ''.join(out)

    def _case_split_alt(self, pat):
        """1.21.260 CASE-QUOTED-PAREN-PIPE-1: split a pattern at its `|`
        alternatives, but never inside quotes."""
        out, cur, q, i = [], '', '', 0
        while i < len(pat):
            c = pat[i]
            if q:
                cur += c
                if c == q:
                    q = ''
                elif c == '\\' and i + 1 < len(pat):
                    cur += pat[i + 1]
                    i += 2
                    continue
                i += 1
                continue
            if c in '"\'':
                q = c
                cur += c
                i += 1
                continue
            if c == '\\' and i + 1 < len(pat):
                cur += pat[i:i + 2]
                i += 2
                continue
            if c == '|':
                out.append(cur)
                cur = ''
                i += 1
                continue
            cur += c
            i += 1
        out.append(cur)
        return out

    def _case_split_arms(self, text):
        """1.21.260: split the inside of a one-line `case ... esac` into
        (pattern, body, terminator) with quotes and a nested case/esac counted,
        so a `)` or a `;;` that belongs to something else is not taken for the
        end of an arm."""
        arms = []
        pat, body, cur, q, depth, i, n = '', None, '', '', 0, 0, len(text)
        while i < n:
            c = text[i]
            if q:
                cur += c
                if c == q:
                    q = ''
                elif c == '\\' and i + 1 < n:
                    cur += text[i + 1]
                    i += 2
                    continue
                i += 1
                continue
            if c in '"\'':
                q = c
                cur += c
                i += 1
                continue
            if c == '\\' and i + 1 < n:
                cur += text[i:i + 2]
                i += 2
                continue
            _prevok = (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_'))
            # a keyword is followed by a space, a newline or the end of the
            # text. `case-match` is a word, not a nested case.
            if body is not None and _prevok and text.startswith('case', i) \
                    and (i + 4 >= n or text[i + 4] in ' \t\n;'):
                depth += 1
                cur += 'case'
                i += 4
                continue
            if body is not None and depth and _prevok and text.startswith('esac', i) \
                    and (i + 4 >= n or text[i + 4] in ' \t\n;'):
                depth -= 1
                cur += 'esac'
                i += 4
                continue
            if c == ')' and body is None:
                pat = cur
                cur = ''
                body = ''
                i += 1
                continue
            if body is not None and depth == 0 and text.startswith(';;&', i):
                arms.append((pat, cur, ';;&')); pat, cur, body = '', '', None; i += 3; continue
            if body is not None and depth == 0 and text.startswith(';;', i):
                arms.append((pat, cur, ';;')); pat, cur, body = '', '', None; i += 2; continue
            if body is not None and depth == 0 and text.startswith(';&', i):
                arms.append((pat, cur, ';&')); pat, cur, body = '', '', None; i += 2; continue
            cur += c
            i += 1
        if body is not None and (pat.strip() or cur.strip()):
            arms.append((pat, cur, ';;'))
        return arms

    def _run_case_core(self, lines, i, header):
        # 1.21.45: a one-line `case ... esac` (path A, stage 3). Everything
        # between `in` and `esac` is split at ';;' and the first matching
        # pattern runs; the multi-line form below is untouched.
        m1 = re.match(r"^case\s+(.+?)\s+in\s+(.+?)\s*esac\s*$", header, re.S)
        if m1:
            word = self.expand_vars(m1.group(1).strip())
            # 1.21.216 (BASH-12): each arm keeps its own terminator, so `;&`
            # falls through and `;;&` goes on testing, exactly as in the
            # multi-line reader below
            _arms = []
            for _pat, _body, _term in self._case_split_arms(m1.group(2)):
                _pat = _pat.strip()
                if _pat.startswith('(') and _pat.endswith(')'):
                    _pat = _pat[1:-1]
                if not _pat:
                    continue
                _pats = [self._case_pattern(p)
                         for p in self._case_split_alt(_pat)]
                _arms.append((_pats, _body.strip(), _term))

            def _one_match(_pats):
                # SHOPT-NOCASEMATCH applies to case too
                return any(self._pat_eq(self._unquote_pattern(word), _p)
                           for _p in _pats)

            _idx = None
            for _n, _a in enumerate(_arms):
                if _one_match(_a[0]):
                    _idx = _n
                    break
            while _idx is not None and _idx < len(_arms):
                _pats, _body, _term = _arms[_idx]
                if _body:
                    self.run_script([_body])
                if _term == ';&':
                    _idx += 1
                    continue
                if _term == ';;&':
                    _nxt = None
                    for _n in range(_idx + 1, len(_arms)):
                        if _one_match(_arms[_n][0]):
                            _nxt = _n
                            break
                    _idx = _nxt
                    continue
                break
            if i < len(lines) and lines[i].strip() == header.strip():
                return i + 1
            return i
        m = re.match(r'case\s+(.*?)\s+in\s*$', header)
        if not m:
            sys.stderr.write("zeroshell: bad case syntax\n")
            return i
        word = self.expand_vars(m.group(1).strip())
        entries = []   # list of (patterns, body_lines)
        patterns = None
        body = []
        depth = 1
        while i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(r'^case\b', l):
                depth += 1
            # 1.21.216 (BASH-9): `esac` may carry the arm's `;;` on the same
            # line (`     esac ;;`), which is how nvm.sh nests a case inside
            # an arm. Comparing the whole line missed it, the depth never came
            # back and the rest of the script was swallowed.
            if re.match(r'^esac\b', l):
                depth -= 1
                if depth == 0:
                    if patterns is not None:
                        entries.append((patterns, body, ';;'))
                    break
                body.append(lines[i - 1])
                continue
            # 1.21.210: inside a nested case, its arms and its `;;` are body
            # text, not arms of this case. nvm.sh nests a case inside its
            # `install` arm; the inner `;;` used to end the OUTER arm, so
            # every arm after it - `--version` among them - was lost and the
            # stray `*)` matched instead. `nvm --version` then ran
            # `nvm --help`, which calls `nvm --version`, forever.
            if depth > 1:
                body.append(lines[i - 1])
                continue
            # 1.21.216 (BASH-9): find the closing paren outside quotes, so a
            # quoted pattern may carry `)` and `|` of its own.
            _masked = self._mask_quotes(l)
            pm = re.match(r'^\(?([^)]+)\)\s*', _masked)
            if pm and patterns is None:
                _pats = l[pm.start(1):pm.end(1)]
                _pmask = _masked[pm.start(1):pm.end(1)]
                _parts = []
                _start = 0
                for _k, _c in enumerate(_pmask):
                    if _c == '|':
                        _parts.append(_pats[_start:_k])
                        _start = _k + 1
                _parts.append(_pats[_start:])
                patterns = [p.strip() for p in _parts]
                rest = l[pm.end():].strip()
                body = []
                if re.match(r'case\b', self._mask_quotes(rest)):
                    # `b) case ... in` opens a nested case on this line
                    depth += 1
                if rest:
                    _term = ''
                    for _t in (';;&', ';;', ';&'):
                        if rest.endswith(_t):
                            _term = _t
                            rest = rest[:-len(_t)].strip()
                            break
                    if _term:
                        if rest:
                            body.append(rest)
                        entries.append((patterns, body, _term))
                        patterns = None
                        body = []
                        continue
                    body.append(rest)
                continue
            # 1.21.216 (BASH-18): the arm's terminator may be `;;`, `;&` or
            # `;;&`; each one decides what happens after the body runs
            _term = ''
            for _t in (';;&', ';;', ';&'):
                if l.endswith(_t):
                    _term = _t
                    break
            if _term:
                rest = l[:-len(_term)].strip()
                if rest:
                    body.append(lines[i - 1][:-len(_term)])
                if patterns is not None:
                    entries.append((patterns, body, _term))
                patterns = None
                body = []
                continue
            body.append(lines[i - 1])
        # 1.21.216 (BASH-18): `;&` runs the next arm's body without testing
        # its pattern; `;;&` goes on testing the arms after it
        def _matches(_pats):
            return any(fnmatch.fnmatch(self._unquote_pattern(word),
                                       self._case_pattern(p))
                       for p in _pats)

        _idx = None
        for _n, _e in enumerate(entries):
            if _matches(_e[0]):
                _idx = _n
                break
        while _idx is not None and _idx < len(entries):
            _pats, _b, _term = entries[_idx]
            self.run_script(_b)
            if _term == ';&':
                _idx += 1
                continue
            if _term == ';;&':
                _nxt = None
                for _n in range(_idx + 1, len(entries)):
                    if _matches(entries[_n][0]):
                        _nxt = _n
                        break
                _idx = _nxt
                continue
            break
        return i

    def _case_pattern(self, p):
        """A case pattern: expanded, then unquoted, then matched.

        1.21.216 (BASH-22): `"${NVM_NODE_PREFIX}"` in an arm never matched
        because the pattern was compared before the variable was expanded.
        """
        return self._unquote_pattern(self.expand_vars(p))

    @staticmethod
    def _strip_comment(s):
        """s with a top-level `#` comment removed.

        1.21.268 (FUNC-COMMENT-1): a comment ends at the newline, so
        `f() { # note` is still a function header and `then # note` is still
        `then`. The structural readers below match the whole line, so the
        comment has to go before they see it. A `#` only starts a comment at
        a word start, so `x=a#b`, `$#` and `${p#/usr}` keep theirs, and a `#`
        inside quotes is text.
        """
        q = None
        i = 0
        n = len(s)
        while i < n:
            c = s[i]
            if q is None:
                if c == '\\' and i + 1 < n:
                    i += 2
                    continue
                if c in ('"', "'"):
                    q = c
                elif c == '#' and (i == 0 or s[i - 1] in ' \t\n;|&(`'):
                    return s[:i].rstrip()
            else:
                if c == '\\' and q == '"' and i + 1 < n:
                    i += 2
                    continue
                if c == q:
                    q = None
            i += 1
        return s

    @staticmethod
    def _mask_quotes(s):
        """Same-length copy of s with everything inside quotes (and the
        quote characters themselves) replaced by spaces, so delimiter
        searches only see top-level text."""
        out = []
        q = None
        i = 0
        while i < len(s):
            c = s[i]
            if q is None:
                if c == '#' and (i == 0 or s[i - 1] in ' \t\n;|&('):
                    # COMMENT-QUOTE-1: a `#` comment runs to the end of the
                    # line, and an apostrophe inside one is text, not the start
                    # of a string. nvm 0.42's install.sh has the comment
                    # `# ... (eg, zsh's ERR_RETURN)` inside a subshell, and
                    # counting that apostrophe as a quote swallowed the rest of
                    # the file: the functions after it were never defined.
                    j = s.find('\n', i)
                    if j < 0:
                        out.append(' ' * (len(s) - i))
                        break
                    out.append(' ' * (j - i))
                    i = j
                    continue
                if c in ('"', "'"):
                    q = c
                    out.append(' ')
                elif c == '\\' and i + 1 < len(s):
                    out.append('  ')
                    i += 2
                    continue
                else:
                    out.append(c)
            else:
                if c == '\\' and q == '"' and i + 1 < len(s):
                    out.append('  ')
                    i += 2
                    continue
                out.append(' ')
                if c == q:
                    q = None
            i += 1
        return ''.join(out)

    def _parse_oneline_if(self, header):
        """Parse a complete one-line if: if c; then x; [elif ..; then ..;]
        [else ..;] fi -> [(cond_or_None, [body_line]), ...] or None.
        Quotes are honored: a '; then' inside quotes never splits."""
        s = header.strip()
        if ';' not in s:
            return None
        masked = self._mask_quotes(s)
        fm = re.search(r';\s*fi\s*$', masked)
        if not fm or '; then' not in masked:
            return None
        # 1.21.223 (NEST-IF-1): a nested one-line `if ... fi` inside a branch
        # has its own `then` and `fi`. The simple split below cannot tell them
        # apart, so a nested `if` takes the depth-aware walk.
        if len(re.findall(r'\bif\b', masked)) > 1:
            return self._parse_oneline_if_nested(s)
        s, masked = s[:fm.start()], masked[:fm.start()]
        seps = [(m.start(), m.end(), m.group(1)) for m in
                re.finditer(r';\s*(then|else|elif)\b', masked)]
        if not seps:
            return None
        m0 = re.match(r'^if\s+(.+)$', s[:seps[0][0]].strip())
        if not m0:
            return None
        pieces = []
        for idx, (st, en, kw) in enumerate(seps):
            nxt = seps[idx + 1][0] if idx + 1 < len(seps) else len(s)
            pieces.append((kw, s[en:nxt].strip()))
        branches = []
        cur = m0.group(1).strip()
        for kw, rest in pieces:
            if kw == 'then':
                if cur is None:
                    return None
                branches.append((cur, [rest] if rest else []))
                cur = None
            elif kw == 'elif':
                if cur is not None:
                    return None
                cur = rest
            else:  # else
                if cur is not None:
                    return None
                branches.append((None, [rest] if rest else []))
                cur = '0'   # no condition may follow else
        if not branches:
            return None
        return branches

    def _parse_oneline_if_nested(self, s):
        """One-line `if` whose branches contain another one-line `if`.

        Walks the `;` segments once, keeping a depth count so an inner `fi`
        closes the inner `if` and the outer body carries on after it. Returns
        the same shape `_parse_oneline_if` does, or None when the text is not
        a complete one-line `if`.
        """
        masked = self._mask_quotes(s)
        if not re.match(r'^if\b', masked):
            return None
        cuts = [m.start() for m in re.finditer(r';', masked)]
        if not cuts:
            return None
        bounds = [0] + [c + 1 for c in cuts]
        segs = []
        for k, st in enumerate(bounds):
            en = cuts[k] if k < len(cuts) else len(s)
            txt = s[st:en].strip()
            if txt:
                segs.append((txt, masked[st:en].strip()))
        if len(segs) < 2 or segs[-1][1] != 'fi':
            return None
        head = segs[0][1]
        hm = re.match(r'^if\s+(.+)$', head)
        if not hm:
            return None
        cur = segs[0][0][3:].strip()
        body = []
        branches = []
        depth = 0
        for txt, msk in segs[1:-1]:
            if depth == 0:
                if msk.startswith('then'):
                    rest = txt[4:].strip()
                    if rest:
                        body.append(rest)
                    # the rest of this segment may open a nested compound
                    depth += (len(re.findall(r'\bif\b', msk))
                              - len(re.findall(r'\bfi\b', msk)))
                    continue
                if msk.startswith('elif'):
                    branches.append((cur, ['; '.join(body)] if body else []))
                    cur = txt[4:].strip()
                    body = []
                    depth += (len(re.findall(r'\bif\b', msk))
                              - len(re.findall(r'\bfi\b', msk)))
                    continue
                if msk.startswith('else'):
                    branches.append((cur, ['; '.join(body)] if body else []))
                    cur = None
                    body = []
                    rest = txt[4:].strip()
                    if rest:
                        body.append(rest)
                    depth += (len(re.findall(r'\bif\b', msk))
                              - len(re.findall(r'\bfi\b', msk)))
                    continue
            body.append(txt)
            depth += (len(re.findall(r'\bif\b', msk))
                      - len(re.findall(r'\bfi\b', msk)))
            if depth < 0:
                return None
        if depth != 0:
            return None
        branches.append((cur, ['; '.join(body)] if body else []))
        return branches or None

    def _run_if_core(self, lines, i, header):
        one = self._parse_oneline_if(header)
        if one is not None:
            for c, b in one:
                if c is None:
                    if b:
                        self.run_script(b)
                    return i
                self.run_cond(c)
                if self.last_status == 0:
                    if b:
                        self.run_script(b)
                    return i
            # IF-STATUS-1: bash gives an `if` whose every condition failed the
            # status 0, the same rule the multi-line reader applies below.
            self.last_status = 0
            return i
        # 1.21.268 (FUNC-COMMENT-1 family): a header can carry a whole branch
        # opener and body text on the same line, the way bash reads a `;` as a
        # newline:
        #   if c; then a; elif d; then b; else   (bodies continue below)
        # Split it into the lines bash would see and read those as the head of
        # the block. The mask is the same length as the header, so its offsets
        # cut the real text.
        _msk = self._mask_quotes(header)
        _seps = list(re.finditer(r';\s*(then|elif|else)\b', _msk))
        if _seps:
            _toks = [header[:_seps[0].start()].strip()]
            for _n, _m in enumerate(_seps):
                _nxt = (_seps[_n + 1].start() if _n + 1 < len(_seps)
                        else len(header))
                _piece = header[_m.end():_nxt].strip().strip(';').strip()
                _kw = _m.group(1)
                if _kw == 'elif':
                    _toks.append('elif ' + _piece)
                    continue
                _toks.append(_kw)
                if _piece:
                    _toks.append(_piece)
            if _toks[0]:
                _pre = len(_toks) - 1
                _r = self._run_if_core(_toks[1:] + list(lines[i:]), 0, _toks[0])
                return i + max(0, _r - _pre)
        cond = re.sub(r'^if\s+', '', header)
        cond = re.sub(r';?\s*then\s*$', '', cond)
        # 1.21.223 (PAREN-GLUE-1): a group condition closes on a later line,
        # with `; then` glued to the closer. Without this the condition was the
        # bare `(` and `); then` ran as commands.
        while (self._mask_quotes(cond).count('(')
               > self._mask_quotes(cond).count(')')) and i < len(lines):
            cond += '\n' + lines[i].strip()
            i += 1
            cond = re.sub(r';?\s*then\s*$', '', cond)
        branches = []   # list of (cond or None, body)
        body = []
        depth = 1
        cur_cond = cond
        while i < len(lines):
            l = lines[i].strip()
            # 1.21.268 (FUNC-COMMENT-1 family): `else # note` is still `else`
            lc = self._strip_comment(l)
            i += 1
            if re.match(r'^if\b', lc):
                depth += 1
                body.append(lines[i - 1])
                continue
            if lc == 'then' or lc == 'do':
                continue
            if lc == 'fi':
                depth -= 1
                if depth == 0:
                    branches.append((cur_cond, body))
                    break
                body.append(l)
                continue
            if depth == 1 and (lc.startswith('elif ') or lc == 'else'):
                branches.append((cur_cond, body))
                if lc == 'else':
                    cur_cond = None
                else:
                    c = re.sub(r'^elif\s+', '', lc)
                    c = re.sub(r';?\s*then\s*$', '', c)
                    cur_cond = c
                body = []
                continue
            body.append(lines[i - 1])
        for c, b in branches:
            if c is None:
                self.run_script(b)
                return i
            self.run_cond(c)
            if self.last_status == 0:
                self.run_script(b)
                return i
        # 1.21.210: bash gives an `if` whose every condition failed the
        # status 0, and nvm's install.sh ends on exactly that.
        self.last_status = 0
        return i

    def _parse_oneline_loop(self, header):
        """Parse a complete one-line for/while:
        for v in a b; do BODY; done  ->  ('for', var, items, [body])
        while c; do BODY; done      ->  ('while', None, cond, [body])
        Returns None to fall back to the multiline reader. Refuses quoted
        text and nested one-line loops rather than mis-splitting."""
        s = header.strip()
        if ';' not in s:
            return None
        masked = self._mask_quotes(s)
        dm = re.search(r';\s*done\s*$', masked)
        if not dm:
            return None
        s, masked = s[:dm.start()], masked[:dm.start()]
        # our keyword: the first for/while/until at the start of the line or
        # just after a ';'. Anything before it is a prefix that runs once.
        kw = re.search(r'(?:^|;)\s*(for|while|until)\b', masked)
        if not kw:
            return None
        prefix = s[:kw.start()].strip().lstrip(';').strip()
        if prefix and re.search(
                r'(?:^|;)\s*(if|for|while|until|select|case)\b',
                masked[:kw.start()]):
            return None   # a compound in front of the loop: not ours to split
        rest, rest_masked = s[kw.end():], masked[kw.end():]
        if re.search(r';\s*(for|while|until|select)\b', rest_masked):
            return None   # nested one-liner in the body
        do = re.search(r';\s*do\b', rest_masked)
        if not do:
            return None
        head, body = rest[:do.start()].strip(), rest[do.end():].strip()
        kind = kw.group(1)
        if kind == 'for':
            m = re.match(r'^(\w+)\s+in\s*(.*)$', head)
            if m:
                return ('for', m.group(1), m.group(2).strip(),
                        [body] if body else [], prefix)
            return None
        cond = head.strip()
        if not cond:
            return None
        return (kind, None, cond, [body] if body else [], prefix)

    def _compound_end(self, s):
        """If s starts with a compound command, return the index just past
        the closer (fi/done/esac) that ends it, tracking nesting; else None.
        Only '; closer' counts (bash requires '; fi' in one-line form), and
        openers count after start/';', 'do', 'then' or 'else'."""
        masked = self._mask_quotes(s)
        tok = re.compile(
            r'(?:^|;)\s*(fi|done|esac)\b'
            r'|(?:^|;|\bdo\s+|\bthen\s+|\belse\s+)'
            r'(if|for|while|until|select|case)\b')
        # NEST-LOOP-IN-COMPOUND-1: a closer ends a compound of its own kind,
        # so an `if` that holds a loop does not end at the loop's `done`.
        # Counting one number for every opener and every closer cut
        # `if true; then echo a; for i in 1; do echo $i; done; fi` at that
        # `done`, which left the `if` open and dropped its body.
        closer_of = {'if': 'fi', 'for': 'done', 'while': 'done',
                     'until': 'done', 'select': 'done', 'case': 'esac'}
        stack = []
        for m in tok.finditer(masked):
            if m.group(1):
                if not stack or closer_of.get(stack[-1]) != m.group(1):
                    continue          # a closer that belongs to nothing here
                stack.pop()
                if not stack:
                    return m.end()
            else:
                stack.append(m.group(2))
        return None

    def run_for_arith(self, lines, i, header):
        """bash `for (( init; cond; step )); do ...; done`, one line or
        multi-line. The (( )) span is found first, because its semicolons are
        not command separators. Returns the next line index, or None when the
        header is not an arithmetic for."""
        masked = self._mask_quotes(header)
        m = re.match(r'for\s*\(\(', masked)
        if not m:
            return None
        start = m.end()
        depth = 0
        end = -1
        j = start
        while j < len(masked) - 1:
            if masked[j] == '(':
                depth += 1
            elif masked[j] == ')':
                if depth == 0 and masked[j:j + 2] == '))':
                    end = j
                    break
                depth -= 1
            j += 1
        if end < 0:
            return None
        parts = header[start:end].split(';')
        init = parts[0].strip() if parts else ''
        cond = parts[1].strip() if len(parts) > 1 else ''
        step = parts[2].strip() if len(parts) > 2 else ''
        rest = header[end + 2:].strip()
        if rest.startswith(';'):
            rest = rest[1:].strip()
        if re.match(r'^do\b', rest):
            one = rest[2:].strip()
            dm = re.search(r';\s*done\s*$', self._mask_quotes(one))
            if dm is not None:
                body = [one[:dm.start()].strip()] if one[:dm.start()].strip() else []
                next_i = i
            else:
                body, next_i = self._gather_done_body(lines, i)
        else:
            body, next_i = self._gather_done_body(lines, i)
        if init:
            try:
                self.arith_eval(init)
            except Exception:
                sys.stderr.write("zeroshell: bad arithmetic in for\n")
                return next_i
        guard = 0
        body_st = 0
        ran = 0
        while (self.running and guard < 100000
               and not getattr(self, 'stop_script', False)):
            if cond:
                try:
                    if self.arith_eval(cond) == 0:
                        break
                except Exception:
                    sys.stderr.write("zeroshell: bad arithmetic in for\n")
                    break
            try:
                self.run_script(body)
            except BreakLoop:
                body_st = self.last_status
                ran += 1
                break
            except ContinueLoop:
                pass
            body_st = self.last_status
            ran += 1
            guard += 1
            if step:
                try:
                    self.arith_eval(step)
                except Exception:
                    sys.stderr.write("zeroshell: bad arithmetic in for\n")
                    break
        self.last_status = body_st if ran else 0
        return next_i

    def _gather_done_body(self, lines, i):
        """Collect lines up to the `done` that closes the current loop."""
        body = []
        depth = 1
        while i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(r'^(for|while|until)\b', l):
                depth += 1
            if l == 'do' or l == 'then':
                continue
            if l == 'done':
                depth -= 1
                if depth == 0:
                    break
            body.append(lines[i - 1])
        return body, i

    _DONE_REDIR = re.compile(
        r'^(?P<head>.*?)(?P<tail>(?:\s+(?:[12&]?>>?\s*[^\s;]+|2>&1))+)\s*$', re.S)

    def _split_done_redirect(self, text):
        """`... done > f 2>&1` -> ('... done', '> f 2>&1'); no tail -> None."""
        masked = self._mask_quotes(text)
        m = self._DONE_REDIR.match(masked)
        if not m:
            return None
        head = text[:len(m.group('head'))]
        if not re.search(r'(?:^|[;\s])done\s*$', head):
            return None
        return head.rstrip(), text[len(m.group('head')):].strip()

    def _apply_fd_redirect(self, tail):
        """Point fd 1/2 at the files named in tail; return the saved fds."""
        saved = {}
        sys.stdout.flush(); sys.stderr.flush()
        # 1.21.228 (REDIR-QVAR-2): the input side. A redirect after a
        # compound's closer is what feeds the loop or the read, so `< file`
        # opens it for reading and points fd 0 at it.
        for m in re.finditer(r'(?<![<>0-9&])(<<<|<)(?!<)\s*("[^"]*"|\'[^\']*\'|\S+)', tail):
            op, raw = m.group(1), m.group(2)
            val = self.expand_text(raw)
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            if op == '<':
                f = os.open(os.path.expanduser(val), os.O_RDONLY)
            else:
                fd, path = tempfile.mkstemp(prefix='zeroshell-herestr-')
                with os.fdopen(fd, 'w') as fh:
                    fh.write(val + '\n')
                f = os.open(path, os.O_RDONLY)
                try:
                    os.unlink(path)
                except OSError:
                    pass
            saved.setdefault(0, os.dup(0))
            os.dup2(f, 0)
            os.close(f)
        # STREAM-ORDER-1: a target stops at `;`, `|` and `&`. `\S*` took
        # `t2.txt;` as the file name, which is how a group typed at the prompt
        # made a file called `t2.txt;` and lost the rest of the line.
        toks = re.findall(r'(2>&1|&>>?|[12]?>>?)\s*([^\s;|&<>]*)', tail)
        for op, target in toks:
            if op == '2>&1':
                saved.setdefault(2, os.dup(2)); os.dup2(1, 2)
                continue
            fd = 2 if op.startswith('2') else 1
            both = op.startswith('&')
            path = self.expand_text(target)
            path = os.path.expanduser(path)
            f = os.open(path, os.O_WRONLY | os.O_CREAT |
                        (os.O_APPEND if op.endswith('>>') else os.O_TRUNC), 0o666)
            saved.setdefault(fd, os.dup(fd)); os.dup2(f, fd)
            if both:
                saved.setdefault(2, os.dup(2)); os.dup2(f, 2)
            os.close(f)
        return saved

    def _restore_fds(self, saved):
        try:
            sys.stdout.flush(); sys.stderr.flush()
        except Exception:
            pass
        for fd, old in saved.items():
            os.dup2(old, fd); os.close(old)

    def _brace_token_error(self, line):
        """The brace token that bash would refuse on this line, or None.

        BRACE-TOKEN-ERROR-1: `} }` or `{ | cat` are syntax errors in bash, not
        commands that fail. This walks the line once, quote-masked, and checks
        the two rules bash actually enforces:
          * a `}` with nothing open, or with no `;` before it inside a group,
            is a syntax error in command position (but a plain word `echo }`
            is fine);
          * a `|` where a command should start is a syntax error.
        A `{` that is not a group opener is skipped whole, so brace expansion
        `{a,b}`, `${x}` and `{1..3}` are untouched."""
        masked = self._mask_quotes(line)
        if '{' not in masked and '}' not in masked:
            return None
        n = len(masked)
        depth = 0
        expect = True          # a command may start here
        prev = ''              # last non-space character seen
        i = 0
        while i < n:
            c = masked[i]
            if c in ' \t\n':
                i += 1
                continue
            if c == '{':
                opener = ((i == 0 or masked[i - 1] in ';&|({\n\t ')
                          and (i + 1 >= n or masked[i + 1] in ' \t\n;'))
                if opener:
                    depth += 1
                    expect, prev = True, '{'
                    i += 1
                    continue
                j, d = i, 0
                while j < n:
                    if masked[j] == '{':
                        d += 1
                    elif masked[j] == '}':
                        d -= 1
                        if d == 0:
                            break
                    j += 1
                expect, prev = False, 'w'
                i = j + 1
                continue
            if c == '}':
                if depth == 0:
                    if expect or prev == '}':
                        return '}'
                    prev = '}'
                    i += 1
                    continue
                if prev not in (';', '&', '}', ')'):
                    return '}'
                depth -= 1
                expect, prev = False, '}'
                i += 1
                continue
            if c == '|':
                if i + 1 < n and masked[i + 1] == '|':
                    expect, prev = True, '|'
                    i += 2
                    continue
                if expect:
                    return '|'
                expect, prev = True, '|'
                i += 1
                continue
            if c in ';&':
                expect, prev = True, c
                i += 1
                continue
            expect, prev = False, 'w'
            i += 1
        return None

    def _brace_end(self, s):
        r"""index just past the `}` that closes a one-line `{ ...; }`, or None.

        BRACE-NEST-PIPE-1: this used to find the tokens with one regex,
        `(?:^|[;\s])\{\s|;\s*\}`. In `{ { a; b; } | sort -r; }` the space
        before the second `{` was consumed by the first match, so the inner
        group never counted as an opener and the first `}` looked like the
        closer: the outer group lost its tail and both braces were run as
        commands, forever. Count the characters instead, so two openers in a
        row are two openers."""
        masked = self._mask_quotes(s)
        depth = 0
        n = len(masked)
        for i, c in enumerate(masked):
            if c == '{':
                # only a group opener: `{ ` at a word start, not ${x} or {1..3}
                if ((i == 0 or masked[i - 1] in ';&|({\n\t ')
                        and (i + 1 >= n or masked[i + 1] in ' \t\n;')):
                    depth += 1
            elif c == '}':
                if depth and (i == 0 or masked[i - 1] in ';&\n\t '):
                    depth -= 1
                    if depth == 0:
                        return i + 1
        return None

    @staticmethod
    @staticmethod
    def _mask_heredoc_body(text, tag):
        """Blank a here-doc body that sits inside `text`.

        1.21.269 (CMDSUB-HEREDOC-1): the line joiner glues a whole
        `$( ... )` into one line, here-doc body and terminator included, so a
        `{` or `}` in that body must not be counted as code. Returns the text
        with the body lines and the terminator line blanked (same length), or
        the text unchanged when the terminator is not inside it. The quotes
        are read across the whole text: the `<<` usually sits on the line that
        closes a multi-line quoted program, so a per-line mask would think it
        was inside a string.
        """
        masked = ZeroShell._mask_quotes(text)
        m = re.search(r'<<-?\s*[\'\"]?' + re.escape(tag), masked)
        if not m:
            return text
        lines = text.split('\n')
        pos = 0
        start = None
        for n, ln in enumerate(lines):
            if pos <= m.start() <= pos + len(ln):
                start = n
                break
            pos += len(ln) + 1
        if start is None:
            return text
        for k in range(start + 1, len(lines)):
            if lines[k].strip() == tag:
                out = list(lines)
                for j in range(start + 1, k + 1):
                    out[j] = ' ' * len(out[j])
                return '\n'.join(out)
        return text

    @staticmethod
    def _heredoc_tag(line):
        """1.21.210: the tag of a here-doc that starts on this line, else
        None. A body line is text, so a `{` inside it opens nothing; nvm.sh
        writes here-docs whose lines end with braces."""
        masked = ZeroShell._mask_quotes(line)
        if '<<<' in masked:
            return None
        m = re.search(r'<<-?', masked)
        if not m:
            return None
        # 1.21.210: the `<<` must be outside quotes, but the tag itself may
        # be quoted (`<<'EOF'`), so it is read from the raw line. nvm.sh
        # glues a multi-line quoted awk program to `; } << EOF` and the
        # `<<` inside that string used to read as a here-doc, which left the
        # tag open forever and stopped the whole file from closing its
        # outer group.
        t = re.match(r"<<-?\s*[\'\"]?([A-Za-z_]\w*)[\'\"]?", line[m.start():])
        return t.group(1) if t else None

    def _heredoc_tail(self, lines, i, body):
        """1.21.210: after a group closes with `...; } << TAG`, the body lines
        of that here-doc belong to the group, not to the script. nvm.sh writes
        `{ awk ... | while read; do ...; done; } << EOF` and the two body
        lines used to run as commands of their own: every line of index.tab
        came out as `command not found` and so did the terminator."""
        if not body:
            return i
        tag = self._heredoc_tag(str(body[-1]).strip())
        if not tag:
            return i
        while i < len(lines):
            l = lines[i]
            i += 1
            body.append(l)
            if l.strip() == tag:
                break
        return i

    @staticmethod
    def _brace_delta(line):
        """1.21.210: net count of the shell brace tokens on one line: +1 for
        each `{` that opens a group or a function body, -1 for each `}` that
        closes one. `${...}`, `$(...)`, brace expansion such as `{1..5}` and
        anything inside quotes count for nothing, so `f() { x; }` is 0 and a
        closer that shares its line with other text still counts. A line can
        carry both: nvm.sh opens with `if [ x ] || {` and a backslash
        continuation glues the body to `}; then`."""
        s = ZeroShell._mask_quotes(line)
        n = len(s)
        skip = [False] * n
        i = 0
        while i < n:
            c = s[i]
            if c == '$' and i + 1 < n and s[i + 1] in '{(':
                oc = s[i + 1]
                cc = '}' if oc == '{' else ')'
                d = 0
                j = i + 1
                while j < n:
                    if s[j] == oc:
                        d += 1
                    elif s[j] == cc:
                        d -= 1
                        if d == 0:
                            break
                    j += 1
                for k in range(i, min(j + 1, n)):
                    skip[k] = True
                i = j + 1
                continue
            i += 1
        out = 0
        for i, c in enumerate(s):
            if skip[i] or c not in '{}':
                continue
            prev = s[i - 1] if i else ' '
            nxt = s[i + 1] if i + 1 < n else ' '
            # COMMENT-QUOTE-1: a newline is a separator too. A multi-line span
            # reaches this function when the reader has already joined lines,
            # and a `{` or `}` that sits next to a newline used to count for
            # nothing, so the span never closed.
            if c == '{':
                if prev in ' \t\n;|&(' and nxt in ' \t\n;|&)}':
                    out += 1
            else:
                if prev in ' \t\n;|&{}' and nxt in ' \t\n;|&)<>;':
                    out -= 1
        return out

    @staticmethod
    def _opens_brace_line(line):
        """1.21.210: does this line open a brace that a later line closes?
        A function header, a bare `{`, or a `|| {` / `&& {` / `; {` tail.
        A line that also carries a real `}` closes what it opens, so it
        counts for nothing. `${VAR}` and `$(cmd)` carry a brace that opens
        nothing: nvm's install.sh joins its remote-add command into one line
        that ends with `|| {` after two expansions, and reading those as a
        closing brace made the whole outer group end early, which put the
        enclosing `else` on a line of its own."""
        l = line.strip()
        probe = re.sub(r'\$\{[^}]*\}', '', l)
        probe = re.sub(r'\$\([^)]*\)', '', probe)
        if '}' in probe:
            return False
        return bool(re.match(r'^\{\s*(?:#.*)?$', probe)
                    or re.search(r'(\|\||&&|;)\s*\{\s*$', probe)
                    or re.match(r'^[A-Za-z_][\w.:+-]*\s*\(\s*\)\s*\{', probe))

    def _brace_delta_in(self, text, q_before):
        """1.21.210: brace delta for one line of a multi-line span, given the
        quote state carried in. `_mask_quotes` starts fresh on every string, so
        masking a span that contains a newline inside a quote leaves the text
        after the closing quote counted as if the quote were never opened: the
        `}` that closes an awk program then closed the enclosing group. Here the
        part of the line inside the carried quote is dropped first."""
        s = text
        if q_before:
            qc = "'" if q_before == 'sq' else '"'
            k = -1
            j = 0
            while j < len(s):
                if s[j] == '\\' and q_before == 'dq':
                    j += 2
                    continue
                if s[j] == qc:
                    k = j
                    break
                j += 1
            if k < 0:
                return 0
            s = s[k + 1:]
        return self._brace_delta(self._mask_quotes(s))

    def _group_tail(self, line):
        """(head, redirect_tail, pipe_rest, rest) when a one-line group is
        followed by a redirect or a pipe; else None."""
        end = self._brace_end(line) if line.startswith('{') else self._compound_end(line)
        if end is None:
            return None
        masked = self._mask_quotes(line)
        # 1.21.211 (BRACE-2): a here-doc is a redirect too. Without it
        # `{ cat ; } << EOF` looked like a group with no tail at all.
        # 1.21.211 (BRACE-2): a plain input redirect (`< file`) is a tail too;
        # without it `{ cat ; } < file` fell through to run_line and ran the
        # group with the shell's own stdin.
        rm = re.match(r'(?:\s+(?:[12&]?(?:<<<|>>?|<<?-?|<)\s*[^\s;|]+|2>&1'
                      r'|<<-?\s*[\'\"]?\w+[\'\"]?))+', masked[end:])
        after = end + (rm.end() if rm else 0)
        # 1.21.229 (HERE-STR-1): a quoted target is blanked in the masked copy,
        # so the operator matched but its word did not. Take the word from the
        # original text.
        if rm:
            _mt = re.match(r'\s*("[^"]*"|\'[^\']*\'|[^\s;|<>]+)', line[after:])
            if _mt:
                after += _mt.end()
        tail = line[end:after].strip() if rm else ''
        pm = re.match(r'\s*\|(?!\|)\s*(.+)$', masked[after:], re.S)
        if pm:
            pipe = line[after:][pm.start(1):].strip()
            return line[:end], tail, pipe, ''
        if not rm:
            return None
        rest = line[after:].strip()
        if rest.startswith(';'):
            rest = rest[1:].strip()
        return line[:end], tail, '', rest

    def _run_group_tail(self, head, tail, pipe):
        tmp = None
        if pipe:
            fd, tmp = tempfile.mkstemp(prefix='zs-pipe-')
            os.close(fd)
            if '>' not in tail.replace('2>&1', ''):
                if '2>&1' in tail:
                    # 1.21.260 PIPE-STREAM-ORDER-1: `{ ...; } 2>&1 | next` puts
                    # both streams in the same file, in the order the commands
                    # wrote them, and the next stage reads that file. Writing
                    # `2>&1 > tmp` instead made stderr the pipe and stdout the
                    # file, so stderr always arrived first.
                    tail = '> %s 2>&1' % tmp
                else:
                    tail = ('%s > %s' % (tail, tmp)).strip()
        # 1.21.211 (BRACE-2): an input redirect (`< file`, a here-doc body)
        # has to reach fd 0. _apply_fd_redirect only knows fd 1 and 2, and an
        # external command inherits fd 0 through Popen(stdin=None), so pull the
        # `< path` out of the tail, keep the rest for the fd layer, and dup2
        # the file onto fd 0 around the run. Re-running the head with the tail
        # appended recursed through this same branch (SIGSEGV).
        _in_fh = None
        # 1.21.229 (HERE-STR-1): `<<< word` after a closer is a here-string, so
        # the word becomes the file on fd 0 rather than a path to open.
        if tail and '<<<' in tail:
            _m_hs = re.search(r'<<<\s*("[^"]*"|\'[^\']*\'|\S+)', tail)
            if _m_hs:
                _w = self.expand_text(_m_hs.group(1))
                if len(_w) >= 2 and _w[0] == _w[-1] and _w[0] in ('"', "'"):
                    _w = _w[1:-1]
                _fd, _p = tempfile.mkstemp(prefix='zeroshell-herestr-')
                with os.fdopen(_fd, 'w') as _fh:
                    _fh.write(_w + '\n')
                _in_fh = open(_p, 'r')
                try:
                    os.unlink(_p)
                except OSError:
                    pass
                tail = (tail[:_m_hs.start()] + tail[_m_hs.end():]).strip()
        if tail and '<' in tail and _in_fh is None:
            _m_in = re.search(r'<\s*("[^"]*"|\'[^\']*\'|[^\s<>]+)', tail)
            if _m_in:
                _in_path = os.path.expanduser(self.expand_text(_m_in.group(1)))
                try:
                    _in_fh = open(_in_path, 'r')
                except OSError:
                    print("zeroshell: %s: No such file or directory" % _in_path,
                          file=sys.stderr)
                    self.last_status = 1
                    if pipe and tmp:
                        try:
                            os.unlink(tmp)
                        except OSError:
                            pass
                    return
                tail = (tail[:_m_in.start()] + tail[_m_in.end():]).strip()
        saved = {}
        try:
            saved = self._apply_fd_redirect(tail) if tail else {}
        except OSError as e:
            if _in_fh is not None:
                _in_fh.close()
            # REDIR-ERRMSG-1: bash names the script, the line and the target,
            # and prints the strerror, not a Python errno repr
            sys.stderr.write("%s%s: %s\n"
                             % (self._errprefix(),
                                getattr(e, 'filename', '') or '',
                                e.strerror or str(e)))
            self.last_status = 1
            return
        _saved0 = None
        try:
            if _in_fh is not None:
                sys.stdout.flush()
                _saved0 = os.dup(0)
                os.dup2(_in_fh.fileno(), 0)
            self.run_script([head])
        finally:
            if _saved0 is not None:
                os.dup2(_saved0, 0)
                os.close(_saved0)
            if _in_fh is not None:
                _in_fh.close()
            self._restore_fds(saved)
        if pipe:
            try:
                # 1.21.210: a redirect on the closer of a compound
                # (`while ...; done < file`) was not applied, so the loop read
                # nothing. Feed the collected output through a pipe instead.
                self.run_line('command cat ' + "'" + tmp.replace("'", "'\\''") + "'"
                              + ' | ' + pipe)
            finally:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    def _split_closer_tail(self, text, closer, multiline=False):
        """`... ; done > f | cmd` -> (head, redirect, pipe); None when the
        closer carries neither. multiline: text is the closer line itself."""
        masked = self._mask_quotes(text)
        m = re.search(r'(?P<head>' + (r'^\s*' if multiline else r'.*?;\s*') + closer + r')',
                      masked, re.S)
        if not m:
            return None
        # 1.21.228 (REDIR-QVAR-2): everything after the closer is read from the
        # ORIGINAL text. The old pattern only knew `>`, `>>`, `2>` and `2>&1`,
        # so `done < "$f"` had no tail at all, and it matched a quoted target
        # against the masked copy, where the quotes are blanked - which is why
        # the quoted form never worked while the literal one did. The masked
        # copy is used only to find a top-level pipe, which masking leaves
        # alone.
        rest_masked = masked[m.end('head'):]
        rest = text[m.end('head'):]
        pipe_at = None
        for pm in re.finditer(r'\|(?!\|)', rest_masked):
            pipe_at = pm.start()
            break
        redir = (rest[:pipe_at] if pipe_at is not None else rest)
        pipe = (rest[pipe_at + 1:].strip() if pipe_at is not None else '')
        if redir.strip() and not re.match(r'^\s*(?:\d?<|\d?>|&>|>\|)', redir):
            return None
        if not redir.strip() and not pipe:
            return None
        return (text[:m.end('head')].rstrip(), redir.strip(), pipe)

    def _run_with_tail(self, tail, pipe, fn):
        """Run fn with fd 1/2 sent to `tail`; with a pipe, collect stdout in a
        temp file and feed it to the rest of the line."""
        tmp = None
        if pipe:
            fd, tmp = tempfile.mkstemp(prefix='zs-pipe-')
            os.close(fd)
            if '>' not in tail.replace('2>&1', ''):
                tail = ('%s > %s' % (tail, tmp)).strip()
        saved = {}
        try:
            saved = self._apply_fd_redirect(tail) if tail else {}
        except OSError as e:
            sys.stderr.write("%s%s: %s\n"
                             % (self._errprefix(),
                                getattr(e, 'filename', '') or '',
                                e.strerror or str(e)))
            self.last_status = 1
            return None, False
        try:
            r = fn()
        finally:
            self._restore_fds(saved)
        if pipe:
            try:
                self.run_line(pipe + ' < ' + "'" + tmp.replace("'", "'\\''") + "'")
            finally:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
        return r, True

    def _run_block_tail(self, core, opener, closer, lines, i, header):
        # 1.21.260 CASE-NESTED-ONELINE-1: a case that opens and closes on this
        # one line is handed to its own reader whole. The old split looked for
        # `;\s*esac` and cut at the inner `esac` of a nested case, so
        # `case $x in a) case $y in y) echo n ;; esac ;; esac` ran the outer
        # header without its tail and then ran `;; esac` as a command.
        if closer == 'esac' and re.match(
                r"^case\s+.+?\s+in\s+.+?\s*esac\s*$", header, re.S):
            return core(lines, i, header)
        new_lines, hit = lines, None
        one = re.search(r';\s*' + closer + r'\b', self._mask_quotes(header)) and \
            self._compound_end(header) is not None
        if one:
            hit = self._split_closer_tail(header, closer)
            if hit:
                header = hit[0]
        else:
            depth, j = 1, i
            while j < len(lines):
                l = lines[j].strip()
                if re.match(opener, l) and self._compound_end(l) is None:
                    depth += 1
                if re.match(closer + r'\b', l):
                    depth -= 1
                    if depth == 0:
                        hit = self._split_closer_tail(l, closer, True)
                        if hit:
                            new_lines = list(lines)
                            new_lines[j] = hit[0]
                        break
                j += 1
        if not hit:
            return core(lines, i, header)
        r, ran = self._run_with_tail(hit[1], hit[2], lambda: core(new_lines, i, header))
        if not ran:
            return self._skip_loop(lines, i, header)
        return r

    def run_loop(self, lines, i, header):
        # BREAK-OUTSIDE-LOOP: the depth is what tells break and continue that
        # there is a loop to leave.
        self._loop_depth = getattr(self, '_loop_depth', 0) + 1
        try:
            return self._run_block_tail(self._run_loop_core,
                                        r'(for|while|until)', 'done',
                                        lines, i, header)
        finally:
            self._loop_depth -= 1

    def run_if(self, lines, i, header):
        return self._run_block_tail(self._run_if_core, r'if', 'fi', lines, i, header)

    def run_case(self, lines, i, header):
        return self._run_block_tail(self._run_case_core, r'case', 'esac', lines, i, header)

    def _skip_loop(self, lines, i, header):
        if re.search(r';\s*done\s*', header):
            return i
        depth = 1
        while i < len(lines):
            l = lines[i].strip(); i += 1
            if re.match(r'^(for|while|until)\b', l):
                depth += 1
            if l == 'done' or l.startswith('done '):
                depth -= 1
                if depth == 0:
                    break
        return i

    @staticmethod
    def _type_body_lines(stmts):
        """TYPE-BODY-COMPOUND-1: lay a function body out the way bash prints
        it. Returns (depth, text, no_semicolon) triples."""
        out = []
        depth = 0
        i = 0
        n = len(stmts)

        def nxt(k):
            return stmts[k] if k < n else ''

        while i < n:
            st = stmts[i].strip()
            head = st.split(' ', 1)[0]
            follow = nxt(i + 1).strip()
            fhead = follow.split(' ', 1)[0] if follow else ''
            if head in ('for',) and fhead == 'do':
                out.append((depth, st, False))
                out.append((depth, 'do', True))
                depth += 1
                rest = follow[2:].strip()
                if rest:
                    out.append((depth, rest, False))
                i += 2
                continue
            if head in ('while', 'until') and fhead == 'do':
                out.append((depth, st + '; do', True))
                depth += 1
                rest = follow[2:].strip()
                if rest:
                    out.append((depth, rest, False))
                i += 2
                continue
            if head in ('if',) and fhead == 'then':
                out.append((depth, st + '; then', True))
                depth += 1
                rest = follow[4:].strip()
                if rest:
                    out.append((depth, rest, False))
                i += 2
                continue
            if head in ('elif',) and fhead == 'then':
                depth = max(0, depth - 1)
                out.append((depth, st + '; then', True))
                depth += 1
                rest = follow[4:].strip()
                if rest:
                    out.append((depth, rest, False))
                i += 2
                continue
            if head in ('else', 'do', 'then'):
                depth = max(0, depth - 1) if head == 'else' else depth
                out.append((depth, head, True))
                depth += 1
                rest = st[len(head):].strip()
                if rest:
                    out.append((depth, rest, False))
                i += 1
                continue
            if head in ('fi', 'done', 'esac', '}'):
                depth = max(0, depth - 1)
                out.append((depth, st, True))
                i += 1
                continue
            out.append((depth, st, False))
            i += 1
        return out

    @staticmethod
    def _trace_word(w):
        """TRACE-EXPAND-1: bash wraps a word in single quotes when it carries
        anything outside the plain set, so `[` traces as `'['`."""
        if w and re.match(r'^[A-Za-z0-9_./:=+@%,-]+$', w):
            return w
        if w == '':
            return "''"
        return "'" + w.replace("'", "'\\''") + "'"

    def _trace_header(self, header):
        """TRACE-LOOP-HEADER-1: bash prints a for header before each
        iteration's body. A while/until header is not traced: bash traces its
        condition instead, which the runner already does."""
        if not self.set_flags.get('xtrace'):
            return
        if not re.match(r'\s*for\b', header):
            return
        _h = re.split(r';\s*do\b', header, 1)[0].strip()
        sys.stderr.write('+ %s\n' % (_h,))

    def _fish_subs(self, text):
        """Replace each `(cmd)` in a for list with what it printed.

        FISH-SUBSHELL-IN-FOR-1: `for x in (printf "a\nb\n")` was lexed as
        the words `(printf`, `a`, `b`, `)` and the loop body printed the
        literal text. `echo (cmd)` already substituted, so the substitution
        belongs here too, in the one place the for list is read. A `$(` is
        left alone: that form is handled by the ordinary expansion.
        """
        out, i, n = [], 0, len(text)
        while i < n:
            c = text[i]
            if c == '(' and not (i and text[i - 1] == '$'):
                depth, j = 0, i
                while j < n:
                    if text[j] == '(':
                        depth += 1
                    elif text[j] == ')':
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                if j < n:
                    _res = self.cmd_subst(text[i + 1:j]) or ''
                    out.append(' ' + ' '.join(x for x in _res.splitlines() if x.strip()) + ' ')
                    i = j + 1
                    continue
            out.append(c)
            i += 1
        return ''.join(out)

    def _run_loop_core(self, lines, i, header):
        if re.match(r'for\s*\(\(', self._mask_quotes(header)):
            r = self.run_for_arith(lines, i, header)
            if r is not None:
                return r
        one = self._parse_oneline_loop(header)
        if one is not None:
            kind, var, src, body, prefix = one
            if prefix:
                # `i=0; until ...`: the prefix is a command of its own and
                # runs once, before the loop (bash semantics)
                self.run_script([prefix])
                if not self.running:
                    return i
            if kind == 'for':
                # FISH-SUBSHELL-IN-FOR-1: `(cmd)` is a substitution here too.
                if '(' in src:
                    src = self._fish_subs(src)
                words = [w[1] for w in lex(src) if w[0] == 'word']
                values = self.expand_argv(words)
                for v in values:
                    os.environ[var] = v
                    self._trace_header(header)
                    try:
                        self.run_script(body)
                    except BreakLoop:
                        break
                    except ContinueLoop:
                        pass
                    if not self.running or getattr(self, 'stop_script', False):
                        break
            else:
                guard = 0
                body_st = 0
                while (self.running and guard < 100000
                       and not getattr(self, 'stop_script', False)):
                    self.run_cond(src)
                    # while loops on a true condition, until on a false one
                    if (self.last_status != 0) != (kind == 'until'):
                        break
                    self._trace_header(header)
                    try:
                        self.run_script(body)
                    except BreakLoop:
                        body_st = self.last_status
                        guard += 1
                        break
                    except ContinueLoop:
                        pass
                    body_st = self.last_status
                    guard += 1
                # bash: while/until exit with the body's last status, 0 if
                # the body never ran
                self.last_status = body_st if guard else 0
            return i
        # a one-line loop whose body holds another one-line loop is not
        # split correctly yet; refuse it instead of looping forever on a
        # condition that never changes (1.21.45 hung on while/while here)
        if re.search(r';\s*(for|while|until)\b',
                     self._mask_quotes(header)[1:]):
            sys.stderr.write(
                "zeroshell: nested one-line loops are not supported yet\n")
            return i
        is_for = re.match(r'^for\b', header)
        is_until = bool(re.match(r'^until\b', header))
        if is_for:
            m = re.match(r'for\s+(\w+)\s+in\s+(.*?);?\s*(do)?$', header)
            if not m:
                sys.stderr.write("zeroshell: bad for syntax\n")
                return i
            var, items = m.group(1), m.group(2)
            cond = None
        else:
            cond = re.sub(r'^(while|until)\s+', '', header)
            cond = re.sub(r';?\s*do\s*$', '', cond)
            var = items = None
        body = []
        depth = 1
        while i < len(lines):
            l = lines[i].strip()
            # 1.21.268 (FUNC-COMMENT-1 family): `do # note` is still `do`
            lc = self._strip_comment(l)
            i += 1
            if re.match(r'^(for|while|until)\b', lc):
                depth += 1
            if lc == 'do' or lc == 'then':
                continue
            if lc == 'done':
                depth -= 1
                if depth == 0:
                    break
            body.append(lines[i - 1])
        guard = 0
        if is_for:
            words = [w[1] for w in lex(items) if w[0] == 'word']
            values = self.expand_argv(words)
            for v in values:
                os.environ[var] = v
                try:
                    self.run_script(body)
                except BreakLoop:
                    break
                except ContinueLoop:
                    pass
                guard += 1
                if guard > 100000 or not self.running:
                    break
        else:
            body_st = 0
            ran = 0
            while self.running and guard < 100000:
                self.run_cond(cond)
                if (self.last_status != 0) != is_until:
                    break
                try:
                    self.run_script(body)
                except BreakLoop:
                    body_st = self.last_status
                    ran += 1
                    break
                except ContinueLoop:
                    pass
                body_st = self.last_status
                ran += 1
                guard += 1
            self.last_status = body_st if ran else 0
        return i

    UNIV_FILE = os.path.expanduser('~/.zeroshell/universal')

    def _load_universal(self):
        try:
            with open(self.UNIV_FILE) as f:
                for ln in f:
                    ln = ln.rstrip('\n')
                    if '=' in ln:
                        k, v = ln.split('=', 1)
                        self.universal[k] = v
                        os.environ[k] = v
        except OSError:
            pass

    def _save_universal(self):
        try:
            os.makedirs(os.path.dirname(self.UNIV_FILE), exist_ok=True)
            with open(self.UNIV_FILE, 'w') as f:
                for k, v in sorted(self.universal.items()):
                    f.write('%s=%s\n' % (k, v))
        except OSError:
            pass

    _CONFIG_PALETTE = ['black', 'red', 'green', 'yellow', 'blue', 'magenta',
                       'cyan', 'white', 'bright-black', 'bright-red',
                       'bright-green', 'bright-yellow', 'bright-blue',
                       'bright-magenta', 'bright-cyan', 'bright-white']

    def builtin_fish_config(self, argv):
        """fish-style LIVE config UI: serves a page on localhost that shows
        and edits theme/colors/options/prompt symbol; submitting applies
        the changes to this running shell immediately. The server is a
        daemon thread and stops when the shell exits."""
        import html as _html
        import http.server
        import threading
        import urllib.parse
        shell = self

        def page():
            e = _html.escape
            h = ['<!doctype html><meta charset="utf-8">'
                 '<title>zeroshell config</title>'
                 '<body style="font-family:monospace;background:#1e1e2e;'
                 'color:#eee;max-width:760px;margin:2em auto">'
                 '<h1>zeroshell %s</h1><p>%s</p>'
                 '<form method="get" action="/apply">'
                 % (e(VERSION), e(BRAND))]
            h.append('<h2>Theme</h2><select name="theme">')
            for t in ('default', 'classic', 'fish', 'minimal'):
                sel = ' selected' if t == shell.theme else ''
                h.append('<option%s>%s</option>' % (sel, t))
            h.append('</select>')
            h.append('<h2>Prompt symbol</h2>'
                     '<input name="symbol" value="%s" size="6">'
                     % e(shell.prompt_symbol, quote=True))
            h.append('<h2>Colors</h2><table cellpadding="3">')
            for k in sorted(shell.colors):
                field = 'color_' + k.replace('.', '_')
                h.append('<tr><td>%s</td><td>'
                         '<select name="%s">' % (e(k), e(field)))
                for c in shell._CONFIG_PALETTE:
                    sel = ' selected' if c == shell.colors[k] else ''
                    h.append('<option%s>%s</option>' % (sel, c))
                h.append('</select></td>'
                         '<td style="background:%s">&nbsp;&nbsp;&nbsp;</td>'
                         '</tr>' % e(shell.colors[k]))
            h.append('</table><h2>Options</h2>')
            for k in sorted(shell.options):
                ck = ' checked' if shell.options[k] else ''
                h.append('<label><input type="checkbox" name="opt_%s"%s> '
                         '%s</label><br>' % (e(k), ck, e(k)))
            h.append('<p><button type="submit" style="font-size:1.1em">'
                     'Apply to the running shell</button></p></form>'
                     '<p style="color:#888">Changes apply immediately; '
                     'this page stops when the shell exits.</p></body>')
            return ''.join(h).encode('utf-8')

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                if u.path == '/apply':
                    t = q.get('theme', [None])[0]
                    if t in ('default', 'classic', 'fish', 'minimal'):
                        shell.theme = t
                    sym = q.get('symbol', [None])[0]
                    if sym:
                        shell.prompt_symbol = sym
                    for k in list(shell.colors):
                        field = 'color_' + k.replace('.', '_')
                        v = q.get(field, [None])[0]
                        if v in shell._CONFIG_PALETTE:
                            shell.colors[k] = v
                    for k in list(shell.options):
                        shell.options[k] = q.get('opt_' + k, [''])[0] == 'on'
                    shell.apply_ls_colors()
                    shell.save_config()
                    shell.save_colors()
                    if shell._restyle:
                        shell._restyle()
                    body = b'<meta http-equiv="refresh" content="0;url=/">'
                else:
                    body = page()
                self.send_response(200)
                self.send_header('Content-Type',
                                 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        try:
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        except OSError as e:
            sys.stderr.write('zeroshell: fish_config: %s\n' % e)
            return 1
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self._config_server = server
        url = 'http://127.0.0.1:%d/' % server.server_address[1]
        opener = shutil.which('xdg-open') or shutil.which('open')
        if opener and os.environ.get('DISPLAY'):
            subprocess.Popen([opener, url],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print('opened %s in your browser' % url)
        else:
            print('config UI: %s' % url)
        print('changes apply live to this shell and are saved; '
              'the server stops when you exit')
        return 0

    def builtin_string(self, argv):
        """fish string builtin: string length/upper/lower/trim/replace/
        split/repeat/sub STR... (args only, no pipes)."""
        if len(argv) < 2:
            sys.stderr.write('usage: string OP [ARGS] STR...\n')
            return 1
        op = argv[1]
        args = argv[2:]
        out = []
        if op == 'length':
            out = [str(len(a)) for a in args]
        elif op in ('upper', 'lower'):
            out = [a.upper() if op == 'upper' else a.lower() for a in args]
        elif op == 'trim':
            out = [a.strip() for a in args]
        elif op == 'replace' and len(args) >= 3:
            old_, new_ = args[0], args[1]
            out = [a.replace(old_, new_) for a in args[2:]]
        elif op == 'split' and args:
            # STRING-SPLIT-PIPE: `echo a,b,c | string split ,` is the example
            # in `help string`, and one argument means read the lines from
            # stdin. A bare `unknown op: split` was the fall-through.
            rest = args[1:]
            if not rest:
                try:
                    data = sys.stdin.read()
                except Exception:
                    data = ''
                rest = data.splitlines() or ([''] if data == '' else [data])
            for a in rest:
                out.extend(a.split(args[0]))
        elif op == 'join' and args:
            # STRING-JOIN
            parts = args[1:]
            if not parts:
                try:
                    parts = sys.stdin.read().splitlines()
                except Exception:
                    parts = []
            out = [args[0].join(parts)]
        elif op == 'repeat' and args:
            # STRING-REPEAT: `string repeat -n 3 ab` (fish) and
            # `string repeat ab 3` both repeat; the second form printed the two
            # arguments on separate lines.
            n = 1
            rest = list(args)
            if rest[:1] == ['-n'] and len(rest) >= 3:
                n = int(rest[1])
                rest = rest[2:]
            elif len(rest) >= 2 and re.fullmatch(r'-?\d+', rest[-1]):
                n = int(rest[-1])
                rest = rest[:-1]
            out = [a * n for a in rest]
        elif op == 'sub':
            start, length = 0, None
            i = 0
            while i < len(args) and args[i].startswith('-'):
                if args[i] in ('-s', '--start') and i + 1 < len(args):
                    start = int(args[i + 1]); i += 2
                elif args[i] in ('-l', '--length') and i + 1 < len(args):
                    length = int(args[i + 1]); i += 2
                else:
                    i += 1
            for a in args[i:]:
                out.append(a[start:] if length is None else a[start:start + length])
        else:
            sys.stderr.write('zeroshell: string: unknown op: %s\n' % op)
            return 1
        for o in out:
            print(o)
        return 0

    def run_csh_arith(self, line):
        """csh @ var = expr / @ var++ / @ var-- / @ var += n ..."""
        m = re.match(r'@\s*(\w+)\s*(\+\+|--|\+=|-=|\*=|/=|%=|=)\s*(.*)$', line)
        if not m:
            sys.stderr.write('zeroshell: bad @ syntax\n')
            return 1
        name, op, expr = m.groups()
        try:
            cur = int(os.environ.get(name, '0') or 0)
        except ValueError:
            cur = 0
        if op == '++':
            val = cur + 1
        elif op == '--':
            val = cur - 1
        else:
            try:
                n = self.arith_eval(self.expand_vars(expr))
            except Exception as _e:
                sys.stderr.write('zeroshell: @: %s\n' % (_e,))
                return 1
            if op == '=':
                val = n
            elif op == '+=':
                val = cur + n
            elif op == '-=':
                val = cur - n
            elif op == '*=':
                val = cur * n
            elif op == '/=':
                val = cur // n if n else 0
            else:
                val = cur % n if n else 0
        os.environ[name] = str(val)
        return 0

    # ----- csh script syntax ---------------------------------------------
    def _csh_cond(self, expr):
        """csh ( expr ) -> our [[ ]] condition."""
        e = expr.strip()
        if e.startswith('(') and e.endswith(')'):
            e = e[1:-1].strip()
        e = e.replace('>=', '-ge').replace('<=', '-le')
        e = re.sub(r'(?<![<>=!\-])>(?!=)', ' -gt ', e)
        e = re.sub(r'(?<![<>=!\-])<(?!=)', ' -lt ', e)
        return '[[ %s ]]' % e

    def _csh_gather(self, lines, i, opener, closer):
        body = []
        depth = 1
        while i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(opener, l):
                depth += 1
            if l == closer:
                depth -= 1
                if depth == 0:
                    break
            body.append(lines[i - 1])
        return body, i

    def run_csh_foreach(self, lines, i, header):
        m = re.match(r'foreach\s+(\w+)\s*\((.*?)\)\s*$', header)
        if not m:
            sys.stderr.write('zeroshell: bad foreach syntax\n')
            return i
        var, items = m.group(1), m.group(2)
        body, i = self._csh_gather(lines, i, r'^(foreach|while)\b', 'end')
        words = [w[1] for w in lex(items) if w[0] == 'word']
        values = self.expand_argv(words)
        guard = 0
        for v in values:
            os.environ[var] = v
            try:
                self.run_script(body)
            except BreakLoop:
                break
            except ContinueLoop:
                pass
            guard += 1
            if guard > 100000 or not self.running:
                break
        return i

    def run_csh_while(self, lines, i, header):
        cond = self._csh_cond(re.sub(r'^while\s*', '', header))
        body, i = self._csh_gather(lines, i, r'^(foreach|while)\b', 'end')
        guard = 0
        while self.running and guard < 100000:
            self.run_cond(cond)
            if self.last_status != 0:
                break
            try:
                self.run_script(body)
            except BreakLoop:
                break
            except ContinueLoop:
                pass
            guard += 1
        return i

    def run_csh_switch(self, lines, i, header):
        m = re.match(r'switch\s*\((.*?)\)\s*$', header)
        if not m:
            sys.stderr.write('zeroshell: bad switch syntax\n')
            return i
        value = self.expand_vars(m.group(1)).strip()
        body, i = self._csh_gather(lines, i, r'^switch\b', 'endsw')
        sections = []           # (pattern|None, [lines])
        cur_pat, cur_lines = None, None
        for l in body:
            ls = l.strip()
            cm = re.match(r'^case\s+(.+?):\s*$', ls)
            if cm:
                if cur_lines is not None:
                    sections.append((cur_pat, cur_lines))
                cur_pat, cur_lines = cm.group(1), []
                continue
            if ls == 'default:':
                if cur_lines is not None:
                    sections.append((cur_pat, cur_lines))
                cur_pat, cur_lines = None, []
                continue
            if ls == 'breaksw':
                if cur_lines is not None:
                    sections.append((cur_pat, cur_lines))
                cur_pat, cur_lines = None, None
                continue
            if cur_lines is not None:
                cur_lines.append(l)
        if cur_lines is not None:
            sections.append((cur_pat, cur_lines))
        default = None
        for pat, sec in sections:
            if pat is None:
                default = sec
                continue
            if fnmatch.fnmatchcase(value, pat):
                try:
                    self.run_script(sec)
                except BreakLoop:
                    pass
                return i
        if default is not None:
            try:
                self.run_script(default)
            except BreakLoop:
                pass
        return i

    # ----- zsh named dirs / programmable completion / vared / zle ---------
    def builtin_hash(self, argv):
        args = argv[1:]
        if args and args[0] == '-d':
            pass                      # zsh named dirs, not the command table
        elif not self.set_flags.get('hashall'):
            # bash: with hashing off, hash reports that and fails
            sys.stderr.write('zeroshell: hash: hashing disabled\n')
            return 1
        if not args:
            # 1.21.23: bash's answer, empty-table message included
            if not self.cmd_hash:
                print('hash: hash table empty')
                return 0
            print('hits\tcommand')
            for name in sorted(self.cmd_hash):
                print('%4d\t%s' % (self.cmd_hash[name][1], self.cmd_hash[name][0]))
            return 0
        if args[0] == '-r':
            # bash's hash -r drops the remembered command table
            self.cmd_hash.clear()
            self.rehash()
            for name in args[1:]:
                if name not in self.cmd_hash:
                    sys.stderr.write('zeroshell: hash: %s: not found\n' % name)
                    return 1
            return 0
        if args[0] == '-p' and len(args) >= 3:
            self.cmd_hash[args[2]] = [args[1], 0]
            return 0
        if args[0] == '-t' and len(args) >= 2:
            rc = 0
            for name in args[1:]:
                ent = self.cmd_hash.get(name)
                if ent is None:
                    sys.stderr.write('zeroshell: hash: %s: not found\n' % name)
                    rc = 1
                else:
                    print(ent[0])
            return rc
        if args[0] == '-l':
            for name in sorted(self.cmd_hash):
                print('builtin hash -p %s %s' % (self.cmd_hash[name][0], name))
            return 0
        if args[0] == '-d':
            # zsh named directories (zeroshell keeps zsh's -d; bash's -d
            # forgets a hashed name - that divergence predates this patch)
            if len(args) == 1:
                for nm, pth in sorted(self.named_dirs.items()):
                    print('%s=%s' % (nm, pth))
                return 0
            for a in args[1:]:
                if '=' in a:
                    nm, pth = a.split('=', 1)
                    self.named_dirs[nm] = pth
            return 0
        rc = 0
        for name in args:
            if name.startswith('-'):
                sys.stderr.write('zeroshell: hash: %s: invalid option\n' % name)
                return 1
            pth = shutil.which(name)
            if pth is None:
                sys.stderr.write('zeroshell: hash: %s: not found\n' % name)
                rc = 1
            elif name not in self.cmd_hash:
                self.cmd_hash[name] = [pth, 0]
        return rc
    def builtin_vared(self, argv):
        if len(argv) < 2:
            sys.stderr.write('usage: vared NAME\n')
            return 1
        _vared_prompt = 'vared> '
        _va = list(argv[1:])
        while _va and _va[0].startswith('-') and len(_va[0]) > 1:
            _o = _va.pop(0)
            if _o == '-p' and _va:
                _vared_prompt = _va.pop(0)
            elif _o == '-r' and _va:
                _va.pop(0)                    # right prompt: not drawn
            elif _o in ('-c', '-h', '-e', '--'):
                if _o == '--':
                    break
            else:
                sys.stderr.write('zeroshell: vared: bad option: %s\n' % _o)
                return 1
        if not _va:
            sys.stderr.write('usage: vared [-p PROMPT] NAME\n')
            return 1
        name = _va[0]
        cur = os.environ.get(name, '')
        if self.interactive and sys.stdin.isatty():
            try:
                from prompt_toolkit import PromptSession
                val = PromptSession().prompt(_vared_prompt, default=cur)
            except (EOFError, KeyboardInterrupt):
                print()
                return 130
        else:
            rl = sys.stdin.readline()
            if rl == '':
                return 1
            val = rl.rstrip('\n')
        os.environ[name] = val
        return 0

    def builtin_compdef(self, argv):
        """compdef cmd word... registers static completions for cmd's args;
        compdef _func cmd registers a completion function whose body runs as
        ordinary shell code and offers candidates via compadd;
        compdef -d cmd removes them."""
        if len(argv) >= 2 and argv[1] == '-d':
            for a in argv[2:]:
                self.compdefs.pop(a, None)
            return 0
        if len(argv) >= 3 and (argv[1].startswith('_')
                               or argv[1] in self.functions):
            for c in argv[2:]:
                self.compdefs[c] = ('func', argv[1])
            return 0
        if len(argv) >= 3:
            self.compdefs[argv[1]] = argv[2:]
            return 0
        if len(argv) == 1:
            for c, w in sorted(self.compdefs.items()):
                if isinstance(w, tuple):
                    print('%s: (function %s)' % (c, w[1]))
                else:
                    print('%s: %s' % (c, ' '.join(w)))
            return 0
        sys.stderr.write('usage: compdef [-d] [_func] cmd [word...]\n')
        return 1

    def builtin_compadd(self, argv):
        """compadd word... offers completion candidates. Meant for completion
        functions registered with compdef; outside Tab completion it just
        prints its words."""
        words = argv[1:]   # builtins receive already-expanded argv
        if self._comp_capture is not None:
            self._comp_capture.extend(words)
        else:
            for w in words:
                print(w)
        return 0

    def run_comp_function(self, fname):
        """Run a registered completion function as ordinary shell code and
        collect the words it passes to compadd. Any body works - loops,
        pipes, command substitution - like zsh. Stray stdout is swallowed
        so the completion menu is not disturbed."""
        body = self.functions.get(fname)
        if not body:
            return []
        if self._comp_capture is not None:
            return []   # a completion function may not complete recursively
        self._comp_capture = []
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.run_script(list(body))
            return self._comp_capture
        except Exception:
            return []
        finally:
            self._comp_capture = None

    def builtin_complete(self, argv):
        """Register static candidates without executing the word list."""
        if len(argv) >= 2 and argv[1] == '-W':
            if len(argv) < 4:
                self.ewrite('usage: complete -W WORDLIST COMMAND...\n')
                return 1
            try:
                words = shlex.split(argv[2])
            except ValueError as e:
                self.ewrite('zeroshell: complete: %s\n' % e)
                return 1
            names = argv[3:]
            if names[0] == '--':
                names = names[1:]
            if not names or any(not name or name.startswith('-') for name in names):
                self.ewrite('usage: complete -W WORDLIST COMMAND...\n')
                return 1
            for name in names:
                self.compdefs[name] = list(words)
            return 0
        if len(argv) >= 3:
            self.compdefs[argv[1]] = argv[2:]
            return 0
        if len(argv) == 1:
            for c, w in sorted(self.compdefs.items()):
                print('%s: %s' % (c, ' '.join(w)))
            return 0
        sys.stderr.write('usage: complete cmd word...\n')
        return 1

    def builtin_uncomplete(self, argv):
        for a in argv[1:]:
            self.compdefs.pop(a, None)
        return 0

    ZLE_BUILTIN_WIDGETS = ['backward-char', 'forward-char',
                          'beginning-of-line', 'end-of-line', 'kill-line',
                          'yank', 'complete-word', 'menu-complete',
                          'accept-line', 'history-search-backward',
                          'history-search-forward', 'clear-screen',
                          'quoted-insert', 'history-backward',
                          'history-forward', 'delete-char',
                          'undefined-key']

    def builtin_zle(self, argv):
        """zle: -l lists widgets (builtin + user), -N name [func] creates a
        widget from a shell function for use with bindkey."""
        if len(argv) >= 2 and argv[1] == '-l':
            for w in self.ZLE_BUILTIN_WIDGETS:
                print(w)
            for w in sorted(self.widgets):
                print(w)
            return 0
        if len(argv) >= 3 and argv[1] == '-N':
            name = argv[2]
            func = argv[3] if len(argv) >= 4 else name
            self.widgets[name] = func
            return 0
        if len(argv) >= 4 and argv[1] == '-A':
            old, new = argv[2], argv[3]
            if old not in self.widgets \
                    and old not in self.ZLE_BUILTIN_WIDGETS:
                sys.stderr.write('zeroshell: zle: no such widget: %s\n' % old)
                return 1
            self.widgets[new] = ('alias', old)
            return 0
        if len(argv) >= 3 and argv[1] == '-U':
            name = argv[2]
            if name not in self.widgets:
                sys.stderr.write('zeroshell: zle: no such widget: %s\n' % name)
                return 1
            del self.widgets[name]
            for km in self.keymaps.values():
                for disp, (_, w) in list(km.items()):
                    if w == name:
                        del km[disp]
            self._rebuild_bindkeys()
            return 0
        if len(argv) >= 2 and argv[1] == '-M':
            print(' '.join(argv[2:]))
            return 0
        sys.stderr.write('usage: zle -l | zle -N WIDGET [FUNCTION] | '
                         'zle -A OLD NEW | zle -U WIDGET | zle -M TEXT\n')
        return 1

    _KEYSEQ_SPECIAL = {
        '^[[A': 'up', '^[[B': 'down', '^[[C': 'right', '^[[D': 'left',
        '^[OA': 'up', '^[OB': 'down', '^[OC': 'right', '^[OD': 'left',
        '^[[H': 'home', '^[[F': 'end', '^[OH': 'home', '^[OF': 'end',
        '^[[3~': 'delete', '^[[Z': 's-tab',
        '^[[1;5C': 'c-right', '^[[1;5D': 'c-left',
        '^[[5~': 'pageup', '^[[6~': 'pagedown',
    }

    def _parse_keyseq(self, s):
        """zsh-style key sequence -> prompt_toolkit key tuple, or None."""
        keys = []
        i = 0
        while i < len(s):
            if s.startswith('^[', i):
                for seq, name in sorted(self._KEYSEQ_SPECIAL.items(),
                                        key=lambda kv: -len(kv[0])):
                    if s.startswith(seq, i):
                        keys.append(name)
                        i += len(seq)
                        break
                else:
                    keys.append('escape')
                    i += 2
            elif s[i] == '^' and i + 1 < len(s):
                ch = s[i + 1].lower()
                if ch == '[':
                    keys.append('escape')
                elif ch == '?':
                    keys.append('backspace')
                elif 'a' <= ch <= 'z':
                    keys.append('c-' + ch)
                else:
                    return None
                i += 2
            else:
                ch = s[i]
                keys.append('space' if ch == ' ' else ch)
                i += 1
        return tuple(keys) if keys else None

    def _run_widget(self, name, event):
        """Run a bindkey-bound widget: builtin action, or the shell function
        behind a zle -N widget with BUFFER/CURSOR shared like zsh."""
        seen = set()
        while True:                      # zle -A widget aliases
            target = self.widgets.get(name)
            if isinstance(target, tuple) and target[0] == 'alias' \
                    and name not in seen:
                seen.add(name)
                name = target[1]
            else:
                break
        buf = event.current_buffer
        if name not in self.widgets:
            if name == 'accept-line':
                buf.validate_and_handle()
            elif name == 'clear-screen':
                event.app.renderer.clear()
            elif name == 'backward-char':
                buf.cursor_left()
            elif name == 'forward-char':
                buf.cursor_right()
            elif name == 'beginning-of-line':
                buf.cursor_position = 0
            elif name == 'end-of-line':
                buf.cursor_position = len(buf.text)
            elif name == 'kill-line':
                buf.cut_selection() if buf.selection_state else \
                    setattr(buf, 'text', buf.text[:buf.cursor_position])
            elif name == 'complete-word':
                buf.start_completion()
            elif name == 'history-backward':
                buf.history_backward()
            elif name == 'history-forward':
                buf.history_forward()
            elif name == 'delete-char':
                buf.delete()
            elif name == 'undefined-key':
                pass
            return
        fname = self.widgets[name]
        os.environ['BUFFER'] = buf.text
        os.environ['CURSOR'] = str(buf.cursor_position)
        try:
            self.run_line(fname)
        except Exception:
            pass
        new = os.environ.get('BUFFER')
        if new is not None and new != buf.text:
            buf.text = new
        try:
            pos = int(os.environ.get('CURSOR', len(buf.text)))
        except ValueError:
            pos = len(buf.text)
        buf.cursor_position = max(0, min(pos, len(buf.text)))

    def _kb_view(self, name):
        """0293: one keymap as display wants it - user bindings win over the
        defaults, and a default the user removed with -r stays out."""
        view = {}
        if name == 'main':
            view.update(self.kb_defaults)
            for disp in self.kb_unbound:
                view.pop(disp, None)
        for disp, (_, wname) in self.keymaps.get(name, {}).items():
            view[disp] = wname
        return view

    def _rebuild_bindkeys(self):
        """Drop all live bindkey bindings and re-apply the active keymap."""
        kb = self._kb
        if kb is None:
            return
        kb._bindings = [b for b in kb.bindings
                        if getattr(b.handler, '_zeroshell_bindkey', None)
                        is None]
        kb._clear_cache()
        for disp, (keys, widget) in self.keymaps[self.keymap].items():
            self._apply_bindkey(disp, keys, widget)

    def _apply_bindkey(self, disp, keys, widget):
        kb = self._kb
        if kb is None:
            return
        def _w(event, _wname=widget):
            self._run_widget(_wname, event)
        _w._zeroshell_bindkey = disp
        kb.add(*keys)(_w)

    def builtin_bindkey(self, argv):
        """bindkey: no args prints the active keymap as a table;
        bindkey KEY prints one binding (or says it is unbound);
        bindkey -L prints it re-sourceable;
        bindkey SEQ WIDGET binds; bindkey -r SEQ removes;
        bindkey -l lists keymaps; -N NAME [PARENT] creates a keymap;
        -A OLD NEW aliases a keymap; -D NAME deletes one;
        -M MAP selects the active keymap (live); -M MAP SEQ WIDGET or
        -M MAP -r SEQ edits MAP. Applies live to the running prompt."""
        a = argv[1:]
        if a and a[0] in ('-v', '-e'):
            self.set_edit_mode('vi' if a[0] == '-v' else 'emacs')
            return 0
        if not a:
            rows = sorted(self._kb_view(self.keymap).items())
            width = max([len('"%s"' % d) for d, _ in rows] or [1])
            if self._lang() == 'ar':
                print('\u062e\u0631\u064a\u0637\u0629 \u0627\u0644\u0645\u0641\u0627\u062a\u064a\u062d: %s' % self.keymap)
                for disp, wname in rows:
                    print('  %s  %s' % (('"%s"' % disp).ljust(width), wname))
                print('\u0644\u0644\u0635\u064a\u063a\u0629 \u0627\u0644\u0642\u0627\u0628\u0644\u0629 \u0644\u0644\u062a\u062d\u0645\u064a\u0644 \u0645\u0646 \u062c\u062f\u064a\u062f\u060c \u0627\u0643\u062a\u0628:')
                print('  bindkey -L')
            else:
                print('keymap: %s' % self.keymap)
                for disp, wname in rows:
                    print('  %s  %s' % (('"%s"' % disp).ljust(width), wname))
            return 0
        if a[0] == '-L':
            for disp, wname in sorted(self._kb_view(self.keymap).items()):
                print('bindkey -M %s "%s" %s' % (self.keymap, disp, wname))
            return 0
        if len(a) == 1 and not a[0].startswith('-'):
            view = self._kb_view(self.keymap)
            wname = view.get(a[0])
            if wname is None:
                if self._lang() == 'ar':
                    print('"%s" \u0645\u0634 \u0645\u0631\u0628\u0648\u0637' % a[0])
                else:
                    print('"%s" is not bound' % a[0])
            else:
                print('"%s" %s' % (a[0], wname))
            return 0
        if a[0] == '-l':
            for name in sorted(self.keymaps):
                mark = ' (active)' if name == self.keymap else ''
                print('%s%s' % (name, mark))
            return 0
        if a[0] == '-N' and len(a) in (2, 3):
            parent = a[2] if len(a) == 3 else None
            if parent is not None and parent not in self.keymaps:
                sys.stderr.write('zeroshell: bindkey: no such keymap: %s\n'
                                 % parent)
                return 1
            self.keymaps[a[1]] = dict(self.keymaps.get(parent, {}))
            return 0
        if a[0] == '-A' and len(a) == 3:
            if a[1] not in self.keymaps:
                sys.stderr.write('zeroshell: bindkey: no such keymap: %s\n'
                                 % a[1])
                return 1
            self.keymaps[a[2]] = self.keymaps[a[1]]
            return 0
        if a[0] == '-D' and len(a) == 2:
            if a[1] == 'main':
                sys.stderr.write('zeroshell: bindkey: cannot delete the '
                                 'main keymap\n')
                return 1
            if a[1] not in self.keymaps:
                sys.stderr.write('zeroshell: bindkey: no such keymap: %s\n'
                                 % a[1])
                return 1
            del self.keymaps[a[1]]
            if self.keymap == a[1]:
                self.keymap = 'main'
                self._rebuild_bindkeys()
            return 0
        if a[0] == '-M' and len(a) >= 2:
            km = a[1]
            if km not in self.keymaps:
                sys.stderr.write('zeroshell: bindkey: no such keymap: %s\n'
                                 % km)
                return 1
            rest = a[2:]
            if not rest:
                self.keymap = km
                self._rebuild_bindkeys()
                if self._lang() == 'ar':
                    print('\u062e\u0631\u064a\u0637\u0629 \u0627\u0644\u0645\u0641\u0627\u062a\u064a\u062d: %s' % km)
                else:
                    print('keymap: %s' % km)
                return 0
            return self._bindkey_edit(self.keymaps[km], rest,
                                      live=(km == self.keymap), kmname=km)
        return self._bindkey_edit(self.keymaps[self.keymap], a, live=True,
                                  kmname=self.keymap)

    def _bindkey_edit(self, mapping, a, live, kmname='main'):
        if len(a) == 2 and a[0] == '-r':
            disp = a[1]
            if disp not in mapping:
                if kmname == 'main' and disp in self.kb_defaults:
                    # a default the editor carries: suppress it for good and
                    # stop the key working, not just hide it from the table
                    self.kb_unbound.add(disp)
                    keys = self._parse_keyseq(disp)
                    if live and keys is not None:
                        self._apply_bindkey(disp, keys, 'undefined-key')
                    return 0
                sys.stderr.write('zeroshell: bindkey: no such binding: %s\n'
                                 % disp)
                return 1
            self.kb_unbound.discard(disp)
            del mapping[disp]
            kb = self._kb
            if live and kb is not None:
                kb._bindings = [b for b in kb.bindings
                                if getattr(b.handler, '_zeroshell_bindkey',
                                           None) != disp]
                kb._clear_cache()
            return 0
        if len(a) == 2:
            disp, widget = a
            keys = self._parse_keyseq(disp)
            if keys is None:
                sys.stderr.write('zeroshell: bindkey: bad key sequence: %s\n'
                                 % disp)
                return 1
            if widget not in self.widgets \
                    and widget not in self.ZLE_BUILTIN_WIDGETS:
                sys.stderr.write('zeroshell: bindkey: no such widget: %s\n'
                                 % widget)
                return 1
            mapping[disp] = (keys, widget)
            self.kb_unbound.discard(disp)
            if live:
                self._apply_bindkey(disp, keys, widget)
            return 0
        if self._lang() == 'ar':
            sys.stderr.write('استخدام:\n  bindkey [-l] [-L] [-N NAME [PARENT]] [-A OLD NEW] [-D NAME] [-M MAP [SEQ [WIDGET]]] [-r SEQ]\n')
        else:
            sys.stderr.write('usage: bindkey [-l] [-L] [-N NAME [PARENT]] '
                             '[-A OLD NEW] [-D NAME] [-M MAP [SEQ WIDGET]] '
                             '[SEQ [WIDGET]] [-r SEQ]\n')
        return 1

    def run_select(self, lines, i, header):
        """bash select: numbered menu, REPLY + var, loops until break/EOF."""
        # 0402: the item list ends at the first unquoted ';'. Without this the
        # one-line form took the whole rest of the line as items and ran no
        # body: select x in a b; do ...; done showed 3) do 4) echo ...
        _head, _rest = _split_top(header, ';')
        m = re.match(r'select\s+(\w+)(?:\s+in\s+(.*))?$', _head.strip())
        if not m:
            sys.stderr.write('zeroshell: bad select syntax\n')
            return i
        var, items = m.group(1), m.group(2)
        body = []
        if _rest.strip():
            _parts = [p.strip() for p in _split_all_top(_rest, ';')]
            if _parts:
                if _parts[0] == 'do':
                    _parts = _parts[1:]
                elif _parts[0].startswith('do '):
                    _parts[0] = _parts[0][3:].strip()
            if _parts:
                if _parts[-1] == 'done':
                    _parts = _parts[:-1]
                elif _parts[-1].endswith(' done'):
                    _parts[-1] = _parts[-1][:-5].strip()
            body = [p for p in _parts if p]
        # SELECT-1: the one-line form closes on its own `done`, so the lines
        # after it belong to the script. The gather below used to swallow
        # them into the body, and `echo after` ran once per menu round.
        _closed_oneline = bool(re.search(r'(^|;)\s*done\s*$', _rest.strip()))
        depth = 1
        while not _closed_oneline and i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(r'^(for|while|select)\b', l):
                depth += 1
            if l == 'do' or l == 'then':
                continue
            if l == 'done':
                depth -= 1
                if depth == 0:
                    break
            body.append(lines[i - 1])
        if items:
            words = [w[1] for w in lex(items) if w[0] == 'word']
            values = self.expand_argv(words)
        else:
            values = list(self.positional)
        # SELECT-1: `select` is a loop, so break and continue belong to it.
        # Without this the body's `break` answered "only meaningful in a
        # for, while or until loop" and the menu came back.
        self._loop_depth = getattr(self, '_loop_depth', 0) + 1
        try:
            return self._run_select_core(i, var, values, body)
        finally:
            self._loop_depth -= 1

    def _run_select_core(self, i, var, values, body):
        guard = 0
        # SELECT-1: bash prints the menu once, when the loop starts, and only
        # re-prompts after that. Printing it on every round repeated the whole
        # list after a `continue`.
        for idx, v in enumerate(values, 1):
            sys.stderr.write('%d) %s\n' % (idx, v))
        while self.running and guard < 10000:
            guard += 1
            ps3 = os.environ.get('PS3', '#? ')
            if self.interactive and sys.stdin.isatty():
                try:
                    reply = input(ps3)
                except (EOFError, KeyboardInterrupt):
                    sys.stderr.write('\n')
                    break
            else:
                sys.stderr.write(ps3)
                rl = sys.stdin.readline()
                if rl == '':
                    # SELECT-1: end of input ends the menu the way bash does -
                    # a newline and the script carries on after the loop. It
                    # used to stop the whole script.
                    sys.stdout.write('\n')
                    sys.stdout.flush()
                    break
                reply = rl.rstrip('\n')
            os.environ['REPLY'] = reply
            if reply.strip().isdigit() and 1 <= int(reply.strip()) <= len(values):
                os.environ[var] = values[int(reply.strip()) - 1]
            else:
                os.environ[var] = ''
            try:
                self.run_script(body)
            except BreakLoop:
                break
            except ContinueLoop:
                continue
        return i

    # ----- config -------------------------------------------------------

    def _init_universal(self):
        self._load_universal()

    def load_foreign_rc(self):
        """Carry aliases, plain exports and functions over from the user's
        bash/zsh/fish/csh startup files. The files are parsed, never
        executed, so bash-only lines are skipped silently and nothing in
        them runs at startup. Read BEFORE the zeroshell rc files, so an
        explicit zeroshell setting wins a name clash."""
        specs = (("~/.bashrc", "bash"), ("~/.zshrc", "zsh"),
                 ("~/.config/fish/config.fish", "fish"), ("~/.cshrc", "csh"))
        for path, dialect in specs:
            try:
                with open(os.path.expanduser(path), encoding="utf-8",
                          errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            for kind, name, value in foreign_rc_items(text, dialect):
                try:
                    if kind == "alias":
                        self.aliases[name] = value
                    elif kind == "export":
                        v = value
                        if v.startswith("~"):
                            v = os.path.expanduser(v)
                        v = os.path.expandvars(v)
                        if "$" in v or "`" in v:
                            continue          # unresolved: never set literally
                        if name == "PATH" and not any(
                                os.path.isdir(d) for d in v.split(os.pathsep)):
                            continue          # would empty PATH
                        os.environ[name] = v
                    elif kind == "function":
                        self.run_script([value])
                except Exception:
                    continue
        return 0

    def load_rc(self):
        self.load_foreign_rc()
        for rc in (SYS_RC, RC_FILE):
            if os.path.isfile(rc):
                try:
                    with open(rc) as f:
                        lines = f.read().splitlines()
                    if rc == RC_FILE:
                        # THEME-NOT-PERSISTED-1: the old generated demo reset
                        # even a saved choice. Recognize its exact heading plus
                        # command only; keep the startup output, other commands
                        # and the file's own bytes.
                        for i in range(1, len(lines)):
                            if (lines[i - 1] == '# prompt theme: default | classic | fish | minimal'
                                    and lines[i] == 'theme default'):
                                lines[i] = 'theme'
                    self.run_script(lines)
                except OSError:
                    pass
        self.load_plugins()
        return 0

    def _lang(self):
        """'ar' or 'en' - the ONE language every popup description, alias
        line and meta label follows. The persisted file is re-statted on
        each call (microseconds), so a language switch in zterminal
        reaches already-open shells within a keystroke."""
        p = zs_read_path(os.path.join(CONF_DIR, "language"), "language")
        try:
            mt = os.stat(p).st_mtime
        except OSError:
            mt = None
        if mt != self._lang_file_state[0]:
            val = ""
            if mt is not None:
                try:
                    with open(p, encoding="utf-8") as f:
                        val = f.read().strip().lower()
                except OSError:
                    val = ""
            self._lang_file_state = [mt, val if val in ("ar", "en") else ""]
        if self._lang_file_state[1]:
            return self._lang_file_state[1]
        if _LANG_ENV:
            return _LANG_ENV
        if self.options.get('META_EN'):
            return 'en'
        if _LANG_LOCALE:
            return _LANG_LOCALE
        return 'ar'

    def builtin_lang(self, argv):
        """lang [ar|en]: show or set the interface language, live and
        persisted - every open zeroshell follows within a keystroke."""
        if len(argv) < 2:
            print(self._lang())
            return 0
        v = argv[1].strip().lower()
        if v not in ("ar", "en"):
            sys.stderr.write("usage: lang [ar|en]\n")
            return 1
        p = zs_write_path(os.path.join(CONF_DIR, "language"), "language")
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write(v + "\n")
            self._lang_file_state = [os.stat(p).st_mtime, v]
        except OSError:
            self._lang_file_state = [None, v]
        return 0

    def command_desc(self, name):
        """Optional bilingual metadata for a command completion row."""
        pair = self.command_desc_pair(name)
        if not pair:
            return self._help_desc(name)
        return pair[0] if self._lang() == 'ar' else pair[1]

    _HELP_DESC_CAP = 80

    def _help_desc(self, name):
        """COMMAND-DESC-HELP-FALLBACK: the popup line for a command the curated
        tables do not describe, taken from its own help topic in the active
        language - one sentence, never the whole topic, and no line at all when
        the topic has nothing usable. `explain` keeps reading the curated pair
        alone, so its output is unchanged."""
        ar = self._lang() == 'ar'
        key = (name, ar)
        cache = getattr(self, '_help_desc_cache', None)
        if cache is None:
            cache = self._help_desc_cache = {}
        if key in cache:
            return cache[key]
        cache[key] = out = self._help_desc_uncached(name, ar)
        return out

    def _help_desc_uncached(self, name, ar):
        topic = BUILTIN_HELP_TOPIC.get(name.lower(), name.lower())
        table = HELP_TOPICS_AR if ar else HELP_TOPICS_EN
        text = table.get(topic) or ''
        if not text:
            return ''
        prose = []
        for line in text.splitlines():
            line = line.strip()
            # a usage example, a heading that leads into examples, or the
            # program name are not a sentence about this command
            if (not line or line.startswith('$') or line.endswith(':')
                    or line.startswith('zeroshell ')):
                continue
            prose.append(line)
        joined = re.sub(r'\s+', ' ', ' '.join(prose)).strip()
        if not joined:
            return ''
        if not re.fullmatch(r'[A-Za-z_][\w-]*', name):
            return ''
        word = re.compile(r'(?<![\w-])%s(?![\w-])' % re.escape(name), re.I)
        picked = ''
        for sentence in re.split(r'(?<=[.!?\u061f])\s+', joined):
            sentence = sentence.strip()
            words = sentence.split()
            # an example line, a list of commands, or a usage line that opens
            # with the command itself is not a sentence about the command
            if (not sentence or '$' in sentence
                    or len(words) < 5 or words[0].lower() == name.lower()
                    or sentence[0] in '#`'
                    or sentence[-1] not in '.!?\u061f\u2026'
                    or any(w.startswith('-') for w in words) or ' / ' in sentence
                    or sentence.count('(') != sentence.count(')')):
                continue
            if word.search(sentence):
                picked = sentence
                break
            if not picked and topic == name.lower():
                picked = sentence
        if not picked:
            return ''
        if len(picked) > self._HELP_DESC_CAP:
            cut = picked[:self._HELP_DESC_CAP]
            if ' ' in cut:
                cut = cut[:cut.rfind(' ')]
            picked = cut.rstrip(' ,;:-') + '\u2026'
        return picked

    def command_desc_pair(self, name):
        """(Arabic, English) for a command, or None - the one table both
        readers use: the Tab popup (command_desc) and `explain`.
        1.21.35: `explain` read EXPLAIN_DB alone, 65 commands, so it said
        'not in the database yet' for sysctl while the popup described the
        same command from the curated table, 518 commands."""
        info = EXPLAIN_DB.get(name)
        if info:
            return info
        return CMD_DESC.get(name)

    def _meta(self, desc):
        """Popup meta text in the active language: known labels translate,
        data (names, states, versions) passes through."""
        if not desc or self._lang() != 'ar':
            return desc or ""
        return _meta_ar(desc)

    def command_options(self, cmd, sub=None, lang=None):
        """[(flag, description)] for cmd, every description in the active
        language (or `lang`: 0 Arabic, 1 English) and never the other: the curated bilingual table wins,
        then the shipped Arabic translation cache (keyed by the English
        text, so aliases share one entry); in Arabic mode a flag with no
        translation yet shows NO description - never English, never a
        placeholder. Two flags inside one command never show the same
        text: the second points at the first ('same as -x' / 'نفس -x').
        `kill -` also offers the static signal table."""
        opts = self._command_options_raw(cmd, sub)
        ar = (self._lang() == 'ar') if lang is None else (lang == 0)
        lang = 0 if ar else 1
        curated = EXPLAIN_FLAGS.get(cmd, {})
        tr = _desc_ar() if ar else None
        out = []
        seen_desc = {}
        _real_at = []
        for flag, raw in opts:
            c = curated.get(flag)
            if c:
                desc = c[lang]
            elif ar:
                desc = tr.get(raw, "") if raw else ""
                if raw and raw.startswith("["):
                    desc = _state_line(raw, True) or desc   # 0291/0292
                if not desc and raw and raw.strip():
                    _m = re.match(r"^same as (\S+)$", raw.strip())
                    if _m:
                        desc = ("نفس %s" % _m.group(1)) if ar else raw.strip()
                    elif not ar:
                        desc = raw.strip()
            else:
                desc = raw or ""
                if raw and raw.startswith("["):
                    desc = _state_line(raw) or desc         # 0291
            real = bool(desc)
            if not desc:
                if not raw or not str(raw).strip():
                    # 1.21.194: nothing describes this option in any source.
                    # The option is still listed; only the line goes, because
                    # "the Arabic explanation is not available yet" would
                    # promise something that can never arrive.
                    desc = ""
                else:
                    # 1.21.21: a row that HAS a description never shows bare -
                    # the placeholder is the honest line for an untranslated
                    # one, in the active language.
                    desc = (("خيار %s: الشرح العربي لسه مش متوفر" % flag) if ar
                            else ("option %s is not documented here" % flag))
            real = bool(desc)
            if real and flag:
                _real_at.append(len(out))
            out.append((flag, desc))
        have = {f for f, _ in out}
        for flag, c in curated.items():
            if flag not in have:
                out.append((flag, c[lang]))
        if cmd == 'kill':
            have = {f for f, _ in out}
            for name, c in KILL_SIGNALS:
                if name not in have:
                    _real_at.append(len(out))
                    out.append((name, c[lang]))
        # 0274: one sentence per group, carried by the shortest flag.
        _groups = {}
        for _i in _real_at:
            _groups.setdefault(out[_i][1], []).append(_i)
        for _desc, _idxs in _groups.items():
            if len(_idxs) < 2:
                continue
            _canon = min(_idxs, key=lambda i: (len(out[i][0]), i))
            if not out[_canon][0]:
                continue
            _cflag = out[_canon][0]
            for _i in _idxs:
                if _i == _canon:
                    continue
                # 0340: the hint says which flag carries the sentence; it never
                # replaces the sentence. "same as -O" alone answers nothing.
                # 0342: no bidi isolates here. The pane drops everything after
                # them when the row is Arabic; the options path's own hint
                # ("\u0646\u0641\u0633 %s") never used them either.
                _hint = (("\u0646\u0641\u0633 %s" % _cflag) if ar
                         else ("same as %s" % _cflag))
                _shared = out[_i][1] or ""
                _row = ("%s: %s" % (_hint, _shared)) if _shared else _hint
                if len(_row) > 398:
                    _room = 398 - len(_hint) - 3
                    _row = "%s: %s \u2026" % (_hint, _shared[:_room].rstrip())
                out[_i] = (out[_i][0], _row)
        return out

    def _command_options_raw(self, cmd, sub=None):
        """[(flag, description)] for cmd (or cmd's subcommand), cached in
        memory and on disk (~/.cache/zeroshell/options.json, keyed by the
        resolved binary's mtime so upgrades refresh it). Descriptions may
        be empty; command_options fills them."""
        if not self.options.get('OPTION_COMPLETE', True):
            return []
        if not sub and cmd in _NO_PARSE:
            # the parse here is a union of every subcommand's flags, not
            # this command's own: the curated table is the whole list
            return []
        subs = [sub] if isinstance(sub, str) else list(sub or [])
        while True:
            topic = "-".join([cmd] + subs)
            if topic in self._opt_cache:
                return self._opt_cache_put(topic, self._opt_cache[topic])
            key = self._opt_key(cmd)
            opts = self._disk_opts(topic, key)
            if opts is None:
                opts = command_options(cmd, subs)
                self._store_opts(topic, key, opts)
            # 1.21.49: the shipped catalog fills whatever the local parse
            # could not describe, so an ssh session into a bare server
            # explains what the desktop explains
            opts = _catalog_merge(cmd, subs, opts)
            self._opt_cache_put(topic, opts)
            if opts or not subs:
                return opts
            subs = subs[:-1]   # nested path unknown: fall back to its parent

    def command_subcommands(self, cmd, sub=None, lang=None):
        """[(name, description)] for cmd's subcommands. The parse is cached
        raw (language-neutral) in memory and on disk like command_options;
        language is applied here so one cache serves both modes: the
        curated bilingual table wins, then the Arabic translation cache;
        in Arabic mode a subcommand with no translation yet shows no
        description."""
        subs = [sub] if isinstance(sub, str) else list(sub or [])
        topic = "sub:" + "-".join([cmd] + subs)
        if topic in self._opt_cache:
            raw = self._opt_cache_put(topic, self._opt_cache[topic])
        else:
            key = self._opt_key(cmd)
            raw = self._disk_opts(topic, key)
            if raw is None:
                raw = command_subcommands(cmd, subs)
                self._store_opts(topic, key, raw)
            self._opt_cache_put(topic, raw)
        ar = (self._lang() == 'ar') if lang is None else (lang == 0)
        lang = 0 if ar else 1
        cur = EXPLAIN_SUB.get(cmd, {}) if not subs else {}
        tr = _desc_ar() if ar else None
        out = []
        seen = set()
        for name, desc in raw:
            c = cur.get(name)
            if c:
                desc = c[lang]
            elif ar:
                _en = desc
                desc = tr.get(desc, "") if desc else ""
                if _en and _en.startswith("["):
                    desc = _state_line(_en, True) or desc   # 0291/0292
                if not desc and _en and _en.strip():
                    _m = re.match(r"^same as (\S+)$", _en.strip())
                    if _m:
                        desc = ("نفس %s" % _m.group(1)) if ar else _en.strip()
                    elif not ar:
                        desc = _en.strip()
            if not desc:
                if not _en or not str(_en).strip():
                    # 1.21.194: no description in any source - list the
                    # subcommand, no line (see command_options)
                    desc = ""
                else:
                    desc = (("أمر فرعي %s: الشرح العربي لسه مش متوفر" % name) if ar
                            else ("subcommand %s is not documented here" % name))
            out.append((name, self._meta(desc)))
            seen.add(name)
        for name, c in cur.items():
            if name not in seen:
                out.append((name, c[lang]))
        return out


    def register_arg_provider(self, name, matcher, timeout=1.0, ttl=5.0):
        """Plug in a custom argument-value provider. matcher(cmd, subs,
        prev, timeout) returns [(value, description)] or None to pass.
        Results are cached ttl seconds; failures are cached 2s so a slow
        or absent tool never blocks typing."""
        self.arg_providers.append((name, matcher, timeout, ttl))

    def arg_values(self, cmd, subs, prev, word=""):
        """Live argument values for the current command position: git
        branches, systemctl units, ssh hosts, users, docker containers...
        A huge pool (an apt package list) waits for two typed characters,
        so an empty word never opens a tens-of-thousands-row menu.
        Every matcher checks the command name before spawning anything, so
        non-matching positions cost nothing; the first matcher with values
        wins. Results are cached per command position with a short TTL
        (2s on failure), so completion never blocks typing."""
        if not self.options.get('OPTION_COMPLETE', True):
            return []
        now = time.time()
        provs = [(n, m, t, 5.0) for n, m, t in _BUILTIN_PROVIDERS]
        for name, matcher, timeout, ttl in provs + self.arg_providers:
            key = (name, cmd, tuple(subs), prev)
            ent = self._arg_cache.get(key)
            if ent and now - ent[0] < ent[2]:
                vals = ent[1]
            else:
                try:
                    vals = matcher(cmd, subs, prev, timeout) or []
                except Exception:
                    vals = []
                self._arg_cache[key] = (now, vals, ttl if vals else 2.0)
            if vals and len(vals) > 2000 and len(word) < 2:
                continue
            if vals:
                return [(v, self._meta(d)) for v, d in vals]
        return []

    _ALLOWED_RX = re.compile(r"allowed values?\s*:\s*([^.]+)", re.I)

    def option_arg_values(self, cmd, sub, flag):
        """Enumerated values for an option when its help text declares them
        ('Allowed values: json, table, yaml' as az prints). [] when the
        option takes a free value (paths are completed by the caller)."""
        for f, desc in self._command_options_raw(cmd, sub):
            if f != flag:
                continue
            m = self._ALLOWED_RX.search(desc or "")
            if m:
                return [v.strip().strip("'\"") for v in
                        m.group(1).split(",") if v.strip()]
        return []

    def _opt_key(self, cmd):
        p = shutil.which(cmd)
        if not p:
            return "none"
        try:
            return "%s:%d:%s" % (os.path.realpath(p), os.stat(p).st_mtime,
                                 _OPT_PARSER_VER)
        except OSError:
            return "none"

    _OPT_CACHE_MAX = 512

    def _opt_cache_put(self, topic, value):
        """1.21.192: bounded LRU for the in-memory option cache. It grew with
        every command completed in a session: the parity gate that walks all
        2199 commands on PATH peaked at 1483 MB, and the same walk with the
        cache emptied per command peaked at 36 MB."""
        c = self._opt_cache
        c.pop(topic, None)
        c[topic] = value
        while len(c) > self._OPT_CACHE_MAX:
            c.pop(next(iter(c)))
        return value

    @staticmethod
    def _opt_cache_path():
        return os.path.join(os.path.expanduser("~"),
                            ".cache", "zeroshell", "options.json")

    def _disk_opts(self, topic, key):
        try:
            with open(self._opt_cache_path()) as f:
                d = json.load(f)
        except Exception:
            return None
        e = d.get(topic)
        # 1.21.205: an entry with no options is not a result. Before this, one
        # failed lookup left an empty list that every later session inherited.
        if e and e.get("key") == key and e.get("opts"):
            return [tuple(x) for x in e.get("opts", [])]
        return None

    def _store_opts(self, topic, key, opts):
        if not opts:
            # 1.21.205: never cache "nothing found"; a command that could not
            # produce its help once must be asked again next time.
            return
        try:
            path = self._opt_cache_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            try:
                with open(path) as f:
                    d = json.load(f)
            except Exception:
                d = {}
            d[topic] = {"key": key, "opts": [list(x) for x in opts]}
            if len(d) > 400:
                d = dict(list(d.items())[-400:])
            with open(path, "w") as f:
                json.dump(d, f)
        except OSError:
            pass

    def command_pool(self):
        """First-word completion pool: builtins, aliases, functions and
        PATH commands, deduped (an alias shadows the same-named command)."""
        seen = set()
        pool = []
        for c in (list(self.builtins()) + list(self.aliases)
                  + list(self.functions) + self.path_commands()):
            if c not in seen:
                seen.add(c)
                pool.append(c)
        return pool

    PATH_CACHE_TTL = 30.0   # seconds; covers programs installed mid-session

    def path_commands(self):
        """Executables on PATH plus installed GUI apps (.desktop launchers,
        e.g. z-code). The cache refreshes when PATH changes or every 30s,
        so programs installed after the shell started still complete."""
        import time as _time
        path = os.environ.get('PATH', '')
        now = _time.time()
        if (self._path_cache is not None and self._path_cache_key == path
                and now - self._path_cache_at < self.PATH_CACHE_TTL):
            return self._path_cache
        cmds = set()
        for d in path.split(os.pathsep):
            try:
                for f in os.listdir(d):
                    if os.access(os.path.join(d, f), os.X_OK):
                        cmds.add(f)
            except OSError:
                continue
        for d in ('/usr/share/applications', '/usr/local/share/applications',
                  os.path.expanduser('~/.local/share/applications')):
            try:
                for f in os.listdir(d):
                    if f.endswith('.desktop'):
                        cmds.add(f[:-len('.desktop')])
            except OSError:
                continue
        self._path_cache = sorted(cmds)
        self._path_cache_key = path
        self._path_cache_at = now
        return self._path_cache

    def rehash(self):
        """Drop the command-completion cache (like zsh rehash)."""
        self._path_cache = None

    def zr_hook_log(self, line):
        """zterminal runbook hook: while zterminal records, append the
        command the shell actually executed (never keystrokes) plus its
        real exit status and cwd to the session log. Costs one stat per
        command when not recording. Under zssh, ZR_REMOTE_LOG points to a
        remote-side file that zssh pulls into the local session log when
        the session ends."""
        try:
            rlog = os.environ.get("ZR_REMOTE_LOG")
            if rlog:
                cmd = line.strip()
                if cmd and cmd not in ("exit", "logout"):
                    row = {"t": time.time(),
                           "exit": int(self.last_status or 0),
                           "cwd": os.getcwd(), "cmd": _rb_mask(cmd),
                           "via": "zssh"}
                    with open(rlog, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                return
            flag = _zr_flag_file()
            if not flag:
                return
            env = {}
            with open(flag) as f:
                for ln in f:
                    if "=" in ln:
                        k, v = ln.rstrip("\n").split("=", 1)
                        env[k] = v
            log, py = env.get("ZR_LOG"), env.get("ZR_PY")
            if not log or not py:
                return
            cmd = line.strip()
            if not cmd or cmd in ("exit", "logout"):
                return
            subprocess.run(["python3", py, "_log", log,
                            str(self.last_status), os.getcwd(),
                            os.environ.get("ZTERM_TAB_ID", "")],
                           input=cmd.encode(),
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=5)
        except Exception:
            pass

    def git_branch(self):
        cwd = os.getcwd()
        if self._git_cache[0] == cwd:
            return self._git_cache[1]
        branch = None
        try:
            r = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'],
                               capture_output=True, text=True, timeout=1,
                               stderr=subprocess.DEVNULL)
            if r.returncode == 0:
                branch = r.stdout.strip()
        except Exception:
            pass
        self._git_cache = (cwd, branch)
        return branch


HELP_TEXT = """\
zeroshell {ver} - {brand}
====================================================
One shell with bash + zsh + fish + csh features

bash : pipes |, redirects > >> < 2> 2>>, aliases, functions, scripts,
       arrays a=(x y) + assoc (declare -A), [[ ]] (==, =~, &&, ||),
       case/esac, here-docs <<EOF, here-strings <<<, process subst <(cmd),
       brace expansion {{a,b,c}} {{1..10}}, local, getopts, trap,
       set -e/-u/-x/-o pipefail, (( arith )), let, select menu loop,
       coproc NAME cmd (talk to it: print -p NAME / read -c NAME var),
       shopt -s/-u extglob globstar nullglob dotglob nocaseglob,
       here-doc bodies expand $vars unless the tag is quoted
zsh  : themes (theme default|classic|fish|minimal), git prompt,
       AUTO_CD (type a dir name to cd), CORRECT, pushd/popd/dirs,
       print, whence
fish : autosuggestions (from history), syntax highlighting,
       abbreviations:  abbr -a gs git status   /  abbr -e gs
csh  : history substitution:  !!  !$  !^  !12  ^old^new
       set var = value, setenv/unsetenv
zero : the built-in text editor (nano-easy + vim-power): zero file
       creates the file if it does not exist; Ctrl shortcuts + :commands

builtins: cd pushd popd dirs pwd echo print export unset alias unalias abbr
          history source . test [ [[ jobs fg bg wait setopt unsetopt
          theme help type which whence clear reload exit plugin
          set trap getopts declare typeset local let setenv unsetenv
          select coproc shopt read print break continue hash vared
          compdef complete uncomplete zle string fish_config
fish    : set -U var val (universal, persisted), set x val, set -e x,
          string upper/lower/length/trim/replace/split/repeat/sub,
          function name ... end
csh syntax: foreach x (a b) ... end | while (expr) ... end
          switch (v) case pat: ... breaksw default: ... endsw | @ v = expr
zsh extra: named dirs (hash -d n=path, cd ~n), EXTENDED_GLOB (setopt) with
          ^pat, pat1~pat2, x#, (ab)## ; qualifiers *(Lk+1) *(m-1) *(u:name:)

plugins : plugin list | enable NAME | disable NAME | install FILE | remove NAME
          dirs: ~/.zeroshell/plugins (yours) + /usr/lib/zeroshell/plugins (bundled)
          a plugin is a .zsh file - header comments: # name: / # description: / # version:
options : setopt AUTO_CD | CORRECT | HIST_IGNORE_DUPS ; unsetopt NAME
colors  : color list | color set <item> <name|0-255|#hex> | color reset
prompt  : the symbol (default ») is green when the last command succeeded
          and red when it failed. change it:  prompt symbol ❯
config  : ~/.zeroshellrc (yours) + /etc/zeroshell/zeroshellrc (system)
code    : /usr/lib/zeroshell/zeroshell.py - edit anything
run     : zeroshell  |  zeroshell script.zsh  |  zeroshell -c 'cmd'
help TOPIC : one topic in detail (cd alias abbr history jobs arrays glob
          functions scripts pipes redirects string test read exit theme
          prompt colors plugins options completion explain danger man zero
          config vars zshfish)
man CMD : the official manual page (man-db, installed with zeroshell)
""".format(ver=VERSION, brand=BRAND)

# v1.11.3: per-topic help, English and Arabic (مساعدة). Topic pages are short;
# the full overview stays what plain `help` / `مساعدة` print.
def _first_strong_ar(s):
    """True when the first strong character of s is Arabic.

    A line that opens with Arabic reads right to left and is padded to the
    right edge; a line that opens with a Latin letter or a digit is a command
    line and stays at the left edge, even when it carries Arabic later.
    """
    for c in s:
        if '\u0600' <= c <= '\u06ff':
            return True
        if c.isalnum():
            return False
    return False


def _ar_out(text):
    """Print Arabic text lines right-aligned to the terminal edge (RTL lines
    anchor from their right end, so left-padding keeps one consistent
    column, same as explain). Non-Arabic lines and non-tty output print
    plainly."""
    try:
        w = os.get_terminal_size().columns
    except (OSError, ValueError):
        w = 0
    for line in text.splitlines():
        # 0424: the line's own direction, not "does it contain Arabic": a
        # command line that quotes an Arabic word ("read -p \"اسمك؟ \" name")
        # belongs in the command column with the other commands.
        is_ar = _first_strong_ar(line)
        if is_ar and line.rstrip().endswith(':'):
            # v1.12: a trailing ':' is bidi-neutral and renders on the LEFT
            # of an Arabic line; drop it (the line reads the same without).
            line = line.rstrip()[:-1].rstrip()
        if w and is_ar:
            pad = w - len(line) - 1
            print(' ' * pad + line if pad > 0 else line)
        else:
            print(line)

HELP_TOPICS_EN = {
    "correct": 'Suggests a close command name from PATH when a command is not found.\nThe suggestion is only a message. The original command returns status 127;\nzeroshell does not ask for input or run the suggested command for you.\n$ setopt CORRECT\n$ lsit\nIf a close match is installed, the error includes its name. Otherwise the\nregular command-not-found error appears.\n$ unsetopt CORRECT\nTurns suggestions off, without changing the command-not-found status.',
    'echo': 'prints its arguments and a newline.\n$ echo hi\n$ echo -n hi ; echo      - no newline\n$ echo -e "a\\tb"         - -e reads \\t \\n \\\\ escapes; -E turns that off\nseveral words keep the spaces between them as one.',
    'print': 'zsh\'s print: writes text, with the flags read before the text.\n$ print hi\n$ print -n hi ; echo     - no newline\n$ print -r "a\\tb"        - raw, the backslash stays\n$ print -e "a\\tb"        - -e reads the escapes\n$ print -- "-n is text"  - -- ends the flags\n$ print -p NAME hello    - write a line to the coprocess NAME',
    'printf': 'formats its arguments the way printf(1) does.\n$ printf "%s-%d\\n" x 3    - x-3\n$ printf "%03d\\n" 7       - 007\nthe format is reused while arguments remain.',
    'type': 'says what a name is: alias, keyword, function, builtin, or the file it names.\n$ type echo              - a builtin\n$ type -t echo           - only the kind: builtin\n$ type -p ls             - only the path\n$ type -a ls             - every place the name is found\n$ whence ls              - same builtin\n$ which ls               - same builtin\n-v and -a are accepted; an unknown option fails with status 2.',
    'command': 'runs a command without looking at functions and aliases first.\n$ command echo hi        - the builtin, not an alias\n$ command -v ls          - how the name would be run\n$ command -V ls          - the same, in words',
    'set': "With no arguments, set prints reusable option settings, like set +o, not variables.\nUse env to list exported environment variables.\n$ set                    - print option settings\n$ set -- a b c ; echo $#  - 3: the positional parameters\n$ set -e                 - stop on the first failing command\n$ set -u                 - an unset variable is an error\n$ set -x                 - trace each command to stderr\n$ set -o pipefail        - a pipeline fails if any stage fails\n$ set +x                 - turn the trace off",
    'shift': 'drops the first positional parameter, or the first N.\n$ set -- a b c ; shift ; echo $1   - b\n$ set -- a b c ; shift 2 ; echo $1 - c',
    'readonly': 'marks a variable that cannot be changed afterwards.\n$ readonly X=1 ; echo $X\na later assignment to X fails.\nThe printing form `readonly -p` prints nothing on this build.',
    'return': 'leaves a function or a sourced script with a status.\n$ f() { echo in ; return 7 ; } ; f ; echo $?   - in, then 7\nOutside a function or a sourced file it is an error, the way bash treats it.',
    'let': 'evaluates arithmetic and stores the result.\n$ let x=2+3 ; echo $x    - 5\n$ let "y = x * 2" ; echo $y - 10\nThe status is 1 when the value is zero, 0 otherwise, like bash.',
    'times': 'prints the CPU time used by the shell and by its children.\n$ times',
    'ulimit': 'shows or sets a resource limit.\n$ ulimit -n              - the open-file limit\n$ ulimit -n 2048         - raise it\n`ulimit -a` is not supported on this build; ask for one limit at a time.',
    'umask': 'shows or sets the file-creation mask.\n$ umask                  - 0022\n$ umask 022 ; umask      - set it, then read it back\n$ umask -S               - the same in letters: u=rwx,g=rx,o=rx',
    'rehash': 'empties the command cache, so the next lookup walks PATH again.\n$ rehash',
    'bindkey': "shows or changes the line editor's key bindings.\n$ bindkey -l             - the keymaps\n$ bindkey -e             - emacs keys\n$ bindkey -v             - vi keys\n$ bindkey -N NAME        - create a keymap\n$ bindkey -L             - the bindings as a script",
    'compadd': 'offers completion candidates. It is meant for a completion function\nregistered with compdef, and prints the candidates it is given.\n$ compadd a b',
    'coproc': "starts a command as a coprocess you can talk to.\n$ coproc C cat\n$ print -p C hello       - write a line to it\n$ read -c C l ; echo $l  - read a line back: hello\n`read -p` is read's prompt flag, not the coprocess form.",
    'break': 'leaves the innermost loop; `continue` jumps to the next iteration.\n$ for i in 1 2 ; do echo $i ; break ; done      - 1\n$ for i in 1 2 ; do continue ; echo no ; done   - nothing printed\nWith no loop around them, both print a warning and leave status 0, like bash;\na subshell and a pipeline stage behave the same way.',
    'lang': 'shows or sets the interface language, live and saved.\n$ lang                   - the current one\n$ lang ar                - Arabic\n$ lang en                - English\nThe next prompt is drawn in the chosen language.\nA help line that mixes Arabic with a Latin word must start in the command column, or stay Arabic only: a line that starts in Arabic is laid out right to left and the Latin word lands away from where it is read.\nAn Arabic user or host name makes the prompt draw its segments out of order:\nthat is the terminal bidi rule, not zeroshell.',
    'eval': "runs its arguments as shell code in the current shell.\n$ eval 'echo hi'",
    'exec': 'replaces the shell with the command, so nothing after it runs.\n$ exec echo hi',
    'true': 'true succeeds, false fails, and : does nothing and succeeds.\n$ true ; echo $?         - 0\n$ false ; echo $?        - 1\n$ : ; echo $?            - 0',
    'arith': 'the arithmetic helper behind (( )) and $(( )).\n$ echo $((2+2))          - 4\n$ (( x = 2 + 3 )) ; echo $x - 5\n$ let "y = x * 2" ; echo $y - 10',
    'cd': """$ cd /tmp        - change directory
$ cd -           - goes back to the previous directory
$ pushd /tmp ; dirs ; popd   - a directory stack
setopt AUTO_CD: type a directory name alone to go there.
named dirs: $ hash -d n=/tmp   then   $ cd ~n""",
    'alias': """$ alias ll='ls -l'   - make a shortcut
$ unalias ll        - remove it
$ alias             - list them all
aliases expand in interactive shells and in scripts.
A few are shipped, and bash has none of them: ls, dir, grep, egrep, fgrep,
diff and ip carry --color=auto. So `type -t ls` answers alias here and file
in bash. A script that wants the binary asks `command -v ls` or uses /bin/ls.
An abbreviation of the same name wins at the prompt, because abbreviations
expand before aliases: define `abbr hi` and `alias hi=...` never runs. The
shell says so when you define the second one.""",
    'abbr': """fish-style abbreviations:
$ abbr -a gs 'git status'   - register an abbreviation
The first word expands when the line runs (Enter at the prompt). A space
does not expand it in the editor, unlike fish.
$ abbr -e gs                 erases it
$ abbr   - lists them
An abbreviation wins over an alias of the same name at the prompt, because it
expands before the alias table is read. The shell warns when the second one of
the two is defined, so the alias never looks broken without a reason.""",
    'history': """$ history   - your past commands, numbered oldest to newest
$ history 5 - show only the latest five entries, keeping their numbers
Ctrl-R: interactive picker - type to filter, arrows to move, Enter runs.
csh shortcuts: !! last command, !$ last arg, !^ first arg, !12 by number,
^old^new re-runs with a fix.
$ setopt HIST_IGNORE_DUPS   - skip repeats in the list""",
    'jobs': """$ sleep 5 &    - runs in the background
$ jobs         - lists what is running
$ fg %1        - bring job 1 to the front
$ bg %1        - send it back to the background
Ctrl-Z suspends the current job.  $ kill %1 stops job 1.""",
    'arrays': """indexed array:
$ a=(one two three)
$ echo ${a[0]} ${a[@]} ${#a[@]}
associative array:
$ declare -A m ; m[key]=val
$ echo ${m[key]} ${(k)m}    - the value, then the keys""",
    'glob': """wildcards:  *  ?  [abc]  [!abc]   and brace expansion {a,b,c} {1..10}
$ shopt -s globstar    - ** crosses directories
$ setopt EXTENDED_GLOB   - ^pat (not), pat1~pat2 (exclude), x# (repeat),
(ab)## (group repeat), qualifiers like *(Lk+1) *(m-1)""",
    'functions': """$ greet() { echo "hi $1"; }; greet zeyad
or:  function greet { ... }
local x=1 keeps a variable inside the function.""",
    'scripts': """zeroshell script.zsh   - runs a file
zeroshell -c 'echo hi' - runs one line
$ source /dev/null       - loads a file into THIS shell (same as . file)
$ set -e -u -x -o pipefail   - strict mode for scripts
getopts parses flags; trap catches signals; select builds menus;
coproc talks to a child process. An EXIT trap set inside ( ... ) runs when
that subshell ends, like bash; a trap set in the parent shell does not run
there.""",
    'pipes': """a | b  sends output of a to b.   a |& b  pipes stderr too.
$ echo a b c | wc -w
> file  >> file (append)  2> err.txt  &> all.txt  < in.txt
$ echo hi &> /tmp/all.txt    - stdout and stderr in one file
<<< "text" feeds a string;  <<EOF a here-doc;  <(cmd) a command as a file.""",
    'redirects': """> file writes, >> appends, < reads, 2> errors, &> everything,
2>&1 merges errors into output.  <<< here-string, <<EOF here-doc,
<(cmd) and >(cmd) process substitution.
$ echo hi > /tmp/zs_out.txt ; cat /tmp/zs_out.txt
$ echo hi &> /tmp/zs_both.txt ; cat /tmp/zs_both.txt
$ cat < /tmp/zs_out.txt""",
    'theme': """$ theme classic   - switch the prompt styles (default, classic, fish, minimal)
the choice is saved to ~/.zeroshell/config for your next sessions.
$ theme""",
    'prompt': """$ prompt default   - pick a prompt style: default, classic, fish, minimal
the symbol (default ») is green when the last command succeeded and red
when it failed.  $ prompt symbol >   - use any ASCII char instead.
inside a git repo the branch shows in the prompt.""",
    'colors': """$ color list   - every colorable item
$ color set prompt.symbol green
$ color set --session ls.dir blue   - until the shell exits only
$ color reset  - back to defaults
items include prompt.user, prompt.symbol, ls.dir, ls.exec, ls.ext.EXT ...""",
    'plugins': """$ plugin list
$ plugin enable NAME
$ plugin disable NAME
$ plugin install FILE
$ plugin remove NAME
a plugin is a .zsh file with header comments:
  # name: my plugin   # description: what it does   # version: 1.0
dirs: ~/.zeroshell/plugins (yours) + /usr/lib/zeroshell/plugins (bundled).""",
    'options': """$ setopt AUTO_CD
$ unsetopt AUTO_CD     - turns one off
setopt names: AUTO_CD CORRECT HIST_IGNORE_DUPS EXTENDED_GLOB DANGER_CONFIRM
               ZSH_ARRAYS (array subscripts count from 1, and ZSH_VERSION is set);
               the same mode can be switched on at startup with ZEROSHELL_MODE=zsh
bash spellings:
$ shopt -s extglob
$ shopt extglob        - prints on/off like bash
$ shopt -u extglob
extglob is the same switch as setopt extended_glob - either spelling works.
lastpipe, failglob and nocasematch are accepted and recorded but have no
effect yet.""",
    'completion': """Tab completes commands, builtins, aliases, functions and paths.
fish-style autosuggestions from your history appear as you type -
accept with the right arrow or End.
$ compdef _mycmd mycmd  - custom completion rules for mycmd
$ compdef -d mycmd      - remove them (also complete/uncomplete)
Type - or -- after any command and its options appear as you type, with short
descriptions pulled live from its man page (or --help output when there is no
man page) and cached in ~/.cache/zeroshell/options.json.
$ setopt OPTION_COMPLETE      - options as you type
$ unsetopt OPTION_COMPLETE    - turn that off
$ setopt META_EN       - descriptions in English instead of Arabic
After kill - the menu offers the signal names with their effect.
$ zle -l               - the line editor's widgets (display-only here)""",
    'explain': """$ explain ls -l        - explains a command, its flags and its subcommands
in Egyptian Arabic (default).
$ explain -e git push  - the same in English.
unwraps sudo, splits pipelines, audits flags per command.""",
    'danger': """the guard asks for an explicit yes before dangerous commands:
rm -rf on critical paths, mkfs, dd to a disk, fork bombs, recursive
chmod/chown on /, shred/wipefs, curl|sh pipes.
$ unsetopt DANGER_CONFIRM   - turns the guard off
$ setopt DANGER_CONFIRM     - turns it back on""",
    'man': """$ man ls   - the official manual page (from man-db, a zeroshell dependency)
$ help     - the short tour; man is the full reference
$ help cd  - one topic in detail""",
    'zero': """$ zero FILE   - the built-in editor: nano-easy by default, vim power
underneath. creates the file if it is missing.
Ctrl-O save, Ctrl-X quit, Ctrl-F find.
Enter inserts a new line; Alt+J reflows the current paragraph.
:commands (:w :q :set number ...) ;  $ zero --vim FILE   - modal vim mode.""",
    'config': """~/.zeroshellrc          - your startup file
/etc/zeroshell/zeroshellrc - system-wide
~/.zeroshell/config     - the saved prompt symbol and theme
zeroshell --version     - what you are running
the shell itself is one readable file: /usr/lib/zeroshell/zeroshell.py""",
    'vars': """$ export X=1 ; unset X
$ echo ${X:-default} $((1+2))
csh style:
$ set x = 1
$ setenv X 1
$ unsetenv X
fish style:
$ set x val
$ set -U x val    - universal, shared by all sessions
$ declare -p X    - prints the declaration of X; no name prints every one""",
    'test': """conditions for if/while: test EXPR, [ EXPR ], [[ EXPR ]]
$ test 1 -eq 1 ; echo $?
$ [ 1 -eq 1 ] ; echo $?
$ [[ 1 -eq 1 && 2 -gt 1 ]] ; echo $?
$ let 'x=1+2' ; echo $x
$ true ; echo $?   $ false ; echo $?
[[ ]] adds pattern matching (== glob) and && || inside.""",
    'string': """fish-style text tools:
$ string upper hi
$ string lower HI
$ string length hello
$ string replace a b aaa
$ string trim " x "
$ string sub -s 1 hello
$ echo a,b,c | string split ,    - one piece per line
$ string join , a b c            - a,b,c
$ string repeat ab 3             - ababab   (also string repeat -n 3 ab)""",
    'zshfish': """what came from zsh and what came from fish, in one place.
zsh:
$ setopt EXTENDED_GLOB
$ declare -A m ; m[a]=1 ; echo ${(k)m} ${(v)m}    - keys, then values
$ echo ${(U)USER}   - upper case
named dirs: $ hash -d n=/tmp ; cd ~n
fish:
$ string split , a,b
$ abbr -a gs 'git status'
Both spellings work where both make sense:
$ shopt -s extglob   and   $ setopt extended_glob   are the same switch.""",
    'exit': """$ exit    - leave the shell (also: quit)
$ clear   - wipe the screen
$ exit 3  - leave with status 3
a command that nests deeper than 64 levels stops with status 2 and
`zeroshell: recursion limit` on stderr, instead of crashing.""",
    'read': """$ read -r NAME          - read a line into NAME
$ read -p "name? " n    - show a prompt first
$ read -n 3 c           - stop after 3 characters, no Enter needed
$ read -N 5 chunk       - read exactly 5 characters, a newline counts too
$ read -s pw            - do not echo what you type (passwords)
$ read -c CAT line      - read the line from that coprocess
a coproc that is not running is an error, not a prompt.""",
    'case': """match a value against patterns; the first arm that matches runs:
$ x=red ; case $x in red) echo warm ;; blue) echo cool ;; *) echo other ;; esac
patterns take | for alternatives and globs:
$ case /usr/lib in /usr/*) echo under-usr ;; esac
;& runs the next arm without testing it, ;;& goes on testing:
$ x=a ; case $x in a) echo one ;;& b) echo two ;;& esac
a whole case can sit on one line, or one arm per line.""",
    'if': """run commands when a test succeeds:
$ if [ 1 -eq 1 ]; then echo yes; else echo no; fi
elif chains the next test:
$ if false; then echo a; elif true; then echo b; fi
[[ ]] adds pattern matching and && || inside:
$ if [[ abc == a* ]]; then echo glob-match; fi
the status of the last command in the branch is the status of the whole if.""",
    'for': """walk a list:
$ for f in one two; do echo $f; done
walk an array, one element per word:
$ a=(x y) ; for e in "${a[@]}"; do echo $e; done
walk what a glob matches:
$ for f in /etc/host*; do echo $f; done
the body may hold break and continue.""",
    'while': """repeat while a test succeeds:
$ i=0 ; while [ $i -lt 2 ]; do echo $i ; i=$((i+1)) ; done
until is the same with the test inverted:
$ i=0 ; until [ $i -ge 2 ]; do i=$((i+1)); done ; echo $i
read a stream line by line:
$ printf 'a\nb\n' | while read -r l; do echo "[$l]"; done""",
    'then': """starts the branch of if or elif:
$ if true; then echo yes; fi""",
    'else': """the branch taken when the if test fails:
$ if false; then echo yes; else echo no; fi""",
    'elif': """the next test in a chain:
$ if false; then echo a; elif true; then echo b; fi""",
    'fi': """closes an if:
$ if true; then echo yes; fi""",
    'esac': """closes a case (case spelled backwards):
$ case a in a) echo match ;; esac""",
    'do': """starts the body of for, while and until:
$ for i in 1 2; do echo $i; done""",
    'done': """closes a loop body:
$ i=0; while [ $i -lt 1 ]; do echo $i; i=$((i+1)); done""",
    'until': """repeat until the test succeeds (while with the test inverted):
$ i=0; until [ $i -ge 1 ]; do i=$((i+1)); done; echo $i""",
    'function': """the other way to define a function:
$ function greet { echo hello; } ; greet
$ greet() { echo hello; } ; greet""",
    'in': """names the list a for walks, and the patterns a case tests:
$ for f in a b; do echo $f; done
$ case a in a) echo match ;; esac""",
    '{': """a brace group runs in this shell, a ( ) subshell runs in a child:
$ { echo one; echo two; }
a space after { and a ; before } are required""",
    '}': """closes a brace group:
$ { echo one; }""",
    '!': """negates the status of the command after it:
$ ! false; echo $?
$ if ! true; then echo not-true; fi""",
    'select': """a loop that prints a numbered menu and reads an answer:
$ select x in a b; do echo "picked $x"; break; done
the menu goes to stderr once, the prompt is PS3 (default `#? `), REPLY holds
what was typed and the name holds the chosen word - empty when the number is
not on the menu. break and continue belong to it, and end of input ends the
menu and the script carries on. With no list it walks "$@":
$ select f; do echo "$f"; done""",
    'time': """a reserved word that times the rest of the line and prints real, user
and sys on stderr, the way bash does:
$ time echo hi
$ time { echo a; echo b; }
$ time grep -r pat /etc | wc -l
the status is the command's own, so `time false; echo $?` answers 1, and the
command's output is untouched on stdout""",
}

# v1.11.4: which help topic each builtin's --help / -h maps to.  Builtins not
# listed keep their literal behavior (echo, print, set, test family except
# via this table, true, false, let) so scripts never change meaning.
BUILTIN_HELP_TOPIC = {
    'echo': 'echo',
    'print': 'print',
    'printf': 'printf',
    'type': 'type',
    'whence': 'type',
    'which': 'type',
    'command': 'command',
    'set': 'set',
    'shift': 'shift',
    'readonly': 'readonly',
    'return': 'return',
    'let': 'let',
    'times': 'times',
    'ulimit': 'ulimit',
    'umask': 'umask',
    'rehash': 'rehash',
    'bindkey': 'bindkey',
    'compadd': 'compadd',
    'coproc': 'coproc',
    'break': 'break',
    'continue': 'break',
    'lang': 'lang',
    'eval': 'eval',
    'exec': 'exec',
    'true': 'true',
    'false': 'true',
    ':': 'true',
    '__arith__': 'arith',
    'مساعدة': 'man',

    'cd': 'cd', 'pushd': 'cd', 'popd': 'cd', 'dirs': 'cd', 'pwd': 'cd',
    'hash': 'cd', 'zargs': 'scripts', 'zmv': 'cd',
    'alias': 'alias', 'unalias': 'alias',
    'abbr': 'abbr',
    'history': 'history',
    'jobs': 'jobs', 'fg': 'jobs', 'bg': 'jobs', 'wait': 'jobs',
    'kill': 'jobs',
    'theme': 'theme', 'prompt': 'prompt',
    'color': 'colors',
    'plugin': 'plugins',
    'setopt': 'options', 'unsetopt': 'options', 'shopt': 'options',
    'explain': 'explain',
    'zero': 'zero',
    'help': 'man',
    'source': 'scripts', '.': 'scripts',
    'reload': 'config', 'fish_config': 'config',
    'export': 'vars', 'unset': 'vars', 'setenv': 'vars', 'unsetenv': 'vars',
    'declare': 'vars', 'typeset': 'vars', 'local': 'vars', 'vared': 'vars',
    'getopts': 'scripts', 'trap': 'scripts',
    'compdef': 'completion', 'complete': 'completion',
    'uncomplete': 'completion', 'zle': 'completion',
    'test': 'test', '[': 'test', '[[': 'test',
    'string': 'string',
    'exit': 'exit', 'quit': 'exit', 'clear': 'exit',
    'read': 'read',
}

HELP_TEXT_AR = """\
zeroshell {ver} - {brand}
====================================================
شل واحد فيه كل مميزات الأربع شلات دول:
bash  zsh  fish  csh

الأساسيات: بايبات وتحويلات وتشغيل في الخلفية ومهام
|  >  >>  <  2>  &
اختصارات ودوال وسكربتات ومصفوفات وقواميس
alias  a=(x y)  declare -A
شروط وفروع وقوائم اختيار
[[ ]]  case  select
هيردوك وبدل العمليات ومد الأقواس
<<EOF  <<<  <(cmd)  {{a,b,c}}  {{1..10}}
وضع صارم للسكربتات وحساب ومعالجة علامات وإشارات
set -e -u -x -o pipefail ; (( x+1 )) ; getopts ; trap ; coproc

ثيمات للبرومبت بيعرض فرع الجيت
theme default|classic|fish|minimal
دخول المجلدات بكتابة الاسم بس، وتصحيح تلقائي للأوامر
setopt AUTO_CD CORRECT
كومة مجلدات
pushd  popd  dirs

اقتراحات تلقائية من السجل وتلوين الأوامر وأنت بتكتب
اختصارات أول كلمة بتتفك وقت تنفيذ السطر، مش وقت الكتابة بالمسافة
abbr -a gs 'git status'

اختصارات السجل السريعة
!!  !$  !^  !12  ^old^new
متغيرات بصيغة سي شل
set var = value  /  setenv X 1

محرر النصوص المدمج زيرو: سهل زي نانو وقوي زي فيم،
وبينشئ الملف لو مش موجود
zero file

الأوامر المدمجة، واكتب مساعدة لشرح أي موضوع بالعربي:
cd pushd popd dirs pwd echo print export unset alias unalias abbr
history source . test [ [[ jobs fg bg wait setopt unsetopt
theme help type which whence clear reload exit plugin
set trap getopts declare typeset local let setenv unsetenv
select coproc shopt read print break continue hash vared
compdef complete uncomplete zle string fish_config

إكمال بالتاب وبحث تفاعلي في السجل
A dim ghost of the first completion appears after the cursor as you type
(falls back to history). Tab accepts the ghost; Tab again opens the menu.
Off with: unsetopt GHOST_COMPLETION - colour: colors autosuggest <colour>

Tab  Ctrl+R
تأكيد قبل الأوامر الخطيرة، وشرح أي أمر بالعربي أو بالإنجليزي
explain ls -l  /  explain -e git push
صفحات الدليل الرسمية متضمنة كاعتمادية مع الشل
man cmd

مساعدة موضوع: شرح مفصّل لموضوع واحد. المواضيع:
المجلدات، الاختصارات، السجل، المهام، المصفوفات، البدل، الدوال،
السكربتات، البايبات، الثيمات، البرومبت، الألوان، الإضافات، الخيارات،
الإكمال، الشرح، الحماية، الدليل، المحرر، الإعدادات، المتغيرات
وتقدر تكتب اسم الموضوع بالإنجليزي برضه
مثال:
مساعدة السجل
""".format(ver=VERSION, brand=BRAND)

HELP_TOPICS_AR = {
    "correct": 'لو الأمر مش موجود، بيقترح اسم قريب من الأوامر الموجودة في المسار.\nالاقتراح مجرد رسالة. حالة الأمر الأصلي 127، والشل ما بيسألش ولا بيشغّل الاقتراح لوحده.\nsetopt CORRECT\nlsit\nلو فيه اسم قريب، بيظهر في الرسالة. لو مفيش، بتظهر رسالة الأمر غير موجود العادية.\nunsetopt CORRECT\nبيقفل الاقتراحات من غير ما يغيّر حالة الأمر غير الموجود.',
    'echo': 'بيطبع الوسايط وبعدهم سطر جديد.\necho hi\nفلاج من غير سطر جديد:\necho -n hi\nتفسير الإسكيبس، وتوقيف تفسيرها:\necho -e "a\\tb"\necho -E "a\\tb"\nالكلمات بتفضل مفصولة بمسافة واحدة زي ما اتكتبت.',
    'print': 'أمر الطباعة: بيكتب نص، والفلاجات بتتقري قبل النص.\nprint hi\nمن غير سطر جديد:\nprint -n hi\nخام، الباك سلاش بيفضل زي ما هو:\nprint -r "a\\tb"\nبيفسّر الإسكيبس:\nprint -e "a\\tb"\nالشرطتين بيقفلوا الفلاجات:\nprint -- "-n is text"\nويكتب سطر للعملية المصاحبة اللي اسمها كذا:\nprint -p NAME hello',
    'printf': 'بينسّق الوسايط زي أمر الطباعة المنسّقة في النظام.\nprintf "%s-%d\\n" x 3\nprintf "%03d\\n" 7\nالفورمات بيتكرر طول ما فيه وسايط.',
    'type': 'بيقولهك الاسم ده إيه: أمر مدمج ولا كلمة محجوزة ولا دالة ولا اختصار ولا ملف.\ntype echo\nالنوع لوحده:\ntype -t echo\nالمسار لوحده:\ntype -p ls\nكل مكان الاسم موجود فيه:\ntype -a ls\nنفس الأمر بشكل أقصر:\nwhence ls\nwhich ls\nالفلاجين مقبولين، وأي فلاج غلط بيرجع الحالة 2.',
    'command': 'بيشغّل الأمر من غير ما يبص للدوال والاختصارات الأول.\ncommand echo hi\nإزاي الاسم هيتشغّل:\ncommand -v ls\nنفس الحاجة بالكلام:\ncommand -V ls',
    'set': 'من غير وسايط، الأمر بيطبع إعدادات الخيارات بصيغة قابلة للتشغيل، مش المتغيرات.\nset\nعرض الخيارات بنفس الصيغة:\nset +o\nعرض متغيرات البيئة المصدّرة:\nenv\nعرض تصريحات التصدير:\nexport -p\nالباراميترز بعد الشرطتين:\nset -- a b c\nيقف عند أول أمر بيفشل:\nset -e\nالمتغير غير المعرّف يبقى خطأ:\nset -u\nيطبع كل أمر على مخرج الأخطاء:\nset -x\nأي مرحلة تفشل في الخط الأنابيب تفشّل الكل:\nset -o pipefail\nيقفل التتبع تاني:\nset +x',
    'shift': 'بيشيل أول باراميتر، أو أول عدد معيّن.\nset -- a b c\nshift\nshift 2',
    'readonly': 'بيعلّم متغير إنه ميتغيّرش بعد كده.\nreadonly X=1\nأي إسناد ليه بعدها بيفشل.\nصيغة الطباعة بالفلاج مش بتطبع حاجة على البناء ده.',
    'return': 'بيخرج من دالة، أو من ملف متعمول له، بحالة.\nf() { echo in ; return 7 ; }\nبرّه دالة أو ملف متعمول له بتبقى خطأ، زي الشل المرجعي.',
    'let': 'بيحسب حساب ويحط الناتج.\nlet x=2+3\nالحساب اللي فيه مسافات لازم يتحط بين علامتي تنصيص:\nlet "y = x * 2"\nالحالة بتبقى 1 لو الناتج صفر، وغير كده 0، زي الشل المرجعي.',
    'times': 'بيطبع وقت المعالج اللي الشل استهلكه هو وأولاده.\ntimes',
    'ulimit': 'بيعرض أو بيحدد حد موارد.\nulimit -n\nulimit -n 2048\nعرض الكل بالفلاج مش مدعوم على البناء ده؛ اطلب حد واحد في المرة.',
    'umask': 'بيعرض أو بيحدد ماسك إنشاء الملفات.\numask\numask 022\nوبالحروف:\numask -S',
    'rehash': 'بيفضّي كاش الأوامر، فالمرة الجاية يدوّر في المسار من الأول.\nrehash',
    'bindkey': 'بيعرض أو بيغيّر مفاتيح محرر السطر.\nbindkey -l\nbindkey -e\nbindkey -v\nbindkey -N NAME\nbindkey -L',
    'compadd': 'بيقدّم اقتراحات إكمال. مكانه جوّه دالة إكمال متسجّلة، وبيطبع الاقتراحات اللي اداها.\ncompadd a b',
    'coproc': 'بيشغّل أمر كعملية مصاحبة تقدر تكلمها.\ncoproc C cat\nيكتب له سطر:\nprint -p C hello\nيقرا سطر منه:\nread -c C l\nفلاج البرومبت في أمر القراءة مش صيغة العملية المصاحبة.',
    'break': 'بيخرج من الحلقة الداخلية، والفلاج التاني بينط للفة اللي بعدها.\nfor i in 1 2 ; do echo $i ; break ; done\nfor i in 1 2 ; do continue ; echo no ; done\nبرّه أي حلقة الاتنين بيطبعوا تحذير ويسيبوا الحالة صفر زي الشل المرجعي، والشل الفرعي ومرحلة الخط الأنابيب نفس الحكاية.',
    'lang': 'بيعرض أو بيغيّر لغة الواجهة، فورًا ومحفوظة.\nlang\nlang ar\nlang en\nالبرومبت اللي بعده بيترسم باللغة المختارة.\nسطر المساعدة اللي فيه عربي وكلمة لاتينية لازم يبدأ بعمود الأمر، أو يفضل عربي بالكامل، لأن السطر اللي بيبدأ بعربي بيتحسب من اليمين للشمال فالكلمة اللاتينية بتطلع مش في مكانها.\nلو اسم المستخدم أو الجهاز عربي، البرومبت بيتعرض بترتيب مقلوب، وده سلوك الطرفية نفسها مش من الشل.',
    'eval': "بيشغّل الوسايط كود شل في نفس الشل.\neval 'echo hi'",
    'exec': 'بيستبدل الشل بالأمر، فمفيش حاجة بعده بتشتغل.\nexec echo hi',
    'true': 'النجاح والفشل وأمر مالوش تأثير.\ntrue\nfalse\n:\nالنجاح بيرجع الحالة صفر، والفشل بيرجع 1.',
    'arith': 'الحساب اللي ورا الشرطتين، واللي جوّه علامة الدولار.\necho $((2+2))\n(( x = 2 + 3 ))\nlet "y = x * 2"',
    'read': """قراءة سطر من الإدخال وتحطه في متغير أو أكتر:
read name
سؤال قبل القراءة، البرومبت بيظهر الأول:
read -p "اسمك؟ " name
قراءة من كوبريك باسم معين (لو مش شغال بيقولك بالاسم، مش بيقرا من الإدخال):
read -c CAT line
توقف بعد عدد حروف من غير ما تستنى إنتر:
read -n 5 code
اقرا عدد حروف بالظبط، والسطر الجديد بيتحسب حرف:
read -N 5 chunk
من غير ما يطبع اللي بتكتبه (كلمات السر):
read -s pass
سيبها على الشرطة المايلة زي ما هي في القيمة:
read -r path""",
    'المجلدات': """التنقل بين المجلدات، والرجوع لآخر مكان، والبيت:
cd dir  /  cd -  /  cd ~
كومة مجلدات:
pushd dir  /  popd  /  dirs
كتابة اسم المجلد لوحده بتدخله:
setopt AUTO_CD
مجلدات مسماة: عرّف الاسم وبعدين استخدمه
hash -d n=path  ;  cd ~n""",
    'الاختصارات': """
فيه اختصارات بتتسطّب مع الشل ومش موجودة في bash خالص: ls و dir و grep
و egrep و fgrep و diff و ip كلهم بـ--color=auto. عشان كده `type -t ls`
بيرد alias هنا و file في bash. السكربت اللي عايز الملف نفسه يسأل
`command -v ls` أو يستخدم /bin/ls.
لو فيه abbreviation بنفس الاسم، هو اللي بيتوسّع عند البرومبت قبل الألياس،
فالألياس مش بيشتغل. الشل بيقولك ده وقت ما تعرّف التاني.
اختصار ثابت بيتبدل بالأمر كله:
alias gs='git status'  ;  unalias gs
اختصار أول كلمة بيتفك وقت تنفيذ السطر، مش وقت الضغط على المسافة:
abbr -a gs 'git status'  ;  abbr -e gs""",
    'السجل': """الأوامر مرقّمة من الأقدم للأحدث:
history
آخر خمس أوامر بنفس أرقامها:
history 5
بحث تفاعلي: اكتب كلمة، الأسهم تتحرك، إنتر ينفّذ، إسكيب يلغي:
Ctrl+R
اختصارات سريعة: آخر أمر، آخر كلمة، أول كلمة، بالرقم، تصحيح:
!!  !$  !^  !12  ^old^new
منع تكرار الأوامر في السجل:
setopt HIST_IGNORE_DUPS""",
    'المهام': """تشغيل أمر في الخلفية وعرض المهام:
cmd &  ;  jobs
تقديم مهمة أو إرجاعها للخلفية، وتعليق مؤقت:
fg %1  /  bg %1  /  Ctrl+Z
قفل مهمة:
kill %1""",
    'المصفوفات': """مصفوفة مرقمة وعرض عناصرها:
a=(one two three)  ;  echo ${a[0]} ${a[@]}
قاموس بمفاتيح:
declare -A m  ;  m[key]=val  ;  echo ${m[key]}""",
    'البدل': """وايلدكاردز ومد الأقواس:
*  ?  [abc]  [!abc]  {a,b,c}  {1..10}
النجمتين بيعدّوا على المجلدات كلها:
shopt -s globstar
بدل متقدم: نفي واستبعاد وتكرار:
setopt EXTENDED_GLOB  ;  ^pat  pat1~pat2  x#""",
    'الدوال': """تعريف دالة ونداءها:
greet() { echo "hi $1"; }  ;  greet zeyad
متغير محلي جوا الدالة بس:
local x=1""",
    'السكربتات': """تشغيل ملف سكربت أو سطر واحد:
zeroshell script.zsh  ;  zeroshell -c 'cmd'
تحميل ملف جوا الشل الحالي:
source file.zsh
وضع صارم وأدوات السكربتات:
set -e -u -x -o pipefail  ;  getopts  ;  trap  ;  select  ;  coproc
مصيدة الخروج اللي بتتسجل جوا شل فرعي بتشتغل عند خروجه زي أي شل عادي، والمصيدة اللي بره ما بتشتغلش جواه.""",
    'البايبات': """توصيل ناتج أمر لأمر تاني، والأخطاء كمان:
a | b  ;  a |& b
تحويلات: كتابة وإلحاق وأخطاء وإدخال:
> file  >> file  2> err  &> all  < in
نص كإدخال، هيردوك، وأمر كأنه ملف:
<<< "text"  <<EOF  <(cmd)""",
    'الثيمات': """أشكال البرومبت المتاحة، وبتتتحفظ للجلسات الجاية:
theme default|classic|fish|minimal""",
    'البرومبت': """الرمز الافتراضي أخضر لما الأمر ينجح وأحمر لما يفشل:
»
تغييره لأي رمز أو حرف:
prompt symbol ❯
وجوا مستودع جيت الفرع بيظهر في البرومبت.""",
    'الألوان': """عرض كل العناصر القابلة للتلوين:
color list
تغيير لون عنصر بالاسم أو رقم أو هيكس:
color set prompt.user '#ffaa00'
الرجوع للألوان الافتراضية:
color reset""",
    'الإضافات': """إدارة الإضافات:
plugin list  /  enable  /  disable  /  install  /  remove
الإضافة ملف سكربت فيه ترويسة اسم ووصف ونسخة:
# name: ...   # description: ...   # version: ...
أماكن الإضافات: بتاعتك والمدمجة:
~/.zeroshell/plugins  +  /usr/lib/zeroshell/plugins""",
    'الخيارات': """تفعيل خيار أو قفله:
setopt AUTO_CD CORRECT HIST_IGNORE_DUPS  ;  unsetopt NAME
خيارات باش بصيغتها:
shopt -s extglob globstar nullglob dotglob nocaseglob""",
    'الإكمال': """تاب بيكمّل أوامر ومدمجين واختصارات ودوال ومسارات.
والاقتراحات من السجل بتظهر وأنت بتكتب وبتتقبل:
Right Arrow  /  End""",
    'الشرح': """شرح أي أمر وعلاماته وأوامره الفرعية بالعربي:
explain ls -l
نفس الشرح بالإنجليزي:
explain -e git push
وبيفك سودو وبيقسّم البايبات.""",
    'الحماية': """تأكيد صريح قبل الأوامر الخطيرة: مسح قسري لمسارات حساسة،
فورمات، نسخ خام على قرص، قنبلة تفرع، تغيير صلاحيات الجذر،
تدمير ملفات، وتشغيل سكربت من النت مباشرة:
rm -rf  /  mkfs  /  dd  /  shred  /  curl | sh
قفل الحارس:
unsetopt DANGER_CONFIRM""",
    'الدليل': """صفحة الدليل الرسمية الكاملة لأي أمر، متضمنة كاعتمادية مع الشل:
man cmd
هيلب جولة سريعة، ومان المرجع الكامل.""",
    'المحرر': """المحرر المدمج: سهل زي نانو وفيه قوة فيم،
وبينشئ الملف لو مش موجود:
zero file
حفظ وخروج وبحث:
Ctrl+O  Ctrl+X  Ctrl+F
سطر جديد:
Enter
إعادة تنسيق الفقرة الحالية:
Alt+J
أوامر فيم ووضع مودال اختياري:
:w  :q  :set number  ;  zero --vim""",
    'الإعدادات': """ملف البداية بتاعك وملف النظام:
~/.zeroshellrc  /etc/zeroshell/zeroshellrc
الرمز والثيم المحفوظين:
~/.zeroshell/config
الشل نفسه ملف بايثون واحد تقراه وتعدّله:
/usr/lib/zeroshell/zeroshell.py""",
    'المتغيرات': """تعريف وعرض ومسح متغيرات:
export X=1  ;  unset X  ;  echo $X ${X:-def}
حساب وتنفيذ جوا السطر:
$((1+2))  $(cmd)
بصيغة سي شل وفيش:
set x = 1  /  setenv X 1  /  set x val  /  set -U x val
طباعة تعريف متغير أو كل المتغيرات:
declare -p X   /   declare -p""",
    'الشروط': """شروط الإف والوايل، بصيغتين:
test EXPR  /  [ EXPR ]  /  [[ EXPR ]]
الأقواس المزدوجة بتزود مطابقة الباترن و && || جواها.
حساب، وحالات خروج 0 و 1 للسكربتات:
let 'x=1+2'  /  true  /  false""",
    'النصوص': """أدوات نصوص بصيغة فيش:
string split SEP / join SEP / upper / lower / length / replace OLD NEW / trim / repeat N
مثال:
echo a,b,c | string split ,""",
    'الخروج': """قفل الشيل، ومسح الشاشة:
exit  /  quit  /  clear
وتحديد كود الخروج:
exit N""",
    'case': """مطابقة قيمة على أنماط، وأول فرع يطابق هو اللي بيتنفذ:
x=red ; case $x in red) echo warm ;; blue) echo cool ;; *) echo other ;; esac
الأنماط بتاخد | للبدائل والجلوب:
case /usr/lib in /usr/*) echo under-usr ;; esac
و ;& بتنفذ الفرع اللي بعده من غير اختبار، و ;;& بتكمل الاختبار.""",
    'if': """تنفيذ أوامر لو الشرط نجح:
if [ 1 -eq 1 ]; then echo yes; else echo no; fi
و elif بتجرّب الشرط اللي بعده:
if false; then echo a; elif true; then echo b; fi
الأقواس المزدوجة [[ ]] بتزود مطابقة الأنماط و && || جواها.""",
    'for': """المرور على قائمة:
for f in one two; do echo $f; done
المرور على مصفوفة، عنصر لكل كلمة:
a=(x y) ; for e in "${a[@]}"; do echo $e; done
المرور على اللي الجلوب بيجيبه:
for f in /etc/host*; do echo $f; done""",
    'while': """التكرار طول ما الشرط ناجح:
i=0 ; while [ $i -lt 2 ]; do echo $i ; i=$((i+1)) ; done
و until نفس الحكاية بالشرط معكوس:
i=0 ; until [ $i -ge 2 ]; do i=$((i+1)); done ; echo $i
وقراءة تيار سطر سطر:
printf 'a\nb\n' | while read -r l; do echo "[$l]"; done""",
    'then': """بداية جسم if أو elif:
if true; then echo yes; fi""",
    'else': """الفرع اللي بيتنفذ لما شرط if يفشل:
if false; then echo yes; else echo no; fi""",
    'elif': """الشرط اللي بعده في السلسلة:
if false; then echo a; elif true; then echo b; fi""",
    'fi': """بتقفل if:
if true; then echo yes; fi""",
    'esac': """بتقفل case (case مكتوبة بالعكس):
case a in a) echo match ;; esac""",
    'do': """بداية جسم for و while و until:
for i in 1 2; do echo $i; done""",
    'done': """بتقفل جسم الحلقة:
i=0; while [ $i -lt 1 ]; do echo $i; i=$((i+1)); done""",
    'until': """كرر لحد ما الشرط ينجح (عكس while):
i=0; until [ $i -ge 1 ]; do i=$((i+1)); done; echo $i""",
    'function': """طريقة تانية لتعريف دالة:
function greet { echo hello; } ; greet
greet() { echo hello; } ; greet""",
    'in': """بتسمّي القائمة اللي for بيمشي عليها، والأنماط اللي case بيختبر بيها:
for f in a b; do echo $f; done
case a in a) echo match ;; esac""",
    '{': """مجموعة أقواس معقوفة بتتنفذ في نفس الشل، و ( ) في شل فرعي:
{ echo one; echo two; }
لازم مسافة بعد { و ; قبل }""",
    '}': """بتقفل مجموعة الأقواس المعقوفة:
{ echo one; }""",
    '!': """بتعكس حالة الأمر اللي بعدها:
! false; echo $?
if ! true; then echo not-true; fi""",
    'select': """حلقة بتطبع قائمة مرقّمة وتقرأ الرد:
select x in a b; do echo "picked $x"; break; done
القائمة بتطلع على stderr مرة واحدة، والبرومبت هو PS3 (الافتراضي `#? `)، وREPLY فيها اللي اتكتب، والاسم فيه الكلمة اللي اتاختارت — وبيبقى فاضي لو الرقم مش في القائمة.
break و continue بتخصها، وآخر الإدخال بيقفل القائمة والسكربت بيكمّل. من غير قائمة بتمشي على "$@":
select f; do echo "$f"; done""",
    'time': """كلمة محجوزة بتقيس اللي بعدها في السطر وبتطبع real و user و sys على stderr زي bash:
time echo hi
time { echo a; echo b; }
time grep -r pat /etc | wc -l
حالة الأمر هي حالة الأمر نفسه، فـ time false; echo $? بترجع 1، ومخرجات الأمر على stdout زي ما هي""",
}
HELP_TOPICS_AR_ORDER = list(HELP_TOPICS_AR)
# English topic names work in مساعدة too, showing the Arabic page.
for _en, _ar in [('cd', 'المجلدات'), ('alias', 'الاختصارات'),
                 ('abbr', 'الاختصارات'), ('history', 'السجل'),
                 ('jobs', 'المهام'), ('arrays', 'المصفوفات'),
                 ('glob', 'البدل'), ('functions', 'الدوال'),
                 ('scripts', 'السكربتات'), ('pipes', 'البايبات'),
                 ('redirects', 'البايبات'), ('theme', 'الثيمات'),
                 ('prompt', 'البرومبت'), ('colors', 'الألوان'),
                 ('plugins', 'الإضافات'), ('options', 'الخيارات'),
                 ('completion', 'الإكمال'), ('explain', 'الشرح'),
                 ('danger', 'الحماية'), ('man', 'الدليل'),
                 ('zero', 'المحرر'), ('config', 'الإعدادات'),
                 ('vars', 'المتغيرات'), ('test', 'الشروط'),
                 ('string', 'النصوص'), ('exit', 'الخروج')]:
    HELP_TOPICS_AR[_en] = HELP_TOPICS_AR[_ar]


# ---------------------------------------------------------------------------
# Interactive mode (fish-style: autosuggest + highlighting via prompt_toolkit)
# ---------------------------------------------------------------------------

DEFAULT_RC = """\
# ~/.zeroshellrc - your zeroshell config. Edit anything.
# zeroshell - Developed by Eng. Zeyad Hossam

# zsh-style options
setopt AUTO_CD
setopt CORRECT

# prompt theme: display the saved choice
theme

# aliases (bash/csh style)
alias ll='ls -alF'
alias la='ls -A'
alias ..='cd ..'
alias ...='cd ../..'

# abbreviations: submit 'gs' to run 'git status'
# abbr -a gs 'git status'
# abbr -a gc 'git commit -m'

# your PATH additions / exports
# export PATH="$PATH:$HOME/bin"
"""


def make_rc_default():
    if not os.path.exists(RC_FILE):
        try:
            with open(RC_FILE, 'w') as f:
                f.write(DEFAULT_RC)
        except OSError:
            pass
    try:
        os.makedirs(CONF_DIR, exist_ok=True)
        os.makedirs(USER_PLUGIN_DIR, exist_ok=True)
    except OSError:
        pass
    if not os.path.exists(zs_read_path(ENABLED_FILE, 'enabled_plugins')):
        # first run: enable the bundled example plugins so they are visible
        try:
            names = []
            for f in sorted(os.listdir(SYS_PLUGIN_DIR)):
                if f.endswith(('.zsh', '.zeroshell', '.sh')):
                    names.append(os.path.splitext(f)[0])
            with open(zs_write_path(ENABLED_FILE, 'enabled_plugins'), 'w') as f:
                f.write('\n'.join(names) + ('\n' if names else ''))
        except OSError:
            pass


class _CRLFWriter:
    """Interactive ttys sometimes lose ONLCR (raw-mode juggling, exotic
    terminal configs); without it a bare \n no longer returns to column 0
    and every printed line staircases right. Translate explicitly - a
    doubled \r on ONLCR terminals is harmless."""
    def __init__(self, wrapped):
        self._wrapped = wrapped

    def write(self, s):
        return self._wrapped.write(s.replace('\n', '\r\n'))

    def __getattr__(self, attr):
        return getattr(self._wrapped, attr)


def interactive_main():
    # v1.20.9: an SSH_ASKPASS_REQUIRE=force/prefer leaked from a parent
    # process makes every ssh/scp/sftp/git-over-ssh child try a graphical
    # askpass helper instead of prompting on the tty - no password prompt
    # ever appears and ssh fails with "Permission denied" or seems frozen.
    # An interactive shell on a real tty never wants forced askpass, so
    # drop the poisoned pair before any child inherits it.
    try:
        if sys.stdin.isatty() and \
                os.environ.get("SSH_ASKPASS_REQUIRE", "").lower() in ("force", "prefer"):
            os.environ.pop("SSH_ASKPASS_REQUIRE", None)
            os.environ.pop("SSH_ASKPASS", None)
    except Exception:
        pass
    shell = ZeroShell(interactive=True)
    make_rc_default()
    shell.load_rc()
    if sys.stdin.isatty():
        sys.stdout = _CRLFWriter(sys.stdout)
        sys.stderr = _CRLFWriter(sys.stderr)

    # real job control: own process group, take the terminal, ignore
    # tty-stop signals in the shell itself
    if sys.stdin.isatty():
        try:
            signal.signal(signal.SIGTTOU, signal.SIG_IGN)
            signal.signal(signal.SIGTTIN, signal.SIG_IGN)
            signal.signal(signal.SIGTSTP, signal.SIG_IGN)
            os.setpgid(0, 0)
            os.tcsetpgrp(sys.stdin.fileno(), os.getpgrp())
            shell.shell_pgid = os.getpgrp()
            shell.orig_termios = termios.tcgetattr(sys.stdin.fileno())
        except OSError:
            pass

        def _on_sigint(signum, frame):
            if 'INT' in shell.traps:
                shell.fire_trap('INT')
            else:
                raise KeyboardInterrupt
        signal.signal(signal.SIGINT, _on_sigint)

    print("zeroshell %s - %s" % (VERSION, BRAND))
    # 1.21.35: the banner follows `lang`, one language at a time. The
    # version+brand line keeps the brand exactly as shipped; the hint line is
    # translated, and the Latin word sits inside bidi isolates so the Arabic
    # sentence cannot be reordered around it.
    if shell._lang() == 'ar':
        print("اكتب ⁦help⁩ لعرض المزايا")
    else:
        print("type 'help' for features")
    print()

    try:
        from prompt_toolkit import PromptSession
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        from prompt_toolkit.history import FileHistory
        from prompt_toolkit.lexers import Lexer
        from prompt_toolkit.completion import Completer, Completion
        from prompt_toolkit.formatted_text import HTML
        from prompt_toolkit.styles import Style
    except ImportError:
        # 1.21.156: emergency mode, not a supported one, and it says so.
        # Without the line editor the arrow keys print raw escape codes.
        if shell._lang() == 'ar':
            print("تنبيه: محرر السطر (prompt_toolkit) مش منصّب، فالشل شغال في وضع الطوارئ.")
            print("في الوضع ده الأسهم و Home/End مش هيشتغلوا.")
            print("للتنصيب: sudo apt install python3-prompt-toolkit")
        else:
            print("warning: the line editor (prompt_toolkit) is not installed.")
            print("running in emergency basic mode: arrow keys and Home/End will not work.")
            print("install it with: sudo apt install python3-prompt-toolkit")
        basic_loop(shell)
        return

    def syn(item, bold=False):
        return 'fg:%s%s' % (color_to_pt(shell.colors[item]), ' bold' if bold else '')

    class ZLexer(Lexer):
        def lex_document(self, document):
            path_cmds = set(shell.path_commands())
            def get_line(lineno):
                line = document.lines[lineno]
                spans = []
                # command position at line start, after every operator and
                # after sudo-style prefixes: unknown words there are
                # flagged live while typing (syntax.unknown = red)
                CMD_PREFIXES = ('sudo', 'doas', 'command', 'builtin',
                                'exec', 'noglob', 'time')
                expect_cmd = True
                for m in re.finditer(
                        r"('[^']*'|\"[^\"]*\"|'[^']*$|\"[^\"]*$|\s+"
                        r"|\|\||&&|[|;&<>]|\$\{[^}]*\}|\$\w+"
                        r"|\$\(.*?\)|\S+)",
                        line):
                    tok = m.group(0)
                    if tok.isspace():
                        spans.append(('', tok))
                    elif tok.startswith(("'", '"')):
                        if len(tok) >= 2 and tok.endswith(tok[0]):
                            spans.append((syn('syntax.string'), tok))
                        else:
                            # unclosed quote: the line cannot run like
                            # this - flag it live
                            spans.append((syn('syntax.unknown'), tok))
                    elif tok.startswith('$'):
                        spans.append((syn('syntax.variable'), tok))
                    elif re.fullmatch(r'\|\||&&|[|;&<>]+', tok):
                        spans.append((syn('syntax.operator'), tok))
                        expect_cmd = True
                    elif expect_cmd:
                        expect_cmd = False
                        name = tok.split('=')[0] if '=' in tok else tok
                        if name in CMD_PREFIXES:
                            spans.append((syn('syntax.command', bold=True),
                                          tok))
                            expect_cmd = True   # sudo gti -> gti is checked
                        elif (name in shell.builtins() or name in path_cmds
                                or name in shell.aliases or os.sep in name):
                            spans.append((syn('syntax.command', bold=True), tok))
                        else:
                            spans.append((syn('syntax.unknown'), tok))
                    else:
                        spans.append(('', tok))
                return spans
            return get_line

    def _desc_display(text, desc):
        """Candidate cell: the completion plus its description as dimmed
        text, because multi-column menus never render display_meta."""
        # 1.21.10: one ordered single-column list. The description is the
        # menu's own meta column (display_meta), so the row you see is the
        # row you walk and nothing is wedged into the label any more.
        return text

    class ZCompleter(Completer):
        def get_completions(self, document, complete_event):
            _st = getattr(shell, "_tab_state", None) or {}
            if (not complete_event.completion_requested
                    and _st.get("suppress") == document.text):
                return
            before = document.text_before_cursor
            word = document.get_word_before_cursor(WORD=True)
            is_first = not before[:len(before) - len(word)].strip()
            if is_first:
                for c in shell.command_pool():
                    if c.startswith(word):
                        _d = shell.command_desc(c)
                        yield Completion(c, start_position=-len(word),
                                         display=_desc_display(c, _d),
                                         display_meta=_d)
            else:
                first = before[:len(before) - len(word)].strip().split()
                if first and word.startswith('-'):
                    base = first[0]
                    if base in shell.aliases:
                        parts = shell.aliases[base].split()
                        if parts:
                            base = parts[0]
                    subs = []
                    for t in first[1:]:
                        if t.startswith('-'):
                            break
                        subs.append(t)
                    for flag, desc in shell.command_options(base, subs):
                        if flag.startswith(word):
                            yield Completion(
                                flag, start_position=-len(word),
                                display=_desc_display(flag, desc),
                                display_meta=desc)
                    return
                base = first[0]
                if base in shell.aliases:
                    parts = shell.aliases[base].split()
                    if parts:
                        base = parts[0]
                subs = []
                for t in first[1:]:
                    if t.startswith('-'):
                        break
                    subs.append(t)
                prev = first[-1]
                if prev.startswith('-') and prev not in ('-', '--'):
                    # completing an option's value: enumerations when the
                    # help text declares them, otherwise paths below
                    vals = shell.option_arg_values(base, subs, prev)
                    for w in vals:
                        if w.startswith(word):
                            yield Completion(
                                w, start_position=-len(word),
                                display=_desc_display(
                                    w, shell._meta("value")),
                                display_meta=shell._meta("value"))
                    if vals:
                        return
                else:
                    if subs:
                        vals = shell.arg_values(base, subs, prev, word)
                        if vals:
                            for w, desc in vals:
                                if w.startswith(word):
                                    yield Completion(
                                        w, start_position=-len(word),
                                        display=_desc_display(w, desc),
                                        display_meta=desc)
                            return
                    offered = False
                    for name, desc in shell.command_subcommands(base, subs):
                        if name.startswith(word):
                            offered = True
                            yield Completion(
                                name, start_position=-len(word),
                                display=_desc_display(name, desc),
                                display_meta=desc)
                    if offered:
                        return
                if word.startswith('$'):
                    body = word[1:]
                    for k in sorted(os.environ):
                        if k.startswith(body):
                            yield Completion('$' + k,
                                             start_position=-len(word),
                                             display=_desc_display(
                                                 '$' + k,
                                                 shell._meta("variable")),
                                             display_meta=shell._meta(
                                                 "variable"))
                    return
                vals = shell.arg_values(base, subs, prev, word)
                if vals:
                    for w, desc in vals:
                        if w.startswith(word):
                            yield Completion(
                                w, start_position=-len(word),
                                display=_desc_display(w, desc),
                                display_meta=desc)
                    return
                if first and first[0] in shell.compdefs:
                    entry = shell.compdefs[first[0]]
                    pool = (shell.run_comp_function(entry[1])
                            if isinstance(entry, tuple) else entry)
                    seen = set()
                    for w in pool:
                        if w not in seen and w.startswith(word):
                            seen.add(w)
                            yield Completion(w, start_position=-len(word))
                    return
                path = os.path.expanduser(word) if word.startswith('~') else word
                dirname, base = os.path.split(path)
                dirname = dirname or '.'
                try:
                    for f in os.listdir(dirname):
                        if f.startswith(base):
                            full = os.path.join(dirname, f)
                            suffix = '/' if os.path.isdir(full) else ''
                            # replace only the basename, so picking a dir
                            # after a trailing / keeps the typed prefix and
                            # the menu can drill into its children
                            yield Completion(f + suffix, start_position=-len(base))
                except OSError:
                    pass

    def build_style():
        c = shell.colors
        report_bad_colors(c)
        bg, fg, cbg, cfg, meta = menu_palette(c)
        # 1.21.10: prompt_toolkit's own defaults paint the menu meta column
        # (#999999 / #aaaaaa), the scrollbar and the whole bottom toolbar
        # (`reverse`!) in light grey. With a dark theme that gave the near
        # white blocks. Every class the menu or the toolbar uses is set here
        # from the SAME resolved palette, and `noreverse` cancels the default.
        return Style.from_dict({
            'auto-suggest': color_to_pt(c['autosuggest']),
            'completion-menu': 'noreverse bg:%s fg:%s' % (bg, fg),
            'completion-menu.completion': 'noreverse bg:%s fg:%s' % (bg, fg),
            'completion-menu.completion.current': 'noreverse bg:%s fg:%s' % (cbg, cfg),
            'completion-menu.meta.completion': 'noreverse bg:%s fg:%s' % (bg, meta),
            'completion-menu.meta.completion.current': 'noreverse bg:%s fg:%s' % (cbg, readable_fg(cbg, meta)),
            'completion-menu.multi-column-meta': 'noreverse bg:%s fg:%s' % (bg, meta),
            'completion-menu.meta': 'fg:%s' % meta,
            'scrollbar.background': 'bg:%s' % bg,
            'scrollbar.button': 'bg:%s' % cbg,
            'scrollbar.arrow': 'noreverse bg:%s fg:%s' % (bg, fg),
            'bottom-toolbar': 'noreverse bg:%s fg:%s' % (bg, fg),
            'bottom-toolbar.text': 'noreverse bg:%s fg:%s' % (bg, fg),
        })

    style = build_style()

    def bottom_bar():
        """0296: the bottom bar names the vi mode while vi editing is on."""
        mode = ''
        try:
            if shell.set_flags.get('vi'):
                from prompt_toolkit.enums import EditingMode
                from prompt_toolkit.key_binding.vi_state import InputMode
                sess = getattr(shell, '_pt_session', None)
                app = getattr(sess, 'app', None)
                if app is not None and app.editing_mode == EditingMode.VI:
                    inserting = (app.vi_state.input_mode == InputMode.INSERT)
                    if shell._lang() == 'ar':
                        word = '\u0625\u062f\u062e\u0627\u0644' if inserting \
                            else '\u0623\u0648\u0627\u0645\u0631'
                    else:
                        word = 'INSERT' if inserting else 'COMMAND'
                    mode = ' | <b>vi: %s</b>' % word
        except Exception:
            mode = ''
        return HTML(' zeroshell %s | <b>%s</b>%s ' % (VERSION, BRAND, mode))

    def prompt():
        c = shell.colors
        pu = color_to_pt(c['prompt.user'])
        ph = color_to_pt(c['prompt.host'])
        pp = color_to_pt(c['prompt.path'])
        pg = color_to_pt(c['prompt.git'])
        ps = color_to_pt(c['prompt.symbol'] if shell.last_status == 0
                         else c['prompt.symbol.error'])
        user = getpass.getuser()
        host = socket.gethostname().split('.')[0]
        cwd = os.getcwd()
        home = os.path.expanduser('~')
        short = '~' + cwd[len(home):] if cwd.startswith(home) else cwd
        branch = shell.git_branch()
        arrow = '<style fg="%s">%s</style>' % (ps, shell.prompt_symbol)
        git = (' <style fg="%s">(%s)</style>' % (pg, branch)) if branch else ''
        uh = '<style fg="%s"><b>%s</b></style>@<style fg="%s"><b>%s</b></style>' % (pu, user, ph, host)
        path = '<style fg="%s">%s</style>' % (pp, short)
        t = shell.theme
        if t == 'classic':
            return HTML('%s %s%s <b>%s</b> ' % (uh, path, git,
                                               shell.prompt_arrow('$')))
        if t == 'fish':
            return HTML('<style fg="%s">%s</style> %s%s <style fg="%s">%s</style>'
                        '<style fg="%s">~</style><style fg="%s">></style> '
                        % (pu, user, path, git, color_to_pt(c['prompt.symbol.error']),
                           shell.prompt_arrow('>'), ps, color_to_pt(c['prompt.path'])))
        if t == 'minimal':
            return HTML('%s ' % arrow)
        return HTML('%s %s%s %s ' % (uh, path, git, arrow))


    from prompt_toolkit.shortcuts import CompleteStyle
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.application.run_in_terminal import run_in_terminal
    kb = KeyBindings()

    # v1.20.9: CSI-u (kitty keyboard protocol) shortcuts sent by zterminal /
    # Z Code: Ctrl+Shift+A selects the whole command line, Ctrl+Shift+C
    # (forwarded by the terminal only when it has no selection of its own)
    # copies that selection. prompt_toolkit 3.0.53 has no keysyms for
    # Ctrl+Shift+letter, so the raw sequences are mapped to function keys
    # no real terminal emits.
    try:
        from prompt_toolkit.input.ansi_escape_sequences \
                import ANSI_SEQUENCES as _ZS_ANSI
        from prompt_toolkit.keys import Keys as _ZSKeys
        from prompt_toolkit.clipboard import ClipboardData as _ZSClipData
        from prompt_toolkit.selection import SelectionType as _ZSSelType
        _ZS_ANSI.setdefault('\x1b[97;6u', _ZSKeys.ControlF24)  # Ctrl+Shift+A
        _ZS_ANSI.setdefault('\x1b[99;6u', _ZSKeys.ControlF23)  # Ctrl+Shift+C
        # 0295: the same protocol carries plain Ctrl keys. Ctrl+U arrives as
        # ESC[117;5u; with nothing registered the parser fell back to ESC plus
        # a literal tail, and the tail was typed into the line ("[117;5u").
        for _n in range(97, 123):                    # a-z
            _ZS_ANSI.setdefault(
                '\x1b[%d;5u' % _n,
                getattr(_ZSKeys, 'Control' + chr(_n - 32)))
        for _n, _k in ((13, _ZSKeys.ControlM), (9, _ZSKeys.ControlI),
                       (27, _ZSKeys.Escape)):
            _ZS_ANSI.setdefault('\x1b[%d;5u' % _n, _k)
        # the parser memoises "is this a prefix of a longer sequence" at import
        # time, so a sequence added afterwards is only seen once that cache is
        # dropped - without this the mapping is registered and still ignored
        try:
            from prompt_toolkit.input import vt100_parser as _zs_vtp
            _zs_vtp._IS_PREFIX_OF_LONGER_MATCH_CACHE.clear()
        except Exception:
            pass

        def _zs_clip_log(msg):
            try:
                d = os.path.join(os.path.expanduser("~"),
                                 ".cache", "zeroshell")
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, "errors.log"), "a") as f:
                    f.write("clipboard: %s\n" % msg)
            except Exception:
                sys.stderr.write("zeroshell clipboard: %s\n" % msg)

        def _osc52_copy(text):
            """Copy: the verified channel is $ZTERM_CLIP_FILE (zterminal
            reads the bytes back and writes the clipboard itself); OSC 52
            stays for Z Code and newer terminals, and the app clipboard
            covers Ctrl+Y paste inside the line editor."""
            try:
                import base64 as _b64
                sys.stdout.write('\x1b]52;c;%s\x07'
                                 % _b64.b64encode(
                                     text.encode('utf-8')).decode('ascii'))
                sys.stdout.flush()
            except Exception as e:
                _zs_clip_log("OSC52 write failed: %r" % (e,))
            dst = os.environ.get("ZTERM_CLIP_FILE")
            if dst:
                try:
                    with open(dst, "w", encoding="utf-8") as f:
                        f.write(text)
                except OSError as e:
                    _zs_clip_log("clip file %s: %r" % (dst, e))
            try:
                from prompt_toolkit.application import get_app as _ga
                _ga().clipboard.set_data(_ZSClipData(text))
            except Exception as e:
                _zs_clip_log("app clipboard: %r" % (e,))

        @kb.add(_ZSKeys.ControlF24)
        def _zs_select_all(event):
            """Ctrl+Shift+A: highlight the whole command line and copy it.
            Typing replaces the highlight and Delete/Backspace clears it
            (native prompt_toolkit selection behavior)."""
            b = event.current_buffer
            b.cursor_position = 0
            b.start_selection(selection_type=_ZSSelType.CHARACTERS)
            b.cursor_position = len(b.text)
            _osc52_copy(b.text)

        @kb.add(_ZSKeys.ControlF23)
        def _zs_copy_selection(event):
            """Ctrl+Shift+C forwarded by zterminal when the TERMINAL has no
            selection: copy the line editor's own selection, or the whole
            current line when nothing is highlighted (the app only asks
            because the user wants the line's text). An empty line is
            nothing to copy - the terminal says so. An unexpected failure
            is logged, never swallowed."""
            b = event.current_buffer
            if b.selection_state is not None:
                text = b.copy_selection().text
            else:
                text = b.text
            if not text:
                return
            try:
                _osc52_copy(text)
            except Exception as e:
                _zs_clip_log("copy selection: %r" % (e,))

        from prompt_toolkit.filters import Condition as _ZSCond

        @_ZSCond
        def _zs_has_sel():
            try:
                from prompt_toolkit.application import get_app as _ga
                return _ga().current_buffer.selection_state is not None
            except Exception:
                return False

        @kb.add('<any>', filter=_zs_has_sel)
        def _zs_type_replaces(event):
            """Typing with a select-all highlight replaces it."""
            b = event.current_buffer
            try:
                b.cut_selection()
            except Exception:
                pass
            if event.data:
                b.insert_text(event.data)

        @kb.add('backspace', filter=_zs_has_sel)
        @kb.add('delete', filter=_zs_has_sel)
        def _zs_delete_clears(event):
            """Delete/Backspace with a select-all highlight clears it."""
            try:
                event.current_buffer.cut_selection()
            except Exception:
                pass
    except Exception:
        pass

    from prompt_toolkit.filters import Condition

    @Condition
    def _comp_selected():
        """A completion menu is open AND a candidate is highlighted."""
        try:
            from prompt_toolkit.application import get_app
            b = get_app().current_buffer
            st = b.complete_state
            return st is not None and st.current_completion is not None
        except Exception:
            return False

    @kb.add('enter', filter=_comp_selected)
    def _drill_or_run(event):
        """Enter on a highlighted candidate: a directory (ends with /) is
        inserted and its children open as the next suggestions - the
        command does NOT run. Anything else (file, option, command) is
        inserted and the line runs as usual."""
        buff = event.current_buffer
        cc = buff.complete_state.current_completion
        descend = cc.text.endswith('/')
        buff.apply_completion(cc)
        if descend:
            # 2026-12-10: arm the same navigation state the Tab path arms
            # (pending / list_from_tab / sel_text) before the new list
            # arrives. Without it the re-opened menu had no highlight and no
            # walk state, so the next Down did nothing and Enter ran the line.
            _st = getattr(shell, "_tab_state", None)
            if _st is not None:
                _st["pending"] = 0
                _st["list_from_tab"] = True
                _st["sel_text"] = buff.text
            buff.start_completion()
        else:
            buff.validate_and_handle()

    # 1.21.5: Tab is now state-driven instead of depending on whether the
    # completion menu happens to be open. With complete_while_typing the
    # menu is often already open, so the old ~has_completions binding never
    # fired and the FIRST Tab went to prompt_toolkit's cycling handler: the
    # line did not get the grey suggestion, and every later Tab just walked
    # the list below. Now:
    #   Tab 1 (nothing changed since the last Tab): accept the grey ghost
    #   Tab 2: open the candidate list with the first entry highlighted
    #   Tab 3+: cycle forward, Shift+Tab cycles back
    # Tab never runs the line; Enter does that.
    shell._tab_state = {"text": None, "prefix": None}

    def _zcands(buff):
        """Does the completer have anything for the text before the cursor?"""
        try:
            from prompt_toolkit.completion import CompleteEvent
            ev = CompleteEvent(completion_requested=True)
            for _c in _zcomp.get_completions(buff.document, ev):
                return True
        except Exception:
            pass
        return False

    def _zghost(buff):
        """The grey suggestion for this buffer, even while the candidate
        list is open (1.21.8: with complete-while-typing the list is open
        most of the time, so buff.suggestion alone was not enough)."""
        sug = buff.suggestion
        if sug is not None and getattr(sug, "text", ""):
            return sug
        try:
            au = buff.auto_suggest
            if au is not None:
                return au.get_suggestion(buff, buff.document)
        except Exception:
            pass
        return None

    def _dbg(where, buff):
        """ZS_DEBUG_TAB=<path>: log the completion state machine for tests."""
        p = os.environ.get("ZS_DEBUG_TAB")
        if not p:
            return
        try:
            cs = buff.complete_state
            idx = None if cs is None else cs.complete_index
            n = 0 if cs is None else len(cs.completions)
            with open(p, "a") as f:
                f.write("%s text=%r idx=%s n=%s\n" % (where, buff.text, idx, n))
        except Exception:
            pass

    def _zapplied(prefix):
        """Every candidate for the text before the cursor, as the full line
        each one would produce - in the exact order the menu draws them."""
        from prompt_toolkit.document import Document
        from prompt_toolkit.completion import CompleteEvent
        out = []
        try:
            d = Document(prefix, len(prefix))
            for c in _zcomp.get_completions(d, CompleteEvent(completion_requested=True)):
                sp = c.start_position or 0
                out.append(prefix[:len(prefix) + sp] + c.text)
        except Exception:
            pass
        return out

    def _go(buff, i):
        """Select entry i of the open list (clamped: no wrap-around)."""
        st = shell._tab_state
        cs = buff.complete_state
        n = len(cs.completions)
        i = max(0, min(n - 1, i))
        if st.get("sel_text") != buff.text and cs.complete_index is None:
            st["orig"] = buff.text
        buff.go_to_completion(i)
        st["sel_idx"] = i
        st["sel_text"] = buff.text
        st["text"] = buff.text
        st["list_from_tab"] = True
        # applying an entry changes the buffer text, and complete-while-typing
        # would recompute the list from that text and collapse it to the one
        # candidate now on the line - the walk then stops after one step. The
        # completer already honours this suppress key for typing events.
        st["suppress"] = buff.text
        _dbg("go-%d" % i, buff)

    def _step(buff, delta):
        """Move the highlight one entry. Stops at both ends. Returns False
        when no list is open."""
        st = shell._tab_state
        cs = buff.complete_state
        if cs is None or not cs.completions:
            return False
        n = len(cs.completions)
        if cs.complete_index is not None:
            cur = cs.complete_index
        elif st.get("sel_text") == buff.text and st.get("sel_idx") is not None:
            cur = st["sel_idx"]
        else:
            cur = -1
        if delta < 0 and cur <= 0:
            return True                      # already on the first entry
        if delta > 0 and cur >= n - 1:
            return True                      # already on the last entry
        _go(buff, cur + delta)
        return True

    def _zcomps_ready(buff):
        """The list for a Tab press has arrived: put the highlight where the
        press asked for."""
        st = shell._tab_state
        want = st.pop("pending", None)
        cs = buff.complete_state
        if cs is None or not cs.completions:
            return
        if want is None:
            # a new list (drilling into a directory reopens it) starts with
            # nothing selected. Keeping the previous list's sel_text made the
            # arrows believe the last entry was already picked, so they never
            # moved and Enter ran the line instead of drilling deeper.
            st["sel_text"] = None
            st["sel_idx"] = None
            return
        _go(buff, want)

    @kb.add('tab')
    def _tab_step(event):
        buff = event.current_buffer
        st = shell._tab_state
        if st.get("no_match") == buff.text:
            # the last Tab on this exact text found no candidates; a
            # repeated Tab leaves the line alone too and never opens a menu
            # over it (G5). 1.21.201: no tab character is inserted - bash
            # leaves the line untouched and rings the bell.
            try:
                event.app.output.bell()
            except Exception:
                pass
            st["text"] = buff.text
            st["no_match"] = buff.text
            st["suppress"] = buff.text
            return
        sug = _zghost(buff)
        _dbg("tab-in", buff)
        cs = buff.complete_state
        # list open with a highlighted entry: Tab walks it, one entry per
        # press, and stays on the last entry (no wrap to the first)
        if (st.get("list_from_tab") and cs is not None and cs.completions
                and st.get("sel_text") == buff.text):
            _step(buff, 1)
            return
        if st.get("text") != buff.text:
            # first Tab for this line: complete to the FIRST candidate (the
            # grey ghost is the first candidate) and remember where we are
            st["prefix"] = buff.text[:buff.cursor_position]
            st["text"] = None
            st["list_from_tab"] = False
            st["suppress"] = None
            st["orig"] = st["prefix"]
            prefix = st["prefix"]
            cands = _zapplied(prefix)
            cs0 = buff.complete_state
            if cs0 is not None and cs0.completions and \
                    len(cs0.completions) > len(cands):
                # the open list is the fuller, already-built candidate set;
                # a freshly computed one can still be half built (the first
                # Tab used to apply that lone half-built candidate)
                try:
                    cands = [prefix[:len(prefix) + (c.start_position or 0)]
                             + c.text for c in cs0.completions]
                except Exception:
                    pass
            # no fallback to the grey suggestion: it can be a single guess
            # (or a history tail), and one guess must never be treated as
            # "the only candidate" and applied to the line in full.
            _dbg("cands=%d" % len(cands), buff)
            if cands:
                # 1.21.201 owner's contract: one candidate completes fully,
                # several complete to the common prefix and show the list,
                # none changes nothing. A candidate never replaces the line on
                # its own - only the preview cycle of the second Tab puts a
                # whole candidate on the line, and that is the user choosing.
                lcp = os.path.commonprefix(cands)
                if not lcp.startswith(prefix):
                    lcp = prefix
                rest = lcp[len(prefix):]
                if len(cands) == 1:
                    # a lone candidate may carry a tail the user did not type
                    # (a whole history line): complete only its first word
                    cut = re.search(r"\s", rest)
                    if cut and cut.start() == 0:
                        rest = ""
                st["cands"] = list(cands)
                st["cand_i"] = 0
                if rest:
                    buff.insert_text(rest)
                st["text"] = buff.text
                st["sel_text"] = None
                st["sel_idx"] = None
                st["list_from_tab"] = False
                st["no_match"] = None
                if len(cands) > 1:
                    # more than one way to go: open the list the arrows and
                    # Esc drive, so there is one list and one state
                    try:
                        buff.start_completion(select_first=False)
                        st["list_from_tab"] = True
                    except Exception:
                        pass
                return
            # nothing matches: leave the line exactly as typed, ring the bell
            st["text"] = buff.text
            st["suppress"] = buff.text
            st["no_match"] = buff.text
            st["prefix"] = None
            st["orig"] = None
            try:
                event.app.output.bell()
            except Exception:
                pass
            return
        # second Tab with the line unchanged: walk the open list one entry at
        # a time, exactly the state Down, Up and Esc use (owner's contract
        # 2026-12-10). The entry is shown on the line as a preview and stays
        # there when the user types or presses Enter.
        if st.get("prefix") is not None and st.get("list_from_tab"):
            prefix = st["prefix"]
            cands = _zapplied(prefix) or (st.get("cands") or [])
            if cands:
                cur = cands.index(buff.text) if buff.text in cands else -1
                target = min(cur + 1, len(cands) - 1)
                if buff.text != prefix:
                    buff.text = prefix
                    buff.cursor_position = len(prefix)
                cs = buff.complete_state
                if cs is not None and cs.completions:
                    # the list is already open for this prefix: apply the
                    # entry now. start_completion would not fire
                    # completions-changed for an identical list, so the
                    # pending entry would never be applied.
                    _go(buff, max(target, 0))
                else:
                    buff.start_completion(select_first=False)
                    st["pending"] = max(target, 0)
                st["text"] = buff.text
                st["list_from_tab"] = True
                return
            cs = buff.complete_state
            if cs is not None and cs.completions:
                _step(buff, 1)
            return
        if not _step(buff, 1):
            buff.start_completion(select_first=True)

    @kb.add('s-tab')
    def _tab_step_back(event):
        buff = event.current_buffer
        if not _step(buff, -1):
            buff.start_completion(select_first=False)

    @kb.add('down', eager=True)
    def _arrow_down(event):
        buff = event.current_buffer
        if not _step(buff, 1):
            buff.history_forward()
        _dbg("down-in", buff)

    @kb.add('up', eager=True)
    def _arrow_up(event):
        buff = event.current_buffer
        if not _step(buff, -1):
            buff.history_backward()
        _dbg("up-in", buff)

    @kb.add('escape', filter=Condition(
        lambda: shell.session_buffer_has_list()))
    def _esc_close(event):
        """Esc closes the list and leaves the line exactly as it was."""
        buff = event.current_buffer
        st = shell._tab_state
        _dbg("esc-in", buff)
        orig = st.get("orig")
        if st.get("sel_text") == buff.text and orig is not None:
            st["suppress"] = orig
            buff.text = orig
            buff.cursor_position = len(orig)
        else:
            st["suppress"] = buff.text
        buff.complete_state = None
        st["list_from_tab"] = False
        st["sel_text"] = None
        st["text"] = None

    @kb.add('c-r')
    def _hist_search(event):
        """Atuin-like full-screen fuzzy history search."""
        buf = event.current_buffer
        items = shell._history_items()

        def _run():
            # run_in_terminal is async: this callback runs after the
            # handler returns, so the buffer update happens here.
            import termios
            try:
                saved_tio = termios.tcgetattr(sys.stdin.fileno())
            except (termios.error, OSError, ValueError):
                saved_tio = None
            cmd = shell.fuzzy_history_pick(items)
            if saved_tio is not None:
                # curses can leave ONLCR off; without it \n no longer
                # returns to column 0 and every later line staircases.
                try:
                    termios.tcsetattr(sys.stdin.fileno(),
                                      termios.TCSANOW, saved_tio)
                except (termios.error, OSError, ValueError):
                    pass
            if cmd:
                buf.text = cmd
                buf.cursor_position = len(cmd)
            # curses' own alt-screen juggling confuses the renderer's
            # idea of what is on screen; force a full repaint.
            event.app.renderer.reset()

        run_in_terminal(_run, in_executor=False)

    # v1.14: user bindkey bindings from .zeroshellrc apply to the live prompt
    shell._kb = kb
    for _disp, (_keys, _wname) in list(shell.bindkeys.items()):
        shell._apply_bindkey(_disp, _keys, _wname)

    from prompt_toolkit.auto_suggest import AutoSuggest, Suggestion
    from prompt_toolkit.completion import CompleteEvent

    class ZGhostSuggest(AutoSuggest):
        """fish-style ghost text after the cursor, from COMPLETION: the
        first completion candidate (commands, options, paths). Falls back
        to history when nothing completes. Tab accepts the ghost, a second
        Tab opens the menu. unsetopt GHOST_COMPLETION keeps history only;
        the colour is the 'autosuggest' colour item."""
        def __init__(self, completer):
            self.completer = completer
            self.hist = AutoSuggestFromHistory()

        def get_suggestion(self, buffer, document):
            if document.cursor_position != len(document.text):
                return None
            if shell.options.get('GHOST_COMPLETION', True):
                try:
                    ev = CompleteEvent(completion_requested=False)
                    for c in self.completer.get_completions(document, ev):
                        sp = c.start_position or 0
                        if sp < 0 and len(c.text) > -sp:
                            return Suggestion(c.text[-sp:])
                except Exception:
                    pass
            return self.hist.get_suggestion(buffer, document)

    _zcomp = ZCompleter()

    def _has_list():
        try:
            b = session.default_buffer
            cs = b.complete_state
            if cs is not None and cs.completions:
                return True
            # the re-completer can leave an empty state for an instant
            # while a picked entry is being applied: still a live pick
            return shell._tab_state.get("sel_text") == b.text and b.text != ""
        except Exception:
            return False
    shell.session_buffer_has_list = _has_list

    shell._prompt_writes_history = True
    session = PromptSession(
        history=FileHistory(HIST_FILE),
        key_bindings=kb,
        auto_suggest=ZGhostSuggest(_zcomp),
        lexer=ZLexer(),
        completer=_zcomp,
        style=style,
        bottom_toolbar=bottom_bar,
        # 1.21.8: the candidate list opens by itself while typing again, on
        # top of the grey ghost (1.21.5 had turned this off, which is why the
        # list stopped appearing on its own). Tab 1 accepts the ghost and
        # closes the list, Tab 2 opens the list with the first entry
        # highlighted, one arrow press moves one entry.
        complete_while_typing=True,
        # zsh-style Tab menu: candidates in columns, navigate with arrows,
        # cycle with Tab, current candidate highlighted
        complete_style=CompleteStyle.COLUMN,
        reserve_space_for_menu=8,
    )

    session.default_buffer.on_completions_changed += _zcomps_ready
    shell._pt_session = session
    if shell.set_flags.get('vi'):
        shell.set_edit_mode('vi')
    # 1.21.10: a lone Esc must act at once. prompt_toolkit waits 1s for a
    # possible Alt-key sequence by default, which made Esc feel dead.
    try:
        session.app.ttimeoutlen = 0.05
        session.app.timeoutlen = 0.35
    except Exception:
        pass

    # v1.20.9: keep type-ahead for the spawned command. prompt_toolkit
    # reads the tty in 1024-byte chunks, so keys typed while the prompt was
    # still up (an ssh password typed right after the ssh command line, or
    # a pasted block) were swallowed by the prompt and replayed into the
    # NEXT prompt instead of reaching the external command - ssh then
    # waited forever for a password that never arrived. Read one byte at a
    # time instead: the Enter that submits the line is processed before the
    # bytes after it are ever read from the fd, so they stay in the tty
    # buffer for the child, exactly like readline/bash behave.
    # 1.21.200: one byte per call was wrong. prompt_toolkit lost the tail of a
    # line written in one piece ("env | grep -c SSH_ASKPASS" echoed as
    # "env | grep -" and never ran; "env | grep -c PATH" was fine, and the same
    # write under bash -i always ran). Read byte by byte up to the newline - so
    # the type-ahead after the Enter still stays in the tty for the child - and
    # hand the whole line to prompt_toolkit in one call.
    try:
        _stdin_reader = session.app.input.stdin_reader
        _orig_stdin_read = _stdin_reader.read
        def _read_line_chunk(count=1024, _orig=_orig_stdin_read):
            data = ''
            while len(data) < max(1, count):
                try:
                    ch = _orig(1)
                except Exception:
                    break
                if not ch:
                    break
                data += ch
                if ch.endswith('\n'):
                    break
            return data
        _stdin_reader.read = _read_line_chunk
    except Exception:
        pass

    def _restyle():
        session.style = build_style()
        try:
            session.app.style = session.style
        except Exception:
            pass
    shell._restyle = _restyle

    def _block_start(s):
        """Line opens a multiline block (for/while/until/select/if/case)."""
        s = s.strip()
        masked = shell._mask_quotes(s)
        # 1.21.209: `{` alone on the line opens a brace group, with or without
        # a comment on the brace. Typed interactively it used to run as a
        # command (`{: command not found`) and `$?` came back 127.
        if re.match(r'^\{\s*(?:#.*)?$', s):
            return True
        return bool(
            (re.search(r'(^|;)\s*(for|while|until|select)\b', masked)
             and re.search(r';\s*do\s*$', masked))
            or (re.search(r'(^|;)\s*if\b', masked)
                and re.search(r';\s*then\s*$', masked))
            or (re.search(r'(^|;)\s*case\b', masked)
                and re.search(r'\bin\s*$', masked))
            or re.match(r'^(foreach\b|while\s*\(|switch\b|function\s+\w+$)', s))

    def _block_end(s):
        # 1.21.209: `}` alone closes the brace group opened above
        return bool(re.match(r'^(done|fi|esac|end|endsw|\})\s*$', s.strip()))

    block_buf = []
    block_depth = 0
    _first_prompt = True
    while shell.running:
        try:
            _osc7()
            # 1.21.16: nothing has run before the first prompt, so the cursor
            # is at column 0 and there is nothing to probe for.
            if _first_prompt:
                _first_prompt = False
            elif _prompt_needs_newline():
                # keep the last line of a program that did not end with a
                # newline instead of letting the prompt redraw over it
                sys.stdout.write('\n')
                sys.stdout.flush()
            # Ctrl+C and Enter can end a prompt without running Esc's menu
            # cleanup. A new prompt must never inherit the previous cycle.
            shell._tab_state = {"text": None, "prefix": None}
            line = session.prompt('> ' if block_buf else prompt)
        except KeyboardInterrupt:
            print()
            block_buf = []
            block_depth = 0
            shell.last_status = 130
            continue
        except EOFError:
            print()
            break
        shell.reap_jobs()
        _t_cmd = time.time()
        # multiline blocks typed interactively: gather lines until the
        # construct closes, then run the whole block like a script
        if block_buf:
            block_buf.append(line)
            if _block_start(line):
                block_depth += 1
            if _block_end(line):
                block_depth -= 1
            if block_depth > 0:
                continue
            shell.run_script(block_buf)
            zterm_notify("\n".join(block_buf), _t_cmd, shell.last_status)
            shell.zr_hook_log("\n".join(block_buf))
            block_buf = []
            continue
        if _block_start(line):
            block_buf = [line]
            block_depth = 1
            # 1.21.260: a block that opens and closes on the same typed line
            # (`case $x in a) ... ;; esac`) is complete, so run it now instead
            # of waiting for a line that never comes.
            if _block_end(line):
                shell.run_script(block_buf)
                zterm_notify("\n".join(block_buf), _t_cmd, shell.last_status)
                shell.zr_hook_log("\n".join(block_buf))
                block_buf = []
                continue
            continue
        # pasted multi-line input that does not start a block
        if '\n' in line:
            shell.run_script(line.split('\n'))
            zterm_notify(line, _t_cmd, shell.last_status)
            shell.zr_hook_log(line)
            continue
        # here-docs typed interactively: read body lines until the tag
        heredocs = None
        hd = list(re.finditer(r'<<(-?)\s*[\'\"]?(\w+)[\'\"]?', line))
        if hd and '<<<' not in line:
            heredocs = {}
            for m in hd:
                tag, strip = m.group(2), m.group(1) == '-'
                quoted = ('\'' in m.group(0)) or ('"' in m.group(0))
                body = []
                while True:
                    try:
                        # 1.21.211 (REPL-HD-1): input() inside a prompt_toolkit
                        # session does not read the tty - it returned at once
                        # and the body lines stayed in the app's buffer, so the
                        # first line after `cat << EOF` ran as its own command.
                        # Read the body through the same reader as the prompt.
                        l = session.prompt('> ')
                    except (EOFError, KeyboardInterrupt):
                        print()
                        break
                    if l.strip() == tag:
                        break
                    l = l.lstrip('\t') if strip else l
                    body.append(l if quoted else shell.expand_text(l))
                heredocs[tag] = '\n'.join(body) + '\n'
        # 1.21.260: a `( ... )` typed at the prompt continues until it closes,
        # through the same balance rule the script reader uses, so the block
        # reaches the shell whole instead of being run a line at a time.
        if (line.lstrip().startswith('(') and not line.lstrip().startswith('((')
                and shell._paren_balance(line) > 0):
            _pbuf = [line]
            while shell._paren_balance('\n'.join(_pbuf)) > 0:
                try:
                    _pl = session.prompt('> ')
                except (EOFError, KeyboardInterrupt):
                    print()
                    _pbuf = []
                    break
                _pbuf.append(_pl)
            if _pbuf:
                line = '\n'.join(_pbuf)
        why = shell.danger_check(line)
        if why:
            shell.ewrite('zeroshell: DANGEROUS command: %s\n' % why)
            try:
                ans = session.prompt(
                    HTML('<style fg="ansired"><b>type yes to run it anyway: '
                         '</b></style>'))
            except (KeyboardInterrupt, EOFError):
                print()
                continue
            if ans.strip() != 'yes':
                print('cancelled - nothing ran. '
                      '(unsetopt DANGER_CONFIRM disables this guard)')
                continue
        try:
            shell.run_line(line, heredocs, prompt=True)
        except KeyboardInterrupt:
            print()
            shell.last_status = 130
        zterm_notify(line, _t_cmd, shell.last_status)
        shell.zr_hook_log(line)
    shell.fire_trap('EXIT')


def zterm_notify(line, t0, status, env=None):
    """1.21.50: notify-send after a long command when zterminal asked for it."""
    env = os.environ if env is None else env
    try:
        if str(env.get("ZTERM_NOTIFY", "")) != "1":
            return False
        try:
            after = float(env.get("ZTERM_NOTIFY_AFTER") or 10)
        except ValueError:
            after = 10.0
        took = time.time() - t0
        if took < after:
            return False
        name = (line or "").strip().split("\n")[0][:60]
        if not shutil.which("notify-send"):
            # 1.21.223: no notification daemon is not the same as nothing to
            # say. The bell is the fallback, otherwise the ZT_NOTIFY_OWN guard
            # above would turn into silence in both places.
            try:
                sys.stdout.write("\a")
                sys.stdout.flush()
            except Exception:
                return False
            return True
        subprocess.Popen(
            ["notify-send", "-a", "zeroshell",
             "Command finished" if not status else "Command failed (exit %s)" % status,
             "%s  (%d s)" % (name, int(took))],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


def basic_loop(shell):
    while shell.running:
        try:
            line = input('zeroshell$ ')
        except (KeyboardInterrupt, EOFError):
            print()
            break
        shell.run_line(line, prompt=True)


def main():
    args = sys.argv[1:]
    if '--version' in args:
        print("zeroshell %s - %s" % (VERSION, BRAND))
        return 0
    if '-c' in args:
        idx = args.index('-c')
        if idx + 1 >= len(args):
            sys.stderr.write("zeroshell: -c: option requires an argument\n")
            return 2
        sh = ZeroShell()
        sh.positional = args[idx + 2:]
        # run_script tolerates multi-line input: function definitions,
        # compound commands and mixed one-liners all parse (v1.17)
        sh.run_script([args[idx + 1]])
        rc = sh.last_status if sh.exit_status is None else sh.exit_status
        sh.fire_trap('EXIT')
        return rc
    if args and not args[0].startswith('-'):
        path = args[0]
        sh = ZeroShell()
        sh.script_name = path
        sh.line_no = 0
        sh.positional = args[1:]
        try:
            with open(path) as f:
                try:
                    sh.run_script(f.read().splitlines())
                except KeyboardInterrupt:
                    sh.fire_trap('INT')
        except OSError as e:
            sys.stderr.write("zeroshell: %s\n" % e)
            return 1
        sh.fire_trap('EXIT')
        return sh.last_status if sh.exit_status is None else sh.exit_status
    interactive_main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
