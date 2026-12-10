"""Canvas documents: the .canvas file behind a board of notes and arrows.

The file is JSON with two lists, nodes and edges, the same shape Obsidian writes,
so a board made here opens there and the other way round. This module holds no
Qt: it is the document, and the board widget draws what it hands over.

Nothing here decides what a node means. A node keeps every key it came with, so
a field this app does not understand yet survives a round trip instead of being
dropped on save.
"""
import json
import math
import os
import time
import uuid

NODE_TYPES = ("text", "file", "link", "group", "sticky", "frame")

# sticky notes: a card that reads as a note on the board, not as a box. The colour
# is the note's own, so a board can be grouped by colour without an extra field.
STICKY_COLORS = ("#ffd966", "#ff9e9e", "#9ee7a0", "#9ec9ff")


def new_id(prefix="n"):
    """An id nobody else will pick: the millisecond plus a short random tail."""
    return "%s%s" % (prefix, uuid.uuid4().hex[:12])


def blank():
    """An empty board."""
    return {"nodes": [], "edges": []}


def load(path):
    """Read a canvas file. A file that is not there is an empty board; a file that
    is not JSON raises, because guessing would overwrite what is in it."""
    if not os.path.exists(path):
        return blank()
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("%s does not hold a canvas" % path)
    doc = dict(data)
    doc["nodes"] = [dict(n) for n in data.get("nodes") or [] if isinstance(n, dict)]
    doc["edges"] = [dict(e) for e in data.get("edges") or [] if isinstance(e, dict)]
    return doc


def save(path, doc, backup=False):
    """Write the board, through a temp file so a crash cannot leave half a canvas.

    backup=True keeps the file that was there as <name>.bak first."""
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    if backup and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
        with open(path + ".bak", "w", encoding="utf-8") as fh:
            fh.write(old)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def node(doc, node_id):
    for n in doc["nodes"]:
        if n.get("id") == node_id:
            return n
    return None


def add_text(doc, text, x=0, y=0, width=250, height=140):
    """A card of text on the board."""
    n = {"id": new_id(), "type": "text", "text": text, "x": x, "y": y,
         "width": width, "height": height}
    doc["nodes"].append(n)
    return n


def add_sticky(doc, text, x=0, y=0, color=None, width=200, height=150):
    """A sticky note: a card that is a note, with its own colour.

    Same JSON shape as every other node, so a board written here still opens
    anywhere else; the colour is a key the other reader can ignore."""
    n = {"id": new_id("s"), "type": "sticky", "text": text, "x": x, "y": y,
         "width": width, "height": height,
         "color": color or STICKY_COLORS[0]}
    doc["nodes"].append(n)
    return n


def add_frame(doc, title, x=0, y=0, width=600, height=400):
    """An area on the board: a titled region the cards stand on.

    It is a node like the rest, so it saves and reloads with the board; a reader
    that does not know the type still sees a rectangle with a title."""
    n = {"id": new_id("fr"), "type": "frame", "title": title, "x": x, "y": y,
         "width": width, "height": height}
    doc["nodes"].append(n)
    return n


def add_file(doc, rel, x=0, y=0, width=400, height=400):
    """A note from the library, drawn on the board as itself."""
    n = {"id": new_id("f"), "type": "file", "file": rel, "x": x, "y": y,
         "width": width, "height": height}
    doc["nodes"].append(n)
    return n


def add_link(doc, url, x=0, y=0, width=400, height=300):
    n = {"id": new_id("l"), "type": "link", "url": url, "x": x, "y": y,
         "width": width, "height": height}
    doc["nodes"].append(n)
    return n


def connect(doc, from_id, to_id, label="", from_side="right", to_side="left"):
    """An arrow between two nodes. Refuses an arrow to nothing: a line to a node
    that is not there is a line the board cannot draw."""
    for end in (from_id, to_id):
        if node(doc, end) is None:
            raise KeyError(end)
    e = {"id": new_id("e"), "fromNode": from_id, "toNode": to_id,
         "fromSide": from_side, "toSide": to_side}
    if label:
        e["label"] = label
    doc["edges"].append(e)
    return e


