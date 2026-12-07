#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
zeroshell - Develop By Zeyad Hossam
A hybrid interactive shell merging features of bash, zsh, fish and csh.

  bash : pipes, redirects, aliases, functions, scripting (if/for/while), $((arith))
  zsh  : themed prompts (git-aware), AUTO_CD, CORRECT, pushd/popd, setopt
  fish : autosuggestions, syntax highlighting, abbreviations, smart completion
  csh  : history substitution (!!, !$, !n, ^old^new)

Everything lives in this one file - edit anything you want.
"""

import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
import os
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
import signal
import tempfile
import termios

VERSION = "1.21.11"
BRAND = "Develop By Zeyad Hossam"

COLOR_FILE = os.path.expanduser("~/.zeroshell/colors")

# every customizable color in the shell -> default
COLOR_ITEMS = {
    'prompt.user': 'cyan', 'prompt.host': 'cyan', 'prompt.path': 'yellow',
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
}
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

    while i < n:
        c = s[i]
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
                    buf += s[i + 1]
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
                elif s[i] == '$' and i + 1 < n and s[i + 1] == '(':
                    depth = 1
                    j = i + 2
                    while j < n and depth:
                        if s[j] == '(':
                            depth += 1
                        elif s[j] == ')':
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
            depth = 1
            j = i + 2
            while j < n and depth:
                if s[j] == '(':
                    depth += 1
                elif s[j] == ')':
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
        three = s[i:i + 3]
        two = s[i:i + 2]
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
        if three in ('2>&', '1>&'):
            flush_chunk('lit'); flush_word()
            tokens.append(('op', three)); i += 3
            continue
        if two == '>&':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '>&')); i += 2
            continue
        if three == '&>>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '&>>')); i += 3
            continue
        if two == '&>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '&>')); i += 2
            continue
        if three == '2>>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '2>>')); i += 3
            continue
        if two in ('>>', '2>', '||', '&&'):
            flush_chunk('lit'); flush_word()
            tokens.append(('op', two)); i += 2
            continue
        if c in '|;<>':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', c)); i += 1
            continue
        if c == '&':
            flush_chunk('lit'); flush_word()
            tokens.append(('op', '&')); i += 1
            continue
        if c in ' \t':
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

_OPT_LINE_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}[A-Za-z][\w.-]*(?:[ =\[]\S+?\]?)?"
    r"(?:\s*,\s*)?)+)(?:\s{2,}|\t+)(\S.*)?$")
_OPT_ONLY_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}[A-Za-z][\w.-]*(?:[ =\[]\S+?\]?)?"
    r"(?:\s*,\s*)?)+)\s*$")
_OPT_FLAG_RX = re.compile(r"-{1,2}[A-Za-z][\w.-]*")
_OPT_COLON_RX = re.compile(
    r"^\s{0,14}((?:-{1,2}[A-Za-z][\w.-]*"
    r"(?:\s+-{1,2}[A-Za-z][\w.-]*)*))\s+:\s+(\S.*)$")
_ANSI_RX = re.compile(r"\x1b\[[0-9;:]*[A-Za-z]")
_NEGATABLE_RX = re.compile(r"(-{1,2})\[no-\]")
_OVERSTRIKE_RX = re.compile(r".\x08")


def parse_option_help(text):
    """Pull (flag, description) pairs out of --help or man page text.
    Handles the common layouts: '-l, --long   description',
    '--color[=WHEN]  description', man pages run through col -b, and
    git-style two-line entries where the description sits indented on
    the next line."""
    # normalize exotic renderers: gcloud styles help with ANSI SGR codes,
    # aws/man-style help uses backspace overstrike for bold/underline
    text = _ANSI_RX.sub("", text or "")
    # vagrant/bundler-style negatable flags: --[no-]provision -> --provision
    text = _NEGATABLE_RX.sub(r"\1", text)
    while "\x08" in text:
        text = _OVERSTRIKE_RX.sub("", text)

    opts = []
    seen = set()

    def _add(flagpart, desc):
        # stop at '=': dash-words inside an option VALUE
        # (--field-manager='kubectl-client-side-apply') are not flags
        flagpart = flagpart.split("=", 1)[0]
        for f in _OPT_FLAG_RX.findall(flagpart):
            f = f.rstrip(".")
            if f not in seen:
                seen.add(f)
                opts.append((f, desc))

    lines = (text or "").splitlines()
    for i, line in enumerate(lines):
        m = _OPT_LINE_RX.match(line)
        if m:
            _add(m.group(1), (m.group(2) or "").strip())
            continue
        m = _OPT_COLON_RX.match(line)
        if m:
            _add(m.group(1), (m.group(2) or "").strip())
            continue
        m = _OPT_ONLY_RX.match(line)
        if m:
            desc = ""
            if i + 1 < len(lines):
                nxt = lines[i + 1]
                if nxt[:1] in (" ", "\t") and nxt.strip() \
                        and not _OPT_FLAG_RX.match(nxt.lstrip()):
                    desc = nxt.strip()
            _add(m.group(1), desc)
    return opts


def _run_text(argv, timeout):
    """Run argv, return combined stdout+stderr as text, never raise."""
    try:
        p = subprocess.run(argv, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                           stderr=subprocess.STDOUT, timeout=timeout,
                           env=dict(os.environ, LC_ALL="C.UTF-8",
                                    MANWIDTH="100",
                                    MANPAGER="cat", PAGER="cat"))
        return p.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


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
            for flag in sorted(set(_OPT_FLAG_RX.findall(text))):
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
        self.abbrs = {}
        self.functions = {}
        self.jobs = []            # list of dicts: {popen, cmdline}
        self.dir_stack = []
        self.last_status = 0
        self.running = True
        self.positional = []
        self.options = {
            'AUTO_CD': True,
            'AUTO_PUSHD': False,
            'CORRECT': True,
            'HIST_IGNORE_DUPS': True,
            'EXTENDED_GLOB': False,
            'DANGER_CONFIRM': True,   # confirm before dangerous commands
            'OPTION_COMPLETE': True,  # offer -/-- options as you type them
            'GHOST_COMPLETION': True,  # dim ghost of the first completion after the cursor
            'SSH_ZSSH': True,       # plain `ssh` lands in zeroshell on the remote (via zssh)
        }
        self._opt_cache = {}
        self._arg_cache = {}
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
        self.set_flags = {'e': False, 'u': False, 'x': False, 'pipefail': False}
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
        self._load_config()
        # v1.4 bash gaps
        self.shopt = {'globstar': False, 'nullglob': False,
                      'dotglob': False, 'nocaseglob': False}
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
                f.write('# zeroshell config - Develop By Zeyad Hossam\n')
                f.write('symbol=%s\n' % self.prompt_symbol)
                f.write('theme=%s\n' % self.theme)
                for k in sorted(self.options):
                    f.write('opt_%s=%s\n'
                            % (k, 'on' if self.options[k] else 'off'))
        except OSError as e:
            sys.stderr.write('zeroshell: cannot save config: %s\n' % e)

    def _load_prompt_symbol(self):
        default = '»' if 'UTF-8' in (os.environ.get('LANG', '')
                                     + os.environ.get('LC_ALL', '')).upper() else '>'
        try:
            with open(zs_read_path(self.CONFIG_FILE, 'config')) as f:
                for line in f:
                    if line.startswith('symbol='):
                        return line.split('=', 1)[1].strip() or default
        except OSError:
            pass
        return default

    def builtin_prompt(self, argv):
        if len(argv) >= 3 and argv[1] == 'symbol':
            sym = argv[2]
            if any(ord(c) > 127 for c in sym) and 'UTF-8' not in (
                    os.environ.get('LANG', '')
                    + os.environ.get('LC_ALL', '')).upper():
                sys.stderr.write(
                    'zeroshell: note: non-ASCII symbol on a non-UTF-8 locale '
                    'may show as a box; consider > or »\n')
            self.prompt_symbol = sym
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
                f.write('# zeroshell colors - Develop By Zeyad Hossam\n'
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
            if len(argv) < 4:
                sys.stderr.write('zeroshell: color: usage: color set <item> <color>\n')
                return 1
            item, spec = argv[2], argv[3]
            if item not in COLOR_ITEMS and not re.fullmatch(r'ls\.ext\.[\w+-]+', item):
                sys.stderr.write("zeroshell: color: unknown item '%s' (see color list)\n" % item)
                return 1
            if not parse_color(spec):
                sys.stderr.write("zeroshell: color: bad color '%s' - use a name, 0-255, #rgb or #rrggbb\n" % spec)
                return 1
            self.colors[item] = spec.lower()
            self.save_colors()
            self.apply_ls_colors()
            if self._restyle:
                self._restyle()
            sgr = color_to_sgr(spec)
            print('\x1b[%sm%s\x1b[0m is now %s (saved)' % (sgr, item, spec))
            return 0
        sys.stderr.write('zeroshell: color: usage: color list | color set <item> <color> | color reset\n')
        return 1

    def ewrite(self, msg):
        """stderr in the user's error color when interactive on a tty."""
        if self.interactive and sys.stderr.isatty():
            sys.stderr.write('\x1b[%sm%s\x1b[0m' % (color_to_sgr(self.colors.get('error', 'red')), msg))
        else:
            sys.stderr.write(msg)

    # ----- expansion -------------------------------------------------

    def arith_eval(self, expr):
        def __v(name):
            if name in self.arrays or name in self.assoc:
                return 0
            v = os.environ.get(name, '0')
            return int(v) if re.fullmatch(r'-?\d+', v) else 0
        expr = re.sub(r'\$([A-Za-z_]\w*)', r'__v("\1")', expr)
        expr = re.sub(r'(?<![\w("])([A-Za-z_]\w*)', r'__v("\1")', expr)
        try:
            if re.fullmatch(r'[\d\s+\-*/%()<>!=&|^~A-Za-z_",]+', expr):
                return int(eval(expr, {'__builtins__': {}}, {'__v': __v}))
        except Exception:
            pass
        return 0

    def lookup_var(self, name, _depth=0):
        """Returns string value for a $name / ${name} style reference."""
        if _depth < 8 and name in self.namerefs:
            return self.lookup_var(self.namerefs[name], _depth + 1)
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
                if key in ('@', '*'):
                    return ' '.join(arr)
                try:
                    return arr[int(key)]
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
        if self.set_flags.get('u'):
            raise UnboundVariable(name)
        return ''

    def expand_vars(self, text):
        # ${#arr[@]} - array length
        def arrlen(m):
            name = m.group(1)
            if name in self.assoc:
                return str(len(self.assoc[name]))
            if name in self.nested:
                return str(len(self.nested[name]))
            return str(len(self.arrays.get(name, [])))
        text = re.sub(r'\$\{#(\w+)\[@\]\}', arrlen, text)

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
        text = re.sub(r'\$\{((?:[A-Za-z_]\w*|\d+|[?@*$#])(?:\[[^\]]*\]){0,2})\}', var, text)
        text = re.sub(r'\$([A-Za-z_]\w*|\d+|[?$#@*])', var, text)
        return text

    def expand_text(self, s):
        """here-doc body expansion: $var ${var} $(cmd) `cmd` $((arith))."""
        prev = None
        while prev != s:
            prev = s
            s = re.sub(r'\$\(\((.+?)\)\)',
                       lambda m: str(self.arith_eval(m.group(1))), s)
        s = re.sub(r'\$\((?!\()((?:[^()]|\([^()]*\))*)\)',
                   lambda m: self.cmd_subst(m.group(1)), s)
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
                self.run_line(code)
                sys.stdout.flush()
            finally:
                os.dup2(saved, 1)
                os.close(saved)
                sys.stdout = old
            tmp.seek(0)
            out = tmp.read().decode('utf-8', 'replace')
            tmp.close()
            return out.rstrip('\n').replace('\n', ' ')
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
                text = re.sub(r'\$\((?!\()((?:[^()]|\([^()]*\))*)\)',
                              lambda m: self.cmd_subst(m.group(1)), text)
                chunks.append((self.expand_vars(text), False))
            elif mode == 'cmd':
                chunks.append((self.cmd_subst(text[2:-1]), True))
            elif mode == 'psub':
                chunks.append((self.proc_subst(text), False))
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
        return self._tilde_join(chunks), do_glob, do_brace

    def expand_word_split(self, pieces):
        """-> (fields, do_glob, do_brace): expand + IFS field splitting of
        unquoted expansion results, exactly like bash: IFS-whitespace runs
        collapse and are ignored at the edges; each non-whitespace IFS char
        delimits a field (adjacent ones yield empty fields: a::b with IFS=:
        gives a, "", b); a trailing delimiter emits nothing; literal and
        quoted text never splits. Zero fields means the word vanishes."""
        chunks, do_glob, do_brace = self._expand_chunks(pieces)
        if not any(can for _, can in chunks):
            return [self._tilde_join(chunks)], do_glob, do_brace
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
                if c in ifs_ws:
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
                for c in text:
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
        for pieces in words:
            # assignment words (name=..., name[i]=...) never field-split
            if (pieces and pieces[0][1] not in ('sq', 'dq', 'cmd', 'psub')
                    and re.match(r'^[A-Za-z_]\w*(\[[^\]]*\])?=',
                                 pieces[0][0])):
                val, do_glob, do_brace = self.expand_word(pieces)
                vals0 = [val]
            else:
                vals0, do_glob, do_brace = self.expand_word_split(pieces)
            for val in vals0:
                vals = self.brace_expand(val) if do_brace else [val]
                for v in vals:
                    if do_glob:
                        matches = self.do_glob(v)
                        if matches:
                            argv.extend(matches)
                            continue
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

    def history_expand(self, line):
        def sub_event(m):
            ev = m.group(1)
            if not self.hist_list:
                return None
            if ev == '!':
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
            if not in_sq and c == '!' and i + 1 < n and line[i + 1] not in ' \t=':
                m = re.match(r'!([!$^]|\d+|[A-Za-z_][\w./-]*)', line[i:])
                if m:
                    rep = sub_event(m)
                    if rep is None:
                        sys.stderr.write("zeroshell: event not found: %s\n" % m.group(0))
                        return None
                    out.append(rep)
                    changed = True
                    i += len(m.group(0))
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
                        i += 2
                        continue
                if val in ('>', '>>', '2>', '2>>', '<', '2>&', '1>&', '>&',
                           '&>', '&>>'):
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
                        elif val == '>&':
                            # >&1 / >&2: the bare form moves stdout
                            if target == '1':
                                redirs['err_to_out'] = True
                            elif target == '2':
                                redirs['out_to_err'] = True
                        elif val == '2>&':
                            # 2>&1: stderr goes where stdout goes
                            if target == '1':
                                redirs['err_to_out'] = True
                        elif val == '1>&':
                            if target == '2':
                                redirs['out_to_err'] = True
                        elif val == '&>':
                            redirs['out'] = target
                            redirs['err'] = target
                        elif val == '&>>':
                            redirs['append_out'] = target
                            redirs['append_err'] = target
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
        self.dir_stack.append(os.getcwd())
        return self.builtin_cd(argv)

    def builtin_popd(self, argv):
        if not self.dir_stack:
            sys.stderr.write("zeroshell: popd: directory stack empty\n")
            return 1
        return self.builtin_cd(['cd', self.dir_stack.pop()])

    def builtin_dirs(self, argv):
        print(' '.join([os.getcwd()] + self.dir_stack))
        return 0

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
        return 0

    def builtin_export(self, argv):
        for a in argv[1:]:
            if '=' in a:
                k, v = a.split('=', 1)
                os.environ[k] = v
            else:
                os.environ.setdefault(a, '')
        return 0

    def builtin_unset(self, argv):
        for a in argv[1:]:
            os.environ.pop(a, None)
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
            elif a in self.aliases:
                print("alias %s='%s'" % (a, self.aliases[a]))
            else:
                sys.stderr.write("zeroshell: alias: %s: not found\n" % a)
                return 1
        return 0

    def builtin_unalias(self, argv):
        for a in argv[1:]:
            self.aliases.pop(a, None)
        return 0

    def builtin_abbr(self, argv):
        args = argv[1:]
        if not args:
            for k, v in sorted(self.abbrs.items()):
                print("abbr %s='%s'" % (k, v))
            return 0
        if args[0] == '-a' and len(args) >= 3:
            self.abbrs[args[1]] = ' '.join(args[2:])
            return 0
        if args[0] == '-e' and len(args) >= 2:
            self.abbrs.pop(args[1], None)
            return 0
        for a in args:
            if '=' in a:
                k, v = a.split('=', 1)
                self.abbrs[k] = v
        return 0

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
        lang = 0  # 0 = Arabic, 1 = English
        args = list(argv[1:])
        if args and args[0] in ('-e', '--en', '--english'):
            lang = 1
            args = args[1:]
        if not args:
            print('استخدام: explain أمر [flags...]')
            print('usage: explain [-e] command [flags...]')
            return 1

        def arline(indent, text):
            # Right-align Arabic lines to the terminal edge: RTL text is
            # anchored from its right end, so left-padding keeps every
            # Arabic line ending in one consistent column.
            try:
                w = os.get_terminal_size().columns
            except (OSError, ValueError):
                w = 80
            line = ' ' * indent + text
            pad = w - len(line) - 1
            print(' ' * max(0, pad) + line if pad > 0 else line)

        def say(flag, desc):
            # one language per visual line: latin token alone, Arabic on its
            # own line, so bidi can never break the layout.
            if lang == 1:
                print('  %s: %s' % (flag, desc[1]))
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
            info = EXPLAIN_DB.get(cmd)
            if info:
                if lang == 1:
                    print('* %s: %s' % (cmd, info[1]))
                else:
                    print('* %s' % cmd)
                    arline(2, info[0])
            else:
                if lang == 1:
                    print('* %s: not in the database yet' % cmd)
                else:
                    print('* %s' % cmd)
                    arline(2, 'مش موجود في قاعدة البيانات لسه')
                print('  man %s' % cmd)
            rest = words[1:]
            subs = EXPLAIN_SUB.get(cmd, {})
            if rest and not rest[0].startswith('-') and rest[0] in subs:
                sub = rest.pop(0)
                say(sub, subs[sub])
            cmd_flags = EXPLAIN_FLAGS.get(cmd, {})
            flags = []
            for flag in rest:
                if not flag.startswith('-'):
                    continue
                # expand combined short flags: -la -> -l -a
                if (flag.startswith('-') and not flag.startswith('--')
                        and len(flag) > 2 and flag not in cmd_flags):
                    flags.extend('-' + ch for ch in flag[1:])
                else:
                    flags.append(flag)
            for flag in flags:
                desc = cmd_flags.get(flag) or EXPLAIN_GLOBAL_FLAGS.get(flag)
                if desc:
                    say(flag, desc)
                else:
                    if lang == 1:
                        print('  %s: unknown for %s' % (flag, cmd))
                    else:
                        print('  %s' % flag)
                        arline(6, 'علم مش معروف عند الأمر ده')
                    print('  man %s' % cmd)
        return 0

    def builtin_history(self, argv):
        try:
            with open(HIST_FILE) as f:
                old = [l.rstrip('\n') for l in f]
        except OSError:
            old = []
        combined = old + self.hist_list
        for i, h in enumerate(combined, 1):
            print("%5d  %s" % (i, h))
        return 0

    def builtin_setopt(self, argv, value):
        for a in argv[1:]:
            key = a.upper()
            if key in self.options:
                self.options[key] = value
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
            except OSError:
                handed = False
        if not handed:
            try:
                job['popen'].wait()
            except KeyboardInterrupt:
                pass
        self.jobs.remove(job)
        self.last_status = job['popen'].returncode or 0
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
            else:
                print("zeroshell: no help topic '%s'" % argv[1])
                print('topics: ' + '  '.join(sorted(HELP_TOPICS_EN)))
                print("or type 'help' for the full overview")
            return 0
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
        try:
            with open(path) as f:
                self.run_script(f.read().splitlines())
        except OSError as e:
            sys.stderr.write("zeroshell: source: %s\n" % e)
            self.positional = old_pos
            return 1
        self.positional = old_pos
        return 0

    # ----- plugins ---------------------------------------------------

    def plugin_dirs(self):
        return [USER_PLUGIN_DIR, SYS_PLUGIN_DIR]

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
                    self.run_script(f.read().splitlines())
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
                    self.run_script(f.read().splitlines())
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

    def builtin_type(self, argv):
        status = 0
        for name in argv[1:]:
            if name in self.builtins():
                print("%s is a zeroshell builtin" % name)
            elif name in self.aliases:
                print("%s is an alias for %s" % (name, self.aliases[name]))
            elif name in self.functions:
                print("%s is a shell function" % name)
            else:
                path = shutil.which(name)
                if path:
                    print("%s is %s" % (name, path))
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
                return fnmatch.fnmatch(a, b) if re.search(r'[*?[]', b) else a == b
            if op == '!=':
                return (not fnmatch.fnmatch(a, b)) if re.search(r'[*?[]', b) else a != b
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

    def builtin_set(self, argv):
        args = argv[1:]
        if not args:
            for k, v in sorted(self.set_flags.items()):
                print('set %so %s' % ('-' if v else '+', k))
            return 0
        i = 0
        while i < len(args):
            a = args[i]
            if a == '--' or (a and a[0] not in '-+'):
                # bash: set -- a b c / set a b c assign the positional params
                rest = args[i + 1:] if a == '--' else args[i:]
                self.positional = rest
                return 0
            if len(a) == 2 and a[0] in '-+' and a[1] in self.set_flags:
                self.set_flags[a[1]] = a[0] == '-'
            elif a in ('-o', '+o') and i + 1 < len(args):
                if args[i + 1] in self.set_flags:
                    self.set_flags[args[i + 1]] = a[0] == '-'
                else:
                    sys.stderr.write("zeroshell: set: unknown option: %s\n" % args[i + 1])
                    return 1
                i += 1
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

    def builtin_declare(self, argv):
        args = argv[1:]
        assoc_flag = '-A' in args
        array_flag = '-a' in args
        names = [a for a in args if not a.startswith('-')]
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
            if assoc_flag:
                self.assoc.setdefault(k, {})
            elif array_flag:
                self.arrays.setdefault(k, [])
            elif v:
                os.environ[k] = v
            else:
                os.environ.setdefault(k, '')
        return 0

    def builtin_local(self, argv):
        if not self.scopes:
            sys.stderr.write("zeroshell: local: can only be used in a function\n")
            return 1
        for a in argv[1:]:
            k, _, v = a.partition('=')
            self.scopes[-1].append(('env', k, os.environ.get(k)))
            os.environ[k] = v
        return 0

    def exit_code_for(self, argv):
        """The code the process must return for `exit N` / `quit N`. With no
        argument the status of the last command is kept, like bash and zsh."""
        if len(argv) >= 2:
            try:
                return int(argv[1]) & 0xFF
            except (TypeError, ValueError):
                return 1
        return self.last_status

    def builtin_let(self, argv):
        """let EXPR ... - arithmetic, and `let x=3+4` really sets x. The return
        code is 0 when the last expression is non-zero, 1 when it is zero."""
        if len(argv) < 2:
            return 1
        rc = 1
        for expr in argv[1:]:
            m = re.fullmatch(r'\s*([A-Za-z_]\w*)\s*=\s*(.+)', expr, re.S)
            if m:
                val = self.arith_eval(m.group(2))
                os.environ[m.group(1)] = str(val)
            else:
                val = self.arith_eval(expr)
            rc = 0 if val != 0 else 1
        return rc

    def builtin_print(self, argv):
        args = argv[1:]
        newline = True
        if args and args[0] == '-n':
            newline = False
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
        sys.stdout.write(' '.join(args) + ('\n' if newline else ''))
        return 0

    def builtin_read(self, argv):
        args = argv[1:]
        if args and args[0] == '-p':      # read -p COPROC var: line from coproc
            if len(args) < 3 or args[1] not in self.coprocs:
                sys.stderr.write('zeroshell: read: -p: no such coproc\n')
                return 1
            line = self.coprocs[args[1]].stdout.readline()
            if line == '':
                return 1
            os.environ[args[2]] = line.rstrip('\n')
            return 0
        var = args[0] if args else 'REPLY'
        line = sys.stdin.readline()
        if line == '':
            return 1
        os.environ[var] = line.rstrip('\n')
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

    def builtin_shopt(self, argv):
        args = argv[1:]
        if not args or args[0] == '-p':
            for k, v in sorted(self.shopt.items()):
                print('shopt %-2s %s' % ('-s' if v else '-u', k))
            return 0
        if args[0] not in ('-s', '-u'):
            sys.stderr.write('zeroshell: shopt: usage: shopt [-s|-u] [name ...]\n')
            return 1
        mode = args[0] == '-s'
        rc = 0
        for name in args[1:]:
            if name in self.shopt:
                self.shopt[name] = mode
            elif name in ('autocd',):
                self.options['AUTO_CD'] = mode
            elif name in ('histappend', 'expand_aliases', 'checkhash',
                          'cmdhist', 'promptvars', 'sourcepath'):
                pass      # always-on behavior in zeroshell
            else:
                sys.stderr.write('zeroshell: shopt: %s: invalid option name\n' % name)
                rc = 1
        return rc

    def builtin_break(self, argv):
        raise BreakLoop()

    def builtin_continue(self, argv):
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
            flag = os.path.expanduser("~/.config/zterminal/recording.env")
            if not os.path.exists(flag):
                flag = os.path.expanduser(
                    "~/.local/share/zterminal/recording.env")
                if not os.path.exists(flag):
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
            'unset': self.builtin_unset, 'alias': self.builtin_alias,
            'unalias': self.builtin_unalias, 'abbr': self.builtin_abbr,
            'history': self.builtin_history, 'source': self.builtin_source,
            'explain': self.builtin_explain,
            'rehash': lambda a: (self.rehash(), print('command cache cleared'), 0)[2],
            '.': self.builtin_source, 'true': lambda a: 0,
            'false': lambda a: 1, 'test': self.builtin_test,
            '[': self.builtin_test, 'jobs': self.builtin_jobs,
            'fg': self.builtin_fg, 'bg': lambda a: 0,
            'kill': self.builtin_kill,
            'wait': self.builtin_wait,
            'setopt': lambda a: self.builtin_setopt(a, True) if len(a) > 1 else self.builtin_setopt_list(a),
            'unsetopt': lambda a: self.builtin_setopt(a, False),
            'theme': self.builtin_theme, 'help': self.builtin_help,
            'مساعدة': self.builtin_help_ar,
            'type': self.builtin_type, 'which': self.builtin_type,
            'clear': lambda a: (os.system('clear'), 0)[1],
            'reload': lambda a: self.load_rc(),
            'plugin': self.builtin_plugin,
            'exit': lambda a: (setattr(self, 'running', False), self.exit_code_for(a))[1],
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
        }

    # ----- execution ---------------------------------------------------

    def reap_jobs(self):
        for j in list(self.jobs):
            if j.get('stopped'):
                # stopped jobs are still alive; only notice if killed meanwhile
                try:
                    wpid, wstatus = os.waitpid(j['popen'].pid, os.WNOHANG)
                except OSError:
                    wpid, wstatus = 0, 0
                if wpid == 0:
                    continue
                rc = os.WEXITSTATUS(wstatus) if os.WIFEXITED(wstatus) \
                    else 128 + os.WTERMSIG(wstatus)
                j['popen'].returncode = rc
                j['stopped'] = False
            else:
                rc = j['popen'].poll()
                if rc is None:
                    continue
            print("[%d] done(%d)  %s" % (self.jobs.index(j) + 1, rc, j['cmdline']))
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

    def run_simple(self, argv, redirs):
        """Single command (builtin or external), no pipeline."""
        if not argv:
            return 0
        if len(argv) == 1 and re.fullmatch(r'[A-Za-z_]\w*=.*', argv[0]):
            k, v = argv[0].split('=', 1)
            seen = set()                       # nameref: write through
            while k in self.namerefs and k not in seen:
                seen.add(k)
                k = self.namerefs[k]
            os.environ[k] = v
            return 0
        if argv[0] in ('exit', 'quit') and (len(argv) < 2
                                            or argv[1] not in ('--help', '-h')):
            self.running = False
            self.exit_status = self.exit_code_for(argv)
            return self.exit_status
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
        if argv[0] in self.functions:
            old = self.positional
            self.positional = argv[1:]
            self.scopes.append([])
            self.run_script(self.functions[argv[0]])
            sc = self.scopes.pop()
            for kind, name, oldval in reversed(sc):
                if kind == 'env':
                    if oldval is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = oldval
            self.positional = old
            return self.last_status

        fin, fout, ferr = None, None, None
        opened = []
        try:
            if 'in' in redirs:
                fin = open(redirs['in'], 'r')
                opened.append(fin)
            if 'out' in redirs:
                fout = open(redirs['out'], 'w')
                opened.append(fout)
            if 'append_out' in redirs:
                fout = open(redirs['append_out'], 'a')
                opened.append(fout)
            if 'err' in redirs:
                ferr = open(redirs['err'], 'w')
                opened.append(ferr)
            if 'append_err' in redirs:
                ferr = open(redirs['append_err'], 'a')
                opened.append(ferr)
        except OSError as e:
            sys.stderr.write("zeroshell: %s\n" % e)
            for f in opened:
                f.close()
            return 1

        err_to_out = bool(redirs.get('err_to_out'))
        out_to_err = bool(redirs.get('out_to_err'))
        if err_to_out:
            ferr = fout                      # 2>&1: stderr follows stdout
        if out_to_err:
            fout = ferr                      # 1>&2: stdout follows stderr

        if self.is_builtin(argv[0]):
            old_out, old_err, old_in = sys.stdout, sys.stderr, sys.stdin
            if out_to_err and fout is None:
                fout = sys.stderr
            if err_to_out and ferr is None:
                ferr = sys.stdout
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
                p = subprocess.Popen(argv, stdin=fin,
                                     stdout=(2 if (out_to_err and fout is None) else fout),
                                     stderr=(subprocess.STDOUT if (err_to_out and ferr is None) else ferr),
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
                p.returncode = rc
            else:
                p = subprocess.Popen(argv, stdin=fin, stdout=fout, stderr=ferr)
                rc = p.wait()
        except FileNotFoundError:
            rc = self.command_not_found(argv[0])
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
                rc2 = self.command_not_found(argv[0])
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
                self.ewrite("zeroshell: %s: permission denied\n" % argv[0])
                rc = 126
        except OSError as e:
            sys.stderr.write("zeroshell: %s: %s\n" % (argv[0], e))
            rc = 126
        except KeyboardInterrupt:
            rc = 130
        finally:
            for f in opened:
                f.close()
        return rc

    def command_not_found(self, name):
        if self.options.get('CORRECT'):
            cmds = self.path_commands()
            close = difflib.get_close_matches(name, cmds, n=1, cutoff=0.7)
            if close:
                if self.interactive:
                    try:
                        ans = input("zeroshell: correct '%s' to '%s'? [yn] " % (name, close[0]))
                    except EOFError:
                        ans = 'n'
                    if ans.lower().startswith('y'):
                        return ('rerun', close[0])
                else:
                    self.ewrite("zeroshell: %s: command not found (did you mean %s?)\n"
                                % (name, close[0]))
                    return 127
        try:
            sgr = color_to_sgr(self.colors.get('error', 'red'))
            self.ewrite("\x1b[%smzeroshell: %s: command not found\x1b[0m\n" % (sgr, name))
        except Exception:
            self.ewrite("zeroshell: %s: command not found\n" % name)
        return 127

    def run_pipeline(self, pipeline, background=False):
        if len(pipeline) == 1 and not background:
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
                            elem = v[am.end():-1]
                            vals = [] if elem == '' else [elem]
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
            argv = self.expand_argv(words)
            if not argv:
                return 0
            argv = self.apply_alias(argv)
            if self.options.get('AUTO_CD') and len(argv) == 1 \
                    and os.path.isdir(argv[0]) and not self.is_builtin(argv[0]) \
                    and not shutil.which(argv[0]):
                return self.builtin_cd(['cd', argv[0]])
            return self.run_simple(argv, redirs)

        # multi-stage pipeline (or background single command)
        cmdline = ' | '.join(' '.join(self.expand_argv(w)) for w, _ in pipeline)
        procs = []
        prev_read = None
        statuses = []
        for idx, (words, redirs) in enumerate(pipeline):
            argv = self.expand_argv(words)
            if not argv:
                continue
            argv = self.apply_alias(argv)
            last = idx == len(pipeline) - 1

            out_target = None
            err_target = None
            opened = []
            try:
                if 'out' in redirs:
                    out_target = open(redirs['out'], 'w'); opened.append(out_target)
                if 'append_out' in redirs:
                    out_target = open(redirs['append_out'], 'a'); opened.append(out_target)
                if 'err' in redirs:
                    err_target = open(redirs['err'], 'w'); opened.append(err_target)
                if 'append_err' in redirs:
                    err_target = open(redirs['append_err'], 'a'); opened.append(err_target)
                in_target = None
                if 'in' in redirs:
                    in_target = open(redirs['in'], 'r'); opened.append(in_target)
            except OSError as e:
                sys.stderr.write("zeroshell: %s\n" % e)
                for f in opened:
                    f.close()
                return 1

            err_to_out = bool(redirs.get('err_to_out'))
            out_to_err = bool(redirs.get('out_to_err'))
            if err_to_out:
                err_target = out_target
            if out_to_err:
                out_target = err_target

            stdin_src = in_target if in_target is not None else prev_read
            next_read = None
            w_fd = None
            if not last and out_target is None:
                r, w = os.pipe()
                w_fd = w
                next_read = r

            if self.is_builtin(argv[0]):
                old_out, old_err, old_in = sys.stdout, sys.stderr, sys.stdin
                saved_fd = None
                tmp_out = None
                if out_target is not None:
                    sys.stdout = out_target
                elif w_fd is not None:
                    saved_fd = os.dup(1)
                    os.dup2(w_fd, 1)
                    tmp_out = io.TextIOWrapper(os.fdopen(os.dup(1), 'wb'))
                    sys.stdout = tmp_out
                if err_target is not None:
                    sys.stderr = err_target
                elif err_to_out and out_target is None:
                    sys.stderr = sys.stdout
                if isinstance(stdin_src, int):
                    sys.stdin = io.TextIOWrapper(os.fdopen(os.dup(stdin_src), 'rb'))
                try:
                    rc = self.run_builtin_capture(argv)
                    sys.stdout.flush()
                finally:
                    sys.stdout, sys.stderr, sys.stdin = old_out, old_err, old_in
                    if tmp_out is not None:
                        try:
                            tmp_out.close()
                        except Exception:
                            pass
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
                        stderr=(subprocess.STDOUT
                                if (err_to_out and err_target is None
                                    and stdout_dst is not None)
                                else err_target),
                        preexec_fn=(lambda: os.setpgid(0, 0)) if background else None,
                    )
                    procs.append(p)
                except FileNotFoundError:
                    rc = self.command_not_found(argv[0])
                    statuses.append(rc if isinstance(rc, int) else 127)
                    if w_fd is not None:
                        os.close(w_fd)
                        w_fd = None
                except PermissionError:
                    sys.stderr.write("zeroshell: %s: permission denied\n" % argv[0])
                    statuses.append(126)
                    if w_fd is not None:
                        os.close(w_fd)
                        w_fd = None
                except OSError as e:
                    sys.stderr.write("zeroshell: %s: %s\n" % (argv[0], e))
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
            return argv[1:]           # `command ssh` = the real binary
        if argv and argv[0] == "ssh" and getattr(self, "interactive", True):
            argv = self._zsshify(argv)
        seen = set()
        while argv and argv[0] in self.aliases and argv[0] not in seen:
            seen.add(argv[0])
            expansion = self.aliases[argv[0]].split()
            argv = expansion + argv[1:]
        return argv

    def run_line(self, line, heredocs=None):
        top = not self._psub_active
        if top:
            self._psub_active = True
            self._psub_after = []
            self._psub_tmps = []
        try:
            return self._run_line_inner(line, heredocs)
        except UnboundVariable as e:
            sys.stderr.write("zeroshell: %s: unbound variable\n" % e.name)
            self.last_status = 1
            return 1
        finally:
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

    def _run_line_inner(self, line, heredocs=None):
        if line.strip().startswith('@'):
            return self.run_csh_arith(line.strip())
        line = line.strip()
        if not line or line.startswith('#'):
            return 0
        # one-line function definition typed at the prompt: f() { cmds; }
        if re.match(r'^[A-Za-z_]\w*\s*\(\s*\)\s*\{.*\}\s*(;.*)?$', line):
            self.run_script([line])
            return self.last_status
        # complete one-line compound commands typed at the prompt
        if re.match(r'^(if|for|while)\b', line):
            if self._compound_end(line) is not None:
                self.run_script([line])
                return self.last_status
        elif re.search(r';\s*(if|for|while|case|select)\b',
                       self._mask_quotes(line)):
            # compound command starting mid-line: n=3; while c; do ..; done
            self.run_script([line])
            return self.last_status
        expanded = self.history_expand(line)
        if expanded is None:
            return 1
        line = self.abbr_expand(expanded)
        if self.interactive and line.strip():
            if not (self.options.get('HIST_IGNORE_DUPS') and self.hist_list
                    and self.hist_list[-1] == line.strip()):
                self.hist_list.append(line.strip())

        # csh-style variable set: set var = value
        m = re.match(r'^set\s+([A-Za-z_]\w*)\s+=\s+(.*)$', line)
        if m:
            os.environ[m.group(1)] = self.expand_vars(m.group(2).strip())
            return 0

        # fish-style set: set [-U] var value... | set -e var | set var
        m = re.match(r'^set\s+(-[Ueg]\s+)?([A-Za-z_]\w*)\s*(.*)$', line)
        if m and m.group(3) and not m.group(3).startswith('='):
            flag, name, rest = m.group(1), m.group(2), m.group(3)
            val = self.expand_vars(rest.strip())
            os.environ[name] = val
            if flag and flag.strip() == '-U':
                self.universal[name] = val
                self._save_universal()
            return 0
        m = re.match(r'^set\s+-e\s+([A-Za-z_]\w*)$', line)
        if m:
            os.environ.pop(m.group(1), None)
            self.universal.pop(m.group(1), None)
            self._save_universal()
            return 0
        m = re.match(r'^set\s+(-[Ueg]\s+)?([A-Za-z_]\w*)\s*$', line)
        if m and ' ' in line.strip():
            name = m.group(2)
            print('%s=%s' % (name, os.environ.get(name, '')))
            return 0

        # bash arithmetic command: (( expr )) - rewrite as a builtin call so
        # it works mid-chain too: (( x > 1 )) && echo big
        line = re.sub(r'(?<!\$)\(\((.+?)\)\)', r"__arith__ '\1'", line)

        # one-line function definition: name() { ... }
        m = re.match(r'^([A-Za-z_]\w*)\s*\(\s*\)\s*\{(.*)\}$', line, re.S)
        if m:
            body = m.group(2).strip().rstrip(';')
            self.functions[m.group(1)] = [body] if body else []
            return 0

        tokens = lex(line)
        seqs = self.parse_line(tokens)
        heredoc_tmps = []
        status = self.last_status
        for entry in seqs:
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
                    content = redirs.pop('herestring') + '\n'
                    fd, path = tempfile.mkstemp(prefix='zeroshell-herestr-')
                    with os.fdopen(fd, 'w') as f:
                        f.write(content)
                    redirs['in'] = path
                    heredoc_tmps.append(path)
            status = self.run_pipeline(pipeline, background)
            self.last_status = status
            if self.set_flags.get('x'):
                sys.stderr.write('+ [%d] %s\n' % (status, line))
        for p in heredoc_tmps:
            try:
                os.unlink(p)
            except OSError:
                pass
        self.last_status = status
        return status

    # ----- script execution with blocks --------------------------------

    def run_script(self, lines):
        # tolerate pasted input: an entry may hold several physical lines
        lines = [s for l in lines for s in str(l).split('\n')]
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            i += 1
            if not line or line.startswith('#'):
                continue

            # compound command starting mid-line: n=3; while c; do ..; done
            if not re.match(r'^(if|for|while|case|select)\b', line):
                masked = self._mask_quotes(line)
                mm = re.search(r';\s*(if|for|while|case|select)\b', masked)
                if mm:
                    self.run_line(line[:mm.start()])
                    lines.insert(i, line[mm.start() + 1:].strip())
                    continue
            else:
                # trailing commands after a complete compound: if ..; fi; echo x
                end = self._compound_end(line)
                if end is not None and line[end:].strip():
                    lines.insert(i, line[end:].strip())
                    line = line[:end].strip()

            # one-line function definition: name() { cmds; }  (; tail ok)
            m = re.match(r'^([A-Za-z_]\w*)\s*\(\s*\)\s*\{(.*)\}\s*;\s*(.+)$',
                         line)
            if m:
                self.functions[m.group(1)] = [m.group(2).strip()]
                lines.insert(i, m.group(3).strip())
                continue
            m = re.match(r'^([A-Za-z_]\w*)\s*\(\s*\)\s*\{(.*)\}\s*$', line)
            if m and m.group(2).strip():
                self.functions[m.group(1)] = [m.group(2).strip()]
                continue

            # multi-line function definition: name() { ... }
            m = re.match(r'^([A-Za-z_]\w*)\s*\(\s*\)\s*(\{)?\s*$', line)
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
                    if l == '}':
                        depth -= 1
                        if depth == 0:
                            break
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
            if re.match(r'^while\s*\(', line):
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
            if re.match(r'^(for|while)\b', line):
                i = self.run_loop(lines, i, line)
                continue
            # here-docs: gather bodies from the following lines
            heredocs = None
            hd = list(re.finditer(r'<<(-?)\s*[\'\"]?(\w+)[\'\"]?', line))
            if hd and '<<<' not in line:
                heredocs = {}
                for m in hd:
                    tag, strip = m.group(2), m.group(1) == '-'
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
            if status != 0:
                self.fire_trap('ERR')
                if self.set_flags.get('e'):
                    self.stop_script = True
            if not self.running or getattr(self, 'stop_script', False):
                break

    def run_case(self, lines, i, header):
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
            if l == 'esac':
                depth -= 1
                if depth == 0:
                    if patterns is not None:
                        entries.append((patterns, body))
                    break
                body.append(lines[i - 1])
                continue
            pm = re.match(r'^\(?([^)]+)\)\s*(.*)$', l)
            if pm and patterns is None:
                patterns = [p.strip() for p in pm.group(1).split('|')]
                rest = pm.group(2).strip()
                body = []
                if rest:
                    if rest.endswith(';;'):
                        rest = rest[:-2].strip()
                        if rest:
                            body.append(rest)
                        entries.append((patterns, body))
                        patterns = None
                        body = []
                        continue
                    body.append(rest)
                continue
            if l.endswith(';;'):
                rest = l[:-2].strip()
                if rest:
                    body.append(lines[i - 1][:-2])
                if patterns is not None:
                    entries.append((patterns, body))
                patterns = None
                body = []
                continue
            body.append(lines[i - 1])
        for pats, b in entries:
            if any(fnmatch.fnmatch(word, p) for p in pats):
                self.run_script(b)
                break
        return i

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

    def run_if(self, lines, i, header):
        one = self._parse_oneline_if(header)
        if one is not None:
            for c, b in one:
                if c is None:
                    if b:
                        self.run_script(b)
                    return i
                self.run_line(c)
                if self.last_status == 0:
                    if b:
                        self.run_script(b)
                    return i
            return i
        cond = re.sub(r'^if\s+', '', header)
        cond = re.sub(r';?\s*then\s*$', '', cond)
        branches = []   # list of (cond or None, body)
        body = []
        depth = 1
        cur_cond = cond
        while i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(r'^if\b', l):
                depth += 1
                body.append(lines[i - 1])
                continue
            if l == 'then' or l == 'do':
                continue
            if l == 'fi':
                depth -= 1
                if depth == 0:
                    branches.append((cur_cond, body))
                    break
                body.append(l)
                continue
            if depth == 1 and (l.startswith('elif ') or l == 'else'):
                branches.append((cur_cond, body))
                if l == 'else':
                    cur_cond = None
                else:
                    c = re.sub(r'^elif\s+', '', l)
                    c = re.sub(r';?\s*then\s*$', '', c)
                    cur_cond = c
                body = []
                continue
            body.append(lines[i - 1])
        for c, b in branches:
            if c is None:
                self.run_script(b)
                return i
            self.run_line(c)
            if self.last_status == 0:
                self.run_script(b)
                return i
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
        if re.search(r';\s*(for|while|until|select)\b', masked):
            return None   # nested one-liner starting mid-line
        s, masked = s[:dm.start()], masked[:dm.start()]
        do = re.search(r';\s*do\b', masked)
        if not do:
            return None
        head, body = s[:do.start()].strip(), s[do.end():].strip()
        m = re.match(r'^for\s+(\w+)\s+in\s*(.*)$', head)
        if m:
            return ('for', m.group(1), m.group(2).strip(), [body] if body else [])
        m = re.match(r'^while\s+(.+)$', head)
        if m:
            return ('while', None, m.group(1).strip(), [body] if body else [])
        return None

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
        depth = 0
        for m in tok.finditer(masked):
            if m.group(1):
                depth -= 1
                if depth == 0:
                    return m.end()
            else:
                depth += 1
        return None

    def run_loop(self, lines, i, header):
        one = self._parse_oneline_loop(header)
        if one is not None:
            kind, var, src, body = one
            if kind == 'for':
                words = [w[1] for w in lex(src) if w[0] == 'word']
                values = self.expand_argv(words)
                for v in values:
                    os.environ[var] = v
                    try:
                        self.run_script(body)
                    except BreakLoop:
                        break
                    except ContinueLoop:
                        pass
                    if not self.running:
                        break
            else:
                guard = 0
                body_st = 0
                while self.running and guard < 100000:
                    self.run_line(src)
                    if self.last_status != 0:
                        break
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
                # bash: while exits with the body's last status, 0 if never run
                self.last_status = body_st if guard else 0
            return i
        is_for = re.match(r'^for\b', header)
        if is_for:
            m = re.match(r'for\s+(\w+)\s+in\s+(.*?);?\s*(do)?$', header)
            if not m:
                sys.stderr.write("zeroshell: bad for syntax\n")
                return i
            var, items = m.group(1), m.group(2)
            cond = None
        else:
            cond = re.sub(r'^while\s+', '', header)
            cond = re.sub(r';?\s*do\s*$', '', cond)
            var = items = None
        body = []
        depth = 1
        while i < len(lines):
            l = lines[i].strip()
            i += 1
            if re.match(r'^(for|while)\b', l):
                depth += 1
            if l == 'do' or l == 'then':
                continue
            if l == 'done':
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
                self.run_line(cond)
                if self.last_status != 0:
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
        elif op == 'split' and len(args) >= 2:
            for a in args[1:]:
                out.extend(a.split(args[0]))
        elif op == 'repeat':
            n = 1
            if args[:1] == ['-n'] and len(args) >= 3:
                n = int(args[1])
                args = args[2:]
            out = [a * n for a in args]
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
            n = self.arith_eval(self.expand_vars(expr))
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
            self.run_line(cond)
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
        if len(argv) >= 2 and argv[1] == '-d':
            if len(argv) == 2:
                for n, pth in sorted(self.named_dirs.items()):
                    print('%s=%s' % (n, pth))
                return 0
            for a in argv[2:]:
                if '=' in a:
                    n, pth = a.split('=', 1)
                    self.named_dirs[n] = pth
            return 0
        return 0   # command hashing: accepted, no-op (PATH cache is dynamic)

    def builtin_vared(self, argv):
        if len(argv) < 2:
            sys.stderr.write('usage: vared NAME\n')
            return 1
        name = argv[1]
        cur = os.environ.get(name, '')
        if self.interactive and sys.stdin.isatty():
            try:
                from prompt_toolkit import PromptSession
                val = PromptSession().prompt('vared> ', default=cur)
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
        """csh complete: complete cmd word... (static word list form)."""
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
                          'quoted-insert']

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
        """bindkey: no args lists the active keymap's bindings;
        bindkey SEQ WIDGET binds; bindkey -r SEQ removes;
        bindkey -l lists keymaps; -N NAME [PARENT] creates a keymap;
        -A OLD NEW aliases a keymap; -D NAME deletes one;
        -M MAP selects the active keymap (live); -M MAP SEQ WIDGET or
        -M MAP -r SEQ edits MAP. Applies live to the running prompt."""
        a = argv[1:]
        if not a:
            for disp, (_, wname) in sorted(self.keymaps[self.keymap].items()):
                print('"%s" %s' % (disp, wname))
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
                print('keymap: %s' % km)
                return 0
            return self._bindkey_edit(self.keymaps[km], rest,
                                      live=(km == self.keymap))
        return self._bindkey_edit(self.keymaps[self.keymap], a, live=True)

    def _bindkey_edit(self, mapping, a, live):
        if len(a) == 2 and a[0] == '-r':
            disp = a[1]
            if disp not in mapping:
                sys.stderr.write('zeroshell: bindkey: no such binding: %s\n'
                                 % disp)
                return 1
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
            if live:
                self._apply_bindkey(disp, keys, widget)
            return 0
        sys.stderr.write('usage: bindkey [-l] [-N NAME [PARENT]] '
                         '[-A OLD NEW] [-D NAME] [-M MAP [SEQ WIDGET]] '
                         '[SEQ WIDGET] [-r SEQ]\n')
        return 1

    def run_select(self, lines, i, header):
        """bash select: numbered menu, REPLY + var, loops until break/EOF."""
        m = re.match(r'select\s+(\w+)(\s+in\s+(.*?))?;?\s*(do)?$', header)
        if not m:
            sys.stderr.write('zeroshell: bad select syntax\n')
            return i
        var, items = m.group(1), m.group(3)
        body = []
        depth = 1
        while i < len(lines):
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
        guard = 0
        while self.running and guard < 10000:
            guard += 1
            for idx, v in enumerate(values, 1):
                sys.stderr.write('%d) %s\n' % (idx, v))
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

    def load_rc(self):
        for rc in (SYS_RC, RC_FILE):
            if os.path.isfile(rc):
                try:
                    with open(rc) as f:
                        self.run_script(f.read().splitlines())
                except OSError:
                    pass
        self.load_plugins()
        return 0

    def command_options(self, cmd, sub=None):
        """[(flag, description)] for cmd (or cmd's subcommand), cached in
        memory and on disk (~/.cache/zeroshell/options.json, keyed by the
        resolved binary's mtime so upgrades refresh it)."""
        if not self.options.get('OPTION_COMPLETE', True):
            return []
        subs = [sub] if isinstance(sub, str) else list(sub or [])
        while True:
            topic = "-".join([cmd] + subs)
            if topic in self._opt_cache:
                return self._opt_cache[topic]
            key = self._opt_key(cmd)
            opts = self._disk_opts(topic, key)
            if opts is None:
                opts = command_options(cmd, subs)
                self._store_opts(topic, key, opts)
            self._opt_cache[topic] = opts
            if opts or not subs:
                return opts
            subs = subs[:-1]   # nested path unknown: fall back to its parent

    def command_subcommands(self, cmd, sub=None):
        """[(name, description)] for cmd's subcommands, cached in memory and
        on disk like command_options (keyed by the binary's mtime)."""
        subs = [sub] if isinstance(sub, str) else list(sub or [])
        topic = "sub:" + "-".join([cmd] + subs)
        if topic in self._opt_cache:
            return self._opt_cache[topic]
        key = self._opt_key(cmd)
        opts = self._disk_opts(topic, key)
        if opts is None:
            opts = command_subcommands(cmd, subs)
            self._store_opts(topic, key, opts)
        self._opt_cache[topic] = opts
        return opts


    def register_arg_provider(self, name, matcher, timeout=1.0, ttl=5.0):
        """Plug in a custom argument-value provider. matcher(cmd, subs,
        prev, timeout) returns [(value, description)] or None to pass.
        Results are cached ttl seconds; failures are cached 2s so a slow
        or absent tool never blocks typing."""
        self.arg_providers.append((name, matcher, timeout, ttl))

    def arg_values(self, cmd, subs, prev):
        """Live argument values for the current command position: git
        branches, systemctl units, ssh hosts, users, docker containers...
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
            if vals:
                return vals
        return []

    _ALLOWED_RX = re.compile(r"allowed values?\s*:\s*([^.]+)", re.I)

    def option_arg_values(self, cmd, sub, flag):
        """Enumerated values for an option when its help text declares them
        ('Allowed values: json, table, yaml' as az prints). [] when the
        option takes a free value (paths are completed by the caller)."""
        for f, desc in self.command_options(cmd, sub):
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
            return "%s:%d" % (os.path.realpath(p), os.stat(p).st_mtime)
        except OSError:
            return "none"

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
        if e and e.get("key") == key:
            return [tuple(x) for x in e.get("opts", [])]
        return None

    def _store_opts(self, topic, key, opts):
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
            flag = os.path.expanduser("~/.config/zterminal/recording.env")
            if not os.path.exists(flag):
                flag = os.path.expanduser(
                    "~/.local/share/zterminal/recording.env")
                if not os.path.exists(flag):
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
       coproc NAME cmd (talk to it: print -p NAME / read -p NAME var),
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
          functions scripts pipes theme prompt colors plugins options
          completion explain danger man zero config vars)
man CMD : the official manual page (man-db, installed with zeroshell)
""".format(ver=VERSION, brand=BRAND)

