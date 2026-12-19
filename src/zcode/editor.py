"""Z Code editor: QsciScintilla with inline ghost completion, path dropdown
and the exact Tab behaviour Zeyad asked for."""
import os
import re
from PyQt5.QtCore import Qt, QTimer, QPoint
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QKeyEvent, QPalette
from PyQt5.QtWidgets import QFrame, QToolTip
from PyQt5.Qsci import (QsciScintilla, QsciLexerPython, QsciLexerBash,
                        QsciLexerYAML, QsciLexerJSON,
                        QsciLexerMarkdown, QsciLexerCPP, QsciLexerHTML,
                        QsciLexerCSS, QsciLexerJavaScript)
try:
    from PyQt5.Qsci import QsciLexerSQL
except ImportError:
    QsciLexerSQL = None
try:
    from PyQt5.Qsci import QsciLexerDiff
except ImportError:
    QsciLexerDiff = None
from . import completion as comp
from .popup import CompletionPopup
from .theme import editor_colors, DEFAULT_THEME, LEGACY, is_dark
from .i18n import T

GHOST_INDIC = 30
LINT_INDIC = 29
BOOKMARK_MARK = 7
BOOKMARK_MASK = 1 << BOOKMARK_MARK
BREAK_MARK = 6
BREAK_MASK = 1 << BREAK_MARK
BP_COND_MARK = 7          # amber dot: this breakpoint has a condition or a log message
BP_COND_MASK = 1 << BP_COND_MARK
DEBUG_LINE_MARK = 11  # current line while stopped (3.48); high number draws over the breakpoint dot
GIT_ADD_MARK, GIT_MOD_MARK, GIT_DEL_MARK = 8, 9, 10
RAINBOW_INDICS = (24, 25, 26, 27, 28)
INDENT_INDICS = (18, 19, 20, 21, 22)   # rainbow indent guides (3.56)
PREFS_DEFAULT = {"family": "", "size": 11, "line_height": 1.5, "rainbow_brackets": True, "rainbow_indent": False}
PREFS = dict(PREFS_DEFAULT)   # editor typography + extras; persisted by MainWindow, live-applied by apply_prefs()
RAINBOW_DARK = ("#E8B33C", "#C586C0", "#61AFEF", "#28C840", "#E59875")
RAINBOW_LIGHT = ("#9A6A00", "#8E3FA3", "#1A6FBF", "#1E7E34", "#B03A2E")
FULL = QsciScintilla.INDIC_TEXTFORE if hasattr(QsciScintilla, "INDIC_TEXTFORE") else 17


def _mono_font(size=None):
    if size is None:
        size = int(PREFS.get("size", 11))
    names = ("JetBrains Mono", "Fira Code", "Cascadia Code", "DejaVu Sans Mono")
    if PREFS.get("family"):
        names = (PREFS["family"],) + names
    f = QFont()
    for name in names:
        f = QFont(name)
        if f.family() == name:
            break
    f.setStyleHint(QFont.Monospace)
    f.setStyleStrategy(QFont.PreferAntialias | QFont.PreferQuality)
    f.setPointSize(size)
    return f


