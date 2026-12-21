"""Terminal emulator widget: a real xterm-style screen (pyte, vendored) painted
with Qt. Handles colours (16/256/truecolor), the alternate screen (vim, less,
htop), application cursor keys, bracketed paste, scrollback, selection,
copy/paste, clickable links and resize. Theme colours come from theme.py."""
import copy
import unicodedata
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_vendor"))
import pyte  # noqa: E402  (vendored, MIT)
from wcwidth import wcwidth  # noqa: E402  (pyte's own dependency)

from PyQt5.QtCore import Qt, QRect, QTimer, QEvent, QUrl, QPointF, pyqtSignal
from PyQt5.QtGui import (QColor, QFont, QFontMetrics, QPainter, QGuiApplication, QDesktopServices,
                         QTextLayout, QTextOption)
from PyQt5.QtWidgets import QWidget, QMenu, QApplication

from .theme import THEMES, DEFAULT_THEME, is_dark, ansi16
from .i18n import T

URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")

DARK_ANSI = ["#5B6577", "#E06C75", "#7EC699", "#E5C07B", "#61AFEF", "#C678DD", "#56B6C2", "#ABB2BF",
             "#5C6370", "#F48A93", "#9AE6B4", "#F2D49B", "#8FB8FF", "#D8A0E8", "#8FE8E0", "#FFFFFF"]
# zeroshell key protocol (CSI-u): select-all on the command line, and copy when
# the widget itself has no selection (zeroshell then copies via OSC 52).
ZS_SELECT_ALL = b"\x1b[97;6u"
ZS_COPY = b"\x1b[99;6u"

LIGHT_ANSI = ["#2B2B2B", "#B3261E", "#1B7F3B", "#8A6100", "#1F5FBF", "#8E3FB0", "#0F7C86", "#5A5A5A",
              "#6B6B6B", "#D13B32", "#2E9E52", "#A97800", "#3D7BE0", "#A95CC9", "#1F9AA6", "#111111"]
NAMES = ["black", "red", "green", "brown", "blue", "magenta", "cyan", "white"]


def mono_font(size=10):
    """First real fixed-pitch family available; never a proportional fallback."""
    from PyQt5.QtGui import QFontDatabase
    db = QFontDatabase()
    fams = set(db.families())
    for name in ("JetBrains Mono", "DejaVu Sans Mono", "Liberation Mono", "Ubuntu Mono", "Noto Sans Mono",
                 "Cascadia Mono", "Fira Mono", "Source Code Pro", "Hack", "Courier New", "FreeMono", "Monospace"):
        if name in fams and db.isFixedPitch(name):
            f = QFont(name)
            break
    else:
        f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    f.setStyleHint(QFont.Monospace)
    f.setFixedPitch(True)
    f.setPointSize(size)
    return f


_DECCKM = 1 << 5  # application cursor keys (private mode 1)


class _WrapRow(pyte.screens.StaticDefaultDict):
    """One screen row that remembers whether its text runs on into the next row.

    pyte clips columns on resize and keeps no record of where a wrap happened, so
    "this row is full" was the only hint available and a line that is exactly the
    width of the tab, followed by a real newline, was mistaken for a wrapped one and
    joined to the next line. The flag is set where the wrap actually happens (in
    draw, below) and travels with the row object into the scrollback.
    """
    wrapped = False