# v1.11.3: per-topic help, English and Arabic (مساعدة). Topic pages are short;
# the full overview stays what plain `help` / `مساعدة` print.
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
        is_ar = any('\u0600' <= c <= '\u06ff' for c in line)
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
    'cd': """cd [dir] - change directory.  cd - goes back, cd ~ goes home.
pushd DIR / popd / dirs - a directory stack.  setopt AUTO_CD: type a
directory name alone to go there.  named dirs: hash -d n=path, then cd ~n""",
    'alias': """alias name='command' - make a shortcut.   unalias name - remove it.
alias (alone) lists them. aliases expand in interactive shells and scripts.""",
    'abbr': """fish-style abbreviations:  abbr -a gs 'git status'  - typing `gs`
expands as you press space/enter.  abbr -e gs erases, abbr lists.""",
    'history': """history - your past commands.  Ctrl-R - interactive picker: type to
filter, arrows to move, Enter runs, Esc cancels.
csh shortcuts: !! last command, !$ last arg, !^ first arg, !12 by number,
^old^new re-run with a fix.  setopt HIST_IGNORE_DUPS skips repeats.""",
    'jobs': """cmd &  runs in the background.  jobs lists them.  fg %1 / bg %1
bring one forward/back.  Ctrl-Z suspends.  kill %1 stops job 1.""",
    'arrays': """a=(one two three)  - indexed array:  echo ${a[0]} ${a[@]} ${#a[@]}
declare -A m ; m[key]=val  - associative:  echo ${m[key]} ${(k)m}""",
    'glob': """wildcards:  *  ?  [abc]  [!abc]   and brace expansion {a,b,c} {1..10}
shopt -s globstar  makes ** cross directories.
setopt EXTENDED_GLOB:  ^pat (not), pat1~pat2 (exclude), x# (repeat),
(ab)## (group repeat), qualifiers like *(Lk+1) *(m-1)""",
    'functions': """greet() { echo "hi $1"; }   or   function greet { ... }
call: greet zeyad.   local x=1 keeps a variable inside the function.""",
    'scripts': """zeroshell script.zsh runs a file;  zeroshell -c 'cmd' runs a line.
source file.zsh  (or  . file.zsh) loads it into THIS shell.
set -e -u -x -o pipefail for strict scripts; getopts parses flags; trap
catches signals; select builds menus; coproc talks to a child process.""",
    'pipes': """a | b  sends output of a to b.   a |& b  pipes stderr too.
> file  >> file (append)  2> err.txt  &> all.txt  < in.txt
<<< "text" feeds a string;  <<EOF a here-doc;  <(cmd) a command as a file.""",
    'redirects': """> file writes, >> appends, < reads, 2> errors, &> everything,
2>&1 merges errors into output.  <<< here-string, <<EOF here-doc,
<(cmd) and >(cmd) process substitution.""",
    'theme': """theme default | classic | fish | minimal - prompt styles, saved
to ~/.zeroshell/config for your next sessions.""",
    'prompt': """the symbol (default ») is green when the last command succeeded,
red when it failed. change it:  prompt symbol ❯  (or any ASCII char).
inside a git repo the branch shows in the prompt.""",
    'colors': """color list  - every colorable item.  color set <item> <name|0-255|#hex>
color reset  - back to defaults.  items include prompt.user, prompt.symbol,
ls.dir, ls.exec, ls.ext.EXT ...""",
    'plugins': """plugin list | enable NAME | disable NAME | install FILE | remove NAME
a plugin is a .zsh file with header comments:
  # name: my plugin   # description: what it does   # version: 1.0
dirs: ~/.zeroshell/plugins (yours) + /usr/lib/zeroshell/plugins (bundled).""",
    'options': """setopt AUTO_CD | CORRECT | HIST_IGNORE_DUPS | EXTENDED_GLOB |
DANGER_CONFIRM ... ; unsetopt NAME turns one off.
shopt -s/-u extglob globstar nullglob dotglob nocaseglob (bash spellings).""",
    'completion': """Tab completes commands, builtins, aliases, functions and paths.
fish-style autosuggestions from your history appear as you type -
accept with the right arrow or End.
compdef / complete / uncomplete - custom completion rules.
Type - or -- after any command and its options appear as you type,
with short descriptions, pulled live from its man page (or --help
output when there is no man page) and cached in
~/.cache/zeroshell/options.json. Subcommands work too:
git commit - shows commit's options. Off with: unsetopt OPTION_COMPLETE
zle - line editor info (display-only in zeroshell).""",
    'explain': """explain ls -l   - explains a command, its flags and its
subcommands in Egyptian Arabic (default).   explain -e git push  - English.
unwraps sudo, splits pipelines, audits flags per command.""",
    'danger': """the guard asks for an explicit yes before dangerous commands:
rm -rf on critical paths, mkfs, dd to a disk, fork bombs, recursive
chmod/chown on /, shred/wipefs, curl|sh pipes.  unsetopt DANGER_CONFIRM
turns it off (setopt DANGER_CONFIRM turns it back on).""",
    'man': """man CMD  - the official manual page (from man-db, installed as a
zeroshell dependency).  help is the short tour; man is the full reference.""",
    'zero': """zero FILE  - the built-in editor: nano-easy by default, vim power
underneath. creates the file if it is missing.
Ctrl-O save, Ctrl-X quit, Ctrl-F find, Alt- bindings for the power keys;
:commands (:w :q :set number ...) ;  zero --vim for modal vim mode.""",
    'config': """~/.zeroshellrc  - your startup file.  /etc/zeroshell/zeroshellrc -
system-wide.  ~/.zeroshell/config - the saved prompt symbol/theme.
the shell itself is one readable file: /usr/lib/zeroshell/zeroshell.py""",
    'vars': """export X=1 ; unset X ; echo $X ${X:-default} $((1+2)) $(cmd)
csh style: set x = 1 / setenv X 1 / unsetenv X
fish style: set x val ; set -U x val (universal, shared by all sessions)""",
    'test': """test EXPR, [ EXPR ], [[ EXPR ]] - conditions for if/while.
[[ ]] adds pattern matching (== glob) and && || inside.  let 'x=1+2' math.
true / false - exit statuses 0 / 1 for scripts.""",
    'string': """fish-style text tools: string split SEP / join SEP / upper / lower /
length / replace OLD NEW / trim / repeat N.  example:
echo a,b,c | string split ,""",
    'exit': """exit / quit - leave the shell.  clear - wipe the screen.
exit N sets the status the shell exits with.""",
}

