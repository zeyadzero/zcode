"""The markdown vault: notes on disk, links between them, and the queries the
UI needs. No UI here, no network, no database - just the folder of .md files.

Everything is plain text on disk so a vault stays readable and portable.
"""

import datetime
import os
import re

WIKILINK = re.compile(r"!?\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|([^\]]*))?\]\]")
TAG = re.compile(r"(?<![\w#])#([A-Za-z0-9_\-/]+)")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE = re.compile(r"^(```|~~~)")


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def split_frontmatter(text):
    """('---' yaml block, body). The block is returned raw; the caller parses it."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            head = text[3:end].strip("\n")
            body = text[end + 4:]
            if body.startswith("\n"):
                body = body[1:]
            return head, body
    return "", text


def _prop_line(key, value):
    """One frontmatter line for a value, written the way parse_properties reads it."""
    if isinstance(value, bool):
        return "%s: %s" % (key, "true" if value else "false")
    if isinstance(value, (list, tuple)):
        return "%s: [%s]" % (key, ", ".join(str(v) for v in value))
    if value is None:
        return "%s:" % key
    return "%s: %s" % (key, value)


def set_properties(text, props):
    """Rewrite the frontmatter from a {key: value} map, keeping the note as it is.

    Keys that were already there keep their place, a key that is new goes at the
    end, and a key mapped to None is removed. A note with no frontmatter gets one
    with the same keys. Comment lines in the block are left alone, and the body is
    never touched: a properties box that reorders or reformats the note under the
    writer is worse than no box."""
    head, body = split_frontmatter(text or "")
    order, kept_comments = [], []
    for line in (head or "").splitlines():
        raw = line.rstrip()
        if not raw.strip():
            continue
        if raw.lstrip().startswith("#"):
            kept_comments.append(raw)
            continue
        if ":" in raw:
            k = raw.split(":", 1)[0].strip()
            if k and k not in order:
                order.append(k)
    lines = list(kept_comments)
    for k in order:
        if k in props and props[k] is not None:
            lines.append(_prop_line(k, props[k]))
    for k, v in props.items():
        if v is None or k in order:
            continue
        lines.append(_prop_line(k, v))
    if not lines:
        # nothing left to say: the block goes away whole, because an empty
        # "---\n---" header is not a header and split_frontmatter stops finding it
        return body[1:] if body.startswith("\n") else body
    # the writer has to hand split_frontmatter back the same body: it strips one
    # newline after the closing dashes, so exactly one is added here
    return "---\n" + "\n".join(lines) + "\n---" + "\n" + body


def parse_properties(text):
    """YAML frontmatter, flat keys only: enough for typed properties."""
    head, _ = split_frontmatter(text)
    props = {}
    for line in head.splitlines():
        line = line.rstrip()
        if not line or line.lstrip().startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            props[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        elif v.lower() in ("true", "false"):
            props[k] = v.lower() == "true"
        elif v == "":
            props[k] = ""
        else:
            try:
                props[k] = int(v)
            except ValueError:
                try:
                    props[k] = float(v)
                except ValueError:
                    props[k] = v.strip("'\"")
    return props


def strip_code(text):
    """Body with fenced code removed, so tags and links inside code do not count."""
    out, inside = [], False
    for line in text.splitlines():
        if FENCE.match(line.strip()):
            inside = not inside
            continue
        if not inside:
            out.append(line)
    return "\n".join(out)


class Vault:
    def __init__(self, root):
        # An unopened vault has no folder. os.path.abspath("") would silently
        # adopt the process working directory and list its .md files.
        self.root = os.path.abspath(root) if root else ""

    # -- the folder ----------------------------------------------------
    def exists(self):
        return os.path.isdir(self.root)

    def notes(self):
        """Every .md file in the vault, as paths relative to the root."""
        found = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            # templates/ is not a folder of notes: a template is a form to copy,
            # and letting it into the note list puts a hundred blanks in front of
            # the person looking for their own writing.
            dirnames[:] = [d for d in dirnames if not d.startswith(".")
                           and not (dirpath == self.root and d == self.TEMPLATE_DIR)]
            for fn in filenames:
                if fn.lower().endswith(".md"):
                    full = os.path.join(dirpath, fn)
                    found.append(os.path.relpath(full, self.root))
        return sorted(found)

    def path_of(self, rel):
        return os.path.join(self.root, rel)

    def name_of(self, rel):
        base = os.path.basename(rel)
        return base[:-3] if base.lower().endswith(".md") else base

    def read(self, rel):
        return _read(self.path_of(rel))

    def write(self, rel, text):
        _write(self.path_of(rel), text)
        return rel

    def create(self, rel, text=""):
        p = self.path_of(rel)
        if os.path.exists(p):
            raise FileExistsError(rel)
        _write(p, text)
        return rel

    # -- templates (row 39 / R35e) --------------------------------------
    TEMPLATE_DIR = "templates"

    def templates(self):
        """Template names: every .md file under templates/, without the suffix."""
        d = os.path.join(self.root, self.TEMPLATE_DIR)
        if not os.path.isdir(d):
            return []
        return sorted(fn[:-3] for fn in os.listdir(d)
                      if fn.lower().endswith(".md") and os.path.isfile(os.path.join(d, fn)))

    def template_text(self, name):
        return _read(os.path.join(self.root, self.TEMPLATE_DIR, name + ".md"))

    def fill_template(self, text, title, day=None):
        """Replace the two placeholders a template can use, and nothing else.

        Only {{title}} and {{date}} are substituted. A template that wants a
        value the app does not know keeps its placeholder visible, so the person
        writing sees what is still to fill instead of a silently blank line.
        """
        day = day or datetime.date.today()
        return (text.replace("{{title}}", title)
                    .replace("{{date}}", day.isoformat()))

    def new_from_template(self, name, rel, day=None):
        """Create `rel` from template `name`. Refuses to overwrite an existing note."""
        body = self.fill_template(self.template_text(name), self.name_of(rel), day)
        return self.create(rel, body)

    # -- daily notes (row 39 / R35e) ------------------------------------
    DAILY_DIR = "daily"

    def daily_rel(self, day=None):
        """Today's note as a vault-relative path: daily/YYYY-MM-DD.md."""
        day = day or datetime.date.today()
        return "%s/%s.md" % (self.DAILY_DIR, day.isoformat())

    def daily_note(self, day=None, template=None):
        """Return (rel, created) for the day's note, creating it the first time.

        A note that already exists is never rewritten: pressing the button in the
        afternoon must not erase what was written in the morning. When the vault
        has a templates/daily.md it is used as the day's page, with {{title}} and
        {{date}} filled; with no template the note starts with its own date as a
        heading, so it reads as a page and not as an empty file named after a day.
        """
        day = day or datetime.date.today()
        rel = self.daily_rel(day)
        if os.path.exists(self.path_of(rel)):
            return rel, False
        if template is None and "daily" in self.templates():
            template = self.fill_template(self.template_text("daily"),
                                          self.name_of(rel), day)
        _write(self.path_of(rel), template if template else "# %s\n\n" % day.isoformat())
        return rel, True

    # -- bookmarks (row 39 / R35d) --------------------------------------
    # A star is a pointer to a note, not a copy of it: it lives in the library's
    # own hidden folder so it travels with the notes and never edits their text.
    BOOKMARK_FILE = os.path.join(".zcode", "bookmarks.json")

    def _bookmark_path(self):
        return os.path.join(self.root, self.BOOKMARK_FILE)

    def bookmarks(self):
        """The starred notes as relative paths, in the order they were starred.

        A missing file means nothing is starred; a broken one means the same thing
        rather than an exception in the middle of drawing the list."""
        import json
        try:
            with open(self._bookmark_path(), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return []
        items = data.get("notes") if isinstance(data, dict) else data
        if not isinstance(items, list):
            return []
        return [x for x in items if isinstance(x, str) and x]

    def is_bookmarked(self, rel):
        return rel in self.bookmarks()

    def bookmark_notes(self):
        """Starred notes that still exist, so a deleted note leaves no dead star."""
        here = set(self.notes())
        return [r for r in self.bookmarks() if r in here]

    def _write_bookmarks(self, items):
        import json
        p = self._bookmark_path()
        os.makedirs(os.path.dirname(p) or self.root, exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"notes": items}, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, p)

    def toggle_bookmark(self, rel):
        """Star or unstar a note; True when it is starred afterwards."""
        items = self.bookmarks()
        if rel in items:
            self._write_bookmarks([x for x in items if x != rel])
            return False
        self._write_bookmarks(items + [rel])
        return True

    # -- snapshots (row 39 / R35h) --------------------------------------
    # A snapshot is the note's text at a moment, kept inside the library so it
    # travels with it. Restoring one takes a snapshot of what is being replaced,
    # so a restore is never a way to lose the paragraph you meant to keep.
    SNAPSHOT_DIR = os.path.join(".zcode", "snapshots")

    def _snapshot_dir(self, rel):
        flat = rel.replace(os.sep, "__").replace("/", "__")
        return os.path.join(self.root, self.SNAPSHOT_DIR, flat)

    def snapshot(self, rel, stamp=None):
        """Keep the note's text as it is now; returns the snapshot's path."""
        import time
        stamp = stamp or time.strftime("%Y-%m-%d-%H%M%S")
        d = self._snapshot_dir(rel)
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "%s.md" % stamp)
        n = 2
        while os.path.exists(path):
            path = os.path.join(d, "%s-%d.md" % (stamp, n))
            n += 1
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.read(rel))
        return path

    def snapshots(self, rel):
        """Snapshot paths for a note, newest first."""
        d = self._snapshot_dir(rel)
        try:
            names = [f for f in os.listdir(d) if f.lower().endswith(".md")]
        except OSError:
            return []
        rows = [os.path.join(d, f) for f in names]
        # newest first by when it was written: two snapshots in the same second get
        # a -2 suffix, and sorting the names alone would put the newer one second
        rows.sort(key=lambda p: (os.path.getmtime(p), os.path.basename(p)), reverse=True)
        return rows

    def restore_snapshot(self, rel, path):
        """Put a snapshot's text back into the note, keeping the current text first.

        Returns the snapshot path that holds the replaced text."""
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        keep = self.snapshot(rel)
        self.write(rel, text)
        return keep

    def rename(self, old, new):
        """Rename a note and repoint every link that named it.

        Refuses to overwrite another note: a rename that silently replaced the
        note already sitting at the new name would destroy it with no way back.
        """
        if new == old:
            return []
        if os.path.exists(self.path_of(new)):
            raise FileExistsError(new)
        old_name = self.name_of(old)
        os.makedirs(os.path.dirname(self.path_of(new)) or self.root, exist_ok=True)
        os.replace(self.path_of(old), self.path_of(new))
        # the star follows the note, otherwise renaming quietly unbookmarks it
        marks = self.bookmarks()
        if old in marks:
            self._write_bookmarks([new if x == old else x for x in marks])
        new_name = self.name_of(new)
        changed = []
        for rel in self.notes():
            text = self.read(rel)
            fixed = self.rewrite_links(text, old_name, new_name)
            if fixed != text:
                self.write(rel, fixed)
                changed.append(rel)
        return changed

    def delete(self, rel):
        """Move the note into the app trash (the same one the file tree uses) and
        return the batch folder, so it can be put back. None when the move failed."""
        from . import ztrash
        out = ztrash.move([self.path_of(rel)])
        # a star that points at a note in the trash is a dead end
        marks = self.bookmarks()
        if rel in marks:
            self._write_bookmarks([x for x in marks if x != rel])
        return out

    def resolve(self, name, current=None):
        """Find the note a [[name]] points at. Same folder first, then anywhere."""
        target = name.strip()
        if target.lower().endswith(".md"):
            target = target[:-3]
        notes = self.notes()
        by_name = {}
        for rel in notes:
            by_name.setdefault(self.name_of(rel).lower(), []).append(rel)
        hit = by_name.get(target.lower())
        if not hit:
            for rel in notes:
                if rel[:-3].lower() == target.lower():
                    return rel
            return None
        if current and len(hit) > 1:
            here = os.path.dirname(current)
            for rel in hit:
                if os.path.dirname(rel) == here:
                    return rel
        return hit[0]

    # -- links ---------------------------------------------------------
    def links(self, rel):
        """Outgoing [[links]] of one note, in order, with their alias."""
        text = strip_code(self.read(rel))
        out = []
        for m in WIKILINK.finditer(text):
            out.append((m.group(1).strip(), (m.group(2) or "").strip()))
        return out

    def backlinks(self, rel):
        """Notes that link to this one."""
        name = self.name_of(rel).lower()
        found = []
        for other in self.notes():
            if other == rel:
                continue
            for target, _alias in self.links(other):
                if self.name_of(target).lower() == name:
                    found.append(other)
                    break
        return found

    def unlinked_mentions(self, rel):
        """Notes that name this note in plain text without linking it."""
        name = self.name_of(rel)
        found = []
        for other in self.notes():
            if other == rel:
                continue
            body = strip_code(self.read(other))
            if name in body and not any(self.name_of(t).lower() == name.lower()
                                        for t, _a in self.links(other)):
                found.append(other)
        return found

    @staticmethod
    def rewrite_links(text, old_name, new_name):
        def sub(m):
            bang = "!" if m.group(0).startswith("!") else ""
            target = m.group(1)
            alias = m.group(2)
            if target.strip().lower() != old_name.lower():
                return m.group(0)
            return "%s[[%s%s]]" % (bang, new_name, ("|" + alias) if alias else "")
        return WIKILINK.sub(sub, text)

    # -- tags, headings, properties ------------------------------------
    def tags(self, rel):
        props = parse_properties(self.read(rel))
        found = set()
        for key in ("tags", "tag"):
            v = props.get(key)
            if isinstance(v, list):
                found.update(str(x).lstrip("#") for x in v)
            elif isinstance(v, str) and v:
                found.update(x.strip().lstrip("#") for x in v.split(",") if x.strip())
        body = strip_code(split_frontmatter(self.read(rel))[1])
        found.update(TAG.findall(body))
        return sorted(found)

    def tag_index(self):
        idx = {}
        for rel in self.notes():
            for t in self.tags(rel):
                idx.setdefault(t, []).append(rel)
        return {k: sorted(v) for k, v in sorted(idx.items())}

    def outline(self, rel):
        body = strip_code(split_frontmatter(self.read(rel))[1])
        out = []
        for line in body.splitlines():
            m = HEADING.match(line)
            if m:
                out.append((len(m.group(1)), m.group(2).strip()))
        return out

    # -- search --------------------------------------------------------
    def search(self, query="", regex=False, tag=None, folder=None, name=None):
        """Return [(rel, line number, line)] for the notes that match.

        query is plain text unless regex=True; tag and folder narrow the set.
        """
        hits = []
        pat = None
        if query:
            pat = re.compile(query if regex else re.escape(query),
                             re.IGNORECASE if not regex else 0)
        for rel in self.notes():
            if folder and not rel.startswith(folder.strip("/") + "/"):
                continue
            if name and name.lower() not in self.name_of(rel).lower():
                continue
            if tag and tag.lstrip("#") not in self.tags(rel):
                continue
            if not pat:
                hits.append((rel, 0, ""))
                continue
            for i, line in enumerate(self.read(rel).splitlines(), 1):
                if pat.search(line):
                    hits.append((rel, i, line.strip()))
        return hits
