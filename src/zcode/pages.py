"""Notion-like pages: the page tree and the blocks a slash menu inserts.

Row 40 / R37a, first slice. A page is a markdown file; the tree comes from the
frontmatter (`parent:` names another page by its vault-relative path, `order:`
sorts siblings) and not from folders, because a page can sit under a page that
lives somewhere else. A page whose parent is missing, or whose parent chain
loops back on itself, is shown at the top level: a loop must never hide a page
or hang the panel that draws it.

No Qt here, so the tree and the block list can be tested without a screen.
"""
import datetime
import json
import os
import re

from .mdvault import Vault, parse_properties, split_frontmatter

# trigger, the pair the menu shows, the markdown it writes, and where the caret
# lands inside that markdown (None means "after it").
# Templates live in this folder inside the vault. A template is an ordinary
# page whose body is the shape a new page starts from, so it is edited in the
# notes editor like anything else.
TEMPLATES_DIR = Vault.TEMPLATE_DIR

SLASH = [
    ("h1", "Heading 1 | عنوان ١", "# ", None),
    ("h2", "Heading 2 | عنوان ٢", "## ", None),
    ("h3", "Heading 3 | عنوان ٣", "### ", None),
    ("bullet", "Bullet list | قايمة نقط", "- ", None),
    ("todo", "To-do | مهمة", "- [ ] ", None),
    ("quote", "Quote | اقتباس", "> ", None),
    ("code", "Code block | كود", "```\n\n```", 4),
    ("divider", "Divider | فاصل", "---\n", None),
    ("page", "Link to a page | لينك لصفحة", "[[", None),
]


def _first_heading(body):
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def templates(root):
    """Every page template as dict(name, title, body), sorted by name.

    Read from disk on each call, so a template edited in the vault is the one
    used next without a restart. A template's own frontmatter is not part of
    the body: what a new page inherits is what the author wrote to be copied.
    """
    out = []
    tdir = os.path.join(root or "", TEMPLATES_DIR)
    if not root or not os.path.isdir(tdir):
        return out
    for fn in sorted(os.listdir(tdir)):
        if not fn.lower().endswith(".md"):
            continue
        full = os.path.join(tdir, fn)
        if not os.path.isfile(full):
            continue
        try:
            text = open(full, encoding="utf-8").read()
        except OSError:
            continue
        props = parse_properties(text)
        _, body = split_frontmatter(text)
        out.append({"name": fn[:-3],
                    "title": str(props.get("title") or _first_heading(body) or fn[:-3]),
                    "body": body})
    return out


def template_body(root, name, title, date=""):
    """The named template's body with {{title}} and {{date}} filled in.

    An unknown name is refused rather than falling back to a blank page: a page
    that silently starts from nothing when the template is missing is the
    failure the person cannot see.
    """
    for t in templates(root):
        if t["name"] == name:
            body = t["body"].replace("{{title}}", title or "")
            return body.replace("{{date}}", date or datetime.date.today().isoformat())
    raise ValueError("no template named %r" % (name,))


def scan(root):
    """Every page under root as dict(rel, title, parent, order)."""
    out = []
    if not root or not os.path.isdir(root):
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        if dirpath == root:
            # templates are the shape a page starts from, not pages themselves
            dirnames[:] = [d for d in dirnames if d != TEMPLATES_DIR]
        for fn in sorted(filenames):
            if not fn.lower().endswith(".md"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root)
            try:
                text = open(full, encoding="utf-8").read()
            except OSError:
                continue
            props = parse_properties(text)
            _, body = split_frontmatter(text)
            title = props.get("title") or _first_heading(body) or fn[:-3]
            order = props.get("order")
            out.append({"rel": rel,
                        "title": str(title),
                        "parent": str(props.get("parent") or ""),
                        "order": order if isinstance(order, (int, float)) else 0})
    return out


def _in_loop(rel, by_rel):
    seen = set()
    cur = rel
    while cur:
        if cur in seen:
            return True
        seen.add(cur)
        nxt = (by_rel.get(cur) or {}).get("parent") or ""
        if nxt not in by_rel:
            return False
        cur = nxt
    return False


