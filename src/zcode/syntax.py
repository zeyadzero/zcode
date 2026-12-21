"""Colour a fenced code block by the language the fence names (row 523).

The rule the row carries is narrow on purpose: colour what the fence says it is, and guess
nothing. A fence with no language, or one this module does not know, comes back as plain
escaped text, so the reader never sees a wrong colour on a right word.
"""
import html
import re

# the languages the app colours, and the words each one reserves. Kept small and honest: a
# keyword list that is too long starts colouring ordinary names, which is worse than no colour.
KEYWORDS = {
    "python": ("def class return if elif else for while in not and or is None True False "
               "import from as with try except finally raise pass break continue lambda yield "
               "global nonlocal assert del async await").split(),
    "py": None,  # filled below from python
    "javascript": ("function const let var return if else for while in of new class extends "
                   "import from export default async await try catch finally throw typeof "
                   "instanceof null undefined true false this").split(),
    "js": None,
    "typescript": None,
    "sql": ("select from where join left right inner outer group by order having insert into "
            "values update set delete create table alter drop index limit offset as on and or "
            "not null distinct union all case when then end").split(),
    "bash": ("if then else elif fi for while do done case esac function return export local "
             "echo cd ls rm mv cp mkdir source exit set unset").split(),
    "sh": None,
    "shell": None,
    "go": ("func package import return if else for range var const type struct interface map "
           "chan go defer select switch case default nil true false").split(),
    "rust": ("fn let mut return if else for while loop match impl struct enum trait use pub mod "
             "crate self Self Some None Ok Err true false").split(),
    "c": ("int char float double void long short unsigned signed struct union enum typedef "
          "return if else for while do switch case break continue const static sizeof").split(),
    "cpp": None,
    "java": ("public private protected class interface extends implements new return if else "
             "for while do switch case break continue static final void int long double float "
             "boolean char String null true false this super import package").split(),
    "yaml": ("true false null yes no").split(),
    "json": ("true false null").split(),
}
KEYWORDS["py"] = KEYWORDS["python"]
KEYWORDS["js"] = KEYWORDS["javascript"]
KEYWORDS["typescript"] = KEYWORDS["javascript"] + ["interface", "type", "implements", "enum", "readonly"]
KEYWORDS["sh"] = KEYWORDS["bash"]
KEYWORDS["shell"] = KEYWORDS["bash"]
KEYWORDS["cpp"] = KEYWORDS["c"] + ["class", "namespace", "template", "using", "public", "private", "virtual", "nullptr"]

# the fence names people write, mapped onto the language whose words we know
ALIASES = {"py3": "python", "python3": "python", "node": "javascript", "jsx": "javascript",
           "ts": "typescript", "tsx": "typescript", "golang": "go", "rs": "rust", "c++": "cpp",
           "yml": "yaml", "postgres": "sql", "psql": "sql", "mysql": "sql", "sqlite": "sql"}

HASH_COMMENT = ("python", "bash", "yaml")
SLASH_COMMENT = ("javascript", "typescript", "go", "rust", "c", "cpp", "java")


CANON = {"py": "python", "python3": "python", "js": "javascript", "sh": "bash",
         "shell": "bash", "c++": "cpp"}


def language(lang):
    """The language we will colour for this fence name, or None when we would be guessing."""
    if not lang:
        return None
    key = str(lang).strip().lower()
    key = ALIASES.get(key, key)
    key = CANON.get(key, key)
    return key if key in KEYWORDS else None


def _words(lang):
    return set(KEYWORDS.get(lang) or ())


COLOURS_DARK = {"k": "#c586c0", "s": "#ce9178", "c": "#6a9955", "n": "#b5cea8", "f": "#dcdcaa"}
COLOURS_LIGHT = {"k": "#af00db", "s": "#a31515", "c": "#008000", "n": "#098658", "f": "#795e26"}


def _span(cls, text, dark=True):
    """One coloured token. The colour rides on the span, so no stylesheet has to arrive with it."""
    col = (COLOURS_DARK if dark else COLOURS_LIGHT)[cls]
    extra = "font-style:italic;" if cls == "c" else ""
    return '<span class="%s" style="color:%s;%s">%s</span>' % (cls, col, extra, html.escape(text, quote=False))


def colour(code, lang, dark=True):
    """HTML for one fenced block: tokens in spans, everything else as it was typed."""
    key = language(lang)
    if key is None:
        return html.escape(code, quote=False)
    words = _words(key)
    parts = []
    i, n = 0, len(code)
    line_start = True
    while i < n:
        ch = code[i]
        # comments run to the end of the line
        if key in HASH_COMMENT and ch == "#":
            j = code.find("\n", i)
            j = n if j < 0 else j
            parts.append(_span("c", code[i:j], dark))
            i = j
            line_start = False
            continue
        if key in SLASH_COMMENT and code.startswith("//", i):
            j = code.find("\n", i)
            j = n if j < 0 else j
            parts.append(_span("c", code[i:j], dark))
            i = j
            line_start = False
            continue
        if key in SLASH_COMMENT and code.startswith("/*", i):
            j = code.find("*/", i + 2)
            j = n if j < 0 else j + 2
            parts.append(_span("c", code[i:j], dark))
            i = j
            line_start = False
            continue
        # strings, including the triple-quoted ones Python fences carry
        if ch in "'\"":
            triple = code.startswith(ch * 3, i)
            quote = ch * 3 if triple else ch
            j = i + len(quote)
            while j < n:
                if code[j] == "\\":
                    j += 2
                    continue
                if code.startswith(quote, j):
                    j += len(quote)
                    break
                j += 1
            parts.append(_span("s", code[i:min(j, n)], dark))
            i = min(j, n)
            line_start = False
            continue
        # numbers, but not the digits inside a name
        if ch.isdigit() and (i == 0 or not (code[i - 1].isalnum() or code[i - 1] == "_")):
            m = re.match(r"\d[\d_]*(\.\d+)?", code[i:])
            j = i + m.end()
            parts.append(_span("n", code[i:j], dark))
            i = j
            line_start = False
            continue
        # names: a reserved word, or a call written as name(
        if ch.isalpha() or ch == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", code[i:])
            word = m.group(0)
            j = i + len(word)
            rest = code[j:j + 1]
            if word in words:
                parts.append(_span("k", word, dark))
            elif rest == "(":
                parts.append(_span("f", word, dark))
            else:
                parts.append(html.escape(word, quote=False))
            i = j
            line_start = False
            continue
        parts.append(html.escape(ch, quote=False))
        line_start = ch == "\n"
        i += 1
    return "".join(parts)


def css(dark=True):
    """The colours the spans above wear, chosen to stay readable on both themes."""
    if dark:
        return ("pre code .k{color:#c586c0}"
                "pre code .s{color:#ce9178}"
                "pre code .c{color:#6a9955;font-style:italic}"
                "pre code .n{color:#b5cea8}"
                "pre code .f{color:#dcdcaa}")
    return ("pre code .k{color:#af00db}"
            "pre code .s{color:#a31515}"
            "pre code .c{color:#008000;font-style:italic}"
            "pre code .n{color:#098658}"
            "pre code .f{color:#795e26}")
