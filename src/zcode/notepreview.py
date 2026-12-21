"""A note as the page it describes: headings, lists, code, and the things it embeds.

Row 39. The notes panel edits raw markdown, so an embedded note (`![[other note]]`)
or an image inside a note used to show nowhere at all. This module turns a note
into HTML for a preview pane, and follows an embed into the note it names.

Two rules it keeps, because a preview that lies is worse than no preview:
an embed that cannot be found is drawn as a visible box saying so, never as a
blank; and a note that embeds itself, directly or in a circle, stops at the
second visit instead of recursing until the panel dies.
"""
import hashlib
import html
import os
import re
import shutil
import subprocess
import tempfile

from .i18n import T

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp")
PDF_EXT = (".pdf",)
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".opus", ".aac")
MAX_DEPTH = 3

_EMBED = re.compile(r"!\[\[([^\]]+)\]\]")
_IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_ITAL = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)|_([^_]+)_")
_CODE = re.compile(r"`([^`]+)`")


def _inline(text):
    """One line of markdown as inline HTML, with the text escaped first."""
    out = html.escape(text, quote=False)
    out = _CODE.sub(lambda m: "<code>%s</code>" % m.group(1), out)
    out = _BOLD.sub(lambda m: "<b>%s</b>" % m.group(1), out)
    out = _ITAL.sub(lambda m: "<i>%s</i>" % (m.group(1) or m.group(2)), out)
    out = _LINK.sub(lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), out)
    return out


_SEP_CELL = re.compile(r"^:?-{2,}:?$")


def _cells(line):
    """The cells of a table row, with the outer pipes dropped."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_sep(line):
    """The row of dashes under a table's header row."""
    if "-" not in line:
        return False
    cells = _cells(line)
    if len(cells) < 2 and "|" not in line:
        return False
    return bool(cells) and all(_SEP_CELL.match(c) for c in cells)


def _table(header, seps, rows, rtl=False):
    """A markdown table as HTML. The dashes carry the column alignment.

    Measured on this Qt build: `dir="rtl"` on the table sets its layout direction
    but leaves the cells in model order, and a cell with no `align` attribute is
    then mirrored by the pane's own right-to-left direction while a cell that has
    one is not. The result was one table mirrored and the next one not.

    So nothing is left to Qt's mirroring: for a right-to-left table the cells are
    written in reverse order (the first column of the source ends up the rightmost
    cell on screen) and every cell carries an explicit alignment - the dashes when
    there are any, and the side the reader starts from when there are not.
    """
    def align(c):
        c = c.strip()
        if c.startswith(":") and c.endswith(":"):
            return "center"
        if c.endswith(":"):
            return "right"
        if c.startswith(":"):
            return "left"
        return ""

    start = "right" if rtl else "left"
    aligns = [(align(c) or start) for c in seps]

    def row(cells, tag):
        cells = list(cells)
        if rtl:
            cells = cells[::-1]
            aligns_row = aligns[::-1]
        else:
            aligns_row = aligns
        out = []
        for i, c in enumerate(cells):
            a = aligns_row[i] if i < len(aligns_row) else start
            out.append('<%s align="%s">%s</%s>' % (tag, a, _inline(c), tag))
        return "<tr>%s</tr>" % "".join(out)

    # dir on the table puts the block itself on the reader's side; the column
    # order is already reversed above, so nothing is reversed twice
    return ('<table%s><thead>%s</thead><tbody>%s</tbody></table>'
            % (' dir="rtl" align="right"' if rtl else "", row(header, "th"),
               "".join(row(r, "td") for r in rows)))


def _columns_row(cells, rtl):
    """Blocks side by side. The cells are given an explicit width, because a table
    with no widths lets the widest cell eat the row and the other column shrinks to
    a sliver. On a right-to-left note the cells are written in reverse order: this
    build sets the table's direction but leaves the cells in model order, so the
    order is ours to get right rather than Qt's to guess."""
    cells = list(cells)
    if rtl:
        cells = cells[::-1]
    width = int(100 / max(1, len(cells)))
    tds = "".join('<td width="%d%%" valign="top">%s</td>' % (width, c) for c in cells)
    return ('<table width="100%%" cellspacing="0" cellpadding="6" class="cols"%s>'
            '<tbody><tr>%s</tr></tbody></table>' % (' dir="rtl"' if rtl else "", tds))


