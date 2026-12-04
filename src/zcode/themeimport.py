"""Import VS Code colour themes (theme .json, or the theme files inside a .vsix) as full Z Code themes.

Maps the VS Code `colors` table and the TextMate `tokenColors` scopes onto Z Code's own palette tokens.
Tokens the file does not define are derived from the closest built-in theme (dark or light), so every
imported theme is complete. Imported themes are stored as small JSON files in the user's config folder and
re-registered at start. The 16 built-in themes cannot be deleted."""
import json
import os
import re

from . import theme as TH


def themes_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "zcode", "themes")


def parse_jsonc(text):
    """VS Code theme files allow // and /* */ comments and trailing commas."""
    out, i, n, in_s = [], 0, len(text), False
    while i < n:
        ch = text[i]
        if in_s:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 1
            elif ch == '"':
                in_s = False
        elif ch == '"':
            in_s = True; out.append(ch)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(ch)
        i += 1
    s = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    return json.loads(s)


def _hex(c):
    """#RGB / #RRGGBB / #RRGGBBAA -> #RRGGBB (alpha dropped), or None."""
    if not isinstance(c, str) or not c.startswith("#"):
        return None
    h = c[1:]
    if len(h) in (3, 4):
        h = "".join(ch * 2 for ch in h[:3])
    if len(h) in (6, 8) and re.fullmatch(r"[0-9a-fA-F]+", h):
        return "#" + h[:6].upper()
    return None


def _lum(c):
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def _mix(a, b, t):
    ra = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    rb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(x + (y - x) * t) for x, y in zip(ra, rb))


# token -> scopes, first scope that matches (prefix rule like TextMate) wins
SCOPE_MAP = {
    "keyword": ["keyword.control", "keyword", "storage.type", "storage"],
    "string": ["string", "string.quoted"],
    "comment": ["comment"],
    "number": ["constant.numeric", "constant.language", "constant"],
    "operator": ["keyword.operator", "punctuation.separator", "punctuation"],
    "cls": ["entity.name.type", "entity.name.class", "support.class", "support.type", "entity.name"],
    "func": ["entity.name.function", "support.function", "meta.function-call", "entity.name.method"],
}


def _scope_color(rules, scopes):
    for want in scopes:
        best = None
        for scs, col in rules:
            for sc in scs:
                sc = sc.strip()
                if want == sc or want.startswith(sc + ".") or sc.startswith(want + "."):
                    # most specific rule (longest scope) wins
                    if best is None or len(sc) > best[0]:
                        best = (len(sc), col)
        if best:
            return best[1]
    return None


def from_vscode(data, fallback_name="Imported"):
    """VS Code theme dict -> (name, tokens, is_dark). Raises ValueError with a readable reason."""
    if not isinstance(data, dict) or ("colors" not in data and "tokenColors" not in data):
        raise ValueError("not a VS Code colour theme: no `colors` or `tokenColors`")
    colors = {k: _hex(v) for k, v in (data.get("colors") or {}).items() if _hex(v)}
    kind = str(data.get("type", "")).lower()
    ed_bg = colors.get("editor.background")
    dark = (kind in ("dark", "hc", "hc-black")) if kind else (_lum(ed_bg) < 0.5 if ed_bg else True)
    if ed_bg:
        dark = _lum(ed_bg) < 0.5
    base = dict(TH.THEMES["Z Dark" if dark else "Z Light"])
    rules = []
    for tc in data.get("tokenColors") or []:
        st = tc.get("settings") or {}
        col = _hex(st.get("foreground"))
        sc = tc.get("scope")
        if not col or sc is None:
            if not sc and col:      # global default foreground
                colors.setdefault("editor.foreground", col)
            continue
        rules.append((sc if isinstance(sc, list) else [x for x in re.split(r"\s*,\s*", sc) if x], col))
    t = dict(base)

    def pick(*names):
        for n in names:
            if colors.get(n):
                return colors[n]
        return None
    m = {
        "editor_bg": pick("editor.background"), "text": pick("editor.foreground", "foreground"),
        "bg": pick("activityBar.background", "titleBar.activeBackground", "editor.background"),
        "panel": pick("sideBar.background", "panel.background", "editor.background"),
        "panel2": pick("editorGroupHeader.tabsBackground", "tab.inactiveBackground", "input.background",
                       "list.hoverBackground"),
        "border": pick("panel.border", "editorGroup.border", "sideBar.border", "contrastBorder"),
        "dim": pick("descriptionForeground", "editorLineNumber.foreground", "sideBar.foreground"),
        "sel": pick("editor.selectionBackground", "list.activeSelectionBackground"),
        "gutter": pick("editorGutter.background", "editor.background"),
        "caret": pick("editorCursor.foreground", "editor.foreground"),
        "accent": pick("focusBorder", "button.background", "activityBarBadge.background", "textLink.foreground"),
        "caret_line": pick("editor.lineHighlightBackground"),
        "indent_guide": pick("editorIndentGuide.background", "editorIndentGuide.background1"),
        "term_bg": pick("terminal.background", "editor.background"),
        "term_fg": pick("terminal.foreground", "editor.foreground"),
    }
    for k, v in m.items():
        if v:
            t[k] = v
    for tok, scopes in SCOPE_MAP.items():
        c = _scope_color(rules, scopes)
        if c:
            t[tok] = c
    # keep derived tokens consistent with the file's own background/text
    bg, tx = t["editor_bg"], t["text"]
    if not m["panel"]:
        t["panel"] = _mix(bg, "#000000" if dark else "#000000", 0.12 if dark else 0.04)
    if not m["bg"]:
        t["bg"] = _mix(bg, "#000000", 0.18 if dark else 0.0) if dark else _mix(bg, "#000000", 0.03)
    if not m["panel2"]:
        t["panel2"] = _mix(t["panel"], tx, 0.07)
    if not m["border"]:
        t["border"] = _mix(bg, tx, 0.18)
    if not m["dim"]:
        t["dim"] = _mix(bg, tx, 0.55)
    if not m["sel"]:
        t["sel"] = _mix(bg, tx, 0.22)
    if not m["gutter"]:
        t["gutter"] = bg
    if not m["caret_line"]:
        t["caret_line"] = _mix(bg, tx, 0.06)
    if not m["indent_guide"]:
        t["indent_guide"] = _mix(bg, tx, 0.12)
    if not m["term_bg"]:
        t["term_bg"] = bg
    if not m["term_fg"]:
        t["term_fg"] = tx
    t["accent_dim"] = _mix(t["accent"], bg, 0.45)
    t["ghost"] = _mix(bg, tx, 0.40)
    name = str(data.get("name") or fallback_name).strip()[:40] or fallback_name
    return name, t, dark