def move(doc, node_id, x, y):
    n = node(doc, node_id)
    if n is None:
        raise KeyError(node_id)
    n["x"], n["y"] = x, y
    return n


def remove_node(doc, node_id):
    """Take a node off the board and every arrow that touched it."""
    before = len(doc["nodes"])
    doc["nodes"] = [n for n in doc["nodes"] if n.get("id") != node_id]
    doc["edges"] = [e for e in doc["edges"]
                    if e.get("fromNode") != node_id and e.get("toNode") != node_id]
    return len(doc["nodes"]) != before


def problems(doc):
    """What is wrong with the board, in plain words, so the app can say it instead
    of drawing something broken."""
    out = []
    ids = [n.get("id") for n in doc["nodes"]]
    seen = set()
    for i, nid in enumerate(ids):
        if not nid:
            out.append("node %d has no id" % i)
        elif nid in seen:
            out.append("two nodes share the id %s" % nid)
        seen.add(nid)
    for n in doc["nodes"]:
        t = n.get("type")
        if t and t not in NODE_TYPES:
            out.append("node %s has the unknown type %r" % (n.get("id"), t))
        if t == "file" and not n.get("file"):
            out.append("node %s is a file with no file" % n.get("id"))
        if t == "link" and not n.get("url"):
            out.append("node %s is a link with no url" % n.get("id"))
    for e in doc["edges"]:
        for end in ("fromNode", "toNode"):
            if e.get(end) not in seen:
                out.append("edge %s points at %r, which is not on the board"
                           % (e.get("id"), e.get(end)))
    return out


def stamps(doc):
    """Counts for a status line: how many cards, how many arrows."""
    return len(doc["nodes"]), len(doc["edges"])


# A board that starts as something, not as an empty sheet. Every template is data:
# nodes in the same shape the file keeps, so what a template puts down is exactly
# what a hand-made board would hold, and it saves and reopens like one.
TEMPLATES = (
    ("مراجعة | retro", (
        ("sticky", "أخد وقت | went well", "#9ee7a0"),
        ("sticky", "وقّفنا | blocked", "#ff9e9e"),
        ("sticky", "هنجرب المرة الجاية | try next", "#ffd966"),
    )),
    ("خطة إطلاق | launch plan", (
        ("frame", "مرحلة النشر | release", None),
        ("sticky", "جرّب على staging", "#ffd966"),
        ("sticky", "بعد ما التستات تعدّي", "#9ee7a0"),
        ("sticky", "رجّع النسخة لو حصلت مشكلة", "#ff9e9e"),
    )),
    ("مخطط سير | flow", (
        ("text", "الفكرة", None),
        ("text", "التنفيذ", None),
        ("text", "المراجعة", None),
    )),
)
TEMPLATE_ARROWS = {"مخطط سير | flow": ((0, 1), (1, 2))}


def template_names():
    return [name for name, _nodes in TEMPLATES]


def apply_template(doc, name, x=40, y=40, tr=None):
    """Put a template on the board at a corner, and return what it made.

    The nodes are laid out left to right with a gap, and the frame of a template
    is made last and pushed behind, so the notes of the template stand on it."""
    spec = None
    for nm, nodes in TEMPLATES:
        if nm == name:
            spec = nodes
            break
    if spec is None:
        raise KeyError(name)
    # the template's words are written as an "ar | en" pair, and the board's own
    # content must hold one language: the pair is resolved here, by the caller's
    # translator, instead of landing on a note as "أخد وقت | went well" (seen on
    # the frame, 10 Dec 05:21)
    _t = tr or (lambda s: s)
    made, frames = [], []
    cx = x
    for kind, text, color in spec:
        text = _t(text)
        if kind == "frame":
            n = add_frame(doc, text, x - 20, y - 40, 700, 300)
            frames.append(n)
        elif kind == "sticky":
            n = add_sticky(doc, text, cx, y, color)
            cx += 200 + 24
        else:
            n = add_text(doc, text, cx, y)
            cx += 250 + 24
        made.append(n)
    for a, b in TEMPLATE_ARROWS.get(name, ()):
        connect(doc, made[a]["id"], made[b]["id"])
    return made