class EmuScreen(pyte.HistoryScreen):
    """pyte screen plus what xterm programs need: alternate screen, bracketed paste."""

    def __init__(self, cols, lines, history=5000):
        super().__init__(cols, lines, history=history, ratio=0.5)
        self._rows()
        self.alt = False
        self.bracketed = False
        self._saved = None

    def _rows(self):
        """Every row this screen hands out is a _WrapRow, including the ones pyte
        creates on demand when a line is erased or the screen scrolls."""
        from collections import defaultdict
        self.buffer = defaultdict(lambda: _WrapRow(self.default_char))

    def reset(self):
        super().reset()
        self._rows()

    # 22 Dec 00:27: pyte's Screen.draw ends its loop at a zero-width character that is not
    # combining ("else: break  # Unprintable character or doesn't advance the cursor"), so
    # everything after the first mark in that call is lost. Measured: "setopt  \u2068<arabic>"
    # drew 6 cells of 24 and the Arabic never reached the screen, and zeroshell's Arabic help
    # carries 29 FSI/PDI pairs in `help setopt` alone. These marks say nothing to this
    # renderer - the row's direction is decided from its first strong character - so dropping
    # them loses no information; a bidi terminal (Vte) still gets them from the shell itself.
    _BIDI_MARKS = dict.fromkeys(map(ord, "\u200e\u200f\u2061\u2062\u2063\u2064"
                                           "\u2066\u2067\u2068\u2069"))

    def _pieces(self, data):
        """The printable runs of one draw() call, with the marks taken out between them.

        The bidi marks are dropped; any other zero-width character is kept on the cell
        before it (a ZWNJ inside a word) so it neither cuts the row nor leaves the text.
        The runs are yielded separately because pyte writes each one where the cursor is:
        batching them would redraw the cell a mark had just been attached to.
        """
        data = data.translate(self._BIDI_MARKS)
        buf = []
        for ch in data:
            if wcwidth(ch) == 0 and not unicodedata.combining(ch):
                if buf:
                    yield "".join(buf)
                    buf = []
                y, x = self.cursor.y, self.cursor.x - 1
                if x >= 0:
                    cell = self.buffer[y][x]
                    self.buffer[y][x] = cell._replace(data=cell.data + ch)
                continue
            buf.append(ch)
        if buf:
            yield "".join(buf)

    def draw(self, data):
        """pyte's draw, plus one fact it throws away: which rows it wrapped.

        Inside a single draw() call the cursor can only move down by wrapping - a
        real newline arrives as linefeed() from the stream, not here - so the rows
        the cursor walked over are exactly the rows whose text continues on the next
        one. A scroll moves the row objects, not their identity, so they are marked
        by object and the mark survives into the scrollback.
        """
        y0 = self.cursor.y
        h0 = len(self.history.top)
        before = [self.buffer[y] for y in range(self.lines)]
        drew = False
        for piece in self._pieces(data):   # lazily: a mark is placed after its own text
            super().draw(piece)
            drew = True
        if not drew:
            return
        moved = (self.cursor.y - y0) + (len(self.history.top) - h0)
        for row in before[y0:y0 + max(0, moved)]:
            row.wrapped = True

    def set_mode(self, *modes, **kw):
        if kw.get("private"):
            for m in modes:
                if m in (47, 1047, 1049):
                    self._enter_alt()
                elif m == 2004:
                    self.bracketed = True
        super().set_mode(*modes, **kw)

    def reset_mode(self, *modes, **kw):
        if kw.get("private"):
            for m in modes:
                if m in (47, 1047, 1049):
                    self._leave_alt()
                elif m == 2004:
                    self.bracketed = False
        super().reset_mode(*modes, **kw)

    def _enter_alt(self):
        if self.alt:
            return
        self.alt = True
        self._saved = (copy.deepcopy(dict(self.buffer)), copy.copy(self.cursor), len(self.history.top))
        self.cursor.x = self.cursor.y = 0
        self.erase_in_display(2)

    # ----- resize with reflow (3.92.9, row 249) -----
    # pyte's own resize clips columns at the right: narrow the window and the tail
    # of every long line is gone for good. Real terminals (xterm has this off by
    # default, GNOME Terminal and Windows Terminal have it on) re-wrap the text
    # instead. A row is treated as continuing onto the next one when its last
    # cell is occupied - that is what a wrap leaves behind - so a wrapped line
    # is rejoined and cut again at the new width.
    def resize(self, lines=None, columns=None):
        lines = lines or self.lines
        columns = columns or self.columns
        if lines == self.lines and columns == self.columns:
            return
        if self.alt or columns == self.columns:
            super().resize(lines, columns)
            return
        self._reflow(lines, columns)

    def _reflow(self, lines, columns):
        old_cols, old_lines = self.columns, self.lines
        src = list(self.history.top)
        base = len(src)
        src += [self.buffer[y] for y in range(old_lines)]

        logical = []          # list of cell-lists, one per real line
        where = {}            # source row index -> (logical index, offset)
        cur = []
        for i, row in enumerate(src):
            where[i] = (len(logical), len(cur))
            for x in sorted(row):
                if x < old_cols:
                    cur.append(row[x])
            last = row.get(old_cols - 1)
            wrapped = (i + 1 < len(src) and getattr(row, "wrapped", False)
                       and last is not None and last.data not in ("", " "))
            if not wrapped:
                logical.append(cur)
                cur = []
        if cur:
            logical.append(cur)

        def blank():
            return _WrapRow(self.default_char)

        def chunks(cells):
            out = []
            n = len(cells)
            start = 0
            while start < n:
                end = min(start + columns, n)
                # never split a wide character from its stub
                if end < n and cells[end].data == "" and end - start > 1:
                    end -= 1
                row = blank()
                for x in range(end - start):
                    row[x] = cells[start + x]
                out.append(row)
                start = end
            return out or [blank()]

        new_rows = []
        starts = []           # first row index of each logical line
        for cells in logical:
            starts.append(len(new_rows))
            parts = chunks(cells)
            for k, row in enumerate(parts):
                row.wrapped = k < len(parts) - 1      # every chunk but the last runs on
                new_rows.append(row)

        # cursor: same logical line, same offset, re-wrapped
        li, off = where.get(base + self.cursor.y, (len(logical) - 1, 0))
        li = min(li, max(0, len(logical) - 1))
        pos = off + max(0, min(self.cursor.x, old_cols))
        cy = starts[li] + pos // columns if starts else 0
        cx = pos % columns

        self.buffer.clear()
        self.history.top.clear()
        keep = new_rows[-lines:] if len(new_rows) > lines else new_rows
        for r in new_rows[:-lines] if len(new_rows) > lines else []:
            self.history.top.append(r)
        for y, r in enumerate(keep):
            self.buffer[y] = r
        self.lines, self.columns = lines, columns
        self.set_margins()
        self.cursor.y = max(0, min(cy - (len(new_rows) - len(keep)), lines - 1))
        self.cursor.x = max(0, min(cx, columns))
        self.dirty.update(range(lines))

    def _leave_alt(self):
        if not self.alt:
            return
        self.alt = False
        buf, cur, hlen = self._saved or ({}, None, len(self.history.top))
        self._saved = None
        self.buffer.clear()
        self.buffer.update(buf)
        if cur is not None:
            self.cursor.x, self.cursor.y = cur.x, cur.y
        while len(self.history.top) > hlen:
            self.history.top.pop()
        self.dirty.update(range(self.lines))