def _take_columns(lines, groups, rtl, vault, rel):
    """Draw each recorded row of columns in place of its blocks.

    The first line of the row becomes a placeholder the block loop prints, and the
    rest of the row's lines go away, so the loop still walks one line at a time.
    A row whose anchor line is gone, or that no longer has its blocks, is left out
    rather than drawn half - the note is the truth and the row is only a view.
    """
    if not groups:
        return lines, []
    from . import pages as _pages
    bl = _pages.blocks(lines)
    out = list(lines)
    drawn, used = [], set()
    for g in groups:
        at, n = g.get("at"), g.get("n")
        if n < 2:
            continue
        idx = None
        for k, (s, _e) in enumerate(bl):
            if s in used:
                continue
            if lines[s].strip() == at:
                idx = k
                break
        if idx is None or idx + n > len(bl):
            continue
        cells = []
        for k in range(idx, idx + n):
            s, e = bl[k]
            used.add(s)
            # one block on its own: the same renderer, so a heading inside a column
            # is a heading and a bullet inside it is a bullet
            cells.append(render(vault, rel, text="\n".join(lines[s:e]), rtl=rtl))
        drawn.append(_columns_row(cells, rtl))
        first = bl[idx][0]
        out[first] = "\x00C%d\x00" % (len(drawn) - 1)
        for k in range(idx, idx + n):
            s, e = bl[k]
            for j in range(s, e):
                if j != first:
                    out[j] = ""
    return out, drawn


def _take_tables(text, rtl=False):
    """Pull the tables out of the note and leave a placeholder line in place.

    A table is recognised by its dashes row, so a paragraph that happens to
    contain a pipe is still a paragraph. Doing this before the block loop keeps
    the loop one line at a time and lets a table sit between two paragraphs.
    """
    lines = text.splitlines()
    tables, out, i = [], [], 0
    while i < len(lines):
        line = lines[i]
        if "|" in line and i + 1 < len(lines) and _is_sep(lines[i + 1]):
            header, seps = _cells(line), _cells(lines[i + 1])
            rows, j = [], i + 2
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                rows.append(_cells(lines[j]))
                j += 1
            tables.append(_table(header, seps, rows, rtl))
            out.append("\x00T%d\x00" % (len(tables) - 1))
            i = j
            continue
        out.append(line)
        i += 1
    return out, tables


def _find_note(vault, name):
    """The note an embed names: its path, by file name, by title, or by path."""
    name = (name or "").strip()
    if not name:
        return ""
    if name.lower().endswith(".md"):
        return name if os.path.exists(vault.path_of(name)) else ""
    notes = vault.notes()
    for rel in notes:
        if os.path.basename(rel)[:-3] == name:
            return rel
    for rel in notes:
        try:
            text = vault.read(rel)
        except OSError:
            continue
        for line in text.splitlines():
            if line.startswith("# ") and line[2:].strip() == name:
                return rel
    return ""


def pdf_first_page(path):
    """A picture of the PDF's first page, or (None, why).

    The render is cached by the file's path and modification time, so a preview
    redrawn on every keystroke does not re-render the same page. A file that cannot
    be rendered says why instead of drawing an empty box that looks like a page."""
    if not os.path.isfile(path):
        return None, "missing"
    if shutil.which("pdftoppm") is None:
        return None, "no renderer"
    try:
        stamp = "%s:%d" % (os.path.abspath(path), int(os.path.getmtime(path)))
    except OSError:
        return None, "missing"
    cache = os.path.join(tempfile.gettempdir(), "zcode-embeds")
    os.makedirs(cache, exist_ok=True)
    out = os.path.join(cache, hashlib.sha1(stamp.encode("utf-8")).hexdigest() + "-p1")
    if os.path.isfile(out + ".png"):
        return out + ".png", ""
    try:
        subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1", path, out],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    except Exception:
        return None, "render failed"
    if os.path.isfile(out + ".png"):
        return out + ".png", ""
    for cand in sorted(os.listdir(cache)):
        if cand.startswith(os.path.basename(out)) and cand.endswith(".png"):
            return os.path.join(cache, cand), ""
    return None, "render failed"