class CodeEditor(QsciScintilla):
    def __init__(self, path=None, parent=None):
        super().__init__(parent)
        self.file_path = path
        self.set_lang(comp.lang_for_path(path) if path else "bash")
        self._ghost_pos = None      # byte pos where ghost starts
        self._ghost_len = 0         # ghost length in bytes
        self._guard = False
        self._doc_words = set()
        self._word_timer = QTimer(self, singleShot=True, interval=600)
        self._word_timer.timeout.connect(self._rebuild_words)
        self._lint_timer = QTimer(self, singleShot=True, interval=900)
        self.lint_request = None   # callable set by MainWindow
        self._lint_timer.timeout.connect(self._emit_lint)
        self._popup = CompletionPopup(self)
        self._path_mode = False
        self._local_suggs = []
        self._lsp_gen = 0
        self._setup_ui()
        self.set_lexer_for_lang()
        self.SCN_CHARADDED.connect(self._on_char_auto_close)
        self.SCN_CHARADDED.connect(lambda _c: self._after_edit())
        self.cursorPositionChanged.connect(self._on_cursor)
        self.setText("")
        self.setModified(False)

    # ---------------- UI / lexer ----------------
    def _setup_ui(self):
        self.setUtf8(True)
        # Row 73 (R47): an Arabic run inside a code line should read right-to-left in its own run.
        # MEASURED 8 Dec: this build cannot do it - QScintilla 2.14.1 has no bidirectional support,
        # SCI_SETBIDIRECTIONAL (2709) is a no-op and SCI_GETBIDIRECTIONAL (2708) returns 0 whatever
        # is set. Left as a note so nobody spends another hour looking for the switch.
        self.setFrameShape(QFrame.NoFrame)
        vp = self.viewport()
        vp.setAutoFillBackground(True)
        pal = vp.palette()
        pal.setColor(QPalette.Window, QColor("#0D1426"))
        vp.setPalette(pal)
        self.setFont(_mono_font())
        self.setMarginsFont(_mono_font(max(7, int(PREFS.get("size", 11)) - 1)))
        self._apply_leading()
        self.setMarginWidth(0, "00000")
        self.setMarginLineNumbers(0, True)
        for m in (1, 2, 3, 4):
            self.setMarginWidth(m, 0)
        self.setMarginsBackgroundColor(QColor("#0A0F1E"))
        self.setMarginsForegroundColor(QColor("#8B97B4"))
        self.setFoldMarginColors(QColor("#0A0F1E"), QColor("#0A0F1E"))
        self.setCaretForegroundColor(QColor("#E8B33C"))
        self.setCaretWidth(2)
        self.setCaretLineVisible(True)
        self.setCaretLineBackgroundColor(QColor("#18223C"))
        self.setSelectionBackgroundColor(QColor("#2A3A5F"))
        self.setTabWidth(4)
        self.setIndentationsUseTabs(False)
        self.setAutoIndent(True)
        self.setBraceMatching(QsciScintilla.SloppyBraceMatch)
        self.setMatchedBraceBackgroundColor(QColor("#2A3A5F"))
        self.setEdgeMode(QsciScintilla.EdgeLine)
        self.setEdgeColumn(100)
        self.setEdgeColor(QColor("#23304F"))
        self.setWrapMode(QsciScintilla.WrapNone)
        self.setAutoCompletionSource(QsciScintilla.AcsNone)  # custom completion
        self.SendScintilla(self.SCI_SETBUFFEREDDRAW, 1)
        # breathing room between lines, subtle indent guides, golden brace match
        self.SendScintilla(self.SCI_SETEXTRAASCENT, 3)
        self.SendScintilla(self.SCI_SETEXTRADESCENT, 2)
        self.setIndentationGuides(True)
        self._apply_guides(editor_colors(DEFAULT_THEME))
        self.SendScintilla(self.SCI_SETCARETPERIOD, 530)
        self.SendScintilla(self.SCI_SETMARGINLEFT, 0, 6)
        self.SendScintilla(self.SCI_SETMARGINRIGHT, 0, 6)
        self.SendScintilla(self.SCI_SETMULTIPLESELECTION, 1)
        self.SendScintilla(self.SCI_SETADDITIONALSELECTIONTYPING, 1)
        self.SendScintilla(self.SCI_SETMULTIPASTE, 1)
        self.SendScintilla(self.SCI_SETSCROLLWIDTHTRACKING, 1)
        # Row 336: Scintilla's scroll width starts at its default 2000 px and
        # SCROLLWIDTHTRACKING only ever grows it, so a 3-line file still reported a
        # 1539 px horizontal range (2000 - 461 px viewport) and drew a scrollbar with
        # nothing to scroll to. Setting it to 1 lets tracking size it from the longest
        # line instead (measured: 2000 -> 202 px on /workspace/zeyad/demo/app.py).
        import os as _os
        if _os.environ.get("ZC_MUTATE_336") != "1":     # mutate: the width only ever grows
            self.SendScintilla(self.SCI_SETSCROLLWIDTH, 1)
        # ghost indicator: draws text in indicator colour
        self.SendScintilla(self.SCI_INDICSETSTYLE, GHOST_INDIC, FULL)
        self.SendScintilla(self.SCI_INDICSETFORE, GHOST_INDIC, QColor("#6E7B9E"))
        self.SendScintilla(self.SCI_INDICSETALPHA, GHOST_INDIC, 160)
        self.SendScintilla(self.SCI_INDICSETSTYLE, LINT_INDIC, QsciScintilla.INDIC_SQUIGGLE)
        self.SendScintilla(self.SCI_INDICSETFORE, LINT_INDIC, QColor("#E06C75"))
        self.SendScintilla(self.SCI_INDICSETUNDER, LINT_INDIC, True)

        # git gutter markers (margin 1)
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 1, 6)
        self.SendScintilla(self.SCI_SETMARGINSENSITIVEN, 1, False)
        for mark, color in ((GIT_ADD_MARK, "#28C840"), (GIT_MOD_MARK, "#E8B33C"),
                            (GIT_DEL_MARK, "#E06C75")):
            self.SendScintilla(self.SCI_MARKERDEFINE, mark, self.SC_MARK_SMALLRECT)
            self.SendScintilla(self.SCI_MARKERSETBACK, mark, QColor(color))
            self.SendScintilla(self.SCI_MARKERSETFORE, mark, QColor(color))
        # bookmarks (margin 3, clickable)
        self.SendScintilla(self.SCI_MARKERDEFINE, BOOKMARK_MARK, self.SC_MARK_CIRCLE)
        self.SendScintilla(self.SCI_MARKERSETBACK, BOOKMARK_MARK, QColor("#61AFEF"))
        self.SendScintilla(self.SCI_MARKERSETFORE, BOOKMARK_MARK, QColor("#61AFEF"))
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 3, 12)
        self.SendScintilla(self.SCI_SETMARGINSENSITIVEN, 3, True)
        # breakpoints (margin 2, red dots, click to toggle - VS Code style)
        self.SendScintilla(self.SCI_MARKERDEFINE, BREAK_MARK, self.SC_MARK_CIRCLE)
        self.SendScintilla(self.SCI_MARKERSETBACK, BREAK_MARK, QColor("#E5484D"))
        self.SendScintilla(self.SCI_MARKERSETFORE, BREAK_MARK, QColor("#E5484D"))
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 2, 16)
        self.SendScintilla(self.SCI_SETMARGINSENSITIVEN, 2, True)
        # 3.59: a second dot marks a conditional / log breakpoint on the same line
        self.SendScintilla(self.SCI_MARKERDEFINE, BP_COND_MARK, self.SC_MARK_CIRCLE)
        self.SendScintilla(self.SCI_MARKERSETBACK, BP_COND_MARK, QColor("#E8B33C"))
        self.SendScintilla(self.SCI_MARKERSETFORE, BP_COND_MARK, QColor("#E8B33C"))
        self._bp_meta = {}   # line (0-based) -> {"condition": str, "logMessage": str}
        # debugger current line (yellow arrow next to the red breakpoint dots)
        self.SendScintilla(self.SCI_MARKERDEFINE, DEBUG_LINE_MARK, self.SC_MARK_ARROW)
        self.SendScintilla(self.SCI_MARKERSETBACK, DEBUG_LINE_MARK, QColor("#E8B33C"))
        self.SendScintilla(self.SCI_MARKERSETFORE, DEBUG_LINE_MARK, QColor("#E8B33C"))
        # folding markers (margin 4)
        self.setFolding(QsciScintilla.BoxedTreeFoldStyle, 4)
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 4, 14)
        self.marginClicked.connect(self._margin_clicked)
        # rainbow bracket pairs (VS Code), refreshed debounced after edits
        for ind in RAINBOW_INDICS:
            self.SendScintilla(self.SCI_INDICSETSTYLE, ind, FULL)
        for ind in INDENT_INDICS:
            self.SendScintilla(self.SCI_INDICSETSTYLE, ind, 16)   # INDIC_FULLBOX, translucent, drawn under text
            self.SendScintilla(self.SCI_INDICSETALPHA, ind, 45)
            self.SendScintilla(self.SCI_INDICSETUNDER, ind, True)
        self._rainbow_timer = QTimer(self, singleShot=True, interval=250)
        self._rainbow_timer.timeout.connect(self._rainbow_refresh)
        self._ws_on = getattr(self.__class__, "_ws_default", True)
        self.setWhitespaceForegroundColor(QColor("#3A4A6B"))
        self.setWhitespaceSize(3)
        if self._ws_on:
            self.setWhitespaceVisibility(QsciScintilla.WsVisible)
        self.SendScintilla(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)
        self.SendScintilla(self.SCI_SETUNDOCOLLECTION, 1)

    def set_lang(self, lang):
        """Assign the buffer language and everything the registry hangs off it:
        auto-close pairs refresh, lexer/comment follow in set_lexer_for_lang
        and comment_string."""
        from . import langregistry
        self.lang = lang
        self.PAIRS = langregistry.pairs_for(lang)

    def set_lexer_for_lang(self):
        colors = editor_colors(LEGACY.get(getattr(self, "_mode", DEFAULT_THEME), getattr(self, "_mode", DEFAULT_THEME)))
        from . import langregistry
        _FACTORY = {
            "python": QsciLexerPython, "bash": QsciLexerBash,
            "yaml": QsciLexerYAML, "json": QsciLexerJSON,
            "markdown": QsciLexerMarkdown, "cpp": QsciLexerCPP,
            "html": QsciLexerHTML, "css": QsciLexerCSS,
            "js": QsciLexerJavaScript,
        }
        from PyQt5 import Qsci as _Q
        for _k, _n in (("java", "Java"), ("csharp", "CSharp"), ("lua", "Lua"), ("perl", "Perl"),
                       ("ruby", "Ruby"), ("makefile", "Makefile"), ("cmake", "CMake"),
                       ("batch", "Batch"), ("properties", "Properties"), ("tcl", "TCL"),
                       ("tex", "TeX"), ("matlab", "Matlab"), ("fortran", "Fortran"),
                       ("pascal", "Pascal"), ("d", "D"), ("verilog", "Verilog"),
                       ("vhdl", "VHDL"), ("coffee", "CoffeeScript"), ("asm", "NASM")):
            _c = getattr(_Q, "QsciLexer" + _n, None)
            if _c is not None:
                _FACTORY[_k] = _c
        if QsciLexerSQL is not None:
            _FACTORY["sql"] = QsciLexerSQL
        if QsciLexerDiff is not None:
            _FACTORY["diff"] = QsciLexerDiff
        cls = _FACTORY.get(langregistry.lexer_for(self.lang))
        lexer = cls(self) if cls else None
        if lexer is None and self.file_path:
            try:
                from . import vsix
                g = vsix.grammar_for(self.file_path)
            except Exception:
                g = None
            if g is not None:
                from .tmlexer import TMLexer
                lexer = TMLexer(self, g)
                lexer.set_theme(colors)
                lexer.setDefaultPaper(QColor(colors["paper"]))
                lexer.setDefaultColor(QColor(colors["text"]))
                lexer.setFont(_mono_font())
                self.setLexer(lexer)
                self.tm_grammar = g
                lexer = None
        if lexer is None and self.lang == "haskell":
            from .haskelllex import HaskellLexer
            lexer = HaskellLexer(self)
            lexer.set_theme(colors)
            lexer.setDefaultPaper(QColor(colors["paper"]))
            lexer.setDefaultColor(QColor(colors["text"]))
            lexer.setFont(_mono_font())
            self.setLexer(lexer)
        if lexer:
            lexer.setDefaultPaper(QColor(colors["paper"]))
            lexer.setDefaultColor(QColor(colors["text"]))
            lexer.setFont(_mono_font())
            self.setLexer(lexer)
            try:
                self._tint_lexer(lexer, colors)
                self._enforce_lexer_contrast(lexer, colors)
            except Exception:
                pass
        for m in (1, 2, 3, 4):
            self.setMarginWidth(m, 0)
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 1, 6)  # git gutter strip
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 2, 16)  # breakpoints
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 3, 12)  # bookmarks
        self.SendScintilla(self.SCI_SETMARGINWIDTHN, 4, 14)  # folding
        self.setMarginsBackgroundColor(QColor(colors["gutter"]))
        self.setMarginsForegroundColor(QColor(colors["margin_fg"]))
        self.setFoldMarginColors(QColor(colors["gutter"]), QColor(colors["gutter"]))
        self.setPaper(QColor(colors["paper"]))
        self.setColor(QColor(colors["text"]))

    _CONTRAST_MAP = (
        ("comment", "comment"),
        ("string", "string"), ("character", "string"), ("scalar", "string"),
        ("here document", "string"), ("verbatim", "string"),
        ("number", "number"), ("float", "number"),
        ("keyword", "keyword"), ("header", "keyword"), ("preprocessor", "keyword"),
        ("directive", "keyword"), ("tag", "keyword"), ("command", "keyword"),
        ("class", "cls"), ("type", "cls"), ("entity", "cls"),
        ("function", "func"), ("method", "func"), ("link", "func"),
        ("emphasis", "cls"), ("code", "number"), ("quote", "string"),
        ("rule", "operator"), ("list", "operator"), ("operator", "operator"),
        ("delimiter", "operator"), ("marker", "operator"), ("punctuation", "operator"),
        ("special", "func"),
        ("identifier", "text"), ("property", "text"), ("attribute", "text"),
        ("variable", "text"), ("reference", "text"), ("label", "text"),
    )

    def _enforce_lexer_contrast(self, lexer, c):
        # WCAG: every named lexer style must sit >= 4.5:1 on the editor paper.
        # Anything the explicit tinting missed (or a lexer-default color that
        # fails on this theme) is remapped to the closest theme token.
        import re
        paper = QColor(c["paper"])

        def ratio(fg, bg):
            def lum(col):
                def f(v):
                    v = v / 255.0
                    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                return 0.2126 * f(col.red()) + 0.7152 * f(col.green()) + 0.0722 * f(col.blue())
            l1, l2 = lum(fg), lum(bg)
            if l1 < l2:
                l1, l2 = l2, l1
            return (l1 + 0.05) / (l2 + 0.05)

        for style in range(128):
            desc = lexer.description(style)
            if not desc:
                continue
            lexer.setPaper(paper, style)
            col = lexer.color(style)
            if ratio(col, paper) >= 4.5:
                continue
            low = desc.lower()
            if "unclosed" in low:
                key = "string"
            elif "error" in low:
                key = "error"
            else:
                key = "text"
                for pat, tok in self._CONTRAST_MAP:
                    if pat in low:
                        key = tok
                        break
            lexer.setColor(QColor(c.get(key, c["text"])), style)

    # style id -> theme token, per lexer class. Numeric ids are stable across
    # QScintilla versions and avoid AttributeError on renamed constants.
    # Goal: every token type in every language gets its own readable color.
    _TINTS = {
        "QsciLexerPython": {
            0: "text", 11: "text", 1: "comment", 12: "comment", 2: "number",
            3: "string", 4: "string", 6: "string", 7: "string", 16: "string",
            17: "string", 18: "string", 19: "string", 5: "keyword",
            15: "keyword", 8: "cls", 14: "cls", 9: "func", 10: "operator",
            13: "error",
        },
        "QsciLexerBash": {
            0: "text", 8: "text", 1: "error", 2: "comment", 3: "number",
            4: "keyword", 5: "string", 6: "string", 11: "string",
            13: "string", 7: "operator", 12: "operator", 9: "cls", 10: "cls",
        },
        "QsciLexerYAML": {
            0: "text",       # values
            1: "comment",
            2: "cls",        # keys
            3: "keyword",
            4: "number",
            5: "func",       # anchors/references
            6: "operator", 7: "operator", 9: "operator",
            8: "error",
        },
        "QsciLexerJSON": {
            0: "text", 1: "number", 2: "string", 3: "error",
            4: "cls",        # property keys
            5: "operator", 8: "operator", 6: "comment", 7: "comment",
            9: "func", 10: "func", 11: "keyword", 12: "keyword", 13: "error",
        },
        "QsciLexerMarkdown": {
            0: "text", 1: "operator", 2: "cls", 3: "cls", 4: "func",
            5: "func", 6: "keyword", 7: "keyword", 8: "keyword",
            9: "keyword", 10: "keyword", 11: "keyword", 12: "operator",
            13: "operator", 14: "operator", 16: "operator", 17: "operator",
            15: "comment",   # block quote
            18: "string",    # link
            19: "number", 20: "number", 21: "number",  # code
        },
        "QsciLexerSQL": {
            0: "text", 11: "text", 1: "comment", 2: "comment", 3: "comment",
            13: "comment", 15: "comment", 4: "number", 5: "keyword",
            8: "keyword", 17: "keyword", 6: "string", 7: "string",
            9: "func", 19: "func", 20: "func", 21: "func", 22: "func",
            10: "operator", 24: "operator", 18: "error", 23: "cls",
        },
        "QsciLexerCSS": {
            0: "text", 1: "keyword", 12: "keyword", 22: "keyword",
            2: "cls", 10: "cls", 16: "cls", 3: "number", 4: "number",
            18: "number", 20: "number", 21: "number", 23: "number",
            5: "operator", 6: "func", 7: "func", 15: "func", 17: "func",
            19: "func", 8: "string", 13: "string", 14: "string",
            9: "comment", 11: "error",
        },
    }

    _HTML_TINT = {
        0: "text", 8: "text", 21: "text", 31: "text", 41: "text",
        56: "text", 71: "text", 76: "text", 81: "text", 86: "text",
        91: "text", 102: "text", 106: "text", 117: "text", 118: "text",
        1: "keyword", 2: "keyword", 11: "keyword", 12: "keyword",
        13: "keyword", 14: "keyword", 18: "keyword", 22: "keyword",
        47: "keyword", 62: "keyword", 74: "keyword", 84: "keyword",
        96: "keyword", 111: "keyword", 121: "keyword",
        3: "cls", 4: "cls", 46: "cls", 61: "cls", 99: "cls", 114: "cls",
        123: "cls", 126: "cls",
        10: "func", 23: "func", 27: "func", 100: "func", 115: "func",
        5: "number", 45: "number", 52: "number", 60: "number",
        67: "number", 73: "number", 83: "number", 93: "number",
        108: "number", 122: "number",
        6: "string", 7: "string", 17: "string", 19: "string",
        24: "string", 25: "string", 48: "string", 49: "string",
        63: "string", 64: "string", 75: "string", 85: "string",
        94: "string", 95: "string", 97: "string", 98: "string",
        109: "string", 110: "string", 112: "string", 113: "string",
        119: "string", 120: "string",
        9: "comment", 20: "comment", 29: "comment", 30: "comment",
        42: "comment", 43: "comment", 44: "comment", 57: "comment",
        58: "comment", 59: "comment", 72: "comment", 82: "comment",
        92: "comment", 107: "comment", 124: "comment", 125: "comment",
        40: "operator", 50: "operator", 55: "operator", 65: "operator",
        70: "operator", 80: "operator", 90: "operator", 101: "operator",
        105: "operator", 116: "operator", 127: "operator",
        26: "error", 51: "error", 66: "error", 77: "error", 87: "error",
    }

    _CPPLIKE_TINT = {
        0: "text", 8: "text", 11: "text", 25: "text",
        1: "comment", 2: "comment", 3: "comment", 15: "comment",
        23: "comment", 24: "comment",
        4: "number", 14: "number",
        5: "keyword", 17: "keyword",
        9: "func", 26: "func",
        6: "string", 7: "string", 13: "string", 20: "string",
        21: "string", 22: "string",
        10: "operator", 27: "operator",
        12: "error", 18: "error",
        16: "cls", 19: "cls",
    }

    def _tint_lexer(self, lexer, c):
        name = type(lexer).__name__
        tints = self._TINTS.get(name)
        if tints is None and name == "QsciLexerHTML":
            tints = self._HTML_TINT
        if tints is None and name in ("QsciLexerCPP", "QsciLexerJavaScript"):
            tints = self._CPPLIKE_TINT
        if tints:
            for style, token in tints.items():
                col = c.get(token)
                if col:
                    lexer.setColor(QColor(col), style)
        if not tints and not (QsciLexerDiff is not None and isinstance(lexer, QsciLexerDiff)):
            # no hand-made table for this lexer: color every named style by role
            for style in range(128):
                desc = lexer.description(style)
                if not desc:
                    continue
                low = desc.lower()
                key = "error" if ("error" in low or "unclosed" in low) else "text"
                if key == "text":
                    for pat, tok in self._CONTRAST_MAP:
                        if pat in low:
                            key = tok
                            break
                col = c.get(key)
                if col:
                    lexer.setColor(QColor(col), style)
        if QsciLexerDiff is not None and isinstance(lexer, QsciLexerDiff):
            D = QsciLexerDiff
            lexer.setColor(QColor(c["text"]), D.Default)
            lexer.setColor(QColor(c["comment"]), D.Comment)
            lexer.setColor(QColor(c["operator"]), D.Command)
            lexer.setColor(QColor(c["keyword"]), D.Header)
            lexer.setColor(QColor(c["func"]), D.Position)
            lexer.setColor(QColor(c["string"]), D.LineAdded)
            lexer.setColor(QColor(c["error"]), D.LineRemoved)
            lexer.setColor(QColor(c["number"]), D.LineChanged)
    def _apply_guides(self, c):
        self.setIndentationGuidesBackgroundColor(QColor(c["paper"]))
        self.setIndentationGuidesForegroundColor(QColor(c["indent_guide"]))
        self.setMatchedBraceForegroundColor(QColor(c["accent"]))
        self.setUnmatchedBraceForegroundColor(QColor(c["error"]))

    def apply_mode(self, mode):
        mode = LEGACY.get(mode, mode)
        self._mode = mode
        c = editor_colors(mode)
        vp = self.viewport()
        pal = vp.palette()
        pal.setColor(QPalette.Window, QColor(c["paper"]))
        vp.setPalette(pal)
        self.setMarginsBackgroundColor(QColor(c["gutter"]))
        self.setMarginsForegroundColor(QColor(c["margin_fg"]))
        self.setCaretForegroundColor(QColor(c["caret"]))
        self.setCaretLineBackgroundColor(QColor(c["panel"] if "panel" in c else c["gutter"]))
        self.setSelectionBackgroundColor(QColor(c["sel"]))
        self.setEdgeColor(QColor(c["border"]))
        self.SendScintilla(self.SCI_INDICSETFORE, GHOST_INDIC, QColor(c["ghost"]))
        self._apply_guides(c)
        rb = RAINBOW_DARK if is_dark(mode) else RAINBOW_LIGHT
        for ind, col in zip(INDENT_INDICS, rb):
            self.SendScintilla(self.SCI_INDICSETFORE, ind, QColor(col))
        for ind, col in zip(RAINBOW_INDICS, rb):
            self.SendScintilla(self.SCI_INDICSETFORE, ind, QColor(col))
        self.SendScintilla(self.SCI_MARKERSETBACK, BREAK_MARK, QColor(c["error"]))
        self.SendScintilla(self.SCI_MARKERSETFORE, BREAK_MARK, QColor(c["error"]))
        self.setFoldMarginColors(QColor(c["gutter"]), QColor(c["gutter"]))
        for mk in range(25, 32):  # SC_MARKNUM_FOLDER* fold symbols
            self.SendScintilla(self.SCI_MARKERSETBACK, mk, QColor(c["margin_fg"]))
            self.SendScintilla(self.SCI_MARKERSETFORE, mk, QColor(c["gutter"]))
        self.setWhitespaceForegroundColor(QColor(c["indent_guide"]))
        self.set_lexer_for_lang()

    # ---------------- ghost text ----------------
    def _caret_byte(self):
        return int(self.SendScintilla(self.SCI_GETCURRENTPOS))

    def _clear_ghost(self):
        if self._ghost_pos is None:
            return
        self.SendScintilla(self.SCI_SETUNDOCOLLECTION, 0)
        self.SendScintilla(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)
        self.SendScintilla(self.SCI_INDICATORCLEARRANGE, self._ghost_pos, self._ghost_len)
        self.SendScintilla(self.SCI_DELETERANGE, self._ghost_pos, self._ghost_len)
        self.SendScintilla(self.SCI_SETUNDOCOLLECTION, 1)
        self._ghost_pos = None
        self._ghost_len = 0

    def _set_ghost(self, text):
        if not text:
            return
        pos = self._caret_byte()
        data = text.encode("utf-8")
        self.SendScintilla(self.SCI_SETUNDOCOLLECTION, 0)
        self.SendScintilla(self.SCI_INSERTTEXT, pos, data)
        self.SendScintilla(self.SCI_GOTOPOS, pos)
        self.SendScintilla(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)
        self.SendScintilla(self.SCI_INDICATORFILLRANGE, pos, len(data))
        self.SendScintilla(self.SCI_SETUNDOCOLLECTION, 1)
        self._ghost_pos = pos
        self._ghost_len = len(data)

    def commit_ghost(self):
        if self._ghost_pos is None:
            return
        self.SendScintilla(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)
        self.SendScintilla(self.SCI_INDICATORCLEARRANGE, self._ghost_pos, self._ghost_len)
        end = self._ghost_pos + self._ghost_len
        self.SendScintilla(self.SCI_GOTOPOS, end)
        self._ghost_pos = None
        self._ghost_len = 0
        self._popup.hide_popup()
        self._after_edit()

    # ---------------- completion ----------------
    def _base_dir(self):
        if self.file_path:
            return os.path.dirname(os.path.abspath(self.file_path))
        return os.path.expanduser("~")

    def _rebuild_words(self):
        try:
            txt = self.text()
        except Exception:
            return
        self._doc_words = set(comp.WORD_RE.findall(txt)) - {"self", "None", "True"}

    # ---------------- 3.69.0: HTML/Vue/XML tag auto-close ----------------
    VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
    TAG_CLOSE_LANGS = ("html", "vue", "xml", "php")
    _OPEN_TAG_END = re.compile(r"<([A-Za-z][\w:.-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>$")
    _ANY_TAG = re.compile(r"</?([A-Za-z][\w:.-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)/?>")

    def _text_before_cursor(self, max_lines=60):
        line, index = self.getCursorPosition()
        start = max(0, line - max_lines)
        parts = [self.text(i) for i in range(start, line)]
        parts.append(self.text(line)[:index])
        return "".join(parts)

    def _on_char_auto_close(self, ch):
        if self._guard or self.lang not in self.TAG_CLOSE_LANGS:
            return
        line, index = self.getCursorPosition()
        text_before = self._text_before_cursor()
        pos = int(self.SendScintilla(self.SCI_GETCURRENTPOS))
        if ch == ord(">"):
            m = self._OPEN_TAG_END.search(text_before)
            if not m:
                return
            tag = m.group(1)
            attrs = m.group(2) or ""
            if attrs.rstrip().endswith("/"):
                return  # self-closed <foo/>
            if self.lang != "xml" and tag.lower() in self.VOID_TAGS:
                return  # void element: no closing tag
            after = self.text(line)[index:index + len(tag) + 4]
            if after.lower().startswith("</" + tag.lower()):
                return  # closing tag already there
            ins = ("</" + tag + ">").encode("utf-8")
            self._guard = True
            try:
                self.SendScintilla(self.SCI_INSERTTEXT, pos, ins)
                self.SendScintilla(self.SCI_GOTOPOS, pos)
            finally:
                self._guard = False
        elif ch == ord("/"):
            if not text_before.endswith("</"):
                return
            tag = self._nearest_unclosed_tag(text_before[:-2])
            if not tag:
                return
            closing = "</" + tag + ">"
            after = self.text(line)[index:index + len(closing)]
            if after.lower() == closing:
                # the closing tag is already right after the caret (auto-close
                # put it there): drop the just-typed "</" and step past it
                self._guard = True
                try:
                    self.SendScintilla(self.SCI_SETTARGETSTART, pos - 2)
                    self.SendScintilla(self.SCI_SETTARGETEND, pos)
                    self.SendScintilla(self.SCI_REPLACETARGET, 0, b"")
                    self.SendScintilla(self.SCI_GOTOPOS, pos - 2 + len(closing.encode("utf-8")))
                finally:
                    self._guard = False
                return
            ins = (tag + ">").encode("utf-8")
            self._guard = True
            try:
                self.SendScintilla(self.SCI_INSERTTEXT, pos, ins)
                self.SendScintilla(self.SCI_GOTOPOS, pos + len(ins))
            finally:
                self._guard = False

    def _nearest_unclosed_tag(self, text):
        stack = []
        for m in self._ANY_TAG.finditer(text):
            whole = m.group(0)
            tag = m.group(1).lower()
            if whole.startswith("</"):
                for i in range(len(stack) - 1, -1, -1):
                    if stack[i] == tag:
                        del stack[i:]
                        break
            elif whole.endswith("/>"):
                continue
            elif self.lang != "xml" and tag in self.VOID_TAGS:
                continue
            else:
                stack.append(tag)
        return stack[-1] if stack else None

    def _emmet_expand(self):
        line, index = self.getCursorPosition()
        tail = self._text_before_cursor(1)
        m = re.search(r"([A-Za-z.#][\w.#>+*=-]*)$", tail)
        if not m:
            return False
        from . import emmet
        out = emmet.expand(m.group(1))
        if not out:
            return False
        pos = int(self.SendScintilla(self.SCI_GETCURRENTPOS))
        self._guard = True
        try:
            self.SendScintilla(self.SCI_SETTARGETSTART, pos - len(m.group(1).encode("utf-8")))
            self.SendScintilla(self.SCI_SETTARGETEND, pos)
            enc = out.encode("utf-8")
            self.SendScintilla(self.SCI_REPLACETARGET, len(enc), enc)
            inner = out.find("</")
            self.SendScintilla(self.SCI_GOTOPOS, pos - len(m.group(1)) + (inner if inner >= 0 else len(out)))
        finally:
            self._guard = False
        return True

    def _after_edit(self):
        if self._guard:
            return
        self._guard = True
        try:
            self._clear_ghost()
            self._refresh_completion()
            self._word_timer.start()
            self._lint_timer.start()
            self._rainbow_timer.start()
        finally:
            self._guard = False

    # ---------------- rainbow brackets / whitespace ----------------
    def _rainbow_refresh(self):
        SCI = self.SendScintilla
        n = int(SCI(self.SCI_GETLENGTH))
        for ind in RAINBOW_INDICS + INDENT_INDICS:
            SCI(self.SCI_SETINDICATORCURRENT, ind)
            SCI(self.SCI_INDICATORCLEARRANGE, 0, n)
        SCI(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)
        want_b, want_i = PREFS.get("rainbow_brackets", True), PREFS.get("rainbow_indent", False)
        if n > 400000 or not (want_b or want_i):
            return  # off, or huge file: skip, keep typing fast
        data = self.text().encode("utf-8")
        if want_i:
            self._rainbow_indent(data)
        if not want_b:
            return
        depth = 0
        fills = [[] for _ in RAINBOW_INDICS]
        total = 0
        for i, b in enumerate(data):
            if b in (40, 91, 123):        # ( [ {
                fills[depth % 5].append(i)
                depth += 1
                total += 1
            elif b in (41, 93, 125):      # ) ] }
                depth = max(0, depth - 1)
                fills[depth % 5].append(i)
                total += 1
        if total > 30000:
            return  # minified blobs: skip
        for ind, ps in zip(RAINBOW_INDICS, fills):
            if not ps:
                continue
            SCI(self.SCI_SETINDICATORCURRENT, ind)
            for pos in ps:
                SCI(self.SCI_INDICATORFILLRANGE, pos, 1)
        SCI(self.SCI_SETINDICATORCURRENT, GHOST_INDIC)

    def _rainbow_indent(self, data):
        """Colour each indent level of leading whitespace (4 spaces or 1 tab = one level)."""
        SCI = self.SendScintilla
        tw = max(1, int(SCI(self.SCI_GETTABWIDTH)))
        off = 0
        for lineno, line in enumerate(data.split(b"\n")):
            if lineno > 20000:
                break
            j, lvl, run = 0, 0, 0
            while j < len(line) and line[j] in (32, 9):
                if line[j] == 9:
                    SCI(self.SCI_SETINDICATORCURRENT, INDENT_INDICS[lvl % 5])
                    SCI(self.SCI_INDICATORFILLRANGE, off + j, 1)
                    lvl += 1; run = 0
                else:
                    run += 1
                    if run == tw:
                        SCI(self.SCI_SETINDICATORCURRENT, INDENT_INDICS[lvl % 5])
                        SCI(self.SCI_INDICATORFILLRANGE, off + j - tw + 1, tw)
                        lvl += 1; run = 0
                j += 1
            off += len(line) + 1

    def _apply_leading(self):
        """Line height: split the extra space above and below the glyphs (VS Code-like)."""
        fh = QFontMetrics(_mono_font()).height()
        extra = max(0, int(round((float(PREFS.get("line_height", 1.5)) - 1.0) * fh)))
        top = extra // 2
        self.SendScintilla(2525, top)            # SCI_SETEXTRAASCENT
        self.SendScintilla(2527, extra - top)    # SCI_SETEXTRADESCENT

    def apply_prefs(self):
        """Re-apply typography + rainbow switches live (Settings > Editor)."""
        f = _mono_font()
        self.setFont(f)
        self.setMarginsFont(_mono_font(max(7, int(PREFS.get("size", 11)) - 1)))
        lx = self.lexer()
        if lx is not None:
            lx.setFont(f)
        self._apply_leading()
        self._rainbow_refresh()

    def set_whitespace_visible(self, on):
        self._ws_on = bool(on)
        self.setWhitespaceVisibility(
            QsciScintilla.WsVisible if on else QsciScintilla.WsInvisible)

    def _emit_lint(self):
        if self.lint_request:
            self.lint_request(self)

    def set_lint_marks(self, rows):
        """rows: [(line0, col0, length)] squiggles."""
        self.SendScintilla(self.SCI_SETINDICATORCURRENT, LINT_INDIC)
        self.SendScintilla(self.SCI_INDICATORCLEARRANGE, 0,
                           int(self.SendScintilla(self.SCI_GETLENGTH)))
        for line0, col0, ln in rows:
            start = int(self.SendScintilla(self.SCI_POSITIONFROMLINE, line0)) + col0
            if ln <= 1:
                # a 1-char mark is nearly invisible: extend to the end of the line
                line_len = int(self.SendScintilla(self.SCI_LINELENGTH, line0))
                ln = max(line_len - col0 - 2, 1)
            self.SendScintilla(self.SCI_INDICATORFILLRANGE, start, ln)

    def set_git_marks(self, added, modified, deleted):
        mask = (1 << GIT_ADD_MARK) | (1 << GIT_MOD_MARK) | (1 << GIT_DEL_MARK)
        self.SendScintilla(self.SCI_MARKERDELETEALL, GIT_ADD_MARK)
        self.SendScintilla(self.SCI_MARKERDELETEALL, GIT_MOD_MARK)
        self.SendScintilla(self.SCI_MARKERDELETEALL, GIT_DEL_MARK)
        for ln in added:
            self.SendScintilla(self.SCI_MARKERADD, ln, GIT_ADD_MARK)
        for ln in modified:
            self.SendScintilla(self.SCI_MARKERADD, ln, GIT_MOD_MARK)
        for ln in deleted:
            self.SendScintilla(self.SCI_MARKERADD, ln, GIT_DEL_MARK)

    def _on_cursor(self, _line, _index):
        if self._guard:
            return
        # caret moved by arrows/click: drop ghost; keep popup only if caret at ghost pos
        if self._ghost_pos is not None and self._caret_byte() != self._ghost_pos:
            self._guard = True
            try:
                self._clear_ghost()
                self._popup.hide_popup()
            finally:
                self._guard = False

    def _refresh_completion(self):
        line, index = self.getCursorPosition()
        text_before = self.text(line)[:index]
        ctx = comp.path_context(text_before, self._base_dir())
        if ctx:
            dir_part, prefix, start_col, token = ctx
            sugg = comp.path_suggestions(dir_part, prefix, token)
            self._path_mode = True
            if sugg and (prefix or text_before.endswith("/")):
                self._show(sugg, prefix, is_path=True)
            else:
                self._popup.hide_popup()
            return
        self._path_mode = False
        doc_prefix = ""
        if self.lang in ("css", "scss"):
            start = max(0, line - 300)
            doc_prefix = "\n".join(self.text(i) for i in range(start, line))
        sugg = comp.code_suggestions(self.lang, text_before, self._doc_words, doc_prefix)
        self._local_suggs = list(sugg or [])
        # the language server is asked in the background: the local list below shows at once and
        # the server's answer is merged into the SAME popup when (and only when) it arrives in time
        self._lsp_gen = getattr(self, "_lsp_gen", 0) + 1
        hook = getattr(self, "lsp_complete", None)
        if hook and text_before.strip() and (text_before[-1:].isalnum() or text_before[-1:] in "._$:>"):
            try:
                hook(self, self._lsp_gen, line, index)
            except Exception:
                pass
        if not sugg:
            self._popup.hide_popup()
            return
        self._show(sugg, "", is_path=False)

    def merge_lsp(self, gen, line, index, items):
        """Merge language-server completions into the popup. Ignored when the caret or text moved on."""
        if gen != getattr(self, "_lsp_gen", 0) or self._path_mode or not items:
            return
        if self.getCursorPosition() != (line, index):
            return
        tb = self.text(line)[:index]
        word = re.search(r"[\w$]*$", tb).group(0)
        seen = {x.label.split("  ")[0] for x in self._local_suggs}
        out = []
        for it in items:
            lab, ins = it["label"].strip(), it["insert"]
            if "\n" in ins or "$" in ins and "${" in ins:
                ins = lab
            if word:
                if ins.lower().startswith(word.lower()):
                    pass
                elif lab.lower().startswith(word.lower()):
                    ins = lab
                else:
                    continue
            rest = ins[len(word):]
            base = lab.split("(")[0]
            if base in seen or lab in seen:
                continue
            seen.add(lab)
            tail = ("  " + it["detail"][:40]) if it.get("detail") else ""
            out.append(comp.Suggestion("lsp", lab + tail, rest, rest))
            if len(out) >= 60:
                break
        if not out:
            return
        self._guard = True
        try:
            self._clear_ghost()
            self._show(out + self._local_suggs, "", is_path=False)
        finally:
            self._guard = False

    def _show(self, suggestions, prefix, is_path):
        self._popup.set_suggestions(suggestions)
        pos = self._caret_byte()
        x = int(self.SendScintilla(self.SCI_POINTXFROMPOSITION, 0, pos))
        y = int(self.SendScintilla(self.SCI_POINTYFROMPOSITION, 0, pos))
        line_h = int(self.SendScintilla(self.SCI_TEXTHEIGHT, self.getCursorPosition()[0]))
        self._popup.show_at(self.mapToGlobal(QPoint(x, y + line_h + 4)))
        self._path_suggs = suggestions if is_path else []
        if not is_path and suggestions and suggestions[0].ghost:
            self._set_ghost(suggestions[0].ghost)
        elif is_path and suggestions:
            # preview the part every match shares (the whole name when there is only one match)
            import os as _os
            cp = _os.path.commonprefix([s.insert for s in suggestions]) if len(suggestions) > 1 else suggestions[0].insert
            if cp:
                self._set_ghost(cp)

    def accept_suggestion(self, s):
        self._guard = True
        try:
            self._clear_ghost()
            if s.kind == "snippet":
                # replace the typed trigger word with the snippet body
                pos0 = self._caret_byte()
                start = int(self.SendScintilla(self.SCI_WORDSTARTPOSITION, pos0, True))
                self.SendScintilla(self.SCI_DELETERANGE, start, pos0 - start)
                self.SendScintilla(self.SCI_GOTOPOS, start)
            pos = self._caret_byte()
            data = s.insert.encode("utf-8")
            self.SendScintilla(self.SCI_INSERTTEXT, pos, data)
            self.SendScintilla(self.SCI_GOTOPOS, pos + len(data))
            if s.kind == "path" and s.is_dir:
                # folders keep completing inside the path
                QTimer.singleShot(0, self._retrigger)
        finally:
            self._guard = False
        self._popup.hide_popup()
        if not s.is_dir:
            self._after_edit()

    def _retrigger(self):
        self._guard = True
        try:
            self._clear_ghost()
            self._refresh_completion()
        finally:
            self._guard = False

    def has_active_completion(self):
        return self._popup.isVisible() or self._ghost_pos is not None

    # ---------------- editing ops (VS Code-style) ----------------
    PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
    CLOSERS = {")", "]", "}", '"', "'"}

    def _line_text(self):
        line, idx = self.getCursorPosition()
        return line, idx, self.text(line) or ""

    def _insert_bytes(self, s, caret_off):
        pos = self._caret_byte()
        data = s.encode("utf-8")
        self.SendScintilla(self.SCI_INSERTTEXT, pos, data)
        self.SendScintilla(self.SCI_GOTOPOS, pos + caret_off)

    def auto_pair(self, ch):
        """Auto-close brackets/quotes, wrap selection, overtype closers.
        Returns True when the key was consumed."""
        line, idx, text = self._line_text()
        prev = text[idx - 1] if idx > 0 else ""
        nxt = text[idx] if idx < len(text) else ""
        sel = self.selectedText()
        if ch in self.PAIRS:
            close = self.PAIRS[ch]
            if ch in ("'", '"') and (prev.isalnum() or prev == "_"):
                return False  # apostrophe inside a word: type it plain
            if sel:
                self.replaceSelectedText(ch + sel + close)
                return True
            self._insert_bytes(ch + close, len(ch.encode()))
            return True
        if ch in self.CLOSERS and not sel and nxt == ch:
            self.SendScintilla(self.SCI_GOTOPOS, self._caret_byte() + 1)
            return True
        return False

    def backspace_pair(self):
        """Backspace between an empty pair deletes both. True when consumed."""
        line, idx, text = self._line_text()
        prev = text[idx - 1] if idx > 0 else ""
        nxt = text[idx] if idx < len(text) else ""
        if prev in self.PAIRS and nxt == self.PAIRS[prev] and not self.selectedText():
            pos = self._caret_byte()
            self.SendScintilla(self.SCI_DELETERANGE, pos - 1, 2)
            return True
        return False

    def comment_string(self):
        from . import langregistry
        return langregistry.comment_for(self.lang)

    # ---------- bookmarks ----------
    def _margin_clicked(self, margin, line, _state):
        if margin == 2:
            self.toggle_breakpoint(line)
        elif margin == 3:
            self.toggle_bookmark(line)

    # 3.57: debugger hooks, set once by the Debug panel (class level, shared by all editors)
    hover_provider = None      # callable(expr:str) -> str|None, only while a session is stopped
    breakpoints_changed = None  # callable(editor) after any gutter/F9 toggle

    def toggle_breakpoint(self, line=None):
        if line is None:
            line = self.getCursorPosition()[0]
        if self._bp_mask(line):
            self.SendScintilla(self.SCI_MARKERDELETE, line, BREAK_MARK)
            self.SendScintilla(self.SCI_MARKERDELETE, line, BP_COND_MARK)
            self._bp_meta.pop(line, None)
        else:
            self.SendScintilla(self.SCI_MARKERADD, line, BREAK_MARK)
        self._notify_bps()

    def _notify_bps(self):
        cb = CodeEditor.breakpoints_changed
        if cb is not None:
            try:
                cb(self)
            except Exception:
                pass

    # ---- hover value while debugging (3.57) ----
    def mouseMoveEvent(self, ev):
        super().mouseMoveEvent(ev)
        if CodeEditor.hover_provider is None:
            return
        self._hover_pt = ev.pos()
        t = getattr(self, "_hover_timer", None)
        if t is None:
            t = self._hover_timer = QTimer(self, singleShot=True, interval=350)
            t.timeout.connect(self._hover_fire)
            self.setMouseTracking(True)
        t.start()

    def expression_at(self, pt):
        pos = int(self.SendScintilla(self.SCI_POSITIONFROMPOINTCLOSE, pt.x(), pt.y()))
        if pos < 0:
            return None
        line, idx = self.lineIndexFromPosition(pos)
        text = self.text(line)
        if idx >= len(text) or not (text[idx].isalnum() or text[idx] in "_."):
            return None
        a = idx
        while a > 0 and (text[a - 1].isalnum() or text[a - 1] in "_."):
            a -= 1
        b = idx
        while b < len(text) and (text[b].isalnum() or text[b] == "_"):
            b += 1
        expr = text[a:b].strip(".")
        return expr if expr and not expr[0].isdigit() else None

    def _hover_fire(self):
        prov = CodeEditor.hover_provider
        pt = getattr(self, "_hover_pt", None)
        if prov is None or pt is None:
            return
        expr = self.expression_at(pt)
        if not expr:
            return
        try:
            val = prov(expr)
        except Exception:
            val = None
        if val is not None:
            QToolTip.showText(self.mapToGlobal(pt), "%s = %s" % (expr, val), self)

    def breakpoint_lines(self):
        """Every line with a breakpoint: plain (red) or conditional / log (amber)."""
        mask = BREAK_MASK | BP_COND_MASK
        out, ln = [], self.SendScintilla(self.SCI_MARKERNEXT, 0, mask)
        while ln >= 0:
            out.append(ln)
            ln = self.SendScintilla(self.SCI_MARKERNEXT, ln + 1, mask)
        return out

    def _bp_mask(self, line):
        return self.SendScintilla(self.SCI_MARKERGET, line) & (BREAK_MASK | BP_COND_MASK)

    # ---- conditional / log breakpoints (3.59) ----
    def breakpoint_meta(self):
        """line -> {condition, logMessage} for the breakpoints that are still set."""
        live = set(self.breakpoint_lines())
        return {l: dict(m) for l, m in self._bp_meta.items() if l in live and m}

    def set_breakpoint_meta(self, line, condition="", log_message=""):
        """Attach a condition and/or a log message to the breakpoint on this line."""
        if not self._bp_mask(line):
            self.SendScintilla(self.SCI_MARKERADD, line, BREAK_MARK)
        m = {}
        if (condition or "").strip():
            m["condition"] = condition.strip()
        if (log_message or "").strip():
            m["logMessage"] = log_message.strip()
        if m:
            self._bp_meta[line] = m
        else:
            self._bp_meta.pop(line, None)
        self._mark_bp_cond(line)
        self._notify_bps()

    def _mark_bp_cond(self, line):
        """One dot per line: amber while it carries a condition or a log message."""
        if not self._bp_mask(line):
            return
        if self._bp_meta.get(line):
            self.SendScintilla(self.SCI_MARKERDELETE, line, BREAK_MARK)
            if not (self.SendScintilla(self.SCI_MARKERGET, line) & BP_COND_MASK):
                self.SendScintilla(self.SCI_MARKERADD, line, BP_COND_MARK)
        else:
            self.SendScintilla(self.SCI_MARKERDELETE, line, BP_COND_MARK)
            if not (self.SendScintilla(self.SCI_MARKERGET, line) & BREAK_MASK):
                self.SendScintilla(self.SCI_MARKERADD, line, BREAK_MARK)

    def edit_breakpoint(self, parent=None):
        """Shift+F9: condition / log message for the breakpoint on the cursor line."""
        from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                                     QLineEdit, QPushButton)
        from .i18n import T
        line = self.getCursorPosition()[0]
        cur = self._bp_meta.get(line, {})
        dlg = QDialog(parent or self)
        dlg.setWindowTitle(T("Breakpoint | نقطة توقف"))
        dlg.setMinimumWidth(460)
        v = QVBoxLayout(dlg)
        # Row 205: "Line %d" carried one language, so the breakpoint dialog said "Line 12"
        # in an Arabic session and could never follow a switch. Both sides of the pair
        # keep the %d, and the format runs on the side T() picked.
        _ln = T("Line %d | سطر %d") % (line + 1)
        v.addWidget(QLabel(_ln + "  ·  " + self.file_path.rsplit("/", 1)[-1]
                           if getattr(self, "file_path", None) else _ln))
        v.addWidget(QLabel(T("Condition: stop only when it is true (empty = always stop) | "
                             "الشرط: يتوقف فقط عندما يكون صحيحًا (فارغ = يتوقف دائمًا)")))
        cond = QLineEdit(cur.get("condition", ""))
        cond.setPlaceholderText(T("i == 3 | x > 10"))
        v.addWidget(cond)
        v.addWidget(QLabel(T("Log message: prints and keeps running, never stops (use {name} for a value) | "
                             "رسالة: تُطبع ويستمر البرنامج دون توقف (استخدم {name} لقيمة متغير)")))
        logm = QLineEdit(cur.get("logMessage", ""))
        logm.setPlaceholderText(T("i is {i}"))
        v.addWidget(logm)
        row = QHBoxLayout()
        ok = QPushButton(T("OK | موافق"))
        ok.setObjectName("accent")
        cancel = QPushButton(T("Cancel | إلغاء"))
        rm = QPushButton(T("Remove breakpoint | احذف نقطة التوقف"))
        row.addWidget(ok); row.addWidget(cancel); row.addStretch(1); row.addWidget(rm)
        v.addLayout(row)
        out = {"remove": False}
        ok.clicked.connect(dlg.accept)
        cancel.clicked.connect(dlg.reject)
        rm.clicked.connect(lambda: (out.__setitem__("remove", True), dlg.accept()))
        if dlg.exec_() != QDialog.Accepted:
            return False
        if out["remove"]:
            if self._bp_mask(line):
                self.toggle_breakpoint(line)
            else:
                self._bp_meta.pop(line, None)
                self._mark_bp_cond(line)
                self._notify_bps()
            return True
        self.set_breakpoint_meta(line, cond.text(), logm.text())
        return True

    def toggle_bookmark(self, line=None):
        if line is None:
            line = self.getCursorPosition()[0]
        if self.SendScintilla(self.SCI_MARKERGET, line) & BOOKMARK_MASK:
            self.SendScintilla(self.SCI_MARKERDELETE, line, BOOKMARK_MARK)
        else:
            self.SendScintilla(self.SCI_MARKERADD, line, BOOKMARK_MARK)

    def bookmark_lines(self):
        out = []
        ln = self.SendScintilla(self.SCI_MARKERNEXT, 0, BOOKMARK_MASK)
        while ln >= 0:
            out.append(ln)
            ln = self.SendScintilla(self.SCI_MARKERNEXT, ln + 1, BOOKMARK_MASK)
        return out

    def next_bookmark(self, backwards=False):
        cur = self.getCursorPosition()[0]
        if backwards:
            ln = self.SendScintilla(self.SCI_MARKERPREVIOUS, cur - 1, BOOKMARK_MASK)
            if ln < 0:
                ln = self.SendScintilla(self.SCI_MARKERPREVIOUS, self.lines(), BOOKMARK_MASK)
        else:
            ln = self.SendScintilla(self.SCI_MARKERNEXT, cur + 1, BOOKMARK_MASK)
            if ln < 0:
                ln = self.SendScintilla(self.SCI_MARKERNEXT, 0, BOOKMARK_MASK)
        if ln >= 0:
            self.SendScintilla(self.SCI_GOTOLINE, ln)
            self.setFocus()

    # ---------- line ops ----------
    def duplicate_line(self):
        self.SendScintilla(self.SCI_LINEDUPLICATE)

    def move_lines(self, down=True):
        self.SendScintilla(self.SCI_MOVESELECTEDLINESDOWN if down else self.SCI_MOVESELECTEDLINESUP)

    def convert_indentation(self, to_spaces=True, width=4):
        lines = (self.text() or "").split("\n")
        out = []
        for l in lines:
            lead = l[:len(l) - len(l.lstrip())]
            rest = l[len(lead):]
            if to_spaces:
                lead = lead.replace("\t", " " * width)
            else:
                lead = "\t" * (len(lead.replace("\t", " " * width)) // width)
            out.append(lead + rest)
        self.SendScintilla(self.SCI_BEGINUNDOACTION)
        self.setText("\n".join(out))
        self.SendScintilla(self.SCI_ENDUNDOACTION)

    def sort_selected_lines(self, dedupe=False):
        l1, _i1, l2, _i2 = self.getSelection()
        if l1 < 0:
            l1, l2 = 0, self.lines() - 1
        lines = [(self.text(l) or "").rstrip("\n") for l in range(l1, l2 + 1)]
        if len(lines) > 1 and lines[-1] == "":  # trailing pseudo-line from the final newline
            lines.pop()
            l2 -= 1
        lines.sort()
        if dedupe:
            seen = set()
            lines = [l for l in lines if not (l in seen or seen.add(l))]
        pos1 = self.SendScintilla(self.SCI_POSITIONFROMLINE, l1)
        pos2 = self.SendScintilla(self.SCI_POSITIONFROMLINE, l2) + len((self.text(l2) or "").rstrip("\n"))
        tail_nl = pos2 < self.length()  # swallow the trailing newline too when there is one
        if tail_nl:
            pos2 += 1
        payload = ("\n".join(lines) + ("\n" if tail_nl else "")).encode("utf-8")
        self.SendScintilla(self.SCI_BEGINUNDOACTION)
        self.SendScintilla(self.SCI_SETTARGETRANGE, pos1, pos2)
        self.SendScintilla(self.SCI_REPLACETARGET, len(payload), payload)
        self.SendScintilla(self.SCI_ENDUNDOACTION)

    def toggle_comment(self):
        cs = self.comment_string()
        if not cs:
            return
        l1, i1, l2, i2 = self.getSelection()
        if l1 < 0:
            l1 = l2 = self.getCursorPosition()[0]
        self.SendScintilla(self.SCI_BEGINUNDOACTION)
        try:
            lines = [self.text(l) or "" for l in range(l1, l2 + 1)]
            stripped = [l.lstrip() for l in lines if l.strip()]
            all_commented = bool(stripped) and all(l.startswith(cs) for l in stripped)
            for l in range(l1, l2 + 1):
                t = self.text(l) or ""
                if not t.strip():
                    continue
                indent = len(t) - len(t.lstrip())
                if all_commented:
                    col = t.index(cs, indent)
                    pos = self.SendScintilla(self.SCI_POSITIONFROMLINE, l) + col
                    # drop the marker and one following space if present
                    after = t[col + len(cs):col + len(cs) + 1]
                    n = len(cs) + (1 if after == " " else 0)
                    self.SendScintilla(self.SCI_DELETERANGE, pos, n)
                else:
                    pos = self.SendScintilla(self.SCI_POSITIONFROMLINE, l) + indent
                    self.SendScintilla(self.SCI_INSERTTEXT, pos, (cs + " ").encode())
        finally:
            self.SendScintilla(self.SCI_ENDUNDOACTION)

    def move_line(self, down):
        line, idx = self.getCursorPosition()
        last = self.lines() - 1
        # strip trailing newline-only last line from navigation
        if down and (line >= last or (line == last - 1 and not self.text(last).strip())):
            return
        if not down and line == 0:
            return
        self.SendScintilla(self.SCI_BEGINUNDOACTION)
        if down:
            self.SendScintilla(self.SCI_GOTOLINE, line + 1)
            self.SendScintilla(self.SCI_LINETRANSPOSE)
            self.SendScintilla(self.SCI_GOTOLINE, line + 1)
        else:
            self.SendScintilla(self.SCI_GOTOLINE, line)
            self.SendScintilla(self.SCI_LINETRANSPOSE)
            self.SendScintilla(self.SCI_GOTOLINE, line - 1)
        self.SendScintilla(self.SCI_ENDUNDOACTION)
        nl, _ = self.getCursorPosition()
        pos = self.SendScintilla(self.SCI_POSITIONFROMLINE, nl) + idx
        self.SendScintilla(self.SCI_GOTOPOS, pos)

    def delete_line(self):
        self.SendScintilla(self.SCI_LINEDELETE)

    def duplicate_line(self):
        self.SendScintilla(self.SCI_LINEDUPLICATE)

    def select_next_occurrence(self):
        sel = self.selectedText()
        pos = self._caret_byte()
        if not sel:
            start = self.SendScintilla(self.SCI_WORDSTARTPOSITION, pos, True)
            end = self.SendScintilla(self.SCI_WORDENDPOSITION, pos, True)
            if end > start:
                self.SendScintilla(self.SCI_SETSEL, start, end)
            return
        data = sel.encode("utf-8")
        doc_len = int(self.SendScintilla(self.SCI_GETLENGTH))
        n_sel = int(self.SendScintilla(self.SCI_GETSELECTIONS))
        if n_sel <= 1:
            search_from = pos
        else:
            # search past the END of the last selection, not its caret (the
            # caret sits at the start, so the same occurrence was re-added)
            last = n_sel - 1
            search_from = max(int(self.SendScintilla(self.SCI_GETSELECTIONNCARET, last)),
                              int(self.SendScintilla(self.SCI_GETSELECTIONNANCHOR, last)))
        for span in ((search_from, doc_len), (0, search_from)):
            self.SendScintilla(self.SCI_SETTARGETSTART, span[0])
            self.SendScintilla(self.SCI_SETTARGETEND, span[1])
            self.SendScintilla(self.SCI_SETSEARCHFLAGS, 0)
            found = int(self.SendScintilla(self.SCI_SEARCHINTARGET, len(data), data))
            if found >= 0 and (n_sel > 1 or found != pos - len(data)):
                if n_sel <= 1:
                    self.SendScintilla(self.SCI_ADDSELECTION, found, found + len(data))
                else:
                    self.SendScintilla(self.SCI_ADDSELECTION, found, found + len(data))
                return
        self.SendScintilla(self.SCI_SETEMPTYSELECTION, pos)

    def select_all_occurrences(self):
        """3.51: every occurrence of the selection (or word at caret) becomes a
        cursor. Returns the number of cursors after the command."""
        sel = self.selectedText()
        if not sel:
            self.select_next_occurrence()  # selects the word at the caret first
            sel = self.selectedText()
        if not sel:
            return int(self.SendScintilla(self.SCI_GETSELECTIONS))
        data = sel.encode("utf-8")
        doc_len = int(self.SendScintilla(self.SCI_GETLENGTH))
        main_start = int(self.SendScintilla(self.SCI_GETSELECTIONSTART))
        pos = 0
        while pos <= doc_len - len(data):
            self.SendScintilla(self.SCI_SETTARGETSTART, pos)
            self.SendScintilla(self.SCI_SETTARGETEND, doc_len)
            self.SendScintilla(self.SCI_SETSEARCHFLAGS, 0)
            found = int(self.SendScintilla(self.SCI_SEARCHINTARGET, len(data), data))
            if found < 0:
                break
            if found != main_start:
                self.SendScintilla(self.SCI_ADDSELECTION, found, found + len(data))
            pos = found + max(1, len(data))
        return int(self.SendScintilla(self.SCI_GETSELECTIONS))

    # ---------------- folding / navigation (3.53) ----------------
    def fold_toggle_current(self):
        """Fold/unfold the block containing the caret."""
        line, _idx = self.getCursorPosition()
        parent = int(self.SendScintilla(self.SCI_GETFOLDPARENT, line))
        target = parent if parent >= 0 else line
        self.SendScintilla(self.SCI_FOLDLINE, target, 2)  # SC_FOLDACTION_TOGGLE

    def fold_all(self):
        self.SendScintilla(self.SCI_FOLDALL, 0)  # SC_FOLDACTION_CONTRACT

    def unfold_all(self):
        self.SendScintilla(self.SCI_FOLDALL, 1)  # SC_FOLDACTION_EXPAND

    def goto_bracket(self):
        """Jump to the matching bracket (VS Code Ctrl+Shift+backslash)."""
        pos = self._caret_byte()
        for p in (pos - 1, pos):
            if p < 0:
                continue
            m = int(self.SendScintilla(self.SCI_BRACEMATCH, p, 0))
            if m >= 0:
                self.SendScintilla(self.SCI_GOTOPOS, m + 1)
                return True
        return False

    def toggle_wrap(self):
        on = self.wrapMode() == QsciScintilla.WrapNone
        self.setWrapMode(QsciScintilla.WrapWord if on else QsciScintilla.WrapNone)
        return on

    # ---------------- keys ----------------
    def keyPressEvent(self, ev: QKeyEvent):
        key = ev.key()
        mods = ev.modifiers()

        # typing while a ghost is showing: drop the ghost first so the
        # typed char never interleaves with it
        if (self._ghost_pos is not None and ev.text()
                and not (mods & (Qt.ControlModifier | Qt.AltModifier))):
            if not (key == Qt.Key_Tab):
                self._guard = True
                try:
                    self._clear_ghost()
                finally:
                    self._guard = False
        if key == Qt.Key_Tab and not (mods & (Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier)):
            # 1) dropdown visible -> accept selection
            if self._popup.isVisible():
                ps = getattr(self, "_path_suggs", [])
                if self._path_mode and len(ps) > 1:
                    # shell-style: complete what every match shares first; then pick from the list
                    import os as _os
                    cp = _os.path.commonprefix([s.insert for s in ps])
                    if cp:
                        self._guard = True
                        try:
                            self._clear_ghost()
                            pos = self._caret_byte()
                            data = cp.encode("utf-8")
                            self.SendScintilla(self.SCI_INSERTTEXT, pos, data)
                            self.SendScintilla(self.SCI_GOTOPOS, pos + len(data))
                        finally:
                            self._guard = False
                        QTimer.singleShot(0, self._retrigger)
                        return
                self._popup.accept_current()
                return
            # 2) ghost visible -> complete it (no tab space)
            if self._ghost_pos is not None:
                self.commit_ghost()
                return
            # 3) Emmet-style expansion in markup langs (div.x>ul>li*3)
            if self.lang in self.TAG_CLOSE_LANGS and self._emmet_expand():
                self._after_edit()
                return
            # 4) no suggestions -> normal tab
            super().keyPressEvent(ev)
            return
        if self._popup.isVisible():
            if key == Qt.Key_Down:
                self._popup.move_selection(1); return
            if key == Qt.Key_Up:
                self._popup.move_selection(-1); return
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._popup.accept_current(); return
            if key == Qt.Key_Escape:
                self._popup.hide_popup(); return
            if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End,
                       Qt.Key_PageUp, Qt.Key_PageDown):
                self._popup.hide_popup()
        # VS Code-style editing keys
        if mods & Qt.AltModifier and not (mods & Qt.ControlModifier):
            if key == Qt.Key_Up:
                self.move_line(down=False); return
            if key == Qt.Key_Down:
                self.move_line(down=True); return
        if mods & Qt.ControlModifier and mods & Qt.ShiftModifier:
            if key == Qt.Key_K:
                self.delete_line(); return
            if key == Qt.Key_D:
                self.duplicate_line(); return
        if mods & Qt.ControlModifier and not (mods & (Qt.AltModifier | Qt.ShiftModifier)):
            if key == Qt.Key_Slash:
                self.toggle_comment(); return
            if key == Qt.Key_D:
                self.select_next_occurrence(); return
        if mods & Qt.AltModifier and mods & Qt.ShiftModifier and key == Qt.Key_Down:
            self.duplicate_line(); return
        # auto-pairs / overtype / pair delete (plain typing only)
        if not (mods & (Qt.ControlModifier | Qt.AltModifier)):
            txt = ev.text()
            if txt and len(txt) == 1 and (txt in self.PAIRS or txt in self.CLOSERS):
                self._guard = True
                try:
                    self._clear_ghost()
                finally:
                    self._guard = False
                if self.auto_pair(txt):
                    self._after_edit()
                    return
            if key == Qt.Key_Backspace and self.backspace_pair():
                self._after_edit()
                return
        super().keyPressEvent(ev)

    def wheelEvent(self, ev):
        if ev.modifiers() & Qt.ControlModifier:
            z = int(self.SendScintilla(self.SCI_GETZOOM)) + (1 if ev.angleDelta().y() > 0 else -1)
            self.SendScintilla(self.SCI_SETZOOM, max(-8, min(20, z)))
            ev.accept()
            return
        super().wheelEvent(ev)

    def focusOutEvent(self, ev):
        self._popup.hide_popup()
        self._guard = True
        try:
            self._clear_ghost()
        finally:
            self._guard = False
        super().focusOutEvent(ev)