def tree(pages):
    """Nest pages by their parent. Missing parents and loops go to the top."""
    by_rel = {p["rel"]: p for p in pages}
    kids = {}
    for p in pages:
        parent = p["parent"] or None
        if parent is not None and (parent not in by_rel or _in_loop(p["rel"], by_rel)):
            parent = None
        kids.setdefault(parent, []).append(p)
    # A page that states an order comes first, in that order; a page that states
    # none comes after them by title, so an unordered page never jumps in front
    # of one the person put in place on purpose.
    for lst in kids.values():
        lst.sort(key=lambda p: ((0, p["order"], p["title"].lower()) if p["order"]
                                else (1, 0, p["title"].lower())))

    def build(parent):
        return [{"page": p, "children": build(p["rel"])} for p in kids.get(parent, [])]

    return build(None)


def flat(nodes, depth=0):
    """[(depth, page)] in the order the tree draws them - what a list view wants."""
    out = []
    for n in nodes:
        out.append((depth, n["page"]))
        out.extend(flat(n["children"], depth + 1))
    return out


def slash_matches(text):
    """The blocks whose trigger starts with `text` (the text after the slash)."""
    t = (text or "").strip().lower()
    return [s for s in SLASH if s[0].startswith(t)]


def block_text(trigger):
    """(markdown, caret offset) for a trigger, or (None, None) if unknown."""
    for name, _label, text, caret in SLASH:
        if name == trigger:
            return text, (caret if caret is not None else len(text))
    return None, None


_BAD = re.compile(r'[\\/:*?"<>|]+')


def _slug(title):
    s = _BAD.sub("-", (title or "").strip()).strip(". ")
    return s or "page"


def new_page(vault, title, parent="", template=""):
    """Create a page file and return its vault-relative path.

    The file name is the title with the characters a path cannot hold replaced by
    "-", and a title already in use gets a number: a new page must never land on
    top of one that is already there. `parent` is written into the frontmatter so
    the page appears under the page it was created from.
    """
    title = (title or "").strip()
    if not title:
        raise ValueError("a page needs a title")
    slug = _slug(title)
    base, n = slug, 1
    while True:
        rel = base + ".md"
        if not os.path.exists(vault.path_of(rel)):
            break
        n += 1
        base = "%s-%d" % (slug, n)
    head = "---\ntitle: %s\n" % title
    if parent:
        head += "parent: %s\n" % parent
    head += "---\n\n"
    body = template_body(vault.root, template, title) if template else "# %s\n" % title
    vault.create(rel, head + body)
    return rel


def split_frontmatter(text):
    """(frontmatter text, body). A page file starts with --- on its own line."""
    t = (text or "").replace("\r\n", "\n")
    if t.startswith("---\n"):
        end = t.find("\n---", 4)
        if end != -1:
            head = t[4:end]
            body = t[end + 4:]
            if body.startswith("\n"):
                body = body[1:]
            return head, body
    return "", t


def frontmatter_value(head, key):
    for line in (head or "").splitlines():
        if ":" in line and line.split(":", 1)[0].strip() == key:
            return line.split(":", 1)[1].strip()
    return ""


_MD_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def page_assets(vault, rel):
    """Local files a page points at, as (as_written, vault_relative_path).

    Only a link that resolves inside the vault is a page asset: a path that
    climbs out with .. or an absolute path is the user's own file elsewhere and
    is not copied into an export.
    """
    text = vault.read(rel) if hasattr(vault, "read") else ""
    base = os.path.dirname(rel)
    out = []
    for m in _MD_LINK.finditer(text or ""):
        target = m.group(1).strip()
        if not target or "://" in target or target.startswith(("#", "mailto:", "data:")):
            continue
        full = os.path.normpath(os.path.join(base, target))
        if full.startswith("..") or os.path.isabs(full):
            continue
        if not os.path.isfile(vault.path_of(full)):
            continue
        out.append((target, full))
    return out


def export_bundle(vault, rel, dest):
    """Write a page and the files it points at into one zip; returns (dest, members, missing).

    The page goes in under its own name at the top of the zip, every asset keeps
    its path inside the vault, so unzipping gives a folder that reads the same as
    the library did. A link to a file that is not there is reported back instead
    of quietly dropped.
    """
    import zipfile
    text = vault.read(rel)
    assets = page_assets(vault, rel)
    missing = []
    for m in _MD_LINK.finditer(text or ""):
        target = m.group(1).strip()
        if not target or "://" in target or target.startswith(("#", "mailto:", "data:")):
            continue
        full = os.path.normpath(os.path.join(os.path.dirname(rel), target))
        if full.startswith("..") or os.path.isabs(full):
            continue
        if not os.path.isfile(vault.path_of(full)):
            missing.append(target)
    members = [rel] + [a[1] for a in assets]
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for member in members:
            z.write(vault.path_of(member), member)
    return dest, members, missing