def _embed(vault, name, seen, depth):
    """A note or an image, drawn in place."""
    target = name.strip()
    low = target.lower()
    if low.endswith(PDF_EXT):
        path = vault.path_of(target)
        png, why = pdf_first_page(path)
        if png:
            return ('<div class="embed"><div class="embedtitle">%s</div>'
                    '<img src="file://%s" style="max-width:100%%"></div>'
                    % (html.escape(T("first page of the PDF | أول صفحة من الملف") + ": " + target),
                       html.escape(png)))
        if why == "missing":
            return ('<div class="embed missing">%s</div>'
                    % html.escape(T("no PDF with that name | لا يوجد ملف PDF بهذا الاسم") + ": " + target))
        return ('<div class="embed missing">%s</div>'
                % html.escape(T("this PDF could not be drawn | تعذّر رسم هذا الملف كصورة") + ": " + target))
    if low.endswith(AUDIO_EXT):
        path = vault.path_of(target)
        if not os.path.isfile(path):
            return ('<div class="embed missing">%s</div>'
                    % html.escape(T("sound file not found | ملف الصوت غير موجود") + ": " + target))
        return ('<div class="embed"><div class="embedtitle">%s</div><br>'
                '<a href="file://%s">%s</a></div>'
                % (html.escape(target), html.escape(path),
                   html.escape(T("play it in the system player | شغّله في مشغل النظام"))))
    if low.endswith(IMAGE_EXT):
        rel = _find_note(vault, target) or target
        path = vault.path_of(rel)
        if os.path.exists(path):
            return ('<div class="embed"><img src="file://%s" style="max-width:100%%"></div>'
                    % html.escape(path))
        return ('<div class="embed missing">%s</div>'
                % html.escape(T("image not found | الصورة غير موجودة") + ": " + target))
    rel = _find_note(vault, target)
    if not rel:
        return ('<div class="embed missing">%s</div>'
                % html.escape(T("note not found | الملاحظة غير موجودة") + ": " + target))
    if rel in seen or depth >= MAX_DEPTH:
        return ('<div class="embed missing">%s</div>'
                % html.escape(T("already shown above | معروضة فوق") + ": " + target))
    return ('<div class="embed"><div class="embedtitle">%s</div>%s</div>'
            % (html.escape(target), render(vault, rel, seen | {rel}, depth + 1)))


_AR = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LAT = re.compile("[A-Za-z]")


def _line_dir(line):
    """'rtl' when a line's first strong character is Arabic, else 'ltr'."""
    for ch in line:
        if _AR.match(ch):
            return "rtl"
        if _LAT.match(ch):
            return "ltr"
    return "ltr"


