"""Haskell lexer: QScintilla ships no Haskell lexer, so this small
QsciLexerCustom covers keywords, types, strings, chars, numbers and
-- / {- -} comments. Five styles, themed by the editor."""
import re
from PyQt5.QtGui import QColor
from PyQt5.Qsci import QsciLexerCustom

KEYWORDS = set(("case class data default deriving do else foreign if import in infix infixl infixr "
                "instance let module newtype of then type where").split())
BUILTINS = set(("True False Just Nothing Left Right IO Maybe Either String Int Integer Double Float "
                "Char Bool Eq Ord Show Read Enum Bounded Num Fractional Floating Functor Applicative "
                "Monad Foldable Traversable").split())

_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_']*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|." , re.S)

DEFAULT, COMMENT, KEYWORD, TYPE, STRING, NUMBER, OPERATOR = range(7)


class HaskellLexer(QsciLexerCustom):
    def __init__(self, parent=None):
        super().__init__(parent)

    def language(self):
        return "Haskell"

    def description(self, style):
        return {DEFAULT: "Default", COMMENT: "Comment", KEYWORD: "Keyword",
                TYPE: "Type", STRING: "String", NUMBER: "Number",
                OPERATOR: "Operator"}.get(style, "")

    def set_theme(self, colors):
        self.setColor(QColor(colors["text"]), DEFAULT)
        self.setColor(QColor(colors["comment"]), COMMENT)
        self.setColor(QColor(colors["keyword"]), KEYWORD)
        self.setColor(QColor(colors.get("number", colors["keyword"])), NUMBER)
        self.setColor(QColor(colors["string"]), STRING)
        self.setColor(QColor(colors.get("function", colors["text"])), TYPE)
        self.setColor(QColor(colors.get("operator", colors["text"])), OPERATOR)
        self.setPaper(QColor(colors["paper"]), DEFAULT)
        self.setPaper(QColor(colors["paper"]), COMMENT)
        self.setPaper(QColor(colors["paper"]), KEYWORD)
        self.setPaper(QColor(colors["paper"]), TYPE)
        self.setPaper(QColor(colors["paper"]), STRING)
        self.setPaper(QColor(colors["paper"]), NUMBER)
        self.setPaper(QColor(colors["paper"]), OPERATOR)

    def styleText(self, start, end):
        ed = self.parent()
        if ed is None:
            return
        text = ed.text()
        # widen to line start so a comment/string started earlier styles right
        ls = text.rfind("\n", 0, start) + 1
        # block comments/strings can start many lines up: scan from the top of
        # the visible chunk only; state is recomputed from line start each call
        i = ls
        self.startStyling(ls)
        n = len(text)
        depth_block = 0
        while i < end and i < n:
            ch = text[i]
            if depth_block:
                j = i
                while j < n and j < end:
                    if text.startswith("{-", j):
                        depth_block += 1
                        j += 2
                    elif text.startswith("-}", j):
                        depth_block -= 1
                        j += 2
                        if depth_block == 0:
                            break
                    else:
                        j += 1
                self.setStyling(j - i, COMMENT)
                i = j
                continue
            if text.startswith("{-", i):
                depth_block = 1
                self.setStyling(2, COMMENT)
                i += 2
                continue
            if text.startswith("--", i):
                j = text.find("\n", i)
                j = n if j < 0 else j
                self.setStyling(min(j, end) - i, COMMENT)
                i = j
                continue
            if ch == '"':
                j = i + 1
                while j < n:
                    if text[j] == "\\":
                        j += 2
                        continue
                    if text[j] == '"' or text[j] == "\n":
                        j += 1 if text[j] == '"' else 0
                        break
                    j += 1
                self.setStyling(min(j, end) - i, STRING)
                i = j
                continue
            if ch == "'":
                m = re.match(r"'(?:\\.|[^'\\])'", text[i:i + 8])
                if m:
                    self.setStyling(min(i + len(m.group(0)), end) - i, STRING)
                    i += len(m.group(0))
                    continue
                self.setStyling(1, OPERATOR)
                i += 1
                continue
            m = _WORD.match(text, i)
            tok = m.group(0)
            if tok.isdigit() or re.match(r"^\d", tok):
                self.setStyling(min(i + len(tok), end) - i, NUMBER)
            elif tok in KEYWORDS:
                self.setStyling(min(i + len(tok), end) - i, KEYWORD)
            elif tok in BUILTINS or (tok[:1].isupper() and tok[0].isalpha()):
                self.setStyling(min(i + len(tok), end) - i, TYPE)
            elif re.match(r"^[A-Za-z_]", tok):
                self.setStyling(min(i + len(tok), end) - i, DEFAULT)
            else:
                self.setStyling(min(i + 1, end) - i, OPERATOR)
            i += len(tok)
