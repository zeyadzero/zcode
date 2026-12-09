"""A note as the page it describes: headings, lists, code, and the things it embeds.

Row 39. The notes panel edits raw markdown, so an embedded note (`![[other note]]`)
or an image inside a note used to show nowhere at all. This module turns a note
into HTML for a preview pane, and follows an embed into the note it names.

Two rules it keeps, because a preview that lies is worse than no preview:
an embed that cannot be found is drawn as a visible box saying so, never as a
blank; and a note that embeds itself, directly or in a circle, stops at the
second visit instead of recursing until the panel dies.
"""
import html
import os
import re

from .i18n import T

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp")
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

    Qt's rich text takes a cell's alignment from the `align` attribute, not from a
    `text-align` style (measured: style left every cell at the default), and it
    takes the column order from `dir` on the table, not from `direction` in CSS.
    So the Arabic table is drawn with dir="rtl" and the first column lands on the
    right, where an Arabic reader starts.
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

    aligns = [align(c) for c in seps]

    def row(cells, tag):
        out = []
        for i, c in enumerate(cells):
            a = aligns[i] if i < len(aligns) else ""
            attr = ' align="%s"' % a if a else ""
            out.append("<%s%s>%s</%s>" % (tag, attr, _inline(c), tag))
        return "<tr>%s</tr>" % "".join(out)

    return ('<table%s><thead>%s</thead><tbody>%s</tbody></table>'
            % (' dir="rtl"' if rtl else "", row(header, "th"),
               "".join(row(r, "td") for r in rows)))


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


def _embed(vault, name, seen, depth):
    """A note or an image, drawn in place."""
    target = name.strip()
    if target.lower().endswith(IMAGE_EXT):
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
    text = "\n".join(lines)

    out, para, list_kind, fence = [], [], None, False
    code = []

    def flush_para():
        if para:
            out.append("<p>%s</p>" % _inline(" ".join(para)))
            del para[:]

    def close_list():
        nonlocal list_kind
        if list_kind:
            out.append("</%s>" % list_kind)
            list_kind = None

    for line in text.splitlines():
        if fence:
            if line.strip().startswith("```"):
                out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code)))
                code, fence = [], False
            else:
                code.append(line)
            continue
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_para()
            close_list()
            fence = True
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
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush_para()
            close_list()
            n = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (n, _inline(m.group(2)), n))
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
            out.append("<li>%s</li>" % _inline(m.group(1)))
            continue
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_kind != "ol":
                close_list()
                out.append("<ol>")
                list_kind = "ol"
            out.append("<li>%s</li>" % _inline(m.group(1)))
            continue
        if stripped.startswith(">"):
            flush_para()
            close_list()
            out.append("<blockquote>%s</blockquote>" % _inline(stripped[1:].strip()))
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
            "th,td{border:1px solid %s;padding:4px 8px}"
            "th{background:%s}"
            "blockquote{border-left:3px solid %s;margin:6px 0;padding-left:8px;color:#8b949e}"
            % (fg, bg, fg, box, box, edge, edge, box, edge, edge, box))
