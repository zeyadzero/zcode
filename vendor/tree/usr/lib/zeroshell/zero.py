#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
zero 1.2.0 - Developed by Eng. Zeyad Hossam
A text editor inside zeroshell: nano-easy by default, vim-power on demand.

  nano side : non-modal, Ctrl shortcuts, on-screen shortcut bar, easy
              navigation, line/region selection and cut/paste
  vim side  : :commands (:w :q :wq :bn :split :vsplit :%s/a/b/g ...),
              search/replace, undo/redo, line numbers, syntax highlight,
              multiple buffers and splits

Run: zero file.py   (or just `zero`)
"""

import sys as _zsys; _zsys.dont_write_bytecode = True  # never leave stale bytecode behind
import curses
import curses.ascii
import os
import re
import sys
import textwrap

VERSION = "2.6.0"
BRAND = "Developed by Eng. Zeyad Hossam"

COLOR_FILE = os.path.expanduser("~/.zeroshell/colors")

_NAMED_CURSES = {'black': 0, 'red': 1, 'green': 2, 'yellow': 3, 'blue': 4,
                 'magenta': 5, 'cyan': 6, 'white': 7, 'brightblack': 8,
                 'brightred': 9, 'brightgreen': 10, 'brightyellow': 11,
                 'brightblue': 12, 'brightmagenta': 13, 'brightcyan': 14,
                 'brightwhite': 15}


def spec_to_curses(spec):
    """color spec -> curses color number (nearest xterm-256 for #hex)."""
    spec = spec.strip().lower()
    if spec in _NAMED_CURSES:
        return _NAMED_CURSES[spec]
    if re.fullmatch(r'\d{1,3}', spec) and int(spec) <= 255:
        return int(spec)
    m = re.fullmatch(r'#([0-9a-f]{6})', spec)
    if m:
        h = m.group(1)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        # nearest of the 6x6x6 cube + grayscale ramp
        def cube(v):
            return 0 if v < 48 else min(5, (v - 55 + 20) // 40)
        ci = 16 + 36 * cube(r) + 6 * cube(g) + cube(b)
        cr, cg, cb = (0 if cube(r) == 0 else 55 + 40 * cube(r)), \
            (0 if cube(g) == 0 else 55 + 40 * cube(g)), \
            (0 if cube(b) == 0 else 55 + 40 * cube(b))
        gray_i = 232 + min(23, max(0, (r + g + b) // 3 - 8) // 10)
        gv = 8 + (gray_i - 232) * 10
        dc = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        dg = (r - gv) ** 2 + (g - gv) ** 2 + (b - gv) ** 2
        return gray_i if dg < dc else ci
    return 7


def editor_colors():
    """editor.* colors from the shared zeroshell colors file."""
    cols = {'editor.keyword': 'cyan', 'editor.string': 'green',
            'editor.comment': 'blue', 'editor.number': 'yellow'}
    try:
        with open(COLOR_FILE) as f:
            for line in f:
                parts = line.split(None, 1)
                if len(parts) == 2 and parts[0] in cols:
                    cols[parts[0]] = parts[1].strip()
    except OSError:
        pass
    return {k: spec_to_curses(v) for k, v in cols.items()}

KEYWORDS = {
    '.py': ('def class import from return if elif else for while try except '
            'finally with as lambda pass break continue raise yield global '
            'nonlocal assert del is in not and or True False None self').split(),
    '.sh': ('if then else elif fi for while do done case esac function in '
            'echo exit return local export source alias set unset shift read').split(),
    '.bash': ('if then else elif fi for while do done case esac function in '
              'echo exit return local export source alias set unset shift read').split(),
    '.zsh': ('if then else elif fi for while do done case esac function in '
             'echo exit return local export source alias set unset shift read '
             'setopt unsetopt abbr plugin theme').split(),
    '.js': ('function var let const return if else for while do switch case '
            'default break continue new delete typeof instanceof class extends '
            'import export from async await try catch finally throw this').split(),
    '.ts': ('function var let const return if else for while do switch case '
            'default break continue new delete typeof instanceof class extends '
            'import export from async await try catch finally throw this '
            'interface type enum namespace implements readonly declare '
            'abstract public private protected string number boolean any').split(),
    '.c': ('int char float double void if else for while do switch case '
           'default break continue return struct typedef enum static const '
           'unsigned signed long short sizeof include define').split(),
    '.cpp': ('int char float double void if else for while do switch case '
             'default break continue return struct typedef enum static const '
             'class namespace template public private protected new delete '
             'this using include define virtual override').split(),
    '.java': ('int char float double void boolean if else for while do switch '
              'case default break continue return class interface extends '
              'implements public private protected static final new this '
              'import package try catch finally throw throws').split(),
    '.go': ('break case chan const continue default defer else fallthrough '
            'for func go goto if import interface map package range return '
            'select struct switch type var').split(),
    '.rs': ('as break const continue crate else enum extern false fn for if '
            'impl in let loop match mod move mut pub ref return self Self '
            'static struct super trait true type unsafe use where while '
            'async await dyn').split(),
    '.rb': ('alias and begin break case class def defined do else elsif end '
            'ensure false for if in module next nil not or redo rescue retry '
            'return self super then true undef unless until when while yield '
            'require attr_accessor attr_reader attr_writer puts').split(),
    '.pl': ('my our sub use strict warnings if elsif else unless while for '
            'foreach given when default return last next redo goto package '
            'print say chomp die warn').split(),
    '.yaml': 'true false null yes no on off'.split(),
    '.yml': 'true false null yes no on off'.split(),
    '.json': 'true false null'.split(),
    '.sql': ('select insert update delete from where join left right inner '
             'outer on group by order having limit offset create table drop '
             'alter add column primary key foreign references unique index '
             'view database values set into as and or not null is in like '
             'between union distinct case when then else end').split(),
    '.html': ('html head body div span p a img link script style meta title '
              'h1 h2 h3 h4 ul ol li table tr td th form input button nav '
              'section article header footer main br hr').split(),
    '.htm': ('html head body div span p a img link script style meta title '
             'h1 h2 h3 h4 ul ol li table tr td th form input button nav '
             'section article header footer main br hr').split(),
    '.xml': 'xml version encoding doctype'.split(),
    '.css': ('color background margin padding border font display position '
             'flex grid width height top left right bottom content hover '
             'active media import keyframes animation transition').split(),
    '.toml': 'true false'.split(),
    '.dockerfile': ('FROM RUN CMD ENTRYPOINT COPY ADD WORKDIR EXPOSE ENV ARG '
                    'LABEL USER VOLUME HEALTHCHECK ONBUILD SHELL STOPSIGNAL AS '
                    'from run cmd entrypoint copy add workdir expose env arg '
                    'label user volume healthcheck onbuild shell stopsignal '
                    'as').split(),
    '.mk': ('ifeq endif ifdef ifndef include export PHONY all clean install '
            'CC CFLAGS LDFLAGS').split(),
    '.cmake': ('cmake_minimum_required project add_executable add_library set '
               'if endif foreach endforeach find_package '
               'target_link_libraries target_include_directories '
               'include_directories message CMAKE_MINIMUM_REQUIRED PROJECT '
               'ADD_EXECUTABLE ADD_LIBRARY SET IF ENDIF FOREACH ENDFOREACH '
               'FIND_PACKAGE TARGET_LINK_LIBRARIES MESSAGE').split(),
}
HASH_COMMENT = {'.py', '.sh', '.bash', '.zsh', '.rb', '.pl', '.yaml', '.yml',
                '.conf', '.toml', '.mk', '.dockerfile', '.cmake', '.ini',
                '.cfg'}
SLASH_COMMENT = {'.js', '.c', '.cpp', '.java', '.go', '.rs', '.ts', '.cs'}
EXTRA_PATTERNS = {
    '.md': [(re.compile(r'^\s{0,3}#{1,6}\s.*'), 1)],
    '.yaml': [(re.compile(r'^\s*[\w.\-]+(?=\s*:)'), 1)],
    '.yml': [(re.compile(r'^\s*[\w.\-]+(?=\s*:)'), 1)],
    '.toml': [(re.compile(r'^\s*\[.*\]\s*$'), 1),
              (re.compile(r'^\s*[\w.\-]+(?=\s*=)'), 1)],
    '.ini': [(re.compile(r'^\s*\[.*\]'), 1)],
    '.cfg': [(re.compile(r'^\s*\[.*\]'), 1)],
    '.conf': [(re.compile(r'^\s*[\w.\-]+(?=\s*=)'), 1)],
}
SPECIAL_NAMES = {
    'dockerfile': '.dockerfile', 'containerfile': '.dockerfile',
    'makefile': '.mk', 'gnumakefile': '.mk', 'cmakelists.txt': '.cmake',
    '.bashrc': '.sh', '.bash_profile': '.sh', '.profile': '.sh',
    '.zshrc': '.zsh', '.zshenv': '.zsh', '.zeroshellrc': '.zsh',
    'gemfile': '.rb', 'vagrantfile': '.rb', 'rakefile': '.rb',
}


def lang_of(filename):
    """Language key for a buffer: special filenames first, then extension."""
    base = os.path.basename(filename or '').lower()
    if base in SPECIAL_NAMES:
        return SPECIAL_NAMES[base]
    return os.path.splitext(base)[1].lower()


PY_BUILTINS = ('print', 'len', 'range', 'str', 'int', 'float', 'list',
               'dict', 'set', 'tuple', 'open', 'enumerate', 'zip', 'sorted',
               'sum', 'min', 'max', 'abs', 'input', 'type', 'isinstance',
               'super', 'repr', 'format', 'round', 'map', 'filter', 'any',
               'all', 'getattr', 'setattr', 'hasattr', 'Exception', 'ValueError')


class Buffer:
    def __init__(self, filename=None, lines=None):
        self.filename = filename
        self.lines = lines if lines is not None else ['']
        self.cx = 0
        self.cy = 0
        self.top = 0
        self.left = 0
        self.modified = False
        self.undo_stack = []
        self.redo_stack = []
        self.mark = None          # (y, x) selection anchor
        self.folds = []           # 2.2: [start, end] inclusive; start+1..end hidden
        self.title = None         # 2.2: display name for scratch buffers

    def name(self):
        if self.title:
            return self.title
        return self.filename if self.filename else '[new]'

    def snapshot(self):
        if getattr(self, '_suppress_snapshot', False):
            return
        if len(self.undo_stack) > 200:
            self.undo_stack.pop(0)
        self.undo_stack.append((list(self.lines), self.cx, self.cy))
        self.redo_stack = []

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append((list(self.lines), self.cx, self.cy))
        self.lines, self.cx, self.cy = self.undo_stack.pop()
        self.modified = True
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append((list(self.lines), self.cx, self.cy))
        self.lines, self.cx, self.cy = self.redo_stack.pop()
        self.modified = True
        return True

    def selection(self):
        """Returns (y1, x1, y2, x2) ordered, or None."""
        if self.mark is None:
            return None
        (y1, x1), (y2, x2) = self.mark, (self.cy, self.cx)
        if (y2, x2) < (y1, x1):
            y1, x1, y2, x2 = y2, x2, y1, x1
        return y1, x1, y2, x2


class Window:
    def __init__(self, buf_index):
        self.buf_index = buf_index


class Split:
    """2.4: a layout split with an adjustable ratio (was a plain 50/50 tuple)."""
    def __init__(self, orient, a, b, ratio=0.5):
        self.orient = orient  # 'h' = stacked (a over b), 'v' = side by side
        self.a = a
        self.b = b
        self.ratio = ratio    # share of height ('h') or width ('v') for a


class ZeroEditor:
    def __init__(self, stdscr, files, vimode=False):
        self.scr = stdscr
        self.buffers = []
        self.clipboard = ''
        self._mouse_drag = False
        self.message = ''
        self.last_search = ''
        self.last_search_dir = True
        self.show_numbers = True
        self.show_syntax = True
        self.running = True
        # layout: binary tree. leaf = Window; split = ('h'|'v', a, b)
        for f in files or []:
            self.open_buffer(f)
        if not self.buffers:
            self.buffers.append(Buffer())
        self.layout = Window(0)
        self.active = self.layout
        self.status_h = 1
        self.bar_h = 2
        # 2.1: registers, macros, marks, jump list
        self.registers = {}          # 'a'..'z','+' -> text ('' register = self.clipboard)
        self.current_register = None
        self.macros = {}             # reg -> [keys]
        self.macro_rec = None        # register name while recording
        self.macro_buf = []
        self.last_macro = None
        self.replay_queue = []
        self._replay_depth = 0
        self.marks = {}              # letter -> (buf_index, cy, cx)
        self.jumps = []              # [(buf_index, cy, cx)]
        self.jump_pos = -1
        # 2.1 editing aids
        self.autoindent = True
        self.autopair = True
        # 2.7: live completion - the popup opens while typing and the first
        # candidate is also shown inline as a grey ghost
        self.ac = None
        self.ac_auto = True
        # 2.2: tabs, soft wrap, folds, list mode, relative numbers
        self.tabs = [[self.layout, self.active]]
        self.tab_index = 0
        self.wrap = False
        self.list_mode = False
        self.relativenumber = False
        self._last_ww = 76        # text width of the active window (set by render)
        # 2.3: optional vim mode
        self.vimode = vimode
        self.mode = 'normal' if vimode else 'insert'  # insert|normal|visual|vline|vblock
        self.vim_pending = ''     # second-key wait: g f F t T r i a ^W
        self.vim_count = ''
        self.vim_op = None        # pending operator d c y > <
        self._yank_linewise = False
        # 2.4: visual block, keymaps, rc/session state
        self._yank_blockwise = False
        self._vblock_change = None  # (y1, y2, x1, tail_len) while inserting
        self.keymaps = {}           # ctrl/alt key -> :command (from ~/.zerorc)
        self.vim_maps = {}          # normal-mode letter -> :command
        self.load_zerorc()

    # ---------- 2.4: ~/.zerorc config ----------

    def load_zerorc(self):
        path = os.path.expanduser('~/.zerorc')
        if os.path.exists(path):
            self.source_rc(path)

    def source_rc(self, path):
        """Run a config file: 'set ...', 'map KEY :cmd', any other :command."""
        loaded = 0
        try:
            f = open(path, 'r', errors='replace')
        except OSError as e:
            self.message = 'rc: cannot read %s: %s' % (path, e)
            return False
        with f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith('#') or line.startswith('"'):
                    continue
                if line.startswith('map '):
                    if self._rc_map(line[4:]):
                        loaded += 1
                    continue
                if line.startswith(':'):
                    line = line[1:]
                self.run_command(line)
                loaded += 1
        self.message = 'rc: %d line(s) from %s' % (loaded, path)
        return True

    def _rc_map(self, spec):
        """map KEY COMMAND - KEY is ^X (ctrl), M-x/A-x (alt) or a letter
        (vim normal mode). COMMAND runs as a :command when the key is hit."""
        parts = spec.split(None, 1)
        if len(parts) != 2:
            return False
        tok, cmdline = parts
        if tok.startswith('^') and len(tok) == 2:
            self.keymaps[ord(tok[1].upper()) & 0x1F] = cmdline
        elif (tok.startswith(('M-', 'A-')) and len(tok) == 3):
            self.keymaps[(27, ord(tok[2]))] = cmdline
        elif len(tok) == 1:
            self.vim_maps[tok] = cmdline
        else:
            return False
        return True

    # ---------- 2.4: sessions ----------

    def _node_json(self, node):
        if isinstance(node, Window):
            return {'win': node.buf_index}
        return {'split': node.orient, 'ratio': node.ratio,
                'a': self._node_json(node.a), 'b': self._node_json(node.b)}

    def mksession(self, path=None):
        import json
        path = path or os.path.abspath('Session.zero')
        self.tabs[self.tab_index] = [self.layout, self.active]
        data = {
            'zero_session': 1,
            'buffers': [os.path.abspath(b.filename) if b.filename else None
                        for b in self.buffers],
            'cursors': [[b.cy, b.cx] for b in self.buffers],
            'tabs': [self._node_json(lay) for lay, _a in self.tabs],
            'active': [self.all_windows(lay).index(a)
                       for lay, a in self.tabs],
            'tab_index': self.tab_index,
        }
        try:
            with open(path, 'w') as f:
                json.dump(data, f, indent=1)
        except OSError as e:
            self.message = 'mksession: cannot write %s: %s' % (path, e)
            return False
        self.message = 'session saved: %s' % path
        return True

    def load_session(self, path):
        import json
        try:
            with open(path, 'r', errors='replace') as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            self.message = 'source: not a session file (%s)' % e
            return False
        if not isinstance(data, dict) or data.get('zero_session') != 1:
            self.message = 'source: not a session file'
            return False
        paths = data.get('buffers', [])
        remap = {}
        skipped = 0
        for old_i, p in enumerate(paths):
            if not p:
                skipped += 1
                continue
            if not os.path.exists(p):
                skipped += 1
                continue
            found = None
            for i, b2 in enumerate(self.buffers):
                if b2.filename and os.path.abspath(b2.filename) == p:
                    found = i
                    break
            remap[old_i] = found if found is not None else self.open_buffer(p)
        for old_i, cur in enumerate(data.get('cursors', [])):
            if old_i in remap:
                b2 = self.buffers[remap[old_i]]
                b2.cy = max(0, min(cur[0], len(b2.lines) - 1))
                b2.cx = max(0, min(cur[1], len(b2.lines[b2.cy])))
        fallback = self.active.buf_index

        def build(j):
            if 'win' in j:
                return Window(remap.get(j['win'], fallback))
            return Split(j.get('split', 'h'), build(j['a']), build(j['b']),
                         max(0.1, min(0.9, j.get('ratio', 0.5))))
        tabs = []
        for j in data.get('tabs') or []:
            lay = build(j)
            tabs.append([lay, self.all_windows(lay)[0]])
        if not tabs:
            self.message = 'source: empty session'
            return False
        act_idx = data.get('active') or []
        for i, a in enumerate(act_idx):
            wins = self.all_windows(tabs[i][0])
            if 0 <= a < len(wins):
                tabs[i][1] = wins[a]
        self.tabs = tabs
        self.tab_index = max(0, min(data.get('tab_index', 0),
                                    len(self.tabs) - 1))
        self.layout, self.active = self.tabs[self.tab_index]
        self._full_redraw()
        msg = 'session restored: %d tab(s), %d buffer(s)' % (
            len(self.tabs), len(remap))
        if skipped:
            msg += ' (%d skipped)' % skipped
        self.message = msg
        return True

    # ---------- 2.4: persistent undo ----------

    def _undo_file(self, b):
        import hashlib
        ap = os.path.abspath(b.filename)
        d = os.path.expanduser('~/.local/state/zero/undo')
        return d, os.path.join(
            d, hashlib.sha256(ap.encode()).hexdigest()[:32] + '.undo')

    def write_undofile(self, b):
        if not b.filename or not (b.undo_stack or b.redo_stack):
            return
        try:
            st = os.stat(b.filename)
        except OSError:
            return
        import pickle
        d, p = self._undo_file(b)
        try:
            os.makedirs(d, exist_ok=True)
            with open(p, 'wb') as f:
                pickle.dump({
                    'path': os.path.abspath(b.filename),
                    'mtime': st.st_mtime, 'size': st.st_size,
                    'undo': b.undo_stack[-100:], 'redo': b.redo_stack[-100:],
                }, f)
        except OSError:
            pass

    def load_undofile(self, b):
        if not b.filename:
            return
        try:
            st = os.stat(b.filename)
        except OSError:
            return
        _d, p = self._undo_file(b)
        import pickle
        try:
            with open(p, 'rb') as f:
                data = pickle.load(f)
        except (OSError, ValueError, EOFError, KeyError):
            return
        if not isinstance(data, dict):
            return
        if (data.get('path') != os.path.abspath(b.filename) or
                data.get('mtime') != st.st_mtime or
                data.get('size') != st.st_size):
            return  # file changed since: old undo history no longer applies
        b.undo_stack = [tuple(s) for s in data.get('undo', [])]
        b.redo_stack = [tuple(s) for s in data.get('redo', [])]

    # ---------- buffers ----------

    def open_buffer(self, path):
        try:
            with open(path, 'r', errors='replace') as f:
                lines = f.read().split('\n')
            if lines and lines[-1] == '':
                lines.pop()
            if not lines:
                lines = ['']
            self.message = 'opened: %s' % path
        except OSError:
            # file does not exist yet: start empty, created on save
            lines = ['']
            self.message = 'new file: %s (created on save)' % path
        buf = Buffer(filename=path, lines=lines)
        self.buffers.append(buf)
        self.load_undofile(buf)
        return len(self.buffers) - 1

    def cur(self):
        return self.buffers[self.active.buf_index]

    def all_windows(self, node=None):
        node = node or self.layout
        if isinstance(node, Window):
            return [node]
        return self.all_windows(node.a) + self.all_windows(node.b)

    def all_windows_everywhere(self):
        wins = []
        for layout, _act in self.tabs:
            wins.extend(self.all_windows(layout))
        return wins

    # ---------- 2.2: folds / wrap / shell helpers ----------

    def _hidden(self, b):
        hidden = set()
        for s, e in b.folds:
            hidden.update(range(s + 1, e + 1))
        return hidden

    def _vis_lines(self, b):
        """Line numbers not hidden inside a fold, in order."""
        if not b.folds:
            return list(range(len(b.lines)))
        hidden = self._hidden(b)
        return [i for i in range(len(b.lines)) if i not in hidden]

    def _seg_count(self, b, li, ww):
        if not self.wrap or ww <= 0:
            return 1
        return max(1, -(-len(b.lines[li]) // ww))  # ceil div

    def _full_redraw(self):
        """Repaint everything next frame (folds/wrap/tabs change line count)."""
        try:
            self.scr.clearok(True)
        except Exception:
            pass

    def _fix_cursor(self, b):
        """Snap the cursor out of folded-away lines and clamp cx."""
        for s, e in b.folds:
            if s < b.cy <= e:
                b.cy = s
                break
        b.cy = max(0, min(b.cy, len(b.lines) - 1))
        b.cx = max(0, min(b.cx, len(b.lines[b.cy])))

    def _syntax_fold_range(self, b):
        """Python syntax fold: smallest def/class block under the cursor (2.6)."""
        if not b.name().endswith('.py'):
            return None
        try:
            import ast
            tree = ast.parse('\n'.join(b.lines))
        except Exception:
            return None
        best = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                y1, y2 = node.lineno - 1, node.end_lineno - 1
                if y1 <= b.cy <= y2 and y2 > y1:
                    if best is None or (y2 - y1) < (best[1] - best[0]):
                        best = (y1, y2)
        return best

    def _all_syntax_folds(self, b):
        """All top-level Python def/class blocks, for close-all (zM)."""
        if not b.name().endswith('.py'):
            return []
        try:
            import ast
            tree = ast.parse('\n'.join(b.lines))
        except Exception:
            return []
        return [[n.lineno - 1, n.end_lineno - 1] for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef)) and n.end_lineno > n.lineno]

    def open_all_folds(self, b):
        self._full_redraw()
        if b.folds:
            b.folds = []
            self.message = 'all folds open'
        else:
            self.message = 'no folds'

    def fold_all(self, b):
        """Close every foldable block: Python top-level defs, else {{{ }}} pairs."""
        self._full_redraw()
        folds = self._all_syntax_folds(b)
        if not folds:
            stack = []
            for i, l in enumerate(b.lines):
                if '{{{' in l:
                    stack.append(i)
                if '}}}' in l and stack:
                    s0 = stack.pop()
                    if i > s0:
                        folds.append([s0, i])
        if folds:
            b.folds = folds
            self._fix_cursor(b)
            self.message = 'folded %d block(s)' % len(folds)
        else:
            self.message = 'nothing to fold'

    def toggle_fold(self, b, key_hint='Alt+z'):
        self._full_redraw()
        sel = b.selection()
        if sel is not None:
            y1, _, y2, _ = sel
            if y2 > y1:
                b.folds.append([y1, y2])
                b.mark = None
                b.cy, b.cx = y1, 0
                self.message = 'folded %d line(s) (%s to open)' % (
                    y2 - y1, key_hint)
                return
        for f in list(b.folds):
            if f[0] <= b.cy <= f[1]:
                b.folds.remove(f)
                self.message = 'unfolded'
                return
        # marker fold {{{ ... }}}
        start = None
        for i in range(b.cy, -1, -1):
            if '{{{' in b.lines[i]:
                start = i
                break
            if '}}}' in b.lines[i]:
                break
        if start is not None:
            for j in range(max(start, b.cy), len(b.lines)):
                if '}}}' in b.lines[j] and j > start:
                    b.folds.append([start, j])
                    b.cy, b.cx = start, 0
                    self.message = 'folded %d line(s) (marker)' % (j - start)
                    return
        # syntax fold (Python def/class under cursor)
        sr = self._syntax_fold_range(b)
        if sr is not None:
            b.folds.append([sr[0], sr[1]])
            b.cy, b.cx = sr[0], 0
            self.message = 'folded %d line(s) (syntax)' % (sr[1] - sr[0])
            return
        # indent fold
        line = b.lines[b.cy]
        if line.strip():
            ind = len(line) - len(line.lstrip())
            j = b.cy + 1
            while j < len(b.lines):
                l = b.lines[j]
                if l.strip() and len(l) - len(l.lstrip()) <= ind:
                    break
                j += 1
            end = j - 1
            while end > b.cy and not b.lines[end].strip():
                end -= 1
            if end > b.cy:
                b.folds.append([b.cy, end])
                b.cx = 0
                self.message = 'folded %d line(s) (indent)' % (end - b.cy)
                return
        self.message = 'nothing to fold here'

    def _match_bracket(self, b):
        """Return (li, ci) of the bracket matching the one at/near the cursor."""
        line = b.lines[b.cy]
        pairs = {'(': ')', '[': ']', '{': '}'}
        ci = None
        if b.cx < len(line) and line[b.cx] in '()[]{}':
            ci = b.cx
        elif 0 < b.cx <= len(line) and line[b.cx - 1] in '()[]{}':
            ci = b.cx - 1
        if ci is None:
            return None
        ch = line[ci]
        if ch in pairs:
            want, step, rng = pairs[ch], 1, range(ci + 1, len(line))
            lines_rng = range(b.cy, len(b.lines))
        else:
            want, step = {')': '(', ']': '[', '}': '{'}[ch], -1
            rng = range(ci - 1, -1, -1)
            lines_rng = range(b.cy, -1, -1)
        depth = 1
        first = True
        for li in lines_rng:
            seg = rng if first else (range(len(b.lines[li])) if step > 0
                                     else range(len(b.lines[li]) - 1, -1, -1))
            for i in seg:
                c = b.lines[li][i]
                if c == ch:
                    depth += 1
                elif c == want:
                    depth -= 1
                    if depth == 0:
                        return (li, i)
            first = False
        return None

    def _run_shell(self, cmd, inp=None):
        """Run a shell command; return stdout text or None (message set)."""
        import subprocess
        try:
            p = subprocess.run(['/bin/bash', '-c', cmd], input=inp,
                               capture_output=True, text=True, timeout=30)
        except Exception as exc:
            self.message = 'shell error: %s' % exc
            return None
        if p.returncode != 0 and not p.stdout:
            err = (p.stderr or 'exit %d' % p.returncode).strip().split('\n')
            self.message = '! failed: %s' % (err[0][:60] if err else '?')
            return None
        return p.stdout

    def shell_out(self, cmd):
        out = self._run_shell(cmd)
        if out is None:
            return
        lines = out.split('\n')
        while lines and lines[-1] == '':
            lines.pop()
        buf = Buffer(lines=lines or ['(no output)'])
        buf.title = '[!%s]' % cmd[:30]
        self.buffers.append(buf)
        self.active.buf_index = len(self.buffers) - 1
        self.message = 'output of !%s (scratch buffer)' % cmd[:40]

    def filter_range(self, b, y1, y2, cmd):
        y1 = max(0, min(y1, len(b.lines) - 1))
        y2 = max(y1, min(y2, len(b.lines) - 1))
        inp = '\n'.join(b.lines[y1:y2 + 1]) + '\n'
        out = self._run_shell(cmd, inp)
        if out is None:
            return
        new = out.split('\n')
        if new and new[-1] == '':
            new.pop()
        b.snapshot()
        b.lines[y1:y2 + 1] = new or ['']
        b.cy, b.cx = y1, 0
        b.modified = True
        self.message = 'filtered %d -> %d line(s) through !%s' % (
            y2 - y1 + 1, len(new), cmd[:30])

    def read_into(self, b, arg):
        if arg.startswith('!'):
            out = self._run_shell(arg[1:].strip())
            if out is None:
                return
            new = out.split('\n')
        else:
            try:
                with open(os.path.expanduser(arg), 'r', errors='replace') as f:
                    new = f.read().split('\n')
            except OSError as exc:
                self.message = 'cannot read %s: %s' % (arg, exc)
                return
        if new and new[-1] == '':
            new.pop()
        if not new:
            self.message = 'nothing read'
            return
        b.snapshot()
        b.lines[b.cy + 1:b.cy + 1] = new
        b.modified = True
        self.message = 'read %d line(s) from %s' % (len(new), arg[:30])

    def format_buffer(self, b):
        ext = lang_of(b.filename or '')
        tool = None
        if ext == '.py':
            tool = 'black -q - 2>/dev/null'
        elif ext in ('.js', '.ts', '.json', '.css', '.html', '.md', '.yml',
                     '.yaml'):
            tool = 'prettier --stdin-filepath x%s 2>/dev/null' % ext
        elif ext in ('.sh', '.bash', '.zsh'):
            tool = 'shfmt 2>/dev/null'
        if tool is None:
            self.message = 'no formatter mapped for %s' % (ext or 'this file')
            return
        import shutil
        if shutil.which(tool.split()[0]) is None:
            self.message = '%s not installed (apt install %s)' % (
                tool.split()[0], tool.split()[0])
            return
        self.filter_range(b, 0, len(b.lines) - 1, tool)

    # ---------- 2.3: vim mode ----------

    def _cls(self, ch):
        if ch.isalnum() or ch == '_':
            return 1
        if ch.isspace():
            return 0
        return 2

    def _word_fwd(self, b):
        y, x = b.cy, b.cx
        line = b.lines[y]
        if x < len(line):
            c = self._cls(line[x])
            if c != 0:
                while x < len(line) and self._cls(line[x]) == c:
                    x += 1
        while True:
            line = b.lines[y]
            while x < len(line) and self._cls(line[x]) == 0:
                x += 1
            if x < len(line):
                break
            if y >= len(b.lines) - 1:
                x = len(line)
                break
            y += 1
            x = 0
        b.cy, b.cx = y, x

    def _word_back(self, b):
        y, x = b.cy, b.cx - 1
        while True:
            line = b.lines[y]
            while x >= 0 and self._cls(line[x]) == 0:
                x -= 1
            if x >= 0:
                c = self._cls(line[x])
                while x > 0 and self._cls(line[x - 1]) == c:
                    x -= 1
                break
            if y == 0:
                x = 0
                break
            y -= 1
            x = len(b.lines[y]) - 1
        b.cy, b.cx = y, max(0, x)

    def _word_end(self, b):
        y, x = b.cy, b.cx + 1
        while True:
            line = b.lines[y]
            while x < len(line) and self._cls(line[x]) == 0:
                x += 1
            if x < len(line):
                c = self._cls(line[x])
                while x + 1 < len(line) and self._cls(line[x + 1]) == c:
                    x += 1
                break
            if y >= len(b.lines) - 1:
                x = max(0, len(line) - 1)
                break
            y += 1
            x = 0
        b.cy, b.cx = y, x

    def _word_end_back(self, b):
        """ge: backwards to the end of the previous word."""
        y, x = b.cy, b.cx - 1
        while True:
            line = b.lines[y]
            while (x >= 0 and self._cls(line[x]) != 0
                   and x + 1 < len(line)
                   and self._cls(line[x + 1]) == self._cls(line[x])):
                x -= 1
            while x >= 0 and self._cls(line[x]) == 0:
                x -= 1
            if x >= 0:
                break
            if y == 0:
                x = 0
                break
            y -= 1
            x = len(b.lines[y]) - 1
            if x < 0:
                # an empty line is itself a word boundary (vim behavior)
                x = 0
                break
        b.cy, b.cx = y, max(0, x)

    def _vim_take_count(self):
        n = int(self.vim_count) if self.vim_count else None
        self.vim_count = ''
        return n

    def _vim_motion(self, b, ch, n):
        old = (b.cy, b.cx)
        cnt = n or 1
        line = b.lines[b.cy]
        if ch == 'h':
            b.cx = max(0, b.cx - cnt)
        elif ch == 'l':
            b.cx = min(max(0, len(line) - 1), b.cx + cnt)
        elif ch in 'jk':
            self._move_vertical(b, 1 if ch == 'j' else -1, cnt)
        elif ch == 'w':
            for _ in range(cnt):
                self._word_fwd(b)
        elif ch == 'b':
            for _ in range(cnt):
                self._word_back(b)
        elif ch == 'e':
            for _ in range(cnt):
                self._word_end(b)
        elif ch == 'ge':
            for _ in range(cnt):
                self._word_end_back(b)
        elif ch == '0':
            b.cx = 0
        elif ch == '$':
            b.cx = max(0, len(line) - 1)
        elif ch == '^':
            b.cx = len(line) - len(line.lstrip())
        elif ch == '{':
            self._push_jump()
            y = b.cy - 1
            while y > 0 and b.lines[y].strip():
                y -= 1
            b.cy = max(0, y)
            b.cx = 0
        elif ch == '}':
            self._push_jump()
            y = b.cy + 1
            while y < len(b.lines) - 1 and b.lines[y].strip():
                y += 1
            b.cy = y
            b.cx = 0
        elif ch == '%':
            m = self._match_bracket(b)
            if m:
                self._push_jump()
                b.cy, b.cx = m
            else:
                self.message = 'no matching bracket'
        elif ch == 'G':
            self._push_jump()
            b.cy = (n - 1) if n else len(b.lines) - 1
            b.cx = 0
        self._fix_cursor(b)
        if self.mode == 'normal':
            b.cx = min(b.cx, max(0, len(b.lines[b.cy]) - 1))
        if self.vim_op:
            op, self.vim_op = self.vim_op, None
            inclusive = ch in ('$', 'e', 'l', '%', 'ge')
            linewise = ch in ('j', 'k', 'G', '}', '{')
            self._vim_operate_range(b, op, old, (b.cy, b.cx), linewise,
                                    inclusive)

    def _vim_find_char(self, b, p, ch, n):
        line = b.lines[b.cy]
        x = b.cx
        for _ in range(n):
            if p in 'ft':
                i = line.find(ch, x + 1)
                if i < 0:
                    self.message = 'not found: %s' % ch
                    return
                x = i
            else:
                i = line.rfind(ch, 0, x)
                if i < 0:
                    self.message = 'not found: %s' % ch
                    return
                x = i
        target = x - 1 if p == 't' else (x + 1 if p == 'T' else x)
        old = (b.cy, b.cx)
        b.cx = max(0, target)
        if self.vim_op:
            op, self.vim_op = self.vim_op, None
            self._vim_operate_range(b, op, old, (b.cy, b.cx), False,
                                    True)

    def _vim_operate_range(self, b, op, p1, p2, linewise, inclusive):
        (y1, x1), (y2, x2) = p1, p2
        if (y2, x2) < (y1, x1):
            y1, x1, y2, x2 = y2, x2, y1, x1
        if inclusive and not linewise:
            x2 += 1
        if op == '=':
            self._reindent(b, y1, y2)
            return
        if op in ('>', '<'):
            b.snapshot()
            for i in range(y1, y2 + 1):
                if op == '>':
                    b.lines[i] = '    ' + b.lines[i]
                else:
                    l = b.lines[i]
                    cut = len(l) - len(l.lstrip(' '))
                    b.lines[i] = l[min(4, cut):]
            b.modified = True
            self.message = '%s %d line(s)' % (
                'indented' if op == '>' else 'dedented', y2 - y1 + 1)
            return
        b.snapshot()
        if linewise:
            text = '\n'.join(b.lines[y1:y2 + 1])
            self._yank_linewise = True
            if op in ('d', 'c'):
                del b.lines[y1:y2 + 1]
                if not b.lines:
                    b.lines = ['']
                b.cy = min(y1, len(b.lines) - 1)
                b.cx = 0
                if op == 'c':
                    b.lines.insert(b.cy, '')
        else:
            if y1 == y2:
                text = b.lines[y1][x1:x2]
                if op in ('d', 'c'):
                    b.lines[y1] = b.lines[y1][:x1] + b.lines[y1][x2:]
            else:
                parts = [b.lines[y1][x1:]] + b.lines[y1 + 1:y2] + \
                    [b.lines[y2][:x2]]
                text = '\n'.join(parts)
                if op in ('d', 'c'):
                    merged = b.lines[y1][:x1] + b.lines[y2][x2:]
                    if merged == '' and x1 == 0 and x2 >= len(b.lines[y2]):
                        b.lines[y1:y2 + 1] = []
                        if not b.lines:
                            b.lines = ['']
                    else:
                        b.lines[y1:y2 + 1] = [merged]
            self._yank_linewise = False
            if op in ('d', 'c'):
                b.cy, b.cx = y1, x1
        self._set_clip(text)
        b.modified = True
        if op == 'y':
            self.message = 'yanked'
        elif op == 'd':
            self.message = 'deleted'
        elif op == 'c':
            self.mode = 'insert'
            self.message = '-- INSERT --'

    def _reindent(self, b, y1, y2, width=4):
        """= operator: smart reindent of lines y1..y2.
        Rules: base indent comes from the nearest non-blank line above,
        +1 level after an opener (':', '{', '(', '[', then/do), -1 level
        for closers and dedent keywords. Python/sh/c-ish."""
        b.snapshot()
        changed = 0
        for i in range(y1, y2 + 1):
            stripped = b.lines[i].strip()
            if not stripped:
                new = ''
            else:
                j = i - 1
                while j >= 0 and not b.lines[j].strip():
                    j -= 1
                if j < 0:
                    level = 0
                else:
                    pl = b.lines[j]
                    ps = pl.strip()
                    level = (len(pl) - len(pl.lstrip())) // width
                    if (ps.endswith(('{', '(', '[', ':'))
                            or ps.endswith(' then') or ps.endswith(' do')
                            or ps in ('then', 'do')):
                        level += 1
                if (stripped[0] in '})]'
                        or re.match(
                            r'(else\b|elif\b|except\b|finally\b|esac\b'
                            r'|fi\b|done\b|end\b|case\b)', stripped)):
                    level = max(0, level - 1)
                new = ' ' * (level * width) + stripped
            if b.lines[i] != new:
                b.lines[i] = new
                changed += 1
        if changed:
            b.modified = True
            self.message = 'reindented %d line(s)' % changed
        else:
            b.undo_stack.pop()
            self.message = 'already indented'

    def _vim_operate_lines(self, b, op, n):
        y1, y2 = b.cy, min(len(b.lines) - 1, b.cy + n - 1)
        if op in ('>', '<', '='):
            self._vim_operate_range(b, op, (y1, 0), (y2, 0), True, False)
            return
        if op == 'y':
            self._set_clip('\n'.join(b.lines[y1:y2 + 1]))
            self._yank_linewise = True
            self.message = 'yanked %d line(s)' % (y2 - y1 + 1)
            return
        b.snapshot()
        self._set_clip('\n'.join(b.lines[y1:y2 + 1]))
        self._yank_linewise = True
        del b.lines[y1:y2 + 1]
        if not b.lines:
            b.lines = ['']
        b.cy = min(y1, len(b.lines) - 1)
        b.cx = 0
        b.modified = True
        if op == 'c':
            b.lines.insert(b.cy, '')
            self.mode = 'insert'
            self.message = '-- INSERT --'
        else:
            self.message = 'deleted %d line(s)' % (y2 - y1 + 1)

    def _vim_operate_visual(self, b, op):
        sel = b.selection()
        if sel is None:
            self.mode = 'normal'
            return
        y1, x1, y2, x2 = sel
        linewise = self.mode == 'vline'
        if linewise:
            x1, x2 = 0, len(b.lines[y2])
        b.mark = None
        self.mode = 'normal'
        self._vim_operate_range(b, op, (y1, x1), (y2, x2), linewise, False)

    def _vim_paste(self, b, ch):
        text = self._get_clip()
        if not text:
            self.message = 'nothing yanked'
            return
        b.snapshot()
        if getattr(self, '_yank_blockwise', False):
            rows = text.split('\n')
            for k, rowtxt in enumerate(rows):
                li = b.cy + k
                while li >= len(b.lines):
                    b.lines.append('')
                line = b.lines[li]
                at = b.cx + (1 if (ch == 'p' and line) else 0)
                if len(line) < at:
                    line += ' ' * (at - len(line))
                b.lines[li] = line[:at] + rowtxt + line[at:]
            b.modified = True
            self.message = 'block pasted'
            return
        if self._yank_linewise:
            at = b.cy + (1 if ch == 'p' else 0)
            new = text.split('\n')
            b.lines[at:at] = new
            b.cy = at
            b.cx = len(b.lines[b.cy]) - len(b.lines[b.cy].lstrip())
        else:
            line = b.lines[b.cy]
            at = b.cx + (1 if (ch == 'p' and line) else 0)
            parts = text.split('\n')
            if len(parts) == 1:
                b.lines[b.cy] = line[:at] + text + line[at:]
                b.cx = at + len(text) - 1
            else:
                b.lines[b.cy] = line[:at] + parts[0]
                b.lines[b.cy + 1:b.cy + 1] = parts[1:-1] + [parts[-1] + line[at:]]
                b.cy += len(parts) - 1
                b.cx = max(0, len(parts[-1]) - 1)
        b.modified = True

    def _vim_text_object(self, b, kind, ch):
        line = b.lines[b.cy]
        rng = None
        if ch == 'w':
            if not line or b.cx >= len(line) or self._cls(line[b.cx]) == 0:
                self.message = 'not on a word'
                return
            c = self._cls(line[b.cx])
            x1 = b.cx
            while x1 > 0 and self._cls(line[x1 - 1]) == c:
                x1 -= 1
            x2 = b.cx
            while x2 < len(line) and self._cls(line[x2]) == c:
                x2 += 1
            if kind == 'a':
                while x2 < len(line) and line[x2] == ' ':
                    x2 += 1
            rng = (b.cy, x1, b.cy, x2)
        elif ch in '"\'`':
            idxs = [i for i, c in enumerate(line) if c == ch]
            pair = None
            for k in range(0, len(idxs) - 1, 2):
                if idxs[k] <= b.cx <= idxs[k + 1]:
                    pair = (idxs[k], idxs[k + 1])
                    break
            if pair is None:
                self.message = 'no quoted text here'
                return
            x1, x2 = pair
            rng = (b.cy, x1 if kind == 'a' else x1 + 1,
                   b.cy, x2 + 1 if kind == 'a' else x2)
        elif ch in '(){}[]<>':
            opens = {'(': ')', '{': '}', '[': ']', '<': '>'}
            o = ch if ch in opens else {v: k for k, v in opens.items()}[ch]
            cl = opens[o]
            depth = 0
            x1 = None
            for i in range(min(b.cx, len(line) - 1), -1, -1):
                if line[i] == cl:
                    depth += 1
                elif line[i] == o:
                    if depth == 0:
                        x1 = i
                        break
                    depth -= 1
            if x1 is None:
                self.message = 'no enclosing %s' % o
                return
            depth = 0
            x2 = None
            for i in range(x1 + 1, len(line)):
                if line[i] == o:
                    depth += 1
                elif line[i] == cl:
                    if depth == 0:
                        x2 = i
                        break
                    depth -= 1
            if x2 is None:
                self.message = 'no closing %s' % cl
                return
            rng = (b.cy, x1 if kind == 'a' else x1 + 1,
                   b.cy, x2 + 1 if kind == 'a' else x2)
        elif ch == 'p':
            y1 = b.cy
            while y1 > 0 and b.lines[y1 - 1].strip():
                y1 -= 1
            y2 = b.cy
            while y2 < len(b.lines) - 1 and b.lines[y2 + 1].strip():
                y2 += 1
            if kind == 'a' and y2 < len(b.lines) - 1:
                y2 += 1
            rng = (y1, 0, y2, len(b.lines[y2]))
        else:
            self.message = 'unknown text object: %s' % ch
            return
        if self.vim_op:
            op, self.vim_op = self.vim_op, None
            self._vim_operate_range(b, op, (rng[0], rng[1]),
                                    (rng[2], rng[3]), False, False)
        else:
            b.mark = (rng[0], rng[1])
            b.cy, b.cx = rng[2], rng[3]
            self.mode = 'visual'
            self.message = '-- VISUAL --'

    def _vblock_rect(self, b):
        """Current visual-block rectangle (y1, x1, y2, x2) or None."""
        if self.mode != 'vblock' or b.mark is None:
            return None
        (ay, ax) = b.mark
        y1, y2 = sorted((ay, b.cy))
        x1, x2 = sorted((ax, b.cx))
        return y1, x1, y2, x2

    def _vblock_commit(self, b):
        """After a block c/I/A insert, replicate the typed text on every
        line of the block (vim behavior on ESC)."""
        st = getattr(self, '_vblock_change', None)
        if not st:
            return
        self._vblock_change = None
        y1, y2, x1, tail_len = st
        first = b.lines[y1]
        inserted = first[x1:len(first) - tail_len]
        if not inserted:
            return
        for i in range(y1 + 1, y2 + 1):
            line = b.lines[i]
            if len(line) < x1:
                line = line + ' ' * (x1 - len(line))
            b.lines[i] = line[:x1] + inserted + line[x1:]
        b.modified = True
        self.message = 'block insert on %d line(s)' % (y2 - y1 + 1)

    def _vim_vblock_operate(self, b, op):
        rect = self._vblock_rect(b)
        if rect is None:
            self.mode = 'normal'
            return
        y1, x1, y2, x2 = rect
        if op in ('>', '<'):
            b.mark = None
            self.mode = 'normal'
            self._vim_operate_range(b, op, (y1, 0), (y2, 0), True, False)
            return
        if op == 'y':
            self._set_clip('\n'.join(
                b.lines[i][x1:min(x2 + 1, len(b.lines[i]))]
                for i in range(y1, y2 + 1)))
            self._yank_linewise = False
            self._yank_blockwise = True
            b.mark = None
            self.mode = 'normal'
            self.message = 'block yanked'
            return
        # d / c / x: cut the rectangle from every line it touches
        b.snapshot()
        cut = []
        for i in range(y1, y2 + 1):
            line = b.lines[i]
            hi = min(x2 + 1, len(line))
            cut.append(line[x1:hi])
            if x1 < len(line):
                b.lines[i] = line[:x1] + line[hi:]
        self._set_clip('\n'.join(cut))
        self._yank_linewise = False
        self._yank_blockwise = True
        b.cy, b.cx = y1, x1
        b.mark = None
        b.modified = True
        if op == 'c':
            self._vblock_change = (y1, y2, x1, len(b.lines[y1]) - x1)
            self.mode = 'insert'
            self.message = '-- INSERT -- (block: ESC repeats on each line)'
        else:
            self.mode = 'normal'
            self.message = 'block deleted'

    def _vim_vblock_insert(self, b, append):
        rect = self._vblock_rect(b)
        if rect is None:
            return
        y1, x1, y2, x2 = rect
        col = x2 + 1 if append else x1
        b.snapshot()
        if append:
            for i in range(y1, y2 + 1):
                if len(b.lines[i]) < col:
                    b.lines[i] = b.lines[i] + ' ' * (col - len(b.lines[i]))
        b.cy = y1
        b.cx = min(col, len(b.lines[y1]))
        self._vblock_change = (y1, y2, b.cx, len(b.lines[y1]) - b.cx)
        b.mark = None
        self.mode = 'insert'
        self.message = '-- INSERT -- (block: ESC repeats on each line)'

    def _vim_key(self, b, key):
        """Handle one key in vim normal/visual mode. True = consumed."""
        # 2026-12-10: the register prefix is the first key of a command only.
        # With an operator or a text-object prefix pending the quote belongs to
        # the text object, so di" da" ci" yi" run the command instead of opening
        # the register chooser.
        if (key == ord('"') and self.mode in ('normal', 'visual', 'vline')
                and not getattr(self, 'vim_pending', '')
                and not getattr(self, 'vim_op', None)):
            # vim register prefix: "+yy yanks to the system clipboard,
            # "ayy to register a. Same chooser as Alt+quote.
            r = self.prompt('register (a-z, +, empty = unnamed): ')
            if r == '':
                self.current_register = None
                self.message = 'unnamed register active'
            elif r[0] == '+' or r[0].isalpha():
                self.current_register = r[0] if r[0] == '+' else r[0].lower()
                self.message = 'register "%s active' % self.current_register
            else:
                self.message = 'bad register'
            return True
        if key == 27:
            self.vim_pending = ''
            self.vim_count = ''
            self.vim_op = None
            if self.mode in ('visual', 'vline', 'vblock'):
                b.mark = None
                self.mode = 'normal'
            self.message = '-- NORMAL --'
            return True
        if key == 22:  # Ctrl+V: enter visual block from normal/visual
            if self.mode == 'vblock':
                b.mark = None
                self.mode = 'normal'
                self.message = '-- NORMAL --'
            else:
                self.mode = 'vblock'
                b.mark = (b.cy, b.cx)
                self.message = '-- VISUAL BLOCK --'
            return True
        if self.mode == 'normal' and key == 13:
            self._move_vertical(b, 1)
            return True
        if self.mode == 'normal' and key == 18:  # Ctrl+R = redo (vim style)
            if b.redo():
                self.message = 'redo'
            return True
        if self.mode == 'normal' and key == 15:  # Ctrl+O: jump back (vim)
            self.jump_back()
            return True
        if self.mode == 'normal' and key == 9:  # Ctrl+I / Tab: jump fwd (vim)
            self.jump_forward()
            return True
        if not isinstance(key, int) or not (32 <= key < 127):
            return False
        ch = chr(key)
        line = b.lines[b.cy]
        # pending two-key states
        if self.vim_pending:
            p, self.vim_pending = self.vim_pending, ''
            if p == 'g':
                if ch == 'g':
                    n = self._vim_take_count()
                    self._vim_motion(b, 'G', n if n else 1)
                elif ch == 'e':
                    n = self._vim_take_count()
                    self._vim_motion(b, 'ge', n if n else 1)
                return True
            if p == '^W':  # window resize: ^W+ ^W- height, ^W> ^W< width
                if ch in ('+', '='):
                    self.resize_active('h', 2)
                elif ch == '-':
                    self.resize_active('h', -2)
                elif ch == '>':
                    self.resize_active('v', 6)
                elif ch == '<':
                    self.resize_active('v', -6)
                elif ch == '_':
                    self.resize_active('h', 0, absolute=10 ** 6)
                elif ch == '|':
                    self.resize_active('v', 0, absolute=10 ** 6)
                else:
                    self.message = '^W: + - < > _ | resize the window'
                return True
            if p in 'fFtT':
                self._vim_find_char(b, p, ch, self._vim_take_count() or 1)
                return True
            if p == 'r':
                if b.cx < len(line):
                    b.snapshot()
                    n = min(self._vim_take_count() or 1, len(line) - b.cx)
                    b.lines[b.cy] = line[:b.cx] + ch * n + line[b.cx + n:]
                    b.modified = True
                return True
            if p in ('i', 'a'):
                self._vim_text_object(b, p, ch)
                return True
            if p == 'z':  # folds (2.6): za toggle, zc close, zo open, zR/zM all
                if ch == 'a':
                    self.toggle_fold(b, key_hint='za')
                elif ch == 'c':
                    if not any(f[0] <= b.cy <= f[1] for f in b.folds):
                        self.toggle_fold(b, key_hint='za')
                    else:
                        self.message = 'already folded'
                elif ch == 'o':
                    for f in list(b.folds):
                        if f[0] <= b.cy <= f[1]:
                            b.folds.remove(f)
                            self._full_redraw()
                            self.message = 'unfolded'
                            break
                    else:
                        self.message = 'no fold here'
                elif ch == 'R':
                    self.open_all_folds(b)
                elif ch == 'M':
                    self.fold_all(b)
                else:
                    self.message = 'folds: za toggle zc close zo open zR/zM all'
                return True
            return True
        # counts (a bare 0 is the line-start motion)
        if ch.isdigit() and (ch != '0' or self.vim_count):
            self.vim_count += ch
            return True
        # operators
        if ch in 'dcy><=':
            if self.mode == 'vblock':
                self._vim_vblock_operate(b, ch)
                return True
            if self.mode in ('visual', 'vline'):
                self._vim_operate_visual(b, ch)
                return True
            if self.vim_op == ch:
                n = self._vim_take_count() or 1
                self.vim_op = None
                self._vim_operate_lines(b, ch, n)
                return True
            self.vim_op = ch
            return True
        # rc keymaps (vim normal-mode letters), lowest precedence
        vmaps = getattr(self, 'vim_maps', None)
        if (vmaps and ch in vmaps and not self.vim_op
                and self.mode == 'normal'):
            self.run_command(vmaps[ch])
            return True
        # text objects after an operator or in visual mode
        if ch in ('i', 'a') and (self.vim_op or self.mode in ('visual',
                                                              'vline')):
            self.vim_pending = ch
            return True
        # motions
        if ch in 'hjklwbe0$^{}%G':
            n = self._vim_take_count()
            self._vim_motion(b, ch, n)
            return True
        if ch == 'g':
            self.vim_pending = 'g'
            return True
        if ch == 'z':
            self.vim_pending = 'z'
            return True
        if ch in 'fFtTr':
            self.vim_pending = ch
            return True
        # single keys
        if ch == 'i':
            self.mode = 'insert'
            self.message = '-- INSERT --'
        elif ch == 'a':
            b.cx = min(len(line), b.cx + 1)
            self.mode = 'insert'
            self.message = '-- INSERT --'
        elif ch == 'A':
            if self.mode == 'vblock':
                self._vim_vblock_insert(b, append=True)
            else:
                b.cx = len(line)
                self.mode = 'insert'
                self.message = '-- INSERT --'
        elif ch == 'I':
            if self.mode == 'vblock':
                self._vim_vblock_insert(b, append=False)
            else:
                b.cx = len(line) - len(line.lstrip())
                self.mode = 'insert'
                self.message = '-- INSERT --'
        elif ch == 'o':
            b.snapshot()
            ind = line[:len(line) - len(line.lstrip())] if self.autoindent \
                else ''
            b.lines.insert(b.cy + 1, ind)
            b.cy += 1
            b.cx = len(ind)
            b.modified = True
            self.mode = 'insert'
            self.message = '-- INSERT --'
        elif ch == 'O':
            b.snapshot()
            ind = line[:len(line) - len(line.lstrip())] if self.autoindent \
                else ''
            b.lines.insert(b.cy, ind)
            b.cx = len(ind)
            b.modified = True
            self.mode = 'insert'
            self.message = '-- INSERT --'
        elif ch == 'v':
            if self.mode == 'visual':
                self.mode = 'normal'
                b.mark = None
                self.message = '-- NORMAL --'
            else:
                self.mode = 'visual'
                b.mark = (b.cy, b.cx)
                self.message = '-- VISUAL --'
        elif ch == 'V':
            if self.mode == 'vline':
                self.mode = 'normal'
                b.mark = None
                self.message = '-- NORMAL --'
            else:
                self.mode = 'vline'
                b.mark = (b.cy, 0)
                self.message = '-- V-LINE --'
        elif ch == 'x':
            if self.mode == 'vblock':
                self._vim_vblock_operate(b, 'd')
                return True
            n = self._vim_take_count() or 1
            if b.cx < len(line):
                b.snapshot()
                self._set_clip(line[b.cx:b.cx + n])
                self._yank_linewise = False
                b.lines[b.cy] = line[:b.cx] + line[b.cx + n:]
                b.cx = min(b.cx, max(0, len(b.lines[b.cy]) - 1))
                b.modified = True
        elif ch == 'X':
            n = min(self._vim_take_count() or 1, b.cx)
            if n:
                b.snapshot()
                self._set_clip(line[b.cx - n:b.cx])
                self._yank_linewise = False
                b.lines[b.cy] = line[:b.cx - n] + line[b.cx:]
                b.cx -= n
                b.modified = True
        elif ch == 's':
            if b.cx < len(line):
                b.snapshot()
                n = min(self._vim_take_count() or 1, len(line) - b.cx)
                self._set_clip(line[b.cx:b.cx + n])
                self._yank_linewise = False
                b.lines[b.cy] = line[:b.cx] + line[b.cx + n:]
                b.modified = True
            self.mode = 'insert'
            self.message = '-- INSERT --'
        elif ch in 'pP':
            self._vim_paste(b, ch)
        elif ch == 'u':
            if b.undo():
                self.message = 'undo'
        elif ch == 'n':
            self.search_repeat(b, True)
        elif ch == 'N':
            self.search_repeat(b, False)
        elif ch == '/':
            self.isearch(b, True)
        elif ch == '?':
            self.isearch(b, False)
        elif ch == ':':
            self.command()
        elif ch == 'D':
            self._vim_operate_range(b, 'd', (b.cy, b.cx),
                                    (b.cy, len(line)), False, False)
        elif ch == 'C':
            self._vim_operate_range(b, 'c', (b.cy, b.cx),
                                    (b.cy, len(line)), False, False)
        elif ch == 'Y':
            self._vim_operate_lines(b, 'y', self._vim_take_count() or 1)
        return True

    # ---------- prompt ----------

    def _read_paste(self):
        """Collect bytes until the ESC[201~ end marker and return them as
        one ('paste', text) key. Blocking reads: a real paste always ends."""
        self.scr.nodelay(False)
        buf = bytearray()
        state = 0                       # bytes matched of ESC [ 2 0 1 ~
        endmark = b'\x1b[201~'
        try:
            while True:
                k = self.scr.getch()
                if k < 0:
                    break
                buf.append(k & 0xFF)
                if bytes(buf[-6:]) == endmark:
                    del buf[-6:]
                    break
        finally:
            self.scr.nodelay(True)
        text = bytes(buf).decode('utf-8', 'replace')
        return ('paste', text)

    def paste_text(self, b, text):
        """Insert a pasted block BYTE FOR BYTE: no autoindent, no autopair,
        no per-line Enter semantics. A trailing newline means the text
        after the cursor continues on a fresh line, so a pasted file's
        final newline does not grow an extra blank line on save; nothing
        is executed or reformatted."""
        b.snapshot()
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        if b.selection() is not None:
            self.delete_selection(b)
        trailing = text.endswith('\n')
        if trailing:
            text = text[:-1]
        parts = text.split('\n')
        line = b.lines[b.cy]
        before, after = line[:b.cx], line[b.cx:]
        if len(parts) == 1 and not trailing:
            b.lines[b.cy] = before + parts[0] + after
            b.cx += len(parts[0])
        else:
            b.lines[b.cy] = before + parts[0]
            for i, p in enumerate(parts[1:], 1):
                b.lines.insert(b.cy + i, p)
            last = b.cy + len(parts) - 1
            if trailing and after:
                b.lines.insert(last + 1, after)
                b.cy = last + 1
                b.cx = 0
            elif trailing:
                # nothing after the cursor: the trailing newline is the
                # file's own final newline, not an extra blank line
                b.cy = last
                b.cx = len(parts[-1])
            else:
                b.lines[last] += after
                b.cy = last
                b.cx = len(parts[-1])
        b.modified = True
        self.message = 'pasted %d line(s)' % len(parts)

    def _next_key(self):
        """Single input source for the whole editor: replay queue first,
        then live input; every key is recorded while macro recording."""
        if self.replay_queue:
            k = self.replay_queue.pop(0)
        else:
            k = self.read_key()
        if self.macro_rec is not None:
            self.macro_buf.append(k)
        return k

    def prompt(self, label, initial=''):
        """Line prompt on the message row. initial is a displayed default:
        typing replaces it, empty Enter returns '' (callers apply defaults).
        Reads via _next_key so prompt input is macro-recordable."""
        try:
            curses.curs_set(1)
        except curses.error:
            pass
        s = ''
        while True:
            h, w = self.scr.getmaxyx()
            self.scr.move(h - self.bar_h - 1, 0)
            self.scr.clrtoeol()
            self.scr.addnstr(h - self.bar_h - 1, 0, label + (s or initial),
                             w - 1, curses.A_REVERSE)
            self.scr.refresh()
            try:
                k = self._next_key()
            except KeyboardInterrupt:
                return ''
            if k in (13, 10, curses.KEY_ENTER):
                return s
            if k == 27:
                return ''
            if k in (curses.KEY_BACKSPACE, 127, 8):
                s = s[:-1]
                continue
            if isinstance(k, tuple) or k == curses.KEY_MOUSE:
                continue
            if 32 <= k < 0x110000:
                s += chr(k)

    # ---------- undo-aware edit helpers ----------

    _PAIRS = {'(': ')', '[': ']', '{': '}', '"': '"', "'": "'"}
    _CLOSERS = ')]}"\''

    def insert_char(self, b, ch):
        b.snapshot()
        line = b.lines[b.cy]
        if b.selection() is not None:
            self.delete_selection(b)
            line = b.lines[b.cy]
        if (self.autopair and ch in self._CLOSERS
                and b.cx < len(line) and line[b.cx] == ch):
            b.cx += 1  # skip over the auto-inserted closer
            b.undo_stack.pop()  # skip-over is not an edit
            return
        if self.autopair and ch in self._PAIRS:
            # don't pair a quote right after a word char (don't -> don''t)
            if not (ch in '"\'' and b.cx > 0
                    and (line[b.cx - 1].isalnum() or line[b.cx - 1] == '_')):
                close = self._PAIRS[ch]
                b.lines[b.cy] = line[:b.cx] + ch + close + line[b.cx:]
                b.cx += 1
                b.modified = True
                return
        if (self.autoindent and ch in ')]}' and b.cx > 0
                and line[:b.cx].strip() == ''
                and line[:b.cx].endswith('    ')):
            # smart dedent: closer typed on an indented empty line
            b.lines[b.cy] = line[:b.cx - 4] + line[b.cx:]
            b.cx -= 4
            line = b.lines[b.cy]
        b.lines[b.cy] = line[:b.cx] + ch + line[b.cx:]
        b.cx += len(ch)
        b.modified = True
        self.ac_refresh(b)

    def newline(self, b):
        b.snapshot()
        if b.selection() is not None:
            self.delete_selection(b)
        line = b.lines[b.cy]
        before, after = line[:b.cx], line[b.cx:]
        indent = ''
        if self.autoindent:
            indent = re.match(r'[ \t]*', before).group(0)
            stripped = before.rstrip()
            if re.search(r'([\{\(\[:]|\b(?:then|do))\s*$', stripped):
                indent += ' ' * 4
        b.lines[b.cy] = before
        b.lines.insert(b.cy + 1, indent + after)
        b.cy += 1
        b.cx = len(indent)
        b.modified = True

    def indent_selection(self, b, spaces):
        """Indent (spaces>0) or unindent (spaces<0) the selected lines,
        or the current line when nothing is selected."""
        sel = b.selection()
        if sel is not None:
            y1, _, y2, _ = sel
        else:
            y1 = y2 = b.cy
        b.snapshot()
        for y in range(y1, y2 + 1):
            l = b.lines[y]
            if spaces > 0:
                b.lines[y] = ' ' * spaces + l
            else:
                n = len(l) - len(l.lstrip(' '))
                b.lines[y] = l[min(-spaces, n):]
        b.modified = True
        self.message = ('indented' if spaces > 0 else 'unindented') \
            + ' %d line(s)' % (y2 - y1 + 1)

    def backspace(self, b):
        if b.selection() is not None:
            b.snapshot()
            self.delete_selection(b)
            b.modified = True
            return
        if b.cx == 0 and b.cy == 0:
            return
        b.snapshot()
        if b.cx > 0:
            line = b.lines[b.cy]
            b.lines[b.cy] = line[:b.cx - 1] + line[b.cx:]
            b.cx -= 1
            self.ac_refresh(b)
        else:
            prev_len = len(b.lines[b.cy - 1])
            b.lines[b.cy - 1] += b.lines[b.cy]
            del b.lines[b.cy]
            b.cy -= 1
            b.cx = prev_len
        b.modified = True

    def delete_char(self, b):
        if b.selection() is not None:
            b.snapshot()
            self.delete_selection(b)
            b.modified = True
            return
        line = b.lines[b.cy]
        if b.cx < len(line):
            b.snapshot()
            b.lines[b.cy] = line[:b.cx] + line[b.cx + 1:]
            b.modified = True
        elif b.cy < len(b.lines) - 1:
            b.snapshot()
            b.lines[b.cy] += b.lines[b.cy + 1]
            del b.lines[b.cy + 1]
            b.modified = True

    def delete_selection(self, b):
        sel = b.selection()
        if sel is None:
            return
        y1, x1, y2, x2 = sel
        if y1 == y2:
            b.lines[y1] = b.lines[y1][:x1] + b.lines[y1][x2:]
        else:
            b.lines[y1] = b.lines[y1][:x1] + b.lines[y2][x2:]
            del b.lines[y1 + 1:y2 + 1]
        b.cy, b.cx = y1, x1
        b.mark = None

    # ---------- registers (2.1) ----------

    def _clip_tool(self):
        import shutil
        for t in ('xclip', 'xsel', 'wl-copy', 'pbcopy'):
            p = shutil.which(t)
            if p:
                return t, p
        return None, None

    def _osc52_write(self, text):
        """Fallback: ask the terminal to set the system clipboard (OSC 52).
        Works in xterm/kitty/foot/iTerm2/Windows Terminal/tmux. No read-back,
        so paste still falls back to the internal register."""
        import base64
        try:
            data = base64.b64encode(text.encode('utf-8')).decode('ascii')
            if len(data) > 74994:
                return False
            with open('/dev/tty', 'wb', buffering=0) as tty:
                tty.write('\x1b]52;c;'.encode() + data.encode() + b'\x07')
            self._full_redraw()
            return True
        except Exception:
            return False

    def _sysclip_write(self, text):
        import subprocess
        # the verified channel first: zterminal watches this file and
        # writes the system clipboard itself (no OSC52 dependency, works
        # on every libvte). Tools and OSC52 stay as fallbacks elsewhere.
        dst = os.environ.get("ZTERM_CLIP_FILE")
        if dst:
            try:
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(text)
                self.message = 'yanked -> clipboard'
                return
            except OSError:
                pass
        t, p = self._clip_tool()
        if not t:
            if self._osc52_write(text):
                self.message = 'yanked -> terminal clipboard (OSC 52)'
            else:
                self.message = 'no clipboard tool and OSC52 failed - kept internally'
            return
        cmd = {'xclip': [p, '-selection', 'clipboard'],
               'xsel': [p, '--clipboard', '--input'],
               'wl-copy': [p], 'pbcopy': [p]}[t]
        try:
            subprocess.run(cmd, input=text.encode(), timeout=3)
        except Exception:
            self.message = 'system clipboard write failed - kept internally'

    def _sysclip_read(self):
        import shutil
        import subprocess
        t, p = self._clip_tool()
        if not t:
            self.message = 'no system clipboard tool (xclip/xsel/wl-paste) - using internal'
            return None
        if t == 'xclip':
            cmd = [p, '-selection', 'clipboard', '-o']
        elif t == 'xsel':
            cmd = [p, '--clipboard', '--output']
        elif t == 'wl-copy':
            wp = shutil.which('wl-paste')
            if not wp:
                return None
            cmd = [wp]
        else:  # pbcopy
            cmd = [p.replace('pbcopy', 'pbpaste')]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=3)
            return r.stdout.decode('utf-8', 'replace')
        except Exception:
            return None

    def _set_clip(self, text):
        reg = self.current_register
        if reg:
            self.registers[reg] = text
            if reg == '+':
                self._sysclip_write(text)
        else:
            self.clipboard = text

    def _get_clip(self):
        reg = self.current_register
        if reg == '+':
            t = self._sysclip_read()
            return t if t else self.registers.get('+', '')
        if reg:
            return self.registers.get(reg, '')
        return self.clipboard

    def cut(self, b):
        b.snapshot()
        sel = b.selection()
        if sel is not None:
            y1, x1, y2, x2 = sel
            if y1 == y2:
                self._set_clip(b.lines[y1][x1:x2])
            else:
                parts = [b.lines[y1][x1:]]
                parts += b.lines[y1 + 1:y2]
                parts.append(b.lines[y2][:x2])
                self._set_clip('\n'.join(parts))
            self.delete_selection(b)
        else:
            # nano-style: cut the current line
            self._set_clip(b.lines[b.cy] + '\n')
            del b.lines[b.cy]
            if not b.lines:
                b.lines = ['']
            b.cy = min(b.cy, len(b.lines) - 1)
            b.cx = min(b.cx, len(b.lines[b.cy]))
        b.modified = True

    def paste(self, b):
        text = self._get_clip()
        if not text:
            self.message = 'clipboard empty'
            return
        b.snapshot()
        if b.selection() is not None:
            self.delete_selection(b)
        line = b.lines[b.cy]
        if '\n' in text:
            before, after = line[:b.cx], line[b.cx:]
            new_lines = text.split('\n')
            tail = new_lines.pop()
            repl = [before + new_lines[0]] + new_lines[1:]
            b.lines[b.cy:b.cy + 1] = repl
            b.cy += len(repl) - 1
            b.cx = len(repl[-1])
            if tail:
                b.lines.insert(b.cy + 1, tail + after)
            else:
                b.lines.insert(b.cy + 1, after)
        else:
            b.lines[b.cy] = before + text + after
            b.cx += len(text)
        b.modified = True

    # ---------- search / replace ----------

    def search(self, b):
        q = self.prompt('Search (^W): ', self.last_search)
        if q == '' and self.last_search:
            q = self.last_search
        if not q:
            return
        self.last_search = q
        rx = self._search_regex(q)
        # search forward from cursor, wrap around
        order = list(range(b.cy, len(b.lines))) + list(range(0, b.cy))
        for y in order:
            start = b.cx + 1 if y == b.cy else 0
            m = rx.search(b.lines[y], start)
            if not m and y == b.cy:
                m = rx.search(b.lines[y])  # same line from start
            if m:
                b.cy, b.cx = y, m.start()
                self.message = 'found: %s' % q
                return
        self.message = 'not found: %s' % q

    @staticmethod
    def _search_regex(q):
        # Compile q as regex; invalid regex falls back to literal text.
        # Always case-insensitive (nano behaviour).
        try:
            return re.compile(q, re.IGNORECASE)
        except re.error:
            return re.compile(re.escape(q), re.IGNORECASE)

    # ---------- incremental search (/ ? style) ----------

    def _find_from(self, b, rx, forward, from_pos):
        """Next match after (or before) from_pos, wrapping. Returns (y, x)."""
        cy, cx = from_pos
        n = len(b.lines)
        if forward:
            # current line from cx+1, following lines, wrap, current line from 0
            for k in range(n + 1):
                y = (cy + k) % n
                start = cx + 1 if k == 0 else 0
                m = rx.search(b.lines[y], start)
                if m:
                    return y, m.start()
        else:
            # current line before cx, previous lines, wrap, whole current line
            for k in range(n + 1):
                y = (cy - k) % n
                upto = cx - 1 if k == 0 else len(b.lines[y])
                last = None
                for m in rx.finditer(b.lines[y]):
                    if m.start() <= upto:
                        last = m
                if last:
                    return y, last.start()
        return None

    def isearch(self, b, forward):
        """Live incremental search: jumps as you type. Enter accepts,
        ESC cancels, ^W adds the word under the cursor."""
        q = ''
        start_pos = (b.cy, b.cx)
        self.message = ''
        while True:
            h, w = self.scr.getmaxyx()
            label = ('ISearch %s: ' % ('fwd' if forward else 'back')) + q
            self.scr.move(h - self.bar_h - 1, 0)
            self.scr.clrtoeol()
            self.scr.addnstr(h - self.bar_h - 1, 0, label, w - 1,
                             curses.A_REVERSE)
            self.scr.refresh()
            k = self._next_key()
            if k == 27 or k == (27,):
                b.cy, b.cx = start_pos
                self.message = 'search cancelled'
                return
            if k in (10, 13, curses.KEY_ENTER):
                if q:
                    self.last_search = q
                    self.last_search_dir = forward
                    if (b.cy, b.cx) != start_pos:
                        new_pos = (b.cy, b.cx)
                        b.cy, b.cx = start_pos
                        self._push_jump()
                        b.cy, b.cx = new_pos
                self.message = ('found: %s' % q) if q else ''
                return
            if k in (curses.KEY_BACKSPACE, 127, 8):
                q = q[:-1]
                b.cy, b.cx = start_pos
            elif k == ('M', 'w') or k == (27, ord('w')):
                word = self._word_at(b)
                if word:
                    q += word
            elif isinstance(k, int) and 32 <= k < 0x110000:
                q += chr(k)
            else:
                continue
            if q:
                rx = self._search_regex(q)
                hit = self._find_from(b, rx, forward, start_pos)
                if hit:
                    b.cy, b.cx = hit
                else:
                    b.cy, b.cx = start_pos
            self.render()

    def search_repeat(self, b, forward):
        if not self.last_search:
            self.message = 'no previous search'
            return
        rx = self._search_regex(self.last_search)
        hit = self._find_from(b, rx, forward, (b.cy, b.cx))
        if hit:
            self._push_jump()
            b.cy, b.cx = hit
            self.message = 'found: %s' % self.last_search
        else:
            self.message = 'not found: %s' % self.last_search

    @staticmethod
    def _word_at(b):
        line = b.lines[b.cy]
        if not line or b.cx >= max(1, len(line)):
            return ''
        x = min(b.cx, len(line) - 1)
        if not (line[x].isalnum() or line[x] == '_'):
            return ''
        s = x
        while s > 0 and (line[s - 1].isalnum() or line[s - 1] == '_'):
            s -= 1
        e = x
        while e < len(line) and (line[e].isalnum() or line[e] == '_'):
            e += 1
        return line[s:e]

    def search_word(self, b, forward):
        word = self._word_at(b)
        if not word:
            self.message = 'no word under cursor'
            return
        self.last_search = re.escape(word)
        self.last_search_dir = forward
        self.search_repeat(b, forward)

    # ---------- justify ----------

    def justify(self, b, width=72):
        """Reflow the paragraph around the cursor (Alt+J)."""
        if not b.lines or not b.lines[b.cy].strip():
            self.message = 'nothing to justify'
            return
        top = b.cy
        while top > 0 and b.lines[top - 1].strip():
            top -= 1
        bot = b.cy
        while bot < len(b.lines) - 1 and b.lines[bot + 1].strip():
            bot += 1
        text = ' '.join(l.strip() for l in b.lines[top:bot + 1])
        wrapped = textwrap.wrap(text, width=width) or ['']
        b.snapshot()
        b.lines[top:bot + 1] = wrapped
        b.cy, b.cx = top, 0
        b.modified = True
        self.message = 'paragraph justified to %d cols' % width

    def replace(self, b):
        q = self.prompt('Replace (^R) - find: ', self.last_search)
        if not q:
            return
        self.last_search = q
        rep = self.prompt('Replace with: ')
        rx = self._search_regex(q)
        count = 0
        b.snapshot()
        for i, line in enumerate(b.lines):
            new, n = rx.subn(rep, line)
            if n:
                b.lines[i] = new
                count += n
        if count:
            b.modified = True
        else:
            b.undo_stack.pop()
        self.message = 'replaced %d occurrence(s)' % count if count else 'not found: %s' % q

    # ---------- completion (2.1) ----------

    def _word_cands(self, b):
        words = set()
        for l in b.lines:
            words.update(re.findall(r'[A-Za-z_]\w{1,}', l))
        words.update(KEYWORDS.get(lang_of(b.filename or b.name()), []))
        return sorted(words)

    def _path_cands(self, prefix):
        import glob
        exp = os.path.expanduser(prefix)
        out = []
        for p in sorted(glob.glob(exp + '*'))[:50]:
            shown = p
            if prefix.startswith('~'):
                shown = '~' + p[len(os.path.expanduser('~')):]
            if os.path.isdir(p):
                shown += '/'
            out.append(shown)
        return out

    def complete(self, b):
        """Ctrl+Space completion: paths when the token looks like a path,
        else buffer words + language keywords, with a popup picker."""
        line = b.lines[b.cy]
        pm = re.search(r'(~?\.{0,2}/[\w.\-/]*)$', line[:b.cx])
        if pm:
            prefix = pm.group(1)
            all_cands = self._path_cands(prefix)
            path_mode = True
        else:
            wm = re.search(r'[A-Za-z_]\w*$', line[:b.cx])
            if not wm:
                self.message = 'nothing to complete'
                return
            prefix = wm.group(0)
            all_cands = self._word_cands(b)
            path_mode = False
        cands = [c for c in all_cands if c.startswith(prefix) and c != prefix]
        if not cands:
            self.message = 'no completions'
            return
        pick = self._complete_popup(b, cands if not path_mode else all_cands,
                                    prefix, path_mode,
                                    all_cands if not path_mode else None)
        if pick is None:
            self.message = 'completion cancelled'
            return
        b.snapshot()
        line = b.lines[b.cy]
        b.lines[b.cy] = line[:b.cx - len(prefix)] + pick + line[b.cx:]
        b.cx += len(pick) - len(prefix)
        b.modified = True
        self.message = 'completed: %s' % pick

    def _complete_popup(self, b, cands, prefix, path_mode, word_source):
        sel = 0
        cur = list(cands)
        while True:
            rect = getattr(self, '_rects', {}).get(self.active, (1, 0, 10, 40))
            ry, rx, rh, rw = rect
            num_w = len(str(len(b.lines))) + 1 if self.show_numbers else 0
            row = ry + min(b.cy - b.top, rh - 2)
            col = rx + num_w + max(0, b.cx - b.left)
            height = min(8, len(cur))
            prow = row + 1 if row + 1 + height < ry + rh else row - height
            width = min(max(len(c) for c in cur[:8]) + 2, rw - 2) if cur else 8
            pcol = min(col, rx + rw - width - 1)
            if not cur:
                return None
            for i in range(height):
                c = cur[i]
                attr = curses.A_REVERSE if i == sel else curses.A_NORMAL
                try:
                    self.scr.addnstr(prow + i, pcol,
                                     (' ' + c).ljust(width), width, attr)
                except curses.error:
                    pass
            self.scr.refresh()
            try:
                k = self._next_key()
            except KeyboardInterrupt:
                return None
            if k == 27:
                return None
            if k in (13, 10, curses.KEY_ENTER):
                return cur[sel]
            if k in (curses.KEY_DOWN, 9):
                sel = (sel + 1) % len(cur)
                continue
            if k == curses.KEY_UP:
                sel = (sel - 1) % len(cur)
                continue
            if k in (curses.KEY_BACKSPACE, 127, 8):
                prefix = prefix[:-1]
                if not prefix:
                    return None
            elif isinstance(k, int) and 32 <= k < 0x110000:
                prefix += chr(k)
            else:
                return None
            if path_mode:
                cur = [c for c in self._path_cands(prefix)
                       if c != prefix] or []
            else:
                cur = [c for c in word_source
                       if c.startswith(prefix) and c != prefix]
            sel = 0
            if not cur:
                self.message = 'no completions'
                return None

    # ---------- live completion while typing (2.7) ----------

    _CMDS = None
    _BUILTINS = ("cd", "ls", "cat", "echo", "pwd", "export", "unset", "alias",
                 "source", "git", "python3", "make", "grep", "sed", "awk",
                 "find", "ssh", "scp", "tar", "zip", "curl", "docker", "sudo",
                 "vim", "nano", "zero", "zeroshell", "which", "chmod", "mkdir")

    def _commands(self):
        """Executables on PATH + the builtins above, cached for the session."""
        if ZeroEditor._CMDS is None:
            names = set(ZeroEditor._BUILTINS)
            for d in (os.environ.get("PATH") or "").split(os.pathsep):
                try:
                    for n in os.listdir(d):
                        p = os.path.join(d, n)
                        try:
                            if os.path.isfile(p) and os.access(p, os.X_OK):
                                names.add(n)
                        except OSError:
                            pass
                except OSError:
                    continue
            ZeroEditor._CMDS = sorted(names)
        return ZeroEditor._CMDS

    def _ac_token(self, b):
        """What is being completed at the cursor: (kind, word, start_col)."""
        line = b.lines[b.cy][:b.cx]
        pm = re.search(r'(~?\.{0,2}/[\w.\-/]*)$', line)
        if pm:
            return ('path', pm.group(1), b.cx - len(pm.group(1)))
        wm = re.search(r'[A-Za-z_][\w.\-]*$', line)
        if not wm:
            return None
        word = wm.group(0)
        before = line[:wm.start()].rstrip()
        kind = 'cmd' if (not before or before[-1] in ';|&(') else 'arg'
        return (kind, word, b.cx - len(word))

    def _ac_candidates(self, b, kind, word):
        if kind == 'path':
            return [c for c in self._path_cands(word) if c != word][:60]
        lang = lang_of(b.filename or b.name())
        pool = list(self._commands()) if kind == 'cmd' else []
        pool += self._word_cands(b)
        pool += KEYWORDS.get(lang, [])
        pool += PY_BUILTINS if lang == '.py' else []
        seen, out = set(), []
        for c in pool:
            if c.startswith(word) and c != word and c not in seen:
                seen.add(c)
                out.append(c)
        return out[:60]

    def ac_refresh(self, b):
        """Rebuild the live popup after an edit."""
        if not getattr(self, 'ac_auto', True):
            self.ac = None
            return
        tok = self._ac_token(b)
        if not tok:
            self.ac = None
            return
        kind, word, start = tok
        if kind != 'path' and len(word) < 2:
            self.ac = None
            return
        cands = self._ac_candidates(b, kind, word)
        if not cands:
            self.ac = None
            return
        prev = self.ac
        sel = 0
        if prev and prev.get('prefix') == word and prev.get('start') == start:
            sel = min(prev.get('sel', 0), len(cands) - 1)
        self.ac = {'kind': kind, 'prefix': word, 'start': start,
                   'cands': cands, 'sel': sel}

    def ac_accept(self, b):
        ac = self.ac
        if not ac:
            return False
        cand = ac['cands'][ac['sel']]
        line = b.lines[b.cy]
        start = ac['start']
        b.snapshot()
        b.lines[b.cy] = line[:start] + cand + line[b.cx:]
        b.cx = start + len(cand)
        b.modified = True
        self.message = 'completed: %s' % cand
        self.ac = None
        return True

    def ac_move(self, step):
        ac = self.ac
        if not ac:
            return False
        ac['sel'] = (ac['sel'] + step) % len(ac['cands'])
        return True

    def ac_draw(self, b):
        """Popup under the cursor + the inline grey ghost."""
        ac = self.ac
        rect = getattr(self, '_rects', {}).get(self.active)
        if not ac or not rect:
            return
        ry, rx, rh, rw = rect
        num_w = len(str(len(b.lines))) + 1 if self.show_numbers else 0
        row = ry + min(b.cy - b.top, max(0, rh - 2))
        col = rx + num_w + max(0, b.cx - b.left)
        cands = ac['cands']
        ghost = cands[ac['sel']][len(ac['prefix']):]
        if ghost:
            try:
                self.scr.addnstr(row, col, ghost, max(0, rx + rw - col - 1),
                                 curses.A_DIM)
            except curses.error:
                pass
        height = min(6, len(cands))
        width = min(max(len(c) for c in cands[:6]) + 2, max(8, rw - 2))
        prow = row + 1 if row + 1 + height < ry + rh - 1 else row - height
        pcol = max(rx, min(col, rx + rw - width - 1))
        for i in range(height):
            attr = curses.A_REVERSE if i == ac['sel'] else curses.A_NORMAL
            try:
                self.scr.addnstr(prow + i, pcol,
                                 (' ' + cands[i]).ljust(width), width, attr)
            except curses.error:
                pass

    # ---------- registers/macros/marks/jumps (2.1) ----------

    def play_macro(self, reg):
        keys = self.macros.get(reg)
        if not keys:
            self.message = 'no macro in @%s' % reg
            return
        if self._replay_depth >= 8:
            self.message = 'macro recursion limit'
            return
        self._replay_depth += 1
        try:
            self.replay_queue.extend(keys)
            self.last_macro = reg
            self.message = 'playing @%s' % reg
        finally:
            self._replay_depth -= 1

    def _push_jump(self):
        b = self.cur()
        pos = (self.buffers.index(b), b.cy, b.cx)
        if self.jump_pos < len(self.jumps) - 1:
            self.jumps = self.jumps[:self.jump_pos + 1]
        if self.jump_pos < 0 or self.jumps[self.jump_pos] != pos:
            self.jumps.append(pos)
            self.jump_pos = len(self.jumps) - 1

    def _goto_pos(self, bi, cy, cx):
        bi = min(bi, len(self.buffers) - 1)
        self.active.buf_index = bi
        b = self.cur()
        b.cy = min(cy, len(b.lines) - 1)
        b.cx = min(cx, len(b.lines[b.cy]))

    def jump_back(self):
        if not self.jumps:
            self.message = 'jump list empty'
            return
        b = self.cur()
        cur = (self.buffers.index(b), b.cy, b.cx)
        if (self.jump_pos == len(self.jumps) - 1
                and self.jumps[self.jump_pos] != cur):
            self.jumps.append(cur)
            self.jump_pos = len(self.jumps) - 1
        if self.jump_pos > 0:
            self.jump_pos -= 1
            self._goto_pos(*self.jumps[self.jump_pos])
            self.message = 'jump %d/%d' % (self.jump_pos + 1, len(self.jumps))
        else:
            self.message = 'already oldest jump'

    def jump_forward(self):
        if self.jump_pos < len(self.jumps) - 1:
            self.jump_pos += 1
            self._goto_pos(*self.jumps[self.jump_pos])
            self.message = 'jump %d/%d' % (self.jump_pos + 1, len(self.jumps))
        else:
            self.message = 'already newest jump'

    # ---------- vim-style command line ----------

    def command(self):
        cmd = self.prompt(':')
        if not cmd:
            return
        self.run_command(cmd.lstrip(':').strip())

    def run_command(self, cmd):
        b = self.cur()
        parts = cmd.strip().split()
        if not parts:
            return
        c = parts[0]
        if re.fullmatch(r'\d+', c):
            self.goto_line(int(c))
            return
        m = re.match(r'^(%|\d+(?:\s*,\s*\d+)?)\s*!\s*(.+)$', cmd.strip())
        if m:
            rng, shell = m.group(1), m.group(2)
            if rng == '%':
                y1, y2 = 0, len(b.lines) - 1
            elif ',' in rng:
                a1, a2 = rng.split(',')
                y1, y2 = int(a1) - 1, int(a2) - 1
            else:
                y1 = y2 = int(rng) - 1
            self.filter_range(b, y1, y2, shell)
            return
        if cmd.strip().startswith('!'):
            self.shell_out(cmd.strip()[1:].strip())
            return
        m = re.fullmatch(r'%?s/(.+?)/(.*?)/([gci]*)', cmd.strip())
        if m:
            find, rep, flags = m.group(1), m.group(2), m.group(3)
            g = 'g' in flags
            fl = re.IGNORECASE if 'i' in flags else 0
            try:
                rx = re.compile(find, fl)
            except re.error:
                rx = re.compile(re.escape(find), fl)
            count = 0
            b.snapshot()

            state = {'all': False}

            def sub_line(lineno, confirm):
                line = b.lines[lineno]
                if not confirm or state['all']:
                    new, n = rx.subn(rep, line,
                                     count=0 if (g or state['all']) else 1)
                    b.lines[lineno] = new
                    return n
                done = 0
                out, last = '', 0
                for mm in rx.finditer(line):
                    b.lines[lineno] = (line[:mm.start()] + '>>' + mm.group(0)
                                       + '<<' + line[mm.end():])
                    self.render()
                    ans = self.prompt('replace with %s? (y/n/a all) ' % rep)
                    b.lines[lineno] = line
                    if ans.lower().startswith('a'):
                        state['all'] = True
                        rest, n = rx.subn(rep, line[mm.start():])
                        out += line[last:mm.start()] + rest
                        b.lines[lineno] = out
                        return done + n
                    if ans.lower().startswith('y'):
                        out += line[last:mm.start()] + mm.expand(rep)
                        done += 1
                    else:
                        out += line[last:mm.end()]
                    last = mm.end()
                    if not g:
                        break
                out += line[last:]
                b.lines[lineno] = out
                return done

            if cmd.strip().startswith('%'):
                for i in range(len(b.lines)):
                    count += sub_line(i, 'c' in flags)
            else:
                count = sub_line(b.cy, 'c' in flags)
            if count:
                b.modified = True
            else:
                b.undo_stack.pop()
            self.message = ':s -> %d replacement(s)' % count
            return
        if c == 'spell':
            import shutil as _sh
            tool = (_sh.which('aspell') or _sh.which('hunspell')
                    or _sh.which('ispell'))
            if tool:
                import subprocess as _sp
                import tempfile as _tf
                with _tf.NamedTemporaryFile('w', suffix='.txt',
                                            delete=False) as f:
                    f.write('\n'.join(b.lines))
                    tmp = f.name
                try:
                    cmd = ([tool, 'list'] if 'aspell' in tool
                           else [tool, '-l'])
                    out = _sp.run(cmd + [tmp], capture_output=True,
                                  text=True).stdout
                    words = sorted(set(w2 for w2 in out.split() if w2))
                finally:
                    os.unlink(tmp)
            else:
                # fallback: wordlist check (system dict, else bundled list)
                wlist = None
                for cand in ('/usr/share/dict/words',
                             os.path.join(os.path.dirname(
                                 os.path.abspath(__file__)), 'words.txt')):
                    if os.path.exists(cand):
                        wlist = cand
                        break
                if not wlist:
                    self.message = 'spell: no aspell/hunspell and no wordlist'
                    return
                try:
                    with open(wlist, encoding='utf-8', errors='replace') as f:
                        known = set(w2.strip().lower() for w2 in f)
                except OSError:
                    self.message = 'spell: could not read wordlist'
                    return
                bad = set()
                for ln in b.lines:
                    for w2 in re.findall(r"[A-Za-z][A-Za-z']{2,}", ln):
                        lw = w2.lower()
                        # skip identifiers: camelCase, PascalCase, ALLCAPS
                        if any(c.isupper() for c in w2[1:]):
                            continue
                        if (lw not in known
                                and lw.rstrip("'s") not in known):
                            bad.add(lw)
                words = sorted(bad)
            if not words:
                self.message = 'spell: no misspellings found'
                return
            self.message = 'spell: %d misspelled: %s' % (
                len(words), ' '.join(words[:5]))
            # jump to the first misspelling
            rx = self._search_regex(re.escape(words[0]))
            hit = self._find_from(b, rx, True, (0, -1))
            if hit:
                b.cy, b.cx = hit
            return
        if c in ('w', 'write'):
            if self.save(b, parts[1] if len(parts) > 1 else None):
                self.message = 'saved: %s' % b.name()
            return
        if c in ('q', 'quit'):
            self.close_window(force=False)
            return
        if c in ('q!', 'quit!'):
            self.close_window(force=True)
            return
        if c in ('wq', 'x'):
            if self.save(b, parts[1] if len(parts) > 1 else None):
                self.close_window(force=True)
            return
        if c in ('bn', 'bnext'):
            self.switch_buffer(1)
            return
        if c in ('bp', 'bprev', 'bN'):
            self.switch_buffer(-1)
            return
        mb = re.fullmatch(r'b(\d+)', c)
        if mb:
            c, parts = 'b', ['b', mb.group(1)]
        if c == 'b' and len(parts) > 1 and parts[1].isdigit():
            idx = int(parts[1]) - 1
            if 0 <= idx < len(self.buffers):
                self.active.buf_index = idx
            return
        if c in ('e', 'edit') and len(parts) > 1:
            idx = self.open_buffer(parts[1])
            self.active.buf_index = idx
            self.message = 'opened: %s' % parts[1]
            return
        if c == 'split':
            self.split_active('h')
            if len(parts) > 1:
                self.active.buf_index = self.open_buffer(parts[1])
                self.message = 'opened: %s' % parts[1]
            return
        if c == 'vsplit':
            self.split_active('v')
            if len(parts) > 1:
                self.active.buf_index = self.open_buffer(parts[1])
                self.message = 'opened: %s' % parts[1]
            return
        if c == 'close':
            self.close_window(force=False)
            return
        if c == 'set' and len(parts) > 1:
            opt = parts[1].lower()
            if opt in ('number', 'nu'):
                self.show_numbers = True
            elif opt in ('nonumber', 'nonu'):
                self.show_numbers = False
            elif opt == 'syntax':
                self.show_syntax = True
            elif opt == 'nosyntax':
                self.show_syntax = False
            elif opt == 'autoindent':
                self.autoindent = True
            elif opt == 'noautoindent':
                self.autoindent = False
            elif opt == 'autopair':
                self.autopair = True
            elif opt == 'noautopair':
                self.autopair = False
            elif opt == 'wrap':
                self.wrap = True
            elif opt == 'nowrap':
                self.wrap = False
            elif opt in ('relativenumber', 'rnu'):
                self.relativenumber = True
            elif opt in ('norelativenumber', 'nornu'):
                self.relativenumber = False
            elif opt == 'list':
                self.list_mode = True
            elif opt == 'nolist':
                self.list_mode = False
            elif opt == 'vimode':
                self.vimode = True
                self.mode = 'normal'
            elif opt == 'novimode':
                self.vimode = False
                self.mode = 'insert'
            self.message = 'set %s' % opt
            return
        if c == 'align' and len(parts) > 1:
            ch = parts[1][0]
            sel = b.selection()
            if sel is not None:
                y1, _, y2, _ = sel
            else:
                y1 = b.cy
                while y1 > 0 and b.lines[y1 - 1].strip():
                    y1 -= 1
                y2 = b.cy
                while y2 < len(b.lines) - 1 and b.lines[y2 + 1].strip():
                    y2 += 1
            rows = []
            for i in range(y1, y2 + 1):
                l = b.lines[i]
                idx = l.find(ch)
                if idx > 0:
                    rows.append((i, l[:idx].rstrip(), l[idx:].lstrip()))
            if rows:
                b.snapshot()
                wmax = max(len(r[1]) for r in rows)
                for i, left, right in rows:
                    b.lines[i] = left.ljust(wmax) + ' ' + right
                b.modified = True
            self.message = 'aligned %d line(s) on %s' % (len(rows), ch)
            return
        if c == 'retab':
            b.snapshot()
            n = 0
            for i, l in enumerate(b.lines):
                if '\t' in l:
                    b.lines[i] = l.expandtabs(4)
                    n += 1
            if n:
                b.modified = True
            else:
                b.undo_stack.pop()
            self.message = ('retab: %d line(s)' % n) if n else 'no tabs'
            return
        if c in ('buffers', 'ls'):
            self.message = '  '.join('%d:%s%s' % (i + 1, bf.name(),
                                     '*' if bf.modified else '')
                                     for i, bf in enumerate(self.buffers))
            return
        if c == 'only':
            self.layout = self.active
            self.tabs[self.tab_index] = [self.layout, self.active]
            self._full_redraw()
            self.message = 'only window kept'
            return
        if c in ('tabnew', 'tabe'):
            self.tabs[self.tab_index] = [self.layout, self.active]
            idx = self.active.buf_index
            if len(parts) > 1:
                idx = self.open_buffer(parts[1])
            self.layout = Window(idx)
            self.active = self.layout
            self.tabs.append([self.layout, self.active])
            self.tab_index = len(self.tabs) - 1
            self.message = 'tab %d/%d' % (self.tab_index + 1, len(self.tabs))
            return
        if c in ('tabn', 'tabnext', 'tabp', 'tabprev'):
            if len(self.tabs) < 2:
                self.message = 'only one tab (:tabnew to add)'
                return
            self.tabs[self.tab_index] = [self.layout, self.active]
            d = 1 if c in ('tabn', 'tabnext') else -1
            self.tab_index = (self.tab_index + d) % len(self.tabs)
            self.layout, self.active = self.tabs[self.tab_index]
            self._full_redraw()
            self.message = 'tab %d/%d' % (self.tab_index + 1, len(self.tabs))
            return
        if c in ('tabc', 'tabclose'):
            if len(self.tabs) < 2:
                self.message = 'cannot close the last tab'
                return
            del self.tabs[self.tab_index]
            self.tab_index = max(0, self.tab_index - 1)
            self.layout, self.active = self.tabs[self.tab_index]
            self._full_redraw()
            self.message = 'tab closed - tab %d/%d' % (self.tab_index + 1,
                                                       len(self.tabs))
            return
        if c == 'r' and len(parts) > 1:
            self.read_into(b, cmd.strip()[1:].strip())
            return
        if c == 'format':
            self.format_buffer(b)
            return
        if c == 'fold':
            self.toggle_fold(b)
            return
        # 2.4: :g/pat/cmd - run a command on every line matching pat
        mg = re.fullmatch(r'(g!|g|v)/(.+?)/(.*)', cmd.strip())
        if mg:
            invert = mg.group(1) in ('g!', 'v')
            pat, sub = mg.group(2), mg.group(3).strip()
            try:
                rx = re.compile(pat)
            except re.error:
                rx = re.compile(re.escape(pat))
            hits = [i for i, l in enumerate(b.lines)
                    if bool(rx.search(l)) != invert]
            if sub in ('d', 'delete'):
                if not hits:
                    self.message = ':g - no matches'
                    return
                b.snapshot()
                for i in reversed(hits):
                    del b.lines[i]
                if not b.lines:
                    b.lines = ['']
                b.cy = min(b.cy, len(b.lines) - 1)
                b.cx = 0
                b.modified = True
                self.message = ':g -> deleted %d line(s)' % len(hits)
                return
            ms = re.fullmatch(r's/(.+?)/(.*?)/([gci]*)', sub)
            if ms:
                find, rep, flags = ms.groups()
                fl = re.IGNORECASE if 'i' in flags else 0
                try:
                    rx2 = re.compile(find, fl)
                except re.error:
                    rx2 = re.compile(re.escape(find), fl)
                b.snapshot()
                count = 0
                for i in hits:
                    new, n = rx2.subn(rep, b.lines[i],
                                      count=0 if 'g' in flags else 1)
                    b.lines[i] = new
                    count += n
                if count:
                    b.modified = True
                else:
                    b.undo_stack.pop()
                self.message = ':g -> %d replacement(s) on %d line(s)' % (
                    count, len(hits))
                return
            if sub in ('p', 'print'):
                self.message = ':g - %d match(es): %s' % (
                    len(hits), ', '.join(str(i + 1) for i in hits[:8]))
                return
            # 2.5: any other ex command runs once per matching line,
            # bottom-up so line numbers stay valid, as a single undo step
            if not sub:
                self.message = ':g/pat/cmd - d, s/old/new/[gi], p, or any :command'
                return
            if getattr(self, '_in_global', False):
                self.message = ':g cannot be nested'
                return
            b.snapshot()
            b._suppress_snapshot = True
            self._in_global = True
            ran = 0
            try:
                for i in reversed(hits):
                    if i >= len(b.lines):
                        continue
                    b.cy, b.cx = i, 0
                    self.run_command(sub)
                    ran += 1
            finally:
                self._in_global = False
                b._suppress_snapshot = False
            if b.lines:
                b.cy = min(hits[0], len(b.lines) - 1)
                b.cx = 0
            b.modified = True
            self.message = ':g -> ran "%s" on %d line(s)' % (sub, ran)
            return
        # 2.4: window resize - :resize N / :resize +/-N / :vertical resize N
        mr = re.fullmatch(r'(vertical\s+)?res(?:ize)?\s*([+-]?\d+)?', cmd.strip())
        if mr:
            vert = bool(mr.group(1))
            num = mr.group(2)
            orient = 'v' if vert else 'h'
            if num is None:
                self.message = ':resize needs a size (N or +N/-N)'
                return
            if num.startswith(('+', '-')):
                self.resize_active(orient, int(num))
            else:
                self.resize_active(orient, 0, absolute=int(num))
            return
        # 2.4: sessions + rc files
        if c in ('mksession', 'mks'):
            self.mksession(parts[1] if len(parts) > 1 else None)
            return
        if c in ('source', 'so') and len(parts) > 1:
            path = os.path.expanduser(parts[1])
            try:
                with open(path, 'r', errors='replace') as f:
                    head = f.read(64).lstrip()
            except OSError as e:
                self.message = 'source: cannot read %s: %s' % (path, e)
                return
            if head.startswith('{'):
                self.load_session(path)
            else:
                self.source_rc(path)
            return
        self.message = 'unknown command: %s' % cmd

    def goto_line(self, n):
        b = self.cur()
        self._push_jump()
        b.cy = max(0, min(n - 1, len(b.lines) - 1))
        b.cx = min(b.cx, len(b.lines[b.cy]))

    def switch_buffer(self, delta):
        w = self.active
        w.buf_index = (w.buf_index + delta) % len(self.buffers)
        self.message = 'buffer %d: %s' % (w.buf_index + 1,
                                          self.buffers[w.buf_index].name())

    def split_active(self, orient):
        new = Window(self.active.buf_index)
        self.layout = self._replace(self.layout, self.active,
                                    Split(orient, self.active, new))
        self.active = new
        self.message = '%ssplit (Ctrl+W to switch)' % ('v' if orient == 'v' else '')

    def _replace(self, node, target, repl):
        if node is target:
            return repl
        if isinstance(node, Split):
            node.a = self._replace(node.a, target, repl)
            node.b = self._replace(node.b, target, repl)
        return node

    # ---------- 2.4: window resize ----------

    def _node_rects(self, node, y, x, h, w, out=None):
        """Pure copy of the render_node geometry: window -> (y, x, h, w)."""
        if out is None:
            out = {}
        if isinstance(node, Window):
            out[node] = (y, x, h, w)
            return out
        if node.orient == 'v':
            w1 = max(10, int(round(w * node.ratio, 6)))
            self._node_rects(node.a, y, x, h, w1, out)
            self._node_rects(node.b, y, x + w1 + 1, h, w - w1 - 1, out)
        else:
            h1 = max(3, int(round(h * node.ratio, 6)))
            self._node_rects(node.a, y, x, h1, w, out)
            self._node_rects(node.b, y + h1 + 1, x, h - h1 - 1, w, out)
        return out

    def resize_active(self, orient, delta, absolute=None):
        """Resize the active window: orient 'h' = height, 'v' = width.
        delta is relative (+/-N); absolute, when set, is the target size."""
        hh, ww = self.scr.getmaxyx()
        area_top = self.status_h
        area_h = hh - self.status_h - self.bar_h - 1
        rects = self._node_rects(self.layout, area_top, 0, area_h, ww)
        if self.active not in rects:
            self.message = 'resize: no window'
            return
        # nearest ancestor split of the wanted orientation containing active
        path = []

        def walk(node, acc):
            if node is self.active:
                path.extend(acc)
                return True
            if isinstance(node, Split):
                return (walk(node.a, acc + [(node, 'a')]) or
                        walk(node.b, acc + [(node, 'b')]))
            return False
        walk(self.layout, [])
        target = None
        for sp, side in reversed(path):
            if sp.orient == orient:
                target = (sp, side)
                break
        if target is None:
            self.message = 'resize: no %s split on this window' % (
                'horizontal' if orient == 'h' else 'vertical')
            return
        sp, side = target
        r = rects.get(sp.a) if side == 'a' else rects.get(sp.b)
        other = rects.get(sp.b) if side == 'a' else rects.get(sp.a)
        if orient == 'h':
            cur = r[2]
            region = r[2] + other[2] + 1
        else:
            cur = r[3]
            region = r[3] + other[3] + 1
        new = absolute if absolute is not None else cur + delta
        lo, hi = (3 if orient == 'h' else 10), region - 1 - (3 if orient == 'h' else 10)
        new = max(lo, min(hi, new))
        # exact: first child gets int(region * ratio); the divider takes 1
        if side == 'a':
            sp.ratio = new / float(region)
        else:
            sp.ratio = 1.0 - (new + 1.0) / region
        self._full_redraw()
        self.message = 'window %s: %d -> %d' % (
            'height' if orient == 'h' else 'width', cur, new)

    def close_window(self, force):
        wins = self.all_windows()
        b = self.cur()
        if b.modified and not force:
            ans = self.prompt('Buffer modified. Save? (y=yes n=no c=cancel) ')
            if ans.lower().startswith('y'):
                if not self.save(b, None):
                    return
            elif ans.lower().startswith('c'):
                return
        if len(wins) == 1:
            if len(self.buffers) > 1:
                self.write_undofile(b)
                del self.buffers[wins[0].buf_index]
                for w2 in self.all_windows_everywhere():
                    w2.buf_index = min(w2.buf_index, len(self.buffers) - 1)
                return
            self.write_undofile(b)
            self.running = False
            return
        # remove active window from layout tree
        self._remove_node(self.active)
        self.active = self.all_windows()[0]

    def _remove_node(self, target):
        def rec(node):
            if isinstance(node, Window):
                return None
            if node.a is target:
                return node.b
            if node.b is target:
                return node.a
            ra = rec(node.a)
            if ra is not None:
                node.a = ra
                return node
            rb = rec(node.b)
            if rb is not None:
                node.b = rb
                return node
            return None
        if self.layout is target:
            return
        new = rec(self.layout)
        if new is not None:
            self.layout = new

    # ---------- save ----------

    def save(self, b, path=None):
        path = path or b.filename
        if not path:
            path = self.prompt('File name to write: ')
            if not path:
                self.message = 'aborted'
                return False
            b.filename = path
        try:
            with open(path, 'w') as f:
                f.write('\n'.join(b.lines) + '\n')
            b.modified = False
            self.write_undofile(b)
            return True
        except OSError as e:
            self.message = 'error writing: %s' % e
            return False

    # ---------- syntax highlight ----------

    def spans_for(self, line, ext):
        spans = []  # (start, end, color_id) 1=kw 2=str 3=comment 4=num
        if ext in HASH_COMMENT:
            m = re.search(r'(^|\s)#', line)
            if m:
                spans.append((m.start(0) if m.group(1) == '' else m.start(0) + 1,
                              len(line), 3))
        if ext in SLASH_COMMENT:
            idx = line.find('//')
            if idx >= 0:
                spans.append((idx, len(line), 3))
        for m in re.finditer(r'"[^"]*"|\'[^\']*\'', line):
            spans.append((m.start(), m.end(), 2))
        for m in re.finditer(r'\b\d+\b', line):
            spans.append((m.start(), m.end(), 4))
        kws = KEYWORDS.get(ext, [])
        if kws:
            for m in re.finditer(r'\b(%s)\b' % '|'.join(re.escape(k) for k in kws), line):
                spans.append((m.start(), m.end(), 1))
        for rx, cid in EXTRA_PATTERNS.get(ext, []):
            m = rx.search(line)
            if m:
                spans.append((m.start(), m.end(), cid))
        return spans

    # ---------- rendering ----------

    def render(self):
        self.scr.erase()
        h, w = self.scr.getmaxyx()
        # top status bar
        b = self.cur()
        wins = self.all_windows()
        buf_list = ' '.join('[%d:%s%s]' % (i + 1, bf.name(),
                            '*' if bf.modified else '')
                            for i, bf in enumerate(self.buffers))
        tabinfo = ('tab %d/%d | ' % (self.tab_index + 1, len(self.tabs))
                   if len(self.tabs) > 1 else '')
        title = ' zero %s - %s | %s%s ' % (VERSION, BRAND, tabinfo, buf_list)
        self.scr.addnstr(0, 0, title, w - 1, curses.A_REVERSE)
        if self.vimode:
            label = {'visual': 'VISUAL', 'vline': 'VISUAL LINE',
                     'vblock': 'VISUAL BLOCK'}.get(self.mode,
                                                  self.mode.upper())
            tag = '-- %s --' % label
            self.scr.addnstr(0, max(0, w - len(tag) - 1), tag, len(tag),
                             curses.A_REVERSE | curses.A_BOLD)

        area_top = self.status_h
        area_h = h - self.status_h - self.bar_h - 1
        self.render_node(self.layout, area_top, 0, area_h, w)

        # 2.7: live completion popup + inline ghost
        try:
            self.ac_draw(b)
        except Exception:
            pass

        # message line
        if self.message:
            self.scr.addnstr(h - self.bar_h - 1, 0, self.message, w - 1,
                             curses.A_BOLD)
        else:
            pos = 'line %d/%d  col %d %s' % (b.cy + 1, len(b.lines), b.cx + 1,
                                             '(modified)' if b.modified else '')
            self.scr.addnstr(h - self.bar_h - 1, 0, pos, w - 1)

        # shortcut bar (nano style)
        bar1 = '^O Save  ^X Exit  ^F Find  ^B Back  ^R Repl  ^K Cut  ^U Paste  M-j Just'
        bar2 = '^A Mark  ^Z Undo  ^Y Redo  ^T :cmd  ^C Pos  M-n Next  M-N Prev  ^G Help'
        self.scr.addnstr(h - 2, 0, bar1, w - 1, curses.A_REVERSE)
        self.scr.addnstr(h - 1, 0, bar2, w - 1, curses.A_REVERSE)

        # place cursor
        self.place_cursor(self.active, self._rects[self.active])
        self.scr.refresh()

    def render_node(self, node, y, x, h, w):
        if not hasattr(self, '_rects'):
            self._rects = {}
        if isinstance(node, Window):
            self._rects[node] = (y, x, h, w)
            self.render_window(node, y, x, h, w)
            return
        if node.orient == 'v':
            w1 = max(10, int(round(w * node.ratio, 6)))
            self.render_node(node.a, y, x, h, w1)
            for row in range(y, y + h):
                try:
                    self.scr.addch(row, x + w1, curses.ACS_VLINE, curses.A_REVERSE)
                except curses.error:
                    pass
            self.render_node(node.b, y, x + w1 + 1, h, w - w1 - 1)
        else:
            h1 = max(3, int(round(h * node.ratio, 6)))
            self.render_node(node.a, y, x, h1, w)
            for col in range(x, x + w):
                try:
                    self.scr.addch(y + h1, col, curses.ACS_HLINE, curses.A_REVERSE)
                except curses.error:
                    pass
            self.render_node(node.b, y + h1 + 1, x, h - h1 - 1, w)

    def render_window(self, win, y, x, h, w):
        if h <= 1 or w <= 1:
            return
        b = self.buffers[win.buf_index]
        ext = lang_of(b.filename or b.name())
        text_h = h - 1
        num_w = len(str(len(b.lines))) + 1 if self.show_numbers else 0
        ww = w - num_w
        if ww < 1:
            return
        active = win is self.active
        if active:
            self._last_ww = ww
            self._fix_cursor(b)
        vis = self._vis_lines(b) or [0]
        cvi = vis.index(b.cy) if b.cy in vis else 0
        # horizontal scroll (unused in wrap mode)
        if not self.wrap:
            if b.cx < b.left:
                b.left = b.cx
            if b.cx >= b.left + ww:
                b.left = b.cx - ww + 1
        else:
            b.left = 0
        # vertical scroll, in visible-line-index space (fold-aware)
        try:
            top_vi = vis.index(b.top)
        except ValueError:
            top_vi = next((i for i, li in enumerate(vis) if li >= b.top), 0)
        if cvi < top_vi:
            top_vi = cvi

        def rows_to_cursor(a):
            rows = sum(self._seg_count(b, vis[i], ww) for i in range(a, cvi))
            if self.wrap and ww > 0:
                rows += b.cx // ww
            return rows

        while top_vi < cvi and rows_to_cursor(top_vi) >= text_h:
            top_vi += 1
        b.top = vis[top_vi]
        sel = b.selection() if self.mode != 'vblock' else None
        block = self._vblock_rect(b) if active else None
        match = self._match_bracket(b) if active else None
        fold_starts = {f[0]: f[1] for f in b.folds}
        row = 0
        vi = top_vi
        while row < text_h and vi < len(vis):
            li = vis[vi]
            line = b.lines[li]
            spans = self.spans_for(line, ext) if self.show_syntax else []
            if self.show_numbers:
                if self.relativenumber and li != b.cy:
                    num = '%*d ' % (num_w - 1, abs(vi - cvi))
                else:
                    num = '%*d ' % (num_w - 1, li + 1)
                self.scr.addnstr(y + row, x, num, num_w, curses.A_DIM)
            if self.wrap:
                segs = [(i * ww, line[i * ww:(i + 1) * ww])
                        for i in range(self._seg_count(b, li, ww))]
            else:
                segs = [(b.left, line[b.left:b.left + ww])]
            fold_end = fold_starts.get(li)
            trail = len(line.rstrip()) if self.list_mode else -1
            for si, (off, segtext) in enumerate(segs):
                if row >= text_h:
                    break
                if si > 0 and self.show_numbers:
                    self.scr.addnstr(y + row, x, ' ' * num_w, num_w)
                col = x + num_w
                for i, ch in enumerate(segtext):
                    real_i = off + i
                    attr = curses.A_NORMAL
                    if self.colors:
                        for s, e, cid in spans:
                            if s <= real_i < e:
                                attr = curses.color_pair(cid)
                                break
                    if sel is not None:
                        y1, x1, y2, x2 = sel
                        if y1 <= li <= y2 and \
                                (li > y1 or real_i >= x1) and \
                                (li < y2 or real_i < x2):
                            attr = curses.A_REVERSE
                    if block is not None:
                        by1, bx1, by2, bx2 = block
                        if by1 <= li <= by2 and bx1 <= real_i <= bx2:
                            attr = curses.A_REVERSE
                    if match and (li, real_i) == match:
                        attr = curses.A_BOLD | curses.A_UNDERLINE
                    try:
                        if ch == '\t':
                            t = '>---' if self.list_mode else '    '
                            self.scr.addstr(y + row, col + i, t[:ww - i], attr)
                        elif self.list_mode and ch == ' ' and real_i >= trail:
                            self.scr.addch(y + row, col + i, '.', attr | curses.A_DIM)
                        else:
                            self.scr.addch(y + row, col + i, ch, attr)
                    except curses.error:
                        pass
                if fold_end is not None and si == 0:
                    note = ' ... (%d folded)' % (fold_end - li)
                    room = ww - len(segtext)
                    if room > 0:
                        self.scr.addnstr(y + row, col + len(segtext), note,
                                         room, curses.A_DIM | curses.A_BOLD)
                row += 1
            vi += 1
        # window status line
        st = ' %s %s ' % (b.name(), '(modified)' if b.modified else '')
        attr = curses.A_REVERSE | (curses.A_BOLD if win is self.active else 0)
        self.scr.addnstr(y + text_h, x, st.ljust(w), w, attr)

    def place_cursor(self, win, rect):
        y, x, h, w = rect
        b = self.buffers[win.buf_index]
        num_w = len(str(len(b.lines))) + 1 if self.show_numbers else 0
        ww = w - num_w
        vis = self._vis_lines(b) or [0]
        cvi = vis.index(b.cy) if b.cy in vis else 0
        try:
            top_vi = vis.index(b.top)
        except ValueError:
            top_vi = 0
        rows = sum(self._seg_count(b, vis[i], ww)
                   for i in range(top_vi, cvi))
        if self.wrap and ww > 0:
            rows += b.cx // ww
            cx = x + num_w + (b.cx % ww)
        else:
            cx = x + num_w + (b.cx - b.left)
        cy = min(y + rows, y + h - 2)
        cx = min(cx, x + w - 1)
        try:
            self.scr.move(cy, cx)
        except curses.error:
            pass

    # ---------- help ----------

    def help_screen(self):
        h, w = self.scr.getmaxyx()
        lines = [
            'zero %s - %s' % (VERSION, BRAND),
            '=' * 40,
            '',
            'NANO-STYLE KEYS (default, non-modal):',
            '  Ctrl+O save        Ctrl+X exit        Ctrl+F find',
            '  Ctrl+R replace     Ctrl+K cut line/selection  Ctrl+U paste',
            '  Ctrl+A set/unset mark (then move to select)',
            '  Ctrl+Z undo        Ctrl+Y redo        Ctrl+_ go to line',
            '  Ctrl+N next buffer Ctrl+P prev buffer Ctrl+W next window',
            '  Ctrl+G this help   Ctrl+T vim-style command line',
            '  Enter new line    Alt+J reflow paragraph',
            '  arrows/home/end/pgup/pgdn move; typing inserts',
            '',
            'VIM-STYLE COMMANDS (^T):',
            '  :w [file] :q :q! :wq :x   :N line  :e file :bn :bp :b N :buffers',
            '  :split :vsplit :close :only - :tabnew :tabn :tabp :tabc (Alt+t/T)',
            '  :%%s/old/new/g - :!cmd output - :r file/:r !cmd - :%%!cmd filter',
            '  :format (black/prettier/shfmt) - :fold - :spell (aspell/wordlist)',
            '^F/^B isearch, M-n/M-N repeat, M-*/M-# word - ^C pos',
            ':set number/syntax/autoindent/autopair/wrap/relativenumber/list (+no)',
            'REGISTERS / MACROS / MARKS (2.1):',
            '  Alt+" pick register a-z/+ - Alt+q record/stop macro - Alt+@/@. play',
            '  Alt+m set mark - Alt+\' goto mark - Alt+o/Alt+i jump back/fwd',
            'COMPLETION / EDITING (2.1):',
            '  Ctrl+Space complete (words, keywords, paths) - Tab/S-Tab indent',
            '  auto-indent + auto-close pairs - :align CHAR - :retab',
            'FOLDS / WRAP (2.2):',
            '  Alt+z fold/open - Alt+Z open all - Alt+\\ soft wrap - match bracket',
            '  vim: za toggle zc close zo open zR/zM all - Python syntax folds',
            'VIM MODE (2.3) - :set vimode or zero --vim (ESC back to normal):',
            '  i a A I o O insert - v/V visual - h j k l w b e ge 0 $ ^ { } % gg G',
            '  f/F/t/T char - counts (3w) - d c y > < = + motion - dd cc yy >> << ==',
            '  x X r s D C Y - p P - u / Ctrl+R - text objects: di( da" daw dip...',
            '  / ? search - n N repeat - ^O/^I jumps - : commands - nano keys work',
            'NEW IN 2.4:',
            '  Ctrl+V visual block - d/y/x cut/yank rect, I/A/c insert on all lines',
            '  :g/pat/d :g/pat/s/a/b/ :g!/pat/d - run a command on matching lines',
            '  :mksession [file] + :source file - save/restore tabs, splits, files',
            '  :resize N / :vertical resize N - ^W + - < > _ | resize the window',
            '  ~/.zerorc: set ... / map ^X :cmd / map M-x :cmd / map x :cmd',
            '  undo history persists across sessions (saved on write/exit)',
            'NEW IN 2.5:',
            '  ge motion (back to word end) - = smart reindent operator (==, =ip)',
            '  :g/pat/<any :command> runs it on every matching line, one undo',
            '  jump list keys in vim mode: Ctrl+O back / Ctrl+I (Tab) forward',
            'NEW IN 2.6:',
            '  mouse drag-select + wheel scroll - clipboard via OSC52 fallback',
            '  vim fold keys (za/zc/zo/zR/zM) + Python syntax folding (ast)',
            '  :spell fallback chain: aspell/hunspell/ispell, else wordlist',
            'press any key to go back',
        ]
        self.scr.erase()
        for i, l in enumerate(lines[:h - 1]):
            self.scr.addnstr(i, 0, l, w - 1)
        self.scr.refresh()
        self.scr.getch()
        self.message = ''

    # ---------- key handling ----------

    def _move_vertical(self, b, delta, count=1):
        """Move by visible lines; with soft wrap, by screen segments."""
        vis = self._vis_lines(b)
        try:
            vi = vis.index(b.cy)
        except ValueError:
            vi = 0
        ww = self._last_ww
        for _ in range(count):
            if self.wrap and ww > 0:
                col = b.cx % ww
                seg = b.cx // ww
                if delta > 0:
                    if seg + 1 < self._seg_count(b, b.cy, ww):
                        b.cx = min(len(b.lines[b.cy]), (seg + 1) * ww + col)
                        continue
                    if vi + 1 >= len(vis):
                        break
                    vi += 1
                    b.cy = vis[vi]
                    b.cx = min(len(b.lines[b.cy]), col)
                else:
                    if seg > 0:
                        b.cx = (seg - 1) * ww + col
                        continue
                    if vi == 0:
                        break
                    vi -= 1
                    b.cy = vis[vi]
                    last = self._seg_count(b, b.cy, ww) - 1
                    b.cx = min(len(b.lines[b.cy]), last * ww + col)
            else:
                nv = vi + delta
                if nv < 0 or nv >= len(vis):
                    break
                vi = nv
                b.cy = vis[vi]
                b.cx = min(b.cx, len(b.lines[b.cy]))

    def move(self, b, key):
        if key == curses.KEY_LEFT:
            if b.cx > 0:
                b.cx -= 1
            elif b.cy > 0:
                b.cy -= 1
                b.cx = len(b.lines[b.cy])
                self._fix_cursor(b)
        elif key == curses.KEY_RIGHT:
            if b.cx < len(b.lines[b.cy]):
                b.cx += 1
            elif b.cy < len(b.lines) - 1:
                b.cy += 1
                b.cx = 0
                self._fix_cursor(b)
        elif key == curses.KEY_UP:
            self._move_vertical(b, -1)
        elif key == curses.KEY_DOWN:
            self._move_vertical(b, 1)
        elif key == curses.KEY_HOME:
            b.cx = 0
        elif key == curses.KEY_END:
            b.cx = len(b.lines[b.cy])
        elif key == curses.KEY_PPAGE:
            self._move_vertical(b, -1, 10)
        elif key == curses.KEY_NPAGE:
            self._move_vertical(b, 1, 10)
        self._fix_cursor(b)

    def handle_key(self, key):
        b = self.cur()
        if isinstance(key, tuple) and key and key[0] == 'paste':
            self.ac = None
            if getattr(self, 'vimode', False) and self.mode != 'insert':
                self.mode = 'insert'
                self.message = '-- INSERT --'
            self.paste_text(b, key[1])
            return
        # 2.7: while the live popup is open it owns the navigation keys.
        # Tab accepts (so does a click on nothing); Enter closes it and
        # makes a normal newline, so a newline is never swallowed.
        if self.ac:
            if key == curses.KEY_DOWN:
                self.ac_move(1)
                return
            if key == curses.KEY_UP:
                self.ac_move(-1)
                return
            if key == 9:
                self.ac_accept(b)
                return
            if key in (10, 13, curses.KEY_ENTER):
                self.ac = None
                self.newline(b)
                return
            if key == 27:
                self.ac = None
                self.message = 'completion closed'
                return
        if getattr(self, 'vimode', False):
            if self.mode != 'insert' and key == 23:  # ^W: window resize prefix

                self.vim_pending = '^W'
                self.message = '^W'
                return
            if self.mode != 'insert' and self._vim_key(b, key):
                return
            if key == 27:
                self._vblock_commit(b)
                self.mode = 'normal'
                if b.cx > 0:
                    b.cx -= 1
                self.message = '-- NORMAL --'
                return
        maps = getattr(self, 'keymaps', None)
        if maps and key in maps:
            self.run_command(maps[key])
            return
        CTRL = lambda c: ord(c.upper()) & 0x1F
        if key in (curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_UP,
                   curses.KEY_DOWN, curses.KEY_HOME, curses.KEY_END,
                   curses.KEY_PPAGE, curses.KEY_NPAGE):
            self.move(b, key)
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            self.backspace(b)
        elif key == curses.KEY_DC:
            self.delete_char(b)
        elif key in (10, 13, curses.KEY_ENTER):
            self.newline(b)
        elif key == CTRL('O'):
            if self.save(b, None):
                self.message = 'saved: %s' % b.name()
        elif key == CTRL('X'):
            self.close_window(force=False)
        elif key == CTRL('C'):
            total = len(b.lines)
            pct = int(100 * (b.cy + 1) / total) if total else 100
            ch = sum(len(l) + 1 for l in b.lines[:b.cy]) + b.cx + 1
            allch = sum(len(l) + 1 for l in b.lines)
            self.message = ('line %d/%d (%d%%), col %d/%d, char %d/%d'
                            % (b.cy + 1, total, pct, b.cx + 1,
                               len(b.lines[b.cy]) + 1, ch, allch))
        elif key == CTRL('F'):
            self.isearch(b, True)
        elif key == CTRL('B'):
            self.isearch(b, False)
        elif key == CTRL('R'):
            self.replace(b)
        elif key == (27, ord('j')):
            self.justify(b)
        elif key == (27, ord('n')):
            self.search_repeat(b, True)
        elif key == (27, ord('N')):
            self.search_repeat(b, False)
        elif key == (27, ord('*')):
            self.search_word(b, True)
        elif key == (27, ord('#')):
            self.search_word(b, False)
        elif key == 0:  # Ctrl+Space: completion popup
            self.complete(b)
        elif key == (27, ord('"')):
            r = self.prompt('register (a-z, +, empty = unnamed): ')
            if r == '':
                self.current_register = None
                self.message = 'unnamed register active'
            elif r[0] == '+' or r[0].isalpha():
                self.current_register = r[0] if r[0] == '+' else r[0].lower()
                self.message = 'register "%s active' % self.current_register
            else:
                self.message = 'bad register'
        elif key == (27, ord('q')):
            if self.macro_rec is not None:
                reg = self.macro_rec
                self.macro_rec = None
                if self.macro_buf:
                    self.macro_buf.pop()  # drop the M-q stop key itself
                self.macros[reg] = list(self.macro_buf)
                self.macro_buf = []
                self.message = 'recorded @%s (%d keys)' % (
                    reg, len(self.macros[reg]))
            else:
                r = self.prompt('record macro into register (a-z): ')
                if r and r[0].isalpha():
                    self.macro_rec = r[0].lower()
                    self.macro_buf = []
                    self.message = 'recording @%s - Alt+q to stop' % self.macro_rec
        elif key == (27, ord('@')):
            r = self.prompt('play macro (a-z): ')
            if r and r[0].isalpha():
                self.play_macro(r[0].lower())
        elif key == (27, ord('.')):
            if self.last_macro:
                self.play_macro(self.last_macro)
            else:
                self.message = 'no macro played yet'
        elif key == (27, ord('m')):
            r = self.prompt('set mark (a-z): ')
            if r and r[0].isalpha():
                self.marks[r[0].lower()] = (self.buffers.index(b), b.cy, b.cx)
                self.message = 'mark %s set' % r[0].lower()
        elif key == (27, ord("'")):
            r = self.prompt("goto mark (a-z, '' = previous position): ")
            if r:
                if r[0] == "'":
                    self.jump_back()
                elif r[0].lower() in self.marks:
                    self._push_jump()
                    self._goto_pos(*self.marks[r[0].lower()])
                else:
                    self.message = 'mark not set'
        elif key == (27, ord('o')):
            self.jump_back()
        elif key == (27, ord('i')):
            self.jump_forward()
        elif key == (27, ord('z')):
            self.toggle_fold(b)
        elif key == (27, ord('Z')):
            self.open_all_folds(b)
        elif key == (27, ord('\\')):
            self._full_redraw()
            self.wrap = not self.wrap
            self.message = 'soft wrap %s' % ('on' if self.wrap else 'off')
        elif key == (27, ord('t')):
            self.run_command('tabn')
        elif key == (27, ord('T')):
            self.run_command('tabp')
        elif key == curses.KEY_MOUSE:
            self.handle_mouse()
        elif key == CTRL('K'):
            self.cut(b)
            self.message = ('cut -> register "%s' % self.current_register
                            if self.current_register else 'cut -> clipboard')
        elif key == CTRL('U'):
            self.paste(b)
        elif key == CTRL('A'):
            if b.mark is None:
                b.mark = (b.cy, b.cx)
                self.message = 'mark set - move to select, ^K cuts'
            else:
                b.mark = None
                self.message = 'mark unset'
        elif key == CTRL('Z'):
            self.message = 'undo' if b.undo() else 'nothing to undo'
        elif key == CTRL('Y'):
            self.message = 'redo' if b.redo() else 'nothing to redo'
        elif key == CTRL('T'):
            self.command()
        elif key == CTRL('N'):
            self.switch_buffer(1)
        elif key == CTRL('P'):
            self.switch_buffer(-1)
        elif key == CTRL('W'):
            wins = self.all_windows()
            i = wins.index(self.active)
            self.active = wins[(i + 1) % len(wins)]
        elif key == CTRL('G'):
            self.help_screen()
        elif key == CTRL('_'):
            n = self.prompt('Go to line: ')
            if n.isdigit():
                self.goto_line(int(n))
        elif key == 9:  # tab: indent selection, else insert tab
            if b.selection() is not None:
                self.indent_selection(b, 4)
            else:
                self.insert_char(b, '\t')
        elif key == curses.KEY_BTAB:  # shift-tab: unindent
            self.indent_selection(b, -4)
        elif isinstance(key, int) and 32 <= key < 0x110000:
            try:
                ch = chr(key)
            except ValueError:
                return
            self.insert_char(b, ch)

    def handle_mouse(self):
        """Click places the cursor; drag selects; wheel scrolls (2.6)."""
        try:
            _id, mx, my, _z, bstate = curses.getmouse()
        except curses.error:
            return
        # wheel scroll (works on the window under the pointer)
        if bstate & getattr(curses, 'BUTTON4_PRESSED', 0):
            self._mouse_scroll(mx, my, -3)
            return
        if bstate & getattr(curses, 'BUTTON5_PRESSED', 0):
            self._mouse_scroll(mx, my, 3)
            return
        found = None
        for win, (y, x, hh, ww) in getattr(self, '_rects', {}).items():
            if y <= my < y + hh and x <= mx < x + ww:
                found = (win, (y, x, hh, ww))
                break
        if not found:
            if bstate & curses.BUTTON1_RELEASED:
                self._mouse_drag = False
            return

        win, (y, x, hh, ww) = found
        self.active = win
        b = self.buffers[win.buf_index]
        num_w = len(str(len(b.lines))) + 1 if self.show_numbers else 0
        row = my - y
        if row >= hh - 1:
            return
        b.cy = min(len(b.lines) - 1, b.top + row)
        b.cx = max(0, min(len(b.lines[b.cy]), b.left + (mx - x - num_w)))
        if bstate & curses.BUTTON1_PRESSED:
            # start a drag: the selection anchor follows the press point
            b.mark = (b.cy, b.cx)
            self._mouse_drag = True
            self.message = ''
            return
        if bstate & curses.BUTTON1_RELEASED:
            if getattr(self, '_mouse_drag', False) and b.mark is not None:
                if b.mark == (b.cy, b.cx):
                    b.mark = None      # plain click, no selection
                else:
                    self.message = 'selected - ^K cuts, ^U pastes, or type over'
            self._mouse_drag = False
            return
        if bstate & curses.BUTTON1_CLICKED:
            if not getattr(self, '_mouse_drag', False):
                b.mark = None
                self.message = ''
            return
        # motion while the button is held extends the selection
        if getattr(self, '_mouse_drag', False) and b.mark is not None:
            self.message = 'selecting...'

    def _mouse_scroll(self, mx, my, delta):
        for win, (y, x, hh, ww) in getattr(self, '_rects', {}).items():
            if y <= my < y + hh and x <= mx < x + ww:
                b = self.buffers[win.buf_index]
                vis = self._vis_lines(b)
                if not vis:
                    return
                try:
                    i = vis.index(b.cy)
                except ValueError:
                    i = 0
                i = max(0, min(len(vis) - 1, i + delta))
                b.cy = vis[i]
                b.cx = min(b.cx, len(b.lines[b.cy]))
                return

    def read_key(self):
        """Read one key; decode ESC-prefixed arrow/nav sequences ourselves so
        arrows work in every terminal mode (normal and application)."""
        k = self.scr.getch()
        if k != 27:
            return k
        self.scr.nodelay(True)
        try:
            k2 = self.scr.getch()
            if k2 not in (91, 79):          # '[' or 'O'
                return 27 if k2 < 0 else (27, k2)
            k3 = self.scr.getch()
            simple = {65: curses.KEY_UP, 66: curses.KEY_DOWN,
                      67: curses.KEY_RIGHT, 68: curses.KEY_LEFT,
                      72: curses.KEY_HOME, 70: curses.KEY_END}
            if k3 in simple:
                return simple[k3]
            if 48 <= k3 <= 57:              # ESC [ N ~
                digits = chr(k3)
                while True:
                    kn = self.scr.getch()
                    if kn < 0:
                        return 27
                    if kn == 126:           # '~'
                        break
                    digits += chr(kn)
                if digits == '200':         # bracketed paste start
                    return self._read_paste()
                tilde = {'1': curses.KEY_HOME, '3': curses.KEY_DC,
                         '4': curses.KEY_END, '5': curses.KEY_PPAGE,
                         '6': curses.KEY_NPAGE, '7': curses.KEY_HOME,
                         '8': curses.KEY_END}
                return tilde.get(digits, 27)
            return 27
        finally:
            self.scr.nodelay(False)

    def run(self):
        # raw mode: Ctrl+Z/Ctrl+S/Ctrl+Q arrive as keys, not tty signals
        try:
            import signal as _sig
            _sig.signal(_sig.SIGTSTP, _sig.SIG_IGN)
        except Exception:
            pass
        curses.raw()
        curses.nonl()  # preserve CR and LF; both insert a newline
        try:
            # short ESCDELAY: ESC alone must register fast (vimode), while
            # real Alt/escape sequences arrive back-to-back and still decode
            curses.set_escdelay(50)
        except Exception:
            pass
        try:
            curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
        except curses.error:
            pass
        try:
            curses.curs_set(1)
        except curses.error:
            pass
        self.colors = False
        if curses.has_colors():
            try:
                curses.start_color()
                try:
                    curses.use_default_colors()
                except curses.error:
                    pass
                ec = editor_colors()
                maxc = curses.COLORS - 1
                def _cp(n):
                    return min(n, maxc) if maxc >= 255 else (n % 8)
                curses.init_pair(1, _cp(ec['editor.keyword']), -1)  # keywords
                curses.init_pair(2, _cp(ec['editor.string']), -1)   # strings
                curses.init_pair(3, _cp(ec['editor.comment']), -1)  # comments
                curses.init_pair(4, _cp(ec['editor.number']), -1)   # numbers
                self.colors = True
            except curses.error:
                self.colors = False
        self.scr.keypad(True)
        # bracketed paste: the terminal wraps pasted text in ESC[200~ ...
        # ESC[201~ so a multi-line paste arrives as ONE block, never as
        # per-line Enters through autoindent (the staircase bug).
        try:
            sys.stdout.write('\x1b[?2004h')
            sys.stdout.flush()
        except Exception:
            pass
        while self.running:
            if hasattr(self, '_rects'):
                del self._rects
            self.render()
            try:
                key = self._next_key()
            except KeyboardInterrupt:
                continue
            self.handle_key(key)
        try:
            sys.stdout.write('\x1b[?2004l')
            sys.stdout.flush()
        except Exception:
            pass
        for b2 in self.buffers:  # 2.4: persistent undo survives the exit
            self.write_undofile(b2)


def main(args):
    session = None
    for a in args:
        if a == '-S':
            i = args.index(a)
            session = args[i + 1] if i + 1 < len(args) else 'Session.zero'
    files = [a for a in args if not a.startswith('-')
             and a != session]
    if session and not files:
        files = []
    if '--version' in args:
        print('zero %s - %s' % (VERSION, BRAND))
        return 0
    if '--help' in args or '-h' in args:
        print('zero %s - %s' % (VERSION, BRAND))
        print('usage: zero [file ...]      nano-easy editor, creates missing files')
        print('       zero --vim [file ...]  start in modal vim mode (:set vimode inside)')
        print('       zero -S [session]    restore a session made with :mksession')
        print('inside: Ctrl-O save  Ctrl-X exit  Ctrl-F find  Ctrl-G full keybinding help')
        print('        Ctrl-T vim-style :commands (:w :q :split :%%s/old/new/g ...)')
        print('        Enter new line  Alt+J reflow paragraph')
        print('config: ~/.zerorc (set ..., map KEY :cmd) - undo persists across runs')
        return 0
    if not sys.stdin.isatty():
        sys.stderr.write('zero: needs a terminal\n')
        return 1
    vim = '--vim' in args
    def _wrapped(stdscr):
        ed = ZeroEditor(stdscr, files, vimode=vim)
        if session:
            ed.load_session(session)
        ed.run()
    try:
        curses.wrapper(_wrapped)
    except curses.error as e:
        sys.stderr.write('zero: terminal error: %s\n' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
