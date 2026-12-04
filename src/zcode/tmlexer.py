"""QScintilla lexer driven by a TextMate-lite grammar (see tmgrammar.py for what is and is not supported)."""
from PyQt5.QtGui import QColor
from PyQt5.Qsci import QsciLexerCustom

DEFAULT, COMMENT, KEYWORD, STRING, NUMBER, OPERATOR, CLASS, FUNC = range(8)
MAX_CHARS = 300000          # beyond this the file is left unstyled (and the user is told)


def style_of(scope):
    s = scope or ""
    if s.startswith("comment"):
        return COMMENT
    if s.startswith("string"):
        return STRING
    if s.startswith("constant.numeric") or s.startswith("constant"):
        return NUMBER
    if s.startswith("entity.name.function") or s.startswith("support.function") or s.startswith("meta.function-call"):
        return FUNC
    if s.startswith(("entity.name", "support.class", "support.type", "storage.type.class")):
        return CLASS
    if s.startswith(("keyword.operator", "punctuation")):
        return OPERATOR
    if s.startswith(("keyword", "storage")):
        return KEYWORD
    return DEFAULT


class TMLexer(QsciLexerCustom):
    def __init__(self, editor, grammar):
        super().__init__(editor)
        self.grammar = grammar
        self.too_big = False

    def language(self):
        return "TextMate"

    def description(self, style):
        return ("Default", "Comment", "Keyword", "String", "Number", "Operator", "Class", "Function")[style] if 0 <= style < 8 else ""

    def set_theme(self, colors):
        cols = {DEFAULT: colors["text"], COMMENT: colors["comment"], KEYWORD: colors["keyword"],
                STRING: colors["string"], NUMBER: colors.get("number", colors["keyword"]),
                OPERATOR: colors.get("operator", colors["text"]), CLASS: colors.get("cls", colors["text"]),
                FUNC: colors.get("func", colors["text"])}
        for st, c in cols.items():
            self.setColor(QColor(c), st)
            self.setPaper(QColor(colors["paper"]), st)

    def styles_for(self, text):
        """-> per-character style list (pure, testable)."""
        st = [DEFAULT] * len(text)
        for s, e, scope in self.grammar.tokenize(text):
            k = style_of(scope)
            if k != DEFAULT:
                for i in range(s, min(e, len(st))):
                    st[i] = k
        return st

    def styleText(self, start, end):
        ed = self.parent()
        if ed is None:
            return
        text = ed.text()
        self.too_big = len(text) > MAX_CHARS
        self.startStyling(0)
        if self.too_big:
            self.setStyling(len(text.encode("utf-8")), DEFAULT)
            return
        st = self.styles_for(text)
        i, n = 0, len(text)
        while i < n:
            j = i
            blen = 0
            while j < n and st[j] == st[i]:
                blen += len(text[j].encode("utf-8"))
                j += 1
            self.setStyling(blen, st[i])
            i = j