def _slug(name):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "theme"


def register(name, tokens, dark):
    TH.THEMES[name] = dict(tokens)
    if dark and name not in TH.DARK_THEMES:
        TH.DARK_THEMES = tuple(TH.DARK_THEMES) + (name,)
    if not dark and name in TH.DARK_THEMES:
        TH.DARK_THEMES = tuple(x for x in TH.DARK_THEMES if x != name)


BUILTIN = None


def builtin_names():
    global BUILTIN
    if BUILTIN is None:
        BUILTIN = frozenset(TH.THEMES)
    return BUILTIN


def import_file(path):
    """Import a VS Code theme .json from disk. -> name. Saved so it survives restarts."""
    builtin_names()
    with open(path, encoding="utf-8") as f:
        data = parse_jsonc(f.read())
    return import_data(data, os.path.splitext(os.path.basename(path))[0])


def import_data(data, fallback_name="Imported", label=None, ui_theme=None):
    """Import an already parsed VS Code theme dict (also used for themes inside a .vsix)."""
    builtin_names()
    if label and not data.get("name"):
        data = dict(data, name=label)
    if ui_theme and "type" not in data:
        data = dict(data, type={"vs": "light", "vs-dark": "dark", "hc-black": "dark", "hc-light": "light"}.get(ui_theme, ""))
    name, tokens, dark = from_vscode(data, fallback_name)
    if name in builtin_names():
        name += " (imported)"
    register(name, tokens, dark)
    os.makedirs(themes_dir(), exist_ok=True)
    with open(os.path.join(themes_dir(), _slug(name) + ".json"), "w", encoding="utf-8") as f:
        json.dump({"name": name, "dark": dark, "tokens": tokens}, f, indent=1)
    return name


def load_user_themes():
    """Register every saved imported theme. -> list of names."""
    builtin_names()
    out = []
    d = themes_dir()
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        try:
            o = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            toks = o["tokens"]
            if all(k in toks for k in TH.THEMES["Z Dark"]):
                register(o["name"], toks, bool(o.get("dark", True)))
                out.append(o["name"])
        except Exception:
            continue
    return out


def user_theme_names():
    return [n for n in TH.THEMES if n not in builtin_names()]


def delete_user_theme(name):
    """-> (ok, message). Built-in themes are refused."""
    if name in builtin_names():
        return False, "built-in themes cannot be deleted"
    if name not in TH.THEMES:
        return False, "no such theme"
    del TH.THEMES[name]
    TH.DARK_THEMES = tuple(x for x in TH.DARK_THEMES if x != name)
    p = os.path.join(themes_dir(), _slug(name) + ".json")
    if os.path.exists(p):
        os.remove(p)
    return True, "deleted"
