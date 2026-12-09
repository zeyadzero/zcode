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


def render(vault, rel, seen=None, depth=0):
    """The note as an HTML fragment. `seen` holds the notes already drawn."""
    seen = seen or {rel}
    try:
        text = vault.read(rel)
    except OSError:
        return '<p class="missing">%s</p>' % html.escape(
            T("this note cannot be read | هذه الملاحظة غير قابلة للقراءة") + ": " + rel)
    from .mdvault import split_frontmatter
    _, text = split_frontmatter(text)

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
            "blockquote{border-left:3px solid %s;margin:6px 0;padding-left:8px;color:#8b949e}"
            % (fg, bg, fg, box, box, edge, edge, box, edge))
