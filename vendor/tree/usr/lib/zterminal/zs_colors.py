"""zs_colors: resolve, show and save the colours zeroshell really uses.
Developed by Eng. Zeyad Hossam

Order the shell applies them (zeroshell.py): theme default, then
~/.zeroshell/colors (or the fallback copy), then every `color set` line of
/etc/zeroshell/zeroshellrc and ~/.zeroshellrc as those files run. The later
one wins, so that is the order resolved here, and every value says which
file (and line) it came from."""
import ast
import os
import re

DEFAULT_ITEMS = {
    'prompt.user': '#00aaaa', 'prompt.host': '#00aaaa', 'prompt.path': 'yellow',
    'prompt.git': 'magenta', 'prompt.symbol': 'green',
    'prompt.symbol.error': 'red',
    'syntax.command': 'cyan', 'syntax.unknown': 'red',
    'syntax.string': 'green', 'syntax.variable': 'yellow',
    'syntax.operator': 'magenta', 'autosuggest': 'brightblack', 'error': 'red',
    'menu.background': '#333333', 'menu.text': '#dddddd',
    'menu.current.background': '#555555',
    'ls.dir': 'blue', 'ls.exec': 'green', 'ls.link': 'cyan',
    'ls.pipe': 'yellow', 'ls.sock': 'magenta', 'ls.archive': 'red',
    'ls.image': 'magenta', 'ls.file': 'white',
    'editor.keyword': 'cyan', 'editor.string': 'green',
    'editor.comment': 'blue', 'editor.number': 'yellow',
}
ANSI16 = ['#000000', '#cd0000', '#00cd00', '#cdcd00', '#0000ee', '#cd00cd',
          '#00cdcd', '#e5e5e5', '#7f7f7f', '#ff0000', '#00ff00', '#ffff00',
          '#5c5cff', '#ff00ff', '#00ffff', '#ffffff']
NAMES = ['black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white',
         'brightblack', 'brightred', 'brightgreen', 'brightyellow',
         'brightblue', 'brightmagenta', 'brightcyan', 'brightwhite']
EXTRA = {'gray': '#808080', 'grey': '#808080', 'darkgray': '#555555',
         'darkgrey': '#555555', 'lightgray': '#c0c0c0', 'lightgrey': '#c0c0c0',
         'silver': '#c0c0c0', 'orange': '#ffa500', 'purple': '#800080',
         'pink': '#ffc0cb', 'brown': '#a52a2a', 'navy': '#000080',
         'teal': '#008080', 'lime': '#00ff00', 'maroon': '#800000',
         'olive': '#808000', 'gold': '#ffd700', 'aqua': '#00ffff',
         'fuchsia': '#ff00ff', 'violet': '#ee82ee', 'indigo': '#4b0082',
         'beige': '#f5f5dc', 'coral': '#ff7f50', 'salmon': '#fa8072',
         'khaki': '#f0e68c', 'crimson': '#dc143c', 'turquoise': '#40e0d0'}