# v1.11.4: which help topic each builtin's --help / -h maps to.  Builtins not
# listed keep their literal behavior (echo, print, set, test family except
# via this table, true, false, let) so scripts never change meaning.
BUILTIN_HELP_TOPIC = {
    'cd': 'cd', 'pushd': 'cd', 'popd': 'cd', 'dirs': 'cd', 'pwd': 'cd',
    'hash': 'cd',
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
اختصارات بتتفك وأنت بتكتب بالمسافة أو إنتر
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
    'المجلدات': """التنقل بين المجلدات، والرجوع لآخر مكان، والبيت:
cd dir  /  cd -  /  cd ~
كومة مجلدات:
pushd dir  /  popd  /  dirs
كتابة اسم المجلد لوحده بتدخله:
setopt AUTO_CD
مجلدات مسماة: عرّف الاسم وبعدين استخدمه
hash -d n=path  ;  cd ~n""",
    'الاختصارات': """اختصار ثابت بيتبدل بالأمر كله:
alias gs='git status'  ;  unalias gs
اختصار فيش بيتفك وأنت بتكتب بالمسافة أو إنتر:
abbr -a gs 'git status'  ;  abbr -e gs""",
    'السجل': """كل أوامرك القديمة:
history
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
set -e -u -x -o pipefail  ;  getopts  ;  trap  ;  select  ;  coproc""",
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
set x = 1  /  setenv X 1  /  set x val  /  set -U x val""",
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
# zeroshell - Develop By Zeyad Hossam

# zsh-style options
setopt AUTO_CD
setopt CORRECT

# prompt theme: default | classic | fish | minimal
theme default

# aliases (bash/csh style)
alias ll='ls -alF'
alias la='ls -A'
alias ..='cd ..'
alias ...='cd ../..'

# abbreviations (fish style): type 'gs' + space -> 'git status'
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
        print("(prompt_toolkit not installed - basic mode. Install: python3-prompt-toolkit)")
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
                        yield Completion(c, start_position=-len(word))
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
                                display=_desc_display(w, "value"),
                                display_meta="value")
                    if vals:
                        return
                else:
                    if subs:
                        vals = shell.arg_values(base, subs, prev)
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
                                                 '$' + k, "variable"),
                                             display_meta="variable")
                    return
                vals = shell.arg_values(base, subs, prev)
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
        return HTML(' zeroshell %s | <b>%s</b> ' % (VERSION, BRAND))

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
            return HTML('%s %s%s <b>$</b> ' % (uh, path, git))
        if t == 'fish':
            return HTML('<style fg="%s">%s</style> %s%s <style fg="%s">></style>'
                        '<style fg="%s">~</style><style fg="%s">></style> '
                        % (pu, user, path, git, color_to_pt(c['prompt.symbol.error']),
                           ps, color_to_pt(c['prompt.path'])))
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

        def _osc52_copy(text):
            """Best-effort clipboard: OSC 52 to the terminal plus the app
            clipboard so Ctrl+Y paste inside the line editor has it too."""
            try:
                import base64 as _b64
                sys.stdout.write('\x1b]52;c;%s\x07'
                                 % _b64.b64encode(
                                     text.encode('utf-8')).decode('ascii'))
                sys.stdout.flush()
            except Exception:
                pass
            try:
                from prompt_toolkit.application import get_app as _ga
                _ga().clipboard.set_data(_ZSClipData(text))
            except Exception:
                pass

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
            """Ctrl+Shift+C with an active line-editor selection: copy it."""
            b = event.current_buffer
            try:
                _osc52_copy(b.copy_selection().text)
            except Exception:
                pass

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
        st["suppress"] = None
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
        if want is None or cs is None or not cs.completions:
            return
        _go(buff, want)

    @kb.add('tab')
    def _tab_step(event):
        buff = event.current_buffer
        st = shell._tab_state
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
            if sug is not None and sug.text:
                buff.insert_text(sug.text)
                buff.complete_state = None
                st["text"] = buff.text
                st["sel_text"] = buff.text
                cands = _zapplied(st["prefix"])
                st["sel_idx"] = cands.index(buff.text) if buff.text in cands else None
                return
            if _zcands(buff):
                buff.start_completion(select_first=True)
                st["text"] = buff.text
                st["pending"] = 0
                return
            buff.insert_text('\t')
            st["text"] = buff.text
            return
        # second Tab: enter the list and move to the NEXT candidate after the
        # one the first Tab produced (first candidate if it was not one)
        if st.get("prefix") is not None:
            cands = _zapplied(st["prefix"])
            cur = cands.index(buff.text) if buff.text in cands else -1
            target = min(max(len(cands) - 1, 0), cur + 1)
            buff.text = st["prefix"]
            buff.cursor_position = len(st["prefix"])
            buff.start_completion(select_first=False)
            st["pending"] = target
            st["list_from_tab"] = True
            st["sel_text"] = None
            st["text"] = buff.text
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
    try:
        _stdin_reader = session.app.input.stdin_reader
        _orig_stdin_read = _stdin_reader.read
        def _read_one_byte(count=1024, _orig=_orig_stdin_read):
            return _orig(1)
        _stdin_reader.read = _read_one_byte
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
        return bool(
            (re.search(r'(^|;)\s*(for|while|until|select)\b', masked)
             and re.search(r';\s*do\s*$', masked))
            or (re.search(r'(^|;)\s*if\b', masked)
                and re.search(r';\s*then\s*$', masked))
            or (re.search(r'(^|;)\s*case\b', masked)
                and re.search(r'\bin\s*$', masked))
            or re.match(r'^(foreach\b|while\s*\(|switch\b|function\s+\w+$)', s))

    def _block_end(s):
        return bool(re.match(r'^(done|fi|esac|end|endsw)\s*$', s.strip()))

    block_buf = []
    block_depth = 0
    while shell.running:
        try:
            _osc7()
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
            shell.zr_hook_log("\n".join(block_buf))
            block_buf = []
            continue
        if _block_start(line):
            block_buf = [line]
            block_depth = 1
            continue
        # pasted multi-line input that does not start a block
        if '\n' in line:
            shell.run_script(line.split('\n'))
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
                        l = input('> ')
                    except (EOFError, KeyboardInterrupt):
                        print()
                        break
                    if l.strip() == tag:
                        break
                    l = l.lstrip('\t') if strip else l
                    body.append(l if quoted else shell.expand_text(l))
                heredocs[tag] = '\n'.join(body) + '\n'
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
            shell.run_line(line, heredocs)
        except KeyboardInterrupt:
            print()
            shell.last_status = 130
        shell.zr_hook_log(line)
    shell.fire_trap('EXIT')


def basic_loop(shell):
    while shell.running:
        try:
            line = input('zeroshell$ ')
        except (KeyboardInterrupt, EOFError):
            print()
            break
        shell.run_line(line)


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
        rc = getattr(sh, 'exit_status', None)
        if rc is None:
            rc = sh.last_status
        sh.fire_trap('EXIT')
        return rc
    if args and not args[0].startswith('-'):
        path = args[0]
        sh = ZeroShell()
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
        rc = getattr(sh, 'exit_status', None)
        return sh.last_status if rc is None else rc
    interactive_main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
