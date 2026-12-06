"""Notes (Obsidian-style vault) reading: notes, wikilinks, tags, graph, search.

Pure logic, no Qt: the Notes page draws what these functions return, so the same
code can be tested without a screen.
"""
import os
import re

SKIP_DIRS = {".obsidian", ".git", ".trash", "node_modules"}
NOTE_EXT = (".md", ".markdown")

WIKILINK = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|([^\]]*))?\]\]")
MDLINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+\.md)\)")
TAG = re.compile(r"(?:^|\s)#([A-Za-z0-9_\-/]{2,})")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def iter_notes(folder):
    """Every markdown file under folder, skipping Obsidian's own hidden folders."""
    out = []
    for root, dirs, files in os.walk(folder or ""):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(files):
            if f.lower().endswith(NOTE_EXT):
                out.append(os.path.join(root, f))
    return out


def note_id(folder, path):
    """Vault-relative name without extension: what [[links]] point at."""
    rel = os.path.relpath(path, folder or os.path.dirname(path))
    return os.path.splitext(rel)[0].replace(os.sep, "/")


def parse_note(folder, path):
    """One note: id, title, headings, links (targets as written), tags, lines."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    lines = text.splitlines()
    title, headings = os.path.basename(path)[:-3], []
    for i, ln in enumerate(lines):
        m = HEADING.match(ln)
        if m:
            headings.append((len(m.group(1)), m.group(2).strip(), i + 1))
    if headings and headings[0][0] == 1:
        title = headings[0][1]
    links = [m.group(1).strip() for m in WIKILINK.finditer(text)]
    links += [m.group(1).strip()[:-3] for m in MDLINK.finditer(text)]
    tags = sorted({m.group(1) for m in TAG.finditer(text)})
    return {"id": note_id(folder, path), "path": path, "title": title,
            "headings": headings, "links": links, "tags": tags, "lines": lines}


def read_vault(folder):
    """All notes in the vault, in path order."""
    return [n for n in (parse_note(folder, p) for p in iter_notes(folder)) if n]


def build_graph(folder):
    """nodes = notes, edges = resolved links, unresolved = links pointing nowhere.
    A link may be written with or without its folder: both resolve by id tail."""
    notes = read_vault(folder)
    by_id = {n["id"].lower(): n["id"] for n in notes}
    by_name = {}
    for n in notes:
        by_name.setdefault(n["id"].split("/")[-1].lower(), n["id"])
    nodes = [{"id": n["id"], "title": n["title"], "tags": n["tags"],
              "links": len(n["links"])} for n in notes]
    edges, unresolved = [], []
    for n in notes:
        for t in n["links"]:
            t2 = t.lower().rstrip("/")
            dst = by_id.get(t2) or by_name.get(t2.split("/")[-1])
            if dst and dst != n["id"]:
                edges.append((n["id"], dst))
            elif not dst:
                unresolved.append((n["id"], t))
    return {"nodes": nodes, "edges": edges, "unresolved": unresolved}


def search(folder, query, case=False, limit=200):
    """Hits inside notes: file, 1-based line number, the line, and the column.
    Matches the note text, not just the file name."""
    q = (query or "").strip()
    if not q:
        return []
    hits, needle = [], q if case else q.lower()
    for n in read_vault(folder):
        for i, ln in enumerate(n["lines"], 1):
            hay = ln if case else ln.lower()
            col = hay.find(needle)
            if col >= 0:
                hits.append({"id": n["id"], "path": n["path"], "line": i,
                             "col": col + 1, "text": ln.strip()})
                if len(hits) >= limit:
                    return hits
    return hits


def backlinks(folder, note):
    """Notes that link to `note` (by id or bare name)."""
    g = build_graph(folder)
    want = note.lower().split("/")[-1]
    return sorted({a for a, b in g["edges"] if b.lower().split("/")[-1] == want})


def tag_index(folder):
    """tag -> list of note ids carrying it."""
    out = {}
    for n in read_vault(folder):
        for t in n["tags"]:
            out.setdefault(t, []).append(n["id"])
    return {k: sorted(v) for k, v in sorted(out.items())}