def xterm_hex(i):
    if i < 16:
        return ANSI16[i]
    if i < 232:
        i -= 16
        lv = (0, 95, 135, 175, 215, 255)
        return '#%02x%02x%02x' % (lv[i // 36], lv[(i // 6) % 6], lv[i % 6])
    g = 8 + (i - 232) * 10
    return '#%02x%02x%02x' % (g, g, g)


def spec_to_hex(spec):
    """'#rrggbb' for a name / 0-255 / #rgb / #rrggbb / rrggbb, else None.
    Same accepted forms as zeroshell's own parse_color."""
    if not isinstance(spec, str):
        return None
    s = spec.strip().strip('"\'').strip().lower()
    if ' #' in s or '\t#' in s:
        s = re.split(r'\s+#', s, 1)[0].strip()
    s = s.replace('-', '').replace('_', '')
    if s in NAMES:
        return ANSI16[NAMES.index(s)]
    if s in EXTRA:
        return EXTRA[s]
    if re.fullmatch(r'\d{1,3}', s) and int(s) <= 255:
        return xterm_hex(int(s))
    m = re.fullmatch(r'#?([0-9a-f]{6})', s)
    if m:
        return '#' + m.group(1)
    m = re.fullmatch(r'#([0-9a-f]{3})', s)
    if m:
        return '#' + ''.join(c * 2 for c in m.group(1))
    return None


def home():
    return os.path.expanduser('~')


def colors_file():
    return os.path.join(home(), '.zeroshell', 'colors')


def fallback_colors_file():
    return os.path.join(home(), '.local', 'share', 'zeroshell', 'colors')


def rc_files():
    return [('/etc/zeroshell/zeroshellrc', '/etc/zeroshell/zeroshellrc'),
            (os.path.join(home(), '.zeroshellrc'), '~/.zeroshellrc')]


def theme_defaults():
    """The installed shell's own COLOR_ITEMS (read from its source without
    importing it), else the embedded copy."""
    root = os.environ.get('ZS_ROOT') or '/usr/lib/zeroshell'
    try:
        with open(os.path.join(root, 'zeroshell.py'), encoding='utf-8') as f:
            tree = ast.parse(f.read())
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(
                    getattr(t, 'id', '') == 'COLOR_ITEMS' for t in n.targets):
                d = ast.literal_eval(n.value)
                if isinstance(d, dict) and d:
                    return d
    except Exception:
        pass
    return dict(DEFAULT_ITEMS)


def _read_lines(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read().splitlines(), ''
    except FileNotFoundError:
        return None, ''
    except OSError as e:
        return None, str(e)


def resolve():
    """-> (items, problems). items: {item: {value, hex, source, default}}.
    problems: readable lines about files that could not be read / bad values."""
    defaults = theme_defaults()
    out = {k: {'value': v, 'hex': spec_to_hex(v), 'source': 'theme default',
               'default': v} for k, v in defaults.items()}
    problems = []

    def apply(item, val, src):
        ok = spec_to_hex(val) is not None
        if item not in out:
            if not re.fullmatch(r'ls\.ext\.[\w+-]+', item):
                problems.append('%s: unknown colour item %r' % (src, item))
                return
            out[item] = {'value': val, 'hex': None, 'source': src,
                         'default': ''}
        if not ok:
            problems.append('%s: %s = %r is not a colour the shell can read '
                            '(it ignores it)' % (src, item, val))
            return
        out[item].update(value=val.strip().lower(), hex=spec_to_hex(val),
                         source=src)

    cf = colors_file()
    path = cf if os.path.exists(cf) else fallback_colors_file()
    lines, err = _read_lines(path)
    if err:
        problems.append('%s cannot be read: %s' % (path, err))
    for no, ln in enumerate(lines or [], 1):
        s = ln.strip()
        if not s or s.startswith('#'):
            continue
        p = s.split(None, 1)
        if len(p) == 2:
            apply(p[0], p[1], '%s:%d' % (path.replace(home(), '~'), no))
        else:
            problems.append('%s:%d: malformed line %r' % (path, no, s))
    for rc, label in rc_files():
        lines, err = _read_lines(rc)
        if err:
            problems.append('%s cannot be read: %s' % (label, err))
        for no, ln in enumerate(lines or [], 1):
            m = re.match(r'\s*color\s+set\s+(\S+)\s+(.+?)\s*$', ln)
            if m:
                apply(m.group(1), m.group(2), '%s:%d' % (label, no))
            elif re.match(r'\s*color\s+reset\b', ln):
                for k in out:
                    out[k].update(value=out[k]['default'],
                                  hex=spec_to_hex(out[k]['default']),
                                  source='%s:%d (color reset)' % (label, no))
    return out, problems


def rc_overrides():
    """{item: 'file:line'} for items an rc file sets (those win at startup)."""
    res = {}
    for rc, label in rc_files():
        lines, _ = _read_lines(rc)
        for no, ln in enumerate(lines or [], 1):
            m = re.match(r'\s*color\s+set\s+(\S+)\s+', ln)
            if m:
                res[m.group(1)] = '%s:%d' % (label, no)
    return res


def bash_colour_lines():
    """Read-only: colour settings in ~/.bashrc (LS_COLORS, dircolors, PS1)."""
    out = []
    for p in (os.path.join(home(), '.bashrc'),):
        lines, err = _read_lines(p)
        if err:
            out.append('~/.bashrc cannot be read: ' + err)
        for no, ln in enumerate(lines or [], 1):
            s = ln.strip()
            if s.startswith('#'):
                continue
            if re.search(r'LS_COLORS|dircolors|^\s*(export\s+)?PS1=', s) and \
                    ('\\033' in s or '\\e[' in s or '\\[' in s or 'LS_COLORS' in s
                     or 'dircolors' in s):
                out.append('~/.bashrc:%d  %s' % (no, s[:110]))
    return out


def write_colors(updates, remove_all=False):
    """Write the colours file the shell reads at start (only items that
    differ from the theme default are kept, like the shell's save_colors).
    Returns the path written. Raises OSError with a plain message."""
    defaults = theme_defaults()
    path = colors_file()
    cur = {}
    if not remove_all:
        read = path if os.path.exists(path) else fallback_colors_file()
        lines, err = _read_lines(read)
        if err:
            raise OSError('cannot read %s: %s' % (read, err))
        for ln in lines or []:
            s = ln.strip()
            if s and not s.startswith('#') and len(s.split(None, 1)) == 2:
                k, v = s.split(None, 1)
                cur[k] = v
    cur.update(updates)
    d = os.path.dirname(path)
    try:
        os.makedirs(d, exist_ok=True)
        if not os.access(d, os.W_OK):
            raise PermissionError('%s is not writable' % d)
    except OSError:
        path = fallback_colors_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('# zeroshell colors - Developed by Eng. Zeyad Hossam\n'
                '# item color   (name | 0-255 | #rrggbb)\n')
        for k in sorted(cur):
            if cur[k] != defaults.get(k):
                f.write('%s %s\n' % (k, cur[k]))
    os.replace(tmp, path)
    return path


def read_file_items():
    """{item: value} exactly as the colours file holds them now."""
    cf = colors_file()
    lines, _ = _read_lines(cf if os.path.exists(cf) else fallback_colors_file())
    out = {}
    for ln in lines or []:
        s = ln.strip()
        if s and not s.startswith('#') and len(s.split(None, 1)) == 2:
            k, v = s.split(None, 1)
            out[k] = v
    return out