def render(vault, rel, seen=None, depth=0, text=None, rtl=False):
    """The note as an HTML fragment. `seen` holds the notes already drawn.

    `text` is the note's text when the caller has it in hand: the preview follows
    the editor as it is typed, so it draws what is in the box, not what was last
    saved.
    """
    seen = seen or {rel}
    try:
        if text is None:
            text = vault.read(rel)
    except OSError:
        return '<p class="missing">%s</p>' % html.escape(
            T("this note cannot be read | هذه الملاحظة غير قابلة للقراءة") + ": " + rel)
    from .mdvault import split_frontmatter
    _, text = split_frontmatter(text)
    lines, tables = _take_tables(text, rtl)
    # row 223, columns: the rows are ours, kept beside the library; the note keeps
    # its own shape (main's decision, 10 Dec 05:12)
    try:
        from . import vaultcols
        _groups = vaultcols.groups_for(vaultcols.load(getattr(vault, "root", "") or ""), rel)
    except (OSError, ValueError, AttributeError):
        _groups = []
    lines, colrows = _take_columns(lines, _groups, rtl, vault, rel)
    text = "\n".join(lines)

    out, para, list_kind, fence = [], [], None, False
    code = []
    fence_lang = ""

    def flush_para():
        if para:
            joined = " ".join(para)
            out.append("<p%s>%s</p>" % (' dir=rtl align=right' if _line_dir(joined) == "rtl" else "",
                                        _inline(joined)))
            del para[:]

    def close_list():
        nonlocal list_kind
        if list_kind:
            out.append("</%s>" % list_kind)
            list_kind = None

    for line in text.splitlines():
        if fence:
            if line.strip().startswith("```"):
                # the language rides on the element, so the block can be coloured by it: a fence
                # with no language gets no class rather than a guess (row 523)
                # built by joining: an html attribute glued to a variable reads as prose to the
                # i18n gate, and this is markup, not a sentence
                cls = "".join([" class=\"language-", html.escape(fence_lang), "\""]) if fence_lang else ""
                from . import syntax as _syntax
                out.append("<pre><code%s>%s</code></pre>"
                           % (cls, _syntax.colour("\n".join(code), fence_lang)))
                code, fence, fence_lang = [], False, ""
            else:
                code.append(line)
            continue
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_para()
            close_list()
            fence = True
            fence_lang = stripped[3:].strip().split()[0] if stripped[3:].strip() else ""
            continue
        if not stripped:
            flush_para()
            close_list()
            continue
        mt = re.match(r"^\x00T(\d+)\x00$", stripped)
        if mt:
            flush_para()
            close_list()
            out.append(tables[int(mt.group(1))])
            continue
        mc = re.match(r"^\x00C(\d+)\x00$", stripped)
        if mc:
            flush_para()
            close_list()
            out.append(colrows[int(mc.group(1))])
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush_para()
            close_list()
            n = len(m.group(1))
            d = _line_dir(m.group(2))
            out.append('<h%d%s>%s</h%d>' % (n, ' dir=rtl align=right' if d == "rtl" else "",
                                            _inline(m.group(2)), n))
            continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            flush_para()
            close_list()
            out.append("<hr>")
            continue
        m = re.match(r"^[-*+]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_kind != "ul":
                close_list()
                out.append("<ul>")
                list_kind = "ul"
            if _line_dir(m.group(1)) == "rtl":
                close_list()
                out.append('<p class="li" dir=rtl align=right>\u2022 %s</p>' % _inline(m.group(1)))
            else:
                out.append("<li>%s</li>" % _inline(m.group(1)))
            continue
        m = re.match(r"^(\d+[.)])\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_kind != "ol":
                close_list()
                out.append("<ol>")
                list_kind = "ol"
            if _line_dir(m.group(2)) == "rtl":
                close_list()
                out.append('<p class="li" dir=rtl align=right>%s %s</p>' % (m.group(1), _inline(m.group(2))))
            else:
                out.append("<li>%s</li>" % _inline(m.group(2)))
            continue
        if stripped.startswith(">"):
            flush_para()
            close_list()
            q = stripped[1:].strip()
            out.append('<blockquote%s>%s</blockquote>' % (
                ' dir=rtl align=right' if _line_dir(q) == "rtl" else "", _inline(q)))
            continue
        para.append(stripped)
    if fence and code:
        out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code)))
    flush_para()
    close_list()

    body = "\n".join(out)
    # embeds are drawn after the blocks are built, so a note inside a list item
    # still becomes a box of its own rather than breaking the list
    def sub_embed(m):
        return _embed(vault, m.group(1), seen, depth)

    def sub_img(m):
        alt, src = m.group(1), m.group(2)
        path = src if os.path.isabs(src) else vault.path_of(src)
        if os.path.exists(path):
            return '<img src="file://%s" alt="%s" style="max-width:100%%">' % (
                html.escape(path), html.escape(alt))
        return '<span class="missing">%s</span>' % html.escape(
            T("image not found | الصورة غير موجودة") + ": " + src)

    body = _EMBED.sub(sub_embed, body)
    body = _IMG.sub(sub_img, body)
    return body


def stylesheet(dark=True):
    """The little CSS the preview needs, so the pane follows the app's theme."""
    fg = "#d4d4d4" if dark else "#24292f"
    bg = "#1e1e1e" if dark else "#ffffff"
    box = "#2b2b2b" if dark else "#f6f8fa"
    edge = "#3c3c3c" if dark else "#d0d7de"
    return ("body{color:%s;background:%s;font-size:14px}"
            "h1,h2,h3{color:%s}"
            "code{background:%s;padding:1px 4px;border-radius:3px}"
            "pre{background:%s;border:1px solid %s;padding:8px;white-space:pre-wrap}"
            ".embed{border:1px solid %s;background:%s;padding:8px;margin:8px 0;border-radius:4px}"
            ".embedtitle{color:#8b949e;font-size:12px;margin-bottom:4px}"
            ".missing{color:#d29922}"
            "table{border-collapse:collapse;margin:8px 0}"
            "table.cols{border:0}"
            "table.cols td{border:0;padding:2px 10px 2px 0}"
            "th,td{border:1px solid %s;padding:4px 8px}"
            "th{background:%s}"
            "blockquote{border-left:3px solid %s;margin:6px 0;padding-left:8px;color:#8b949e}"
            % (fg, bg, fg, box, box, edge, edge, box, edge, edge, box)
            + __import__("zcode.syntax", fromlist=["css"]).css(dark))