class EmulatorView(QWidget):
    send = pyqtSignal(bytes)          # bytes to write to the PTY
    resized = pyqtSignal(int, int)    # cols, rows
    zoom_request = pyqtSignal(int)
    metrics_changed = pyqtSignal(int, int)   # cw, ch - the cell changed, so any height asked of
                                             # the layout from the old cell has to be asked again

    def __init__(self, parent=None):
        self._font_cache = {}
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMouseTracking(True)
        self.setCursor(Qt.IBeamCursor)
        self._font = mono_font(10)
        self._metrics()
        self.cols, self.rows = 80, 24
        self._fitted = False   # True once the widget has computed its own size at least once
        self.screen = EmuScreen(self.cols, self.rows)
        self.screen.write_process_input = lambda d: self.send.emit(d.encode("utf-8", "ignore"))
        self.stream = pyte.ByteStream(self.screen)
        self.scroll = 0               # lines scrolled back from the bottom
        self.sel = None               # ((row, col), (row, col)) absolute rows
        self._anchor = None
        self._pending = False
        # 3.92.x: a terminal that stops painting while output keeps arriving is the
        # "terminal hangs" report. Keep a record, so a hang on the user's machine leaves
        # a log line instead of a description.
        self._last_paint = time.time()
        self._feed_since_paint = 0
        self._paint_count = 0
        self._watch = QTimer(self)
        self._watch.timeout.connect(self._watchdog)
        self._watch.start(4000)
        self.set_colors(DEFAULT_THEME)

    # ----- look -----
    def _metrics(self):
        fm = QFontMetrics(self._font)
        old = (getattr(self, "cw", None), getattr(self, "ch", None))
        self.cw = max(1, fm.horizontalAdvance("M"))
        self.ch = max(1, fm.height())
        self.asc = fm.ascent()
        if old != (None, None) and old != (self.cw, self.ch):
            self.metrics_changed.emit(self.cw, self.ch)

    def setFont(self, f):
        self._font = f
        self._font_cache = {}   # 3.56: cached bold/italic copies kept the OLD size, so zoom only changed spacing
        super().setFont(f)
        self._metrics()
        self._fit()
        self.update()

    def set_colors(self, theme=DEFAULT_THEME):
        c = THEMES.get(theme, THEMES[DEFAULT_THEME])
        self.bg = QColor(c["term_bg"])
        self.fg = QColor(c["term_fg"])
        self.palette16 = [QColor(x) for x in ansi16(theme)]
        self.sel_color = QColor(c.get("accent", "#6699ff"))
        self.sel_color.setAlpha(110)
        self.update()

    def _color(self, name, default):
        if name == "default":
            return default
        if name in NAMES:
            return self.palette16[NAMES.index(name)]
        if name.startswith("bright") and name[6:] in NAMES:
            return self.palette16[8 + NAMES.index(name[6:])]
        if len(name) == 6:
            try:
                return QColor("#" + name)
            except Exception:
                pass
        return default

    # ----- data in -----
    def feed_bytes(self, data):
        self._feed_since_paint += len(data)
        self.stream.feed(data)
        if self.scroll and not self.screen.alt:
            pass
        else:
            self.scroll = 0
        self._schedule()

    def feed_text(self, text):
        self.feed_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8", "replace"))

    def clear(self):
        self.screen.reset()

    def _watchdog(self):
        """Log a paint stall: output is arriving but nothing has been drawn for seconds."""
        try:
            gap = time.time() - self._last_paint
            if self._feed_since_paint <= 0 or gap <= 4.0:
                return
            d = os.path.join(os.path.expanduser("~"), ".cache", "zcode")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "terminal-watch.log"), "a") as fh:
                fh.write("%s no paint for %.1fs while %d bytes arrived (paints=%d)\n"
                         % (time.strftime("%Y-%m-%d %H:%M:%S"), gap,
                            self._feed_since_paint, self._paint_count))
            self._feed_since_paint = 0
        except Exception:
            pass
        self.screen.history.top.clear()
        self.screen.history.bottom.clear()
        self.scroll = 0
        self.sel = None
        self.update()

    def _schedule(self):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(12, self._flush)

    def _flush(self):
        self._pending = False
        self.screen.dirty.clear()
        self.update()

    # ----- geometry -----
    def _fit(self):
        self._fitted = True
        # Row 344: the pane is no longer taller than the dock that shows it (the dock minimum
        # includes its frame now), so the widget's own height is what is on screen. Measuring
        # visibleRegion() instead was wrong: mid-layout it can be a fraction of the pane, and the
        # pty was told 5 rows on a 9-row pane - zeroshell then printed "Window too small" and the
        # debugger tab never got a prompt (row 347).
        cols = max(20, self.width() // self.cw)
        rows = max(3, self.height() // self.ch)
        if (cols, rows) != (self.cols, self.rows):
            self.cols, self.rows = cols, rows
            self.screen.resize(rows, cols)
            self.resized.emit(cols, rows)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._fit()

    def viewport(self):
        return self

    def sizeHint(self):
        from PyQt5.QtCore import QSize
        return QSize(self.cw * 80, self.ch * 24)

    def minimumSizeHint(self):
        from PyQt5.QtCore import QSize
        return QSize(self.cw * 20, self.ch * 3)

    # ----- lines -----
    def _hist(self):
        return self.screen.history.top

    def _total(self):
        return len(self._hist()) + self.rows

    def _line(self, absrow):
        h = self._hist()
        if absrow < len(h):
            return h[absrow]
        return self.screen.buffer[absrow - len(h)]

    def _text_of(self, absrow):
        ln = self._line(absrow)
        return "".join((ln[x].data or " ") if x in ln else " " for x in range(self.cols)).rstrip()

    def toPlainText(self):
        return "\n".join(self._text_of(r) for r in range(self._total())).rstrip("\n")

    def _top_row(self):
        return max(0, self._total() - self.rows - self.scroll)

    def _draw_rtl(self, p, text, x, y, width, fg, key):
        """One right-to-left segment drawn into the cells it occupies. Qt shapes and
        reorders it, so Arabic joins and a wrapped line starts at the right edge."""
        f = self._font_for(*key)
        p.setFont(f)
        p.setPen(fg)
        lay = QTextLayout(text, f)
        opt = QTextOption()
        opt.setTextDirection(Qt.RightToLeft)
        opt.setAlignment(Qt.AlignRight)
        lay.setTextOption(opt)
        lay.beginLayout()
        line = lay.createLine()
        if line is not None:
            line.setLineWidth(width)
        lay.endLayout()
        if line is not None:
            line.draw(p, QPointF(x, y + self.asc - line.ascent()))

    def _font_for(self, bold, ital, und, strike):
        key = (bool(bold), bool(ital), bool(und), bool(strike))
        f = self._font_cache.get(key)
        if f is None:
            f = QFont(self._font)
            f.setBold(key[0]); f.setItalic(key[1])
            f.setUnderline(key[2]); f.setStrikeOut(key[3])
            self._font_cache[key] = f
        return f

    # ----- painting -----
    def paintEvent(self, ev):
        # batched renderer: consecutive same-style ASCII cells are drawn as ONE
        # drawText run. Per-cell painting (~10k drawText on a big terminal) is
        # what made typing feel like the whole IDE froze.
        self._paint_count += 1
        self._last_paint = time.time()
        self._feed_since_paint = 0
        p = QPainter(self)
        p.setFont(self._font)
        p.fillRect(self.rect(), self.bg)
        top = self._top_row()
        h = self._hist()
        sel = self._norm_sel()
        cur = self.screen.cursor
        cur_abs = len(h) + cur.y
        has_focus = self.hasFocus()
        for r in range(self.rows):
            absrow = top + r
            if absrow >= self._total():
                break
            ln = self._line(absrow)
            y = r * self.ch
            # 3.92.0: a row whose first strong character is Arabic is a right-to-left
            # paragraph: the whole row is laid out RTL, so the cell a character sits in is
            # mirrored. Decide that before the cells are resolved, because the cursor block
            # has to be painted at the mirrored cell too, or the caret sits at the far left
            # of the row while the text it belongs to ends at the right margin.
            _first = ""
            for _x in range(self.cols):
                _d = ln[_x].data if _x in ln else ""
                if _d and _d.strip():
                    _first = _d
                    break
            _rtl = bool(_first) and any("\u0590" <= c <= "\u08ff" or "\ufb50" <= c <= "\ufdff"
                                        or "\ufe70" <= c <= "\ufeff" for c in _first)
            cur_paint = (self.cols - 1 - cur.x) if _rtl else cur.x
            # resolve the row once: (data, fg, bg, stylekey, is_cur) per cell
            datas, fgs, bgs, keys, curs = [], [], [], [], []
            for x in range(self.cols):
                chd = ln[x] if x in ln else None
                data = chd.data if chd is not None else " "
                if not data:
                    data = " "
                fg = self._color(chd.fg, self.fg) if chd is not None else self.fg
                bg = self._color(chd.bg, self.bg) if chd is not None else self.bg
                if chd is not None and chd.reverse:
                    fg, bg = bg, fg
                if chd is not None and chd.bold and chd.fg in NAMES:
                    fg = self.palette16[8 + NAMES.index(chd.fg)]
                is_cur = (absrow == cur_abs and x == cur_paint and not cur.hidden and self.scroll == 0)
                if is_cur and has_focus:
                    fg, bg = self.bg, self.fg
                datas.append(data)
                fgs.append(fg)
                bgs.append(bg)
                keys.append((chd.bold, chd.italics, chd.underscore, chd.strikethrough)
                            if chd is not None else (False, False, False, False))
                curs.append(is_cur)
            # pass 1: background runs (same bg) + cursor outline
            x = 0
            while x < self.cols:
                bg = bgs[x]
                if bg == self.bg and not curs[x]:
                    x += 1
                    continue
                x0 = x
                while x < self.cols and bgs[x] == bg and (bg != self.bg or curs[x]):
                    x += 1
                p.fillRect(x0 * self.cw, y, (x - x0) * self.cw, self.ch, bg)
            for x in range(self.cols):
                if curs[x] and not has_focus:
                    p.setPen(self.fg)
                    p.drawRect(x * self.cw, y, self.cw - 1, self.ch - 1)
            # 3.92.0: a row whose first strong character is Arabic is a right-to-left
            # paragraph: lay the whole row out RTL so the run ends at the right margin and a
            # wrapped continuation starts from the right edge. LTR rows keep the cell grid.
            # (_rtl was decided above, before the cursor cell was placed.)
            if _rtl:
                _txt = "".join(datas).rstrip()
                if _txt:
                    self._draw_rtl(p, _txt, 0, y, self.cols * self.cw, fgs[0], keys[0])
            # pass 2: text runs (same fg + same style, ASCII batchable)
            x = self.cols if _rtl else 0
            while x < self.cols:
                data, fg, key = datas[x], fgs[x], keys[x]
                if data == " " and not key[2]:
                    x += 1
                    continue
                # batch the run of same-style ASCII cells into one drawText
                x0 = x
                run = []
                while x < self.cols and fgs[x] == fg and keys[x] == key:
                    d = datas[x]
                    if (d == " " and run) or any(ord(c) >= 128 for c in d):
                        break
                    run.append(d)
                    x += 1
                if run:
                    p.setFont(self._font_for(*key))
                    p.setPen(fg)
                    p.drawText(x0 * self.cw, y + self.asc, "".join(run))
                else:
                    p.setFont(self._font_for(*key))
                    p.setPen(fg)
                    if data != " ":
                        if any(ord(c) >= 128 for c in data):
                            # 3.92.0: Arabic was drawn one glyph per cell, so it never joined
                            # or reordered. Take the whole non-ASCII segment and let Qt lay it
                            # out right-to-left inside the cells it occupies.
                            seg = [data]
                            x1 = x + 1
                            while (x1 < self.cols and fgs[x1] == fg and keys[x1] == key
                                   and any(ord(c) >= 128 for c in datas[x1])):
                                seg.append(datas[x1])
                                x1 += 1
                            self._draw_rtl(p, "".join(seg), x * self.cw, y,
                                           (x1 - x) * self.cw, fg, key)
                            x = x1
                            continue
                        p.drawText(x * self.cw, y + self.asc, data)
                    elif key[2]:
                        p.drawLine(x * self.cw, y + self.ch - 2, (x + 1) * self.cw, y + self.ch - 2)
                    x += 1
            # pass 3: selection overlay runs
            if sel:
                x = 0
                while x < self.cols:
                    if not self._in_sel(sel, absrow, x):
                        x += 1
                        continue
                    x0 = x
                    while x < self.cols and self._in_sel(sel, absrow, x):
                        x += 1
                    p.fillRect(x0 * self.cw, y, (x - x0) * self.cw, self.ch, self.sel_color)
        p.end()

    # ----- selection -----
    def _norm_sel(self):
        if not self.sel:
            return None
        a, b = self.sel
        return (a, b) if a <= b else (b, a)

    @staticmethod
    def _in_sel(sel, row, col):
        return sel[0] <= (row, col) <= sel[1]

    def _cell(self, pos):
        col = min(self.cols - 1, max(0, pos.x() // self.cw))
        row = self._top_row() + min(self.rows - 1, max(0, pos.y() // self.ch))
        return (row, col)

    def selected_text(self):
        s = self._norm_sel()
        if not s:
            return ""
        (r0, c0), (r1, c1) = s
        out = []
        for r in range(r0, r1 + 1):
            t = self._text_of(r)
            a = c0 if r == r0 else 0
            b = c1 + 1 if r == r1 else len(t) + 1
            out.append(t[a:b].rstrip() if r != r1 else t[a:b])
        return "\n".join(out)

    def copy(self):
        t = self.selected_text()
        if t:
            QApplication.clipboard().setText(t)

    def paste(self):
        t = QApplication.clipboard().text()
        self._paste_text(t)

    def _paste_text(self, t):
        if not t:
            return
        data = t.replace("\r\n", "\n").replace("\n", "\r").encode("utf-8", "ignore")
        if self.screen.bracketed:
            data = b"\x1b[200~" + data + b"\x1b[201~"
        self.send.emit(data)

    def select_all(self):
        self.sel = ((0, 0), (self._total() - 1, self.cols - 1))
        self.update()

    def _url_at(self, cell):
        t = self._text_of(cell[0])
        for m in URL_RE.finditer(t):
            if m.start() <= cell[1] < m.end():
                return m.group(0).rstrip(".,;:")
        return None

    def mousePressEvent(self, ev):
        self.setFocus()
        cell = self._cell(ev.pos())
        if ev.button() == Qt.LeftButton:
            if ev.modifiers() & Qt.ControlModifier:
                u = self._url_at(cell)
                if u:
                    QDesktopServices.openUrl(QUrl(u))
                    return
            self._anchor = cell
            self.sel = None
            self.update()
        elif ev.button() == Qt.MiddleButton:
            cb = QApplication.clipboard()
            self._paste_text(cb.text(cb.Selection) or cb.text())
        elif ev.button() == Qt.RightButton:
            self._menu(ev.globalPos())

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.LeftButton and self._anchor is not None:
            self.sel = (self._anchor, self._cell(ev.pos()))
            self.update()
        elif ev.modifiers() & Qt.ControlModifier:
            self.setCursor(Qt.PointingHandCursor if self._url_at(self._cell(ev.pos())) else Qt.IBeamCursor)
        else:
            self.setCursor(Qt.IBeamCursor)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.sel:
            cb = QApplication.clipboard()
            t = self.selected_text()
            if t and cb.supportsSelection():
                cb.setText(t, cb.Selection)

    def mouseDoubleClickEvent(self, ev):
        r, c = self._cell(ev.pos())
        t = self._text_of(r)
        if c >= len(t) or t[c].isspace():
            return
        a = c
        while a > 0 and not t[a - 1].isspace():
            a -= 1
        b = c
        while b + 1 < len(t) and not t[b + 1].isspace():
            b += 1
        self.sel = ((r, a), (r, b))
        self.update()

    def _menu(self, gpos):
        self._build_menu().exec_(gpos)

    def _build_menu(self):
        """Row 162: built here, shown by _menu, and every action carries its own callback, so a
        rig can press it instead of waiting for exec_ to come back with a choice."""
        m = QMenu(self)
        a_copy = m.addAction(T("Copy | نسخ"), self.copy)
        a_copy.setData("copy")
        a_copy.setEnabled(bool(self.selected_text()))
        m.addAction(T("Paste | لصق"), self.paste).setData("paste")
        m.addAction(T("Select all | تحديد الكل"), self.select_all).setData("all")
        m.addSeparator()
        m.addAction(T("Clear | مسح"), lambda: self.send.emit(b"\x0c")).setData("clear")
        return m

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y()
        if ev.modifiers() & Qt.ControlModifier:
            self.zoom_request.emit(1 if dy > 0 else -1)
            ev.accept()
            return
        steps = max(1, abs(dy) // 40)
        if self.screen.alt:
            self.send.emit((b"\x1b[A" if dy > 0 else b"\x1b[B") * steps)
        else:
            self.scroll = min(len(self._hist()), max(0, self.scroll + (3 * steps if dy > 0 else -3 * steps)))
            self.update()
        ev.accept()

    # ----- keyboard -----
    def focusNextPrevChild(self, nxt):
        return False

    def event(self, ev):
        if ev.type() == QEvent.ShortcutOverride:
            k, m = ev.key(), ev.modifiers()
            ide = (k == Qt.Key_QuoteLeft and m & Qt.ControlModifier) or \
                  (m & Qt.AltModifier and m & Qt.ControlModifier) or \
                  (m & Qt.ControlModifier and m & Qt.ShiftModifier and k not in (Qt.Key_C, Qt.Key_V, Qt.Key_A)) or \
                  (Qt.Key_F1 <= k <= Qt.Key_F35 and k in (Qt.Key_F5, Qt.Key_F7, Qt.Key_F11))
            if not ide:
                ev.accept()
                return True
        return super().event(ev)

    CSI = {Qt.Key_Up: "A", Qt.Key_Down: "B", Qt.Key_Right: "C", Qt.Key_Left: "D", Qt.Key_Home: "H", Qt.Key_End: "F"}
    TILDE = {Qt.Key_Insert: 2, Qt.Key_Delete: 3, Qt.Key_PageUp: 5, Qt.Key_PageDown: 6}
    FKEYS = {Qt.Key_F1: "OP", Qt.Key_F2: "OQ", Qt.Key_F3: "OR", Qt.Key_F4: "OS", Qt.Key_F5: "[15~",
             Qt.Key_F6: "[17~", Qt.Key_F7: "[18~", Qt.Key_F8: "[19~", Qt.Key_F9: "[20~", Qt.Key_F10: "[21~",
             Qt.Key_F11: "[23~", Qt.Key_F12: "[24~"}

    def keyPressEvent(self, ev):
        k, m = ev.key(), ev.modifiers()
        ctrl, shift, alt = bool(m & Qt.ControlModifier), bool(m & Qt.ShiftModifier), bool(m & Qt.AltModifier)
        if ctrl and shift and k == Qt.Key_A:
            # zeroshell select-all on the command line (CSI-u); never an IDE shortcut
            self.send.emit(ZS_SELECT_ALL)
            return
        if ctrl and shift and k == Qt.Key_C:
            # with a widget selection: copy locally, shell gets nothing;
            # without one: zeroshell copies its select-all highlight itself
            if self.selected_text():
                self.copy()
            else:
                self.send.emit(ZS_COPY)
            return
        if (ctrl and shift and k == Qt.Key_V) or (shift and k == Qt.Key_Insert):
            self.paste()
            return
        if shift and k in (Qt.Key_PageUp, Qt.Key_PageDown) and not self.screen.alt:
            d = self.rows - 1
            self.scroll = min(len(self._hist()), max(0, self.scroll + (d if k == Qt.Key_PageUp else -d)))
            self.update()
            return
        if ctrl and k in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom_request.emit(1)
            return
        if ctrl and k == Qt.Key_Minus:
            self.zoom_request.emit(-1)
            return
        app = _DECCKM in self.screen.mode
        data = None
        mod = 1 + (1 if shift else 0) + (2 if alt else 0) + (4 if ctrl else 0)
        if k in self.CSI:
            if mod > 1:
                data = "\x1b[1;%d%s" % (mod, self.CSI[k])
            else:
                data = ("\x1bO" if app else "\x1b[") + self.CSI[k]
        elif k in self.TILDE:
            data = "\x1b[%d%s~" % (self.TILDE[k], (";%d" % mod) if mod > 1 else "")
        elif k in self.FKEYS:
            f = self.FKEYS[k]
            data = "\x1b" + f
        elif k == Qt.Key_Backtab:
            data = "\x1b[Z"
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            data = "\x1b\r" if alt else "\r"
        elif k == Qt.Key_Backspace:
            data = "\x1b\x7f" if alt else ("\x08" if ctrl else "\x7f")
        elif k == Qt.Key_Tab:
            data = "\t"
        elif k == Qt.Key_Escape:
            data = "\x1b"
        elif ctrl and Qt.Key_A <= k <= Qt.Key_Z:
            data = chr(k - Qt.Key_A + 1)
            if alt:
                data = "\x1b" + data
        elif ctrl and k == Qt.Key_Space:
            data = "\x00"
        elif ctrl and k == Qt.Key_BracketLeft:
            data = "\x1b"
        elif ctrl and k == Qt.Key_Backslash:
            data = "\x1c"
        elif ctrl and k == Qt.Key_BracketRight:
            data = "\x1d"
        else:
            t = ev.text()
            if t and not ctrl:
                data = ("\x1b" + t) if alt else t
        if data:
            self.scroll = 0
            self.send.emit(data.encode("utf-8", "ignore"))
        else:
            ev.ignore()

    def inputMethodEvent(self, ev):
        t = ev.commitString()
        if t:
            self.send.emit(t.encode("utf-8", "ignore"))

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        self.update()

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self.update()
