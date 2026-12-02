"""3.14.0 contrast audit (Zeyad): every theme must give WCAG >= 4.5:1 for
editor text, line numbers, syntax tokens, panels, tables, tabs and buttons
against their backgrounds. Checks BOTH the theme tokens and the live lexer
colors after apply_mode (catches untinted lexer styles).
Ghost text and indent guides are intentionally excluded: transient hint /
decorative marks, not content text."""
import sys
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QColor

app = QApplication.instance() or QApplication([])
from zcode.theme import THEMES, editor_colors  # noqa: E402

MIN = 4.5
fails = []


def lum(hexc):
    c = QColor(hexc)
    def f(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def ratio(fg, bg):
    l1, l2 = lum(fg), lum(bg)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def check(name, fg, bg, minimum=MIN):
    r = ratio(fg, bg)
    ok = r >= minimum
    print(("ok  " if ok else "FAIL") + " - %-52s %.2f:1" % (name, r))
    if not ok:
        fails.append((name, fg, bg, r))


# ---- 1: theme token pairs ----
for theme in THEMES:
    c = editor_colors(theme)
    t = THEMES[theme]
    check(f"{theme}: editor text", c["text"], c["paper"])
    check(f"{theme}: line numbers", c["margin_fg"], c["gutter_bg"])
    for tok in ("keyword", "string", "comment", "number", "operator", "cls", "func"):
        check(f"{theme}: syntax {tok}", c[tok], c["paper"])
    check(f"{theme}: panel text", t["text"], t["panel"])
    check(f"{theme}: secondary (dim) text", t["dim"], t["panel"])
    check(f"{theme}: table text", t["text"], t["panel"])
    check(f"{theme}: tab text", t["dim"], t["bg"])           # inactive tabs use dim on bg
    check(f"{theme}: tab active", t["accent"], c["paper"])
    check(f"{theme}: button text", t["text"], t["panel2"])
    check(f"{theme}: banner text", t["accent"], t["panel"])
    check(f"{theme}: terminal", t["term_fg"], t["term_bg"])

# ---- 2: live lexer audit per theme x language ----
from zcode.editor import CodeEditor  # noqa: E402

SAMPLES = {
    "python": "def f(x):\n    return 's'  # c\n",
    "yaml": "key: value\nlist:\n  - 1\n",
    "bash": "#!/bin/bash\necho 'hi'  # c\n",
    "json": '{"a": 1, "b": "x"}',
    "markdown": "# Title\n**bold** `code`\n",
    "sql": "SELECT * FROM t WHERE id = 1; -- c\n",
    "html": "<html><body><!-- c --><p class='a'>hi</p></body></html>\n",
    "css": "a { color: red; } /* c */\n",
    "js": "function f() { return 1; } // c\n",
}
import zcode.editor as ed_mod

for theme in THEMES:
    for lang, sample in SAMPLES.items():
        ed = CodeEditor()
        ed.lang = lang
        ed.apply_mode(theme)
        lex = ed.lexer()
        if lex is None:
            continue
        paper = lex.paper(0)
        used = set()
        for style in range(0, 128):
            if not lex.description(style):
                continue
            col = lex.color(style)
            key = (col.name(), paper.name())
            if key in used:
                continue
            used.add(key)
            r = ratio(col.name(), paper.name())
            if r < MIN:
                name = "%s: lexer %s style %d (%s)" % (theme, lang, style, lex.description(style))
                print("FAIL - %-52s %.2f:1" % (name, r))
                fails.append((name, col.name(), paper.name(), r))
        ed.deleteLater()

print("PASS" if not fails else "FAIL - %d low-contrast pairs" % len(fails))
sys.exit(1 if fails else 0)
