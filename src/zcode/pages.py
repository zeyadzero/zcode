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

INDENT = "  "


_PREFIXES = [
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


def block_kind(line):
    """What kind of block this line is, read off its own prefix."""
    for name, rx in _PREFIXES:
        if rx.match(line):
            return name
    return "paragraph"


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