def import_markdown(vault, src, parent=""):
    """Bring a .md file in as a page of this vault; returns its vault-relative path.

    The title comes from the file's own frontmatter, else its first `# heading`,
    else its file name. A heading used as the title is dropped from the body so
    the page does not say its name twice. A title already in use gets a number
    (new_page's rule), so an import never lands on top of an existing page.
    """
    with open(src, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    head, body = split_frontmatter(raw)
    title = frontmatter_value(head, "title")
    body = body.strip("\n")
    if not title:
        lines = body.splitlines()
        first = lines[0].strip() if lines else ""
        if first.startswith("# "):
            title = first[2:].strip()
            body = "\n".join(lines[1:]).strip("\n")
    if not title:
        title = os.path.splitext(os.path.basename(src))[0].strip() or "imported"
    rel = new_page(vault, title, parent)
    if body:
        made = vault.read(rel)
        cut = made.find("\n---", 4)
        front = made[:cut + 4] if cut != -1 else ""
        vault.write(rel, front + "\n\n" + body + "\n")
    return rel


def would_loop(pages_list, rel, parent):
    """True when making `parent` the parent of `rel` would close a loop."""
    if not parent:
        return False
    if parent == rel:
        return True
    by_rel = {p["rel"]: p for p in pages_list}
    cur, seen = parent, set()
    while cur and cur in by_rel:
        if cur == rel or cur in seen:
            return True
        seen.add(cur)
        cur = by_rel[cur]["parent"] or ""
    return False


def set_parent(vault, rel, parent):
    """Write `parent:` into a page's frontmatter and return True when it changed.

    Refuses a move that would make the page its own ancestor: a loop is exactly
    the state the tree has to defend against, so it must not be writable here.
    An empty parent takes the page to the top level.
    """
    pages_list = scan(vault.root)
    if would_loop(pages_list, rel, parent):
        raise ValueError("that would make the page its own ancestor")
    text = vault.read(rel)
    head, body = split_frontmatter(text)
    keep = [l for l in head.splitlines()
            if l.strip() and not l.strip().startswith("parent:")]
    if parent:
        keep.append("parent: %s" % parent)
    new = ("---\n" + "\n".join(keep) + "\n---\n" + body) if keep else body
    if new == text:
        return False
    vault.write(rel, new)
    return True


def block_bounds(text, pos):
    """The run of lines around `pos`, bounded by blank lines: (start, end).

    A caret sitting on the blank line between two blocks belongs to the block
    above it, the way a cursor at the end of a paragraph does."""
    pos = min(max(pos, 0), len(text))
    if pos > 0 and text[pos:pos + 1] == "\n" and text[pos - 1:pos] == "\n":
        pos -= 1
    start = text.rfind("\n\n", 0, pos)
    start = 0 if start < 0 else start + 2
    end = text.find("\n\n", pos)
    end = len(text) if end < 0 else end
    return start, end


def move_block(text, pos, direction):
    """Swap the block under `pos` with the block above (-1) or below (+1).

    Returns (new_text, new_pos), the caret still inside the same block so a
    second press moves the same block again, or None when there is nothing to
    swap with on that side."""
    start, end = block_bounds(text, pos)
    # a caret sitting on the blank line after a block still belongs to it
    pos = min(max(pos, start), end)
    if not text[start:end].strip():
        return None
    if direction < 0:
        if start == 0:
            return None
        pstart, pend = block_bounds(text, start - 1)
        above = text[pstart:pend]
        if pend != start - 2 or not above.strip():
            return None
        new = text[:pstart] + text[start:end] + "\n\n" + above + text[end:]
        return new, pstart + (pos - start)  # MUTANT
    if end >= len(text):
        return None
    nstart, nend = block_bounds(text, end + 2)
    below = text[nstart:nend]
    if nstart != end + 2 or not below.strip():
        return None
    new = text[:start] + below + "\n\n" + text[start:end] + text[nend:]
    return new, start + len(below) + 2 + (pos - start)


def block_ranges(text):
    """Every block of the note as (start, end): the runs of lines between blank lines."""
    import re as _re
    out, start = [], 0
    for m in _re.finditer(r"\n[ \t]*\n", text):
        out.append((start, m.start()))
        start = m.end()
    out.append((start, len(text)))
    return [(a, b) for a, b in out if text[a:b].strip()]


def move_block_to(text, pos, target):
    """Drag the block under `pos` onto the block under `target`.

    Returns (new_text, new_pos) with the caret inside the block that moved, or
    None when both points are in the same block (a drag that goes nowhere)."""
    rs = block_ranges(text)
    if not rs:
        return None

    def idx(p):
        for i, (a, b) in enumerate(rs):
            if a <= p <= b:
                return i
        return len(rs) - 1

    i, j = idx(pos), idx(target)
    if i == j:
        return None
    blocks = [text[a:b] for a, b in rs]
    moved = blocks.pop(i)
    blocks.insert(j, moved)
    new = "\n\n".join(blocks)
    start = sum(len(b) + 2 for b in blocks[:j])
    return new, start + min(pos - rs[i][0], len(moved))

def list_line_marks(line):
    """(indent, kind, body) for a list line, or None when the line is not a list item."""
    m = re.match(r"^(\s*)([-*]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)(.*)$", line)
    if not m:
        return None
    indent, mark, body = m.group(1), m.group(2), m.group(3)
    if re.match(r"^\d+[.)]\s+$", mark):
        return indent, "number", body
    if mark.startswith("- [") or mark.startswith("* ["):
        return indent, "todo", body
    return indent, "bullet", body


def todo_toggle(text, pos):
    """Tick or untick the to-do under the caret.

    The words of the item never change - only the box - and the caret stays where it
    was relative to the text, so ticking a line does not move the reader's place
    (row 522). Returns (new_text, new_pos), or None when the line is not a to-do.
    """
    ls = text.rfind("\n", 0, pos) + 1
    le = text.find("\n", pos)
    le = len(text) if le < 0 else le
    line = text[ls:le]
    m = re.match(r"^(\s*[-*]\s+)\[([ xX])\](\s+.*)$", line)
    if not m:
        return None
    box = "x" if m.group(2) == " " else " "
    new_line = m.group(1) + "[" + box + "]" + m.group(3)
    return text[:ls] + new_line + text[le:], min(pos, ls + len(new_line))


_FENCE = re.compile(r"^(\s*)```(\S*)\s*$")


def _rows_with_offsets(text):
    """Every line with the offset it starts at, so a fence can be found and cut by position."""
    out, off = [], 0
    for ln in text.split("\n"):
        out.append((off, ln))
        off += len(ln) + 1
    return out


def code_fence(text, pos):
    """(start, end, language, code) for the fenced block under `pos`, or None.

    A fence carries its language on its own opening line, so the language travels
    with the note and survives the file. An opening fence with no closing one is
    not a code block - it is half-typed text - and returns None instead of
    swallowing the rest of the page (row 523).
    """
    pos = min(max(pos, 0), len(text))
    rows = _rows_with_offsets(text)
    opened = None
    lang = ""
    for i, (off, ln) in enumerate(rows):
        m = _FENCE.match(ln)
        if not m:
            continue
        if opened is None:
            opened, lang = i, m.group(2)
            continue
        start = rows[opened][0]
        end = off + len(ln)
        if start <= pos <= end:
            code = "\n".join(l for _o, l in rows[opened + 1:i])
            return (start, end, lang, code)
        opened = None
    return None


def code_copy(text, pos):
    """The code inside the fence under `pos`, exactly as written, without the fences.

    What the copy button puts on the clipboard: the lines a person would run, not
    the markdown around them (row 523).
    """
    f = code_fence(text, pos)
    return None if f is None else f[3]


def code_set_language(text, pos, lang):
    """Set the language on the fence under `pos`, leaving every code line alone.

    Only the opening fence changes, so choosing a language never touches the code
    and the caret stays on the line it was on (row 523). Returns (new_text,
    new_pos), or None when the caret is not inside a fenced block.
    """
    f = code_fence(text, pos)
    if f is None:
        return None
    start, _end, _old, _code = f
    first_end = text.find("\n", start)
    first_end = len(text) if first_end < 0 else first_end
    new_first = "```" + (lang or "")
    delta = len(new_first) - (first_end - start)
    newpos = pos + delta if pos >= first_end else min(pos, start + len(new_first))
    return text[:start] + new_first + text[first_end:], max(start, newpos)


def code_block(text, pos, lang=""):
    """Make the block under `pos` a code block in that language, without retyping it.

    A paragraph becomes fenced code with its lines untouched, and a block that is
    already code only has its language set - wrapping it twice would put a fence
    inside a fence (row 523). Returns (new_text, new_pos) with the caret on the
    same code line, or None when there is nothing to convert.
    """
    start, end = block_bounds(text, pos)
    body = text[start:end]
    if not body.strip():
        return None
    if code_fence(text, pos) is not None:
        return code_set_language(text, pos, lang)
    fence = "```" + (lang or "")
    new_body = fence + "\n" + body + "\n```"
    newpos = min(max(pos, start) + len(fence) + 1, start + len(new_body))
    return text[:start] + new_body + text[end:], newpos


def list_enter(text, pos):
    """Enter inside a list item: the next item starts below, at the same indent and kind.

    On an empty item it ends the list instead of adding one more empty bullet - the
    way a person expects to get out (row 521). Returns (new_text, new_pos), or None
    when the caret is not on a list line.
    """
    ls = text.rfind("\n", 0, pos) + 1
    le = text.find("\n", pos)
    le = len(text) if le < 0 else le
    got = list_line_marks(text[ls:le])
    if got is None:
        return None
    indent, kind, body = got
    if not body.strip():
        new = text[:ls] + text[le + 1:] if le < len(text) else text[:ls]
        return new, min(ls, len(new))
    mark = {"bullet": "- ", "todo": "- [ ] ", "number": "1. "}[kind]
    new_item = "\n" + indent + mark
    return text[:le] + new_item + text[le:], le + len(new_item)


def list_indent(text, pos, direction=1):
    """Tab indents a list item one level, Shift+Tab takes a level off."""
    ls = text.rfind("\n", 0, pos) + 1
    le = text.find("\n", pos)
    le = len(text) if le < 0 else le
    if list_line_marks(text[ls:le]) is None:
        return None
    if direction > 0:
        return text[:ls] + INDENT + text[ls:], pos + len(INDENT)
    for _ in range(len(INDENT)):
        if text[ls:ls + 1] == " ":
            text = text[:ls] + text[ls + 1:]
            pos = max(ls, pos - 1)
    return text, pos


def list_renumber(text):
    """Numbers run 1..n again after an item is removed, and each indent level counts alone."""
    out, counters, last_kind = [], {}, None
    for line in text.split("\n"):
        got = list_line_marks(line)
        if got is None:
            counters, last_kind = {}, None
            out.append(line)
            continue
        indent, kind, body = got
        if kind != "number":
            # a bullet between numbered items interrupts the list: the next number starts at one
            counters, last_kind = {}, kind
            out.append(line)
            continue
        if last_kind != "number":
            counters = {}
        last_kind = kind
        n = counters.get(indent, 0) + 1
        counters[indent] = n
        for deeper in [k for k in counters if len(k) > len(indent)]:
            del counters[deeper]
        out.append("%s%d. %s" % (indent, n, body))
    return "\n".join(out)


INDENT = "  "


_PREFIXES = [
    ("code", re.compile(r"^\s*```")),
    ("heading1", re.compile(r"^#{1}\s+")),
    ("heading2", re.compile(r"^#{2}\s+")),
    ("heading3", re.compile(r"^#{3}\s+")),
    ("quote", re.compile(r"^>\s?")),
    ("todo", re.compile(r"^[-*]\s+\[[ xX]\]\s+")),
    ("bullet", re.compile(r"^[-*]\s+")),
    ("number", re.compile(r"^\d+[.)]\s+")),
]
_MARKS = {"heading1": "# ", "heading2": "## ", "heading3": "### ",
          "quote": "> ", "todo": "- [ ] ", "bullet": "- ", "number": "1. ", "paragraph": ""}


def block_at_offset(text, pos):
    """The block under a character offset, as (start, end, kind, body).

    A paragraph is one block like any other: a note mixing Arabic and English in
    the same paragraph has to come back as that same paragraph, with its words in
    order and its offset unchanged, so an editor can put the caret back where it
    was (row 519). Returns None when the text has no blocks at all.
    """
    rs = block_ranges(text)
    if not rs:
        return None
    for a, b in rs:
        if a <= pos <= b:
            return (a, b, block_kind(text[a:b].splitlines()[0] if text[a:b] else ""), text[a:b])
    a, b = rs[-1]
    return (a, b, block_kind(text[a:b].splitlines()[0] if text[a:b] else ""), text[a:b])


def block_kind(line):
    """What kind of block this line is, read off its own prefix."""
    for name, rx in _PREFIXES:
        if rx.match(line):
            return name
    return "paragraph"


_HEADING_KEYS = {"1": "heading1", "2": "heading2", "3": "heading3", "0": "paragraph"}


def apply_heading_key(text, pos, key):
    """Ctrl+1/2/3 makes the block a heading of that level, Ctrl+0 makes it a paragraph.

    The words never change - only the prefix - and the caret stays on the same
    line, so pressing the same key twice is not a way to lose a sentence
    (row 520). Returns (new_text, new_pos), or None for a key that is not a
    heading key.
    """
    kind = _HEADING_KEYS.get(str(key))
    if kind is None:
        return None
    return convert_block(text, pos, kind)


def convert_block(text, pos, kind):
    """Change the kind of the block under `pos` without retyping it.

    The old prefix comes off every line and the new one goes on, so a paragraph
    becomes a heading with its words intact, a to-do becomes a quote, and a
    heading goes back to a paragraph. Returns (new_text, new_pos), the caret on
    the same line, or None when there is nothing to convert."""
    if kind not in _MARKS:
        return None
    start, end = block_bounds(text, pos)
    body = text[start:end]
    if not body.strip():
        return None
    mark = _MARKS[kind]
    lines = []
    for i, ln in enumerate(body.split("\n")):
        if not ln.strip():
            lines.append(ln)
            continue
        bare = ln
        for _name, rx in _PREFIXES:
            m = rx.match(bare)
            if m:
                bare = bare[m.end():]
                break
        lines.append(mark + bare if (mark or i == 0 or True) else bare)
    new_body = "\n".join(lines)
    delta = len(new_body) - len(body)
    newpos = min(max(pos + (delta if pos >= start else 0), start), start + len(new_body))
    return text[:start] + new_body + text[end:], newpos


def block_depth(line):
    """How deep a line sits, in two-space steps (a tab counts as one step)."""
    n = 0
    while line.startswith(INDENT) or line.startswith("\t"):
        n += 1
        line = line[1:] if line.startswith("\t") else line[len(INDENT):]
    return n


def indent_block(text, pos):
    """Nest the block under `pos` one level deeper, in markdown (two spaces a level).

    Returns (new_text, new_pos) with the caret still inside the same block, or
    None when there is nothing to nest. A blank line inside the block stays
    blank: indenting whitespace would leave a note that looks different and
    means the same."""
    start, end = block_bounds(text, pos)
    body = text[start:end]
    if not body.strip():
        return None
    new_body = "\n".join((INDENT + ln) if ln.strip() else ln for ln in body.split("\n"))
    return text[:start] + new_body + text[end:], pos + len(INDENT)


def outdent_block(text, pos):
    """Take one nesting level off the block under `pos`. None when it is already flat."""
    start, end = block_bounds(text, pos)
    body = text[start:end]
    if not body.strip():
        return None
    out, removed = [], 0
    for ln in body.split("\n"):
        if ln.startswith(INDENT):
            out.append(ln[len(INDENT):]); removed = max(removed, len(INDENT))
        elif ln[:1] in (" ", "\t"):
            out.append(ln[1:]); removed = max(removed, 1)
        else:
            out.append(ln)
    if not removed:
        return None
    return text[:start] + "\n".join(out) + text[end:], max(start, pos - removed)

# ---- toggles (row 223) -------------------------------------------------------
# A toggle is a bullet that owns the lines indented under it. Nothing about that
# needs new syntax: markdown already says a deeper line belongs to the bullet above
# it, and Obsidian reads it the same way. Only the open/closed state is ours, and it
# lives in .zcode/ inside the library - the .md file is never touched (main's
# decision, 10 Dec 05:12).

def indent_of(line):
    return len(line) - len(line.lstrip(" \t"))


def is_bullet(line):
    t = line.lstrip(" \t")
    return t.startswith("- ") or t.startswith("* ") or t.startswith("+ ")


def toggle_span(lines, index):
    """(start, end) of the lines a toggle at `index` owns, end exclusive.

    Empty lines do not end a toggle: a list with a blank line inside is still one
    list in markdown. The span ends at the first non-empty line that is not indented
    deeper than the toggle itself."""
    if index < 0 or index >= len(lines):
        return None
    base = indent_of(lines[index])
    end = index + 1
    while end < len(lines):
        ln = lines[end]
        if not ln.strip():
            end += 1
            continue
        if indent_of(ln) <= base:
            break
        end += 1
    # trailing blank lines are not children: a bullet followed only by an empty line
    # has nothing to fold, and hiding that line would look like a fold that did nothing
    while end > index + 1 and not lines[end - 1].strip():
        end -= 1
    return (index + 1, end)


def blocks(lines):
    """(start, end) of every block in the note, end exclusive.

    A block is a run of non-empty lines: markdown already separates blocks with a
    blank line, so a column needs no new syntax in the file to say where it ends."""
    out, i, n = [], 0, len(lines)
    while i < n:
        if not lines[i].strip():
            i += 1
            continue
        j = i
        while j < n and lines[j].strip():
            j += 1
        out.append((i, j))
        i = j
    return out


def block_at(lines, index):
    """The block that holds `index`, or None when that line is blank."""
    if index < 0 or index >= len(lines):
        return None
    for s, e in blocks(lines):
        if s <= index < e:
            return (s, e)
    return None


def column_span(lines, start, n):
    """(start, end) of the `n` blocks that begin at line `start`, or None.

    None means the note does not have that many blocks left, so a recorded row that
    no longer fits is dropped from the view instead of drawing half of itself."""
    if n < 2:
        return None
    bl = blocks(lines)
    idx = None
    for k, (s, _e) in enumerate(bl):
        if s == start:
            idx = k
            break
    if idx is None or idx + n > len(bl):
        return None
    return (bl[idx][0], bl[idx + n - 1][1])


def fold_key(line):
    """What a fold is remembered by: the toggle line's own text, trimmed.

    Not the line number - the file is edited by hand and by other editors, so a
    number would point at the wrong block after one insert. Editing the toggle line
    itself resets its state to open, which is the safe way to be wrong."""
    return line.strip()


# ---- R37b-d: databases, views and relations ----------------------------------
#
# A database is a page, so it lives in the tree beside every other page and a link
# to it is an ordinary page link. The rows are not markdown: a table written as
# markdown cannot hold a typed column, a filter or a relation without inventing a
# dialect nobody else can read. They live in a sidecar next to the page,
# "<page>.md.db.json", and the page itself stays a page with a title and a body.

DB_SUFFIX = ".db.json"
COLUMN_TYPES = ("text", "number", "select", "checkbox", "date", "relation")
VIEW_KINDS = ("table", "list", "board")


def _db_path(vault, rel):
    return os.path.join(vault.root, rel + DB_SUFFIX)


def db_load(vault, rel):
    """The database behind a page: columns, rows, views. Missing sidecar is empty."""
    try:
        with open(_db_path(vault, rel), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    return {"columns": list(data.get("columns") or []),
            "rows": list(data.get("rows") or []),
            "views": list(data.get("views") or [])}


def db_save(vault, rel, data):
    path = _db_path(vault, rel)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def check_columns(columns):
    """A column list is valid or it is refused before anything is written.

    Two columns with one name is the defect this catches: every filter and every
    relation names a column by its name, so a duplicate makes the answer to
    "which column" ambiguous and the first one silently wins.
    """
    seen = set()
    for c in columns or []:
        name = str((c or {}).get("name") or "").strip()
        kind = str((c or {}).get("type") or "").strip()
        if not name:
            raise ValueError("every column needs a name")
        if kind not in COLUMN_TYPES:
            raise ValueError("column %r has an unknown type %r" % (name, kind))
        if name.lower() in seen:
            raise ValueError("two columns are called %r" % name)
        seen.add(name.lower())
    if not columns:
        raise ValueError("a database needs at least one column")
    return True


def db_create(vault, title, columns, parent=""):
    """Create a database page and its sidecar; returns the page's vault path."""
    check_columns(columns)
    rel = new_page(vault, title, parent=parent)
    head, body = split_frontmatter(open(vault.path_of(rel), encoding="utf-8").read())
    head = (head + "\ntype: database").strip("\n")
    vault.write(rel, "---\n%s\n---\n%s" % (head, body if body.startswith("\n") else "\n" + body))
    db_save(vault, rel, {"columns": columns, "rows": [], "views": []})
    return rel


def _coerce(kind, value, column):
    if kind == "number":
        if isinstance(value, bool):
            raise ValueError("%s is a number column, not a checkbox" % column["name"])
        if isinstance(value, (int, float)):
            return value
        text = str(value).strip()
        try:
            return float(text) if "." in text else int(text)
        except ValueError:
            raise ValueError("%s needs a number, got %r" % (column["name"], value))
    if kind == "checkbox":
        if isinstance(value, bool):
            return value
        raise ValueError("%s needs true or false, got %r" % (column["name"], value))
    if kind == "select":
        options = list(column.get("options") or [])
        if options and value not in options:
            raise ValueError("%s must be one of %s, got %r"
                             % (column["name"], ", ".join(options), value))
        return value
    if kind == "relation":
        if not isinstance(value, list):
            raise ValueError("%s holds a list of row ids" % column["name"])
        return [str(v) for v in value]
    return "" if value is None else str(value)


def db_add_row(vault, rel, values):
    """Add a row. An unknown column or a value of the wrong type is refused."""
    data = db_load(vault, rel)
    by_name = {c["name"].lower(): c for c in data["columns"]}
    row = {"id": "r%d" % (len(data["rows"]) + 1)}
    for key, val in (values or {}).items():
        col = by_name.get(str(key).lower())
        if col is None:
            raise ValueError("no column called %r in this database" % key)
        row[col["name"]] = _coerce(col["type"], val, col)
    data["rows"].append(row)
    db_save(vault, rel, data)
    return row


def db_update_row(vault, rel, row_id, values):
    data = db_load(vault, rel)
    by_name = {c["name"].lower(): c for c in data["columns"]}
    for row in data["rows"]:
        if row.get("id") != row_id:
            continue
        for key, val in (values or {}).items():
            col = by_name.get(str(key).lower())
            if col is None:
                raise ValueError("no column called %r in this database" % key)
            row[col["name"]] = _coerce(col["type"], val, col)
        db_save(vault, rel, data)
        return row
    raise KeyError("no row %r" % row_id)


def db_delete_row(vault, rel, row_id):
    data = db_load(vault, rel)
    keep = [r for r in data["rows"] if r.get("id") != row_id]
    if len(keep) == len(data["rows"]):
        raise KeyError("no row %r" % row_id)
    data["rows"] = keep
    db_save(vault, rel, data)
    return True


def _matches(row, f):
    """One filter against one row. An unknown column matches nothing, not everything."""
    col = f.get("column")
    op = (f.get("op") or "is").strip().lower()
    want = f.get("value")
    have = row.get(col)
    if op == "is empty":
        return have in (None, "", [], False)
    if op == "is not empty":
        return have not in (None, "", [], False)
    if op == "contains":
        return str(want or "").lower() in str(have or "").lower()
    if op == "is not":
        return have != want
    if op == ">":
        return _num(have) is not None and _num(want) is not None and _num(have) > _num(want)
    if op == "<":
        return _num(have) is not None and _num(want) is not None and _num(have) < _num(want)
    return have == want


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def view_apply(rows, view):
    """A view is a filter and a sort over the same rows; the rows are never copied.

    Sorting is stable and a value that cannot be compared (a number column with a
    blank cell) goes last in both directions: a blank must not jump to the top
    just because the sort was flipped.
    """
    out = list(rows or [])
    for f in (view or {}).get("filter") or []:
        out = [r for r in out if _matches(r, f)]
    for s in reversed((view or {}).get("sort") or []):
        col = s.get("column")
        desc = bool(s.get("desc"))

        def key(r, col=col):
            v = r.get(col)
            n = _num(v)
            if n is not None:
                return (0, n, "")
            if v in (None, ""):
                return (2, 0, "")
            return (1, 0, str(v))

        out.sort(key=key, reverse=desc)
        if desc:
            out.sort(key=lambda r, col=col: r.get(col) in (None, ""))
    return out


def db_relation_titles(vault, rel, column):
    """For a relation column: (row id, title of the row it points at, page title).

    The target is the database page named in the column's "database" key. A row id
    that no longer exists comes back with an empty title, so a deleted row shows as
    a broken link instead of vanishing from the cell.
    """
    data = db_load(vault, rel)
    col = next((c for c in data["columns"]
                if c["name"].lower() == str(column).lower()), None)
    if col is None or col.get("type") != "relation":
        raise ValueError("%r is not a relation column" % column)
    target = str(col.get("database") or "")
    tdata = db_load(vault, target) if target else {"rows": []}
    titles = {r.get("id"): row_title(tdata, r) for r in tdata["rows"]}
    out = []
    for row in data["rows"]:
        for rid in row.get(col["name"]) or []:
            out.append((row.get("id"), rid, titles.get(rid, "")))
    return out


def row_title(data, row):
    """What a row is called in a link: its title column, else its first text column."""
    cols = data.get("columns") or []
    named = [c for c in cols if str(c.get("name", "")).lower() in ("title", "name")]
    for c in named or [c for c in cols if c.get("type") == "text"]:
        val = row.get(c["name"])
        if val not in (None, ""):
            return str(val)
    return row.get("id", "")