def add_comment(doc, node_id, text, at=None):
    """A comment on a card: kept on the node, in the same file.

    A board read by someone else still shows the card; the comments ride along as
    a key they can ignore, which is the same bargain every other node key makes."""
    n = node(doc, node_id)
    if n is None:
        raise KeyError(node_id)
    text = (text or "").strip()
    if not text:
        raise ValueError("an empty comment")
    cm = n.setdefault("comments", [])
    entry = {"text": text, "at": at or time.strftime("%Y-%m-%d %H:%M")}
    cm.append(entry)
    return entry


def comments_of(doc, node_id):
    n = node(doc, node_id)
    return list((n or {}).get("comments") or [])


def mindmap(doc, topic, branches, x=40, y=40, radius=360, width=260, height=120):
    """A topic with its branches around it, joined by arrows.

    The branches sit on a circle, evenly spaced, starting at the top and going
    round: a map read in one direction is a map someone can follow, where a pile of
    cards around a centre is not. Positions are integers, so the file does not
    change shape between one save and the next."""
    branches = [b.strip() for b in branches if str(b).strip()]
    # the topic sits one radius in, so no branch can land at a negative position
    mx, my = x + radius, y + radius
    centre = add_text(doc, topic, mx, my, width=width, height=height)
    made = []
    n = max(1, len(branches))
    for i, b in enumerate(branches):
        ang = math.radians(-90 + i * 360.0 / n)
        cx = int(round(mx + radius * math.cos(ang)))
        cy = int(round(my + radius * math.sin(ang)))
        child = add_text(doc, b, cx, cy, width=width, height=height)
        # the arrow leaves the side facing the branch, so it does not cross the card
        if cx + width / 2 < mx + width / 2:
            connect(doc, centre["id"], child["id"], from_side="left", to_side="right")
        else:
            connect(doc, centre["id"], child["id"], from_side="right", to_side="left")
        made.append(child)
    return centre, made


def slides(doc):
    """The cards as a run of slides, in the order the board reads.

    A presentation follows what the board already says: top to bottom, then left to
    right. Areas are floors and are not slides. Every slide keeps the card's own
    words and colour, so a sticky is shown as the note it is."""
    out = []
    for n in doc["nodes"]:
        if n.get("type") == "frame":
            continue
        text = n.get("text") or n.get("file") or n.get("url") or ""
        if not str(text).strip():
            continue
        out.append({"text": str(text), "color": n.get("color"),
                    "x": int(n.get("x") or 0), "y": int(n.get("y") or 0)})
    out.sort(key=lambda s: (s["y"], s["x"]))
    return out


def tidy(doc, gap=24, per_row=4):
    """Put the cards in a grid, keeping the order the reader already sees.

    The order is by the card's own place on the board (top to bottom, then left to
    right), so tidying a board that was arranged by hand does not shuffle it: it
    only squares it up. Areas are floors, not cards, and they are left where they
    are - moving a floor would carry nothing with it."""
    cards = [n for n in doc["nodes"] if n.get("type") != "frame"]
    if not cards:
        return 0
    cards.sort(key=lambda n: (int(n.get("y") or 0), int(n.get("x") or 0)))
    x0 = min(int(n.get("x") or 0) for n in cards)
    y0 = min(int(n.get("y") or 0) for n in cards)
    col_w = max(int(n.get("width") or 250) for n in cards)
    row_h = max(int(n.get("height") or 140) for n in cards)
    for i, n in enumerate(cards):
        r, c = divmod(i, max(1, int(per_row)))
        n["x"] = x0 + c * (col_w + gap)
        n["y"] = y0 + r * (row_h + gap)
    return len(cards)


def default_name():
    """A file name for a new board."""
    return time.strftime("canvas-%Y-%m-%d-%H%M.canvas")
