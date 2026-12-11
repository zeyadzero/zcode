"""Canvas documents: a board of notes and arrows that survives a round trip.

No Qt here: this is the file, and the board widget is a separate piece of work."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import canvasdoc as C

fails, checks = [], 0
def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "board.canvas")

# a file that is not there is an empty board, not an error
doc = C.load(path)
ck(doc == {"nodes": [], "edges": []}, "a missing file loaded as %r" % doc)
ck(C.stamps(doc) == (0, 0), "an empty board counted %r" % (C.stamps(doc),))

a = C.add_text(doc, "الفكرة الأولى", x=40, y=60)
b = C.add_file(doc, "notes/weekly.md", x=400, y=60)
c = C.add_link(doc, "https://example.com", x=40, y=300)
ck(len({a["id"], b["id"], c["id"]}) == 3, "three nodes got duplicate ids")
ck(a["type"] == "text" and a["text"] == "الفكرة الأولى", "the text card holds %r" % a)
ck(b["type"] == "file" and b["file"] == "notes/weekly.md", "the file card holds %r" % b)
ck(c["type"] == "link" and c["url"] == "https://example.com", "the link card holds %r" % c)

e1 = C.connect(doc, a["id"], b["id"], label="بيودي على")
e2 = C.connect(doc, b["id"], c["id"])
ck(e1["fromNode"] == a["id"] and e1["toNode"] == b["id"], "the arrow is not between a and b")
ck(e1["label"] == "بيودي على", "the arrow lost its label: %r" % e1)
ck(e2.get("label") is None, "an arrow with no label grew one: %r" % e2)
ck(C.stamps(doc) == (3, 2), "the board counted %r, expected (3, 2)" % (C.stamps(doc),))

# an arrow to nothing is refused
try:
    C.connect(doc, a["id"], "nope")
    ck(False, "an arrow to a node that is not there was accepted")
except KeyError:
    ck(True, "an arrow to a node that is not there is refused")

# a field this app does not know survives the round trip
a["color"] = "3"
a["unknown_field"] = {"deep": [1, 2]}
doc["view"] = {"zoom": 1.25}
C.save(path, doc)
back = C.load(path)
ck(back["view"] == {"zoom": 1.25}, "the file-level view was dropped: %r" % back.get("view"))
ck(C.node(back, a["id"]).get("unknown_field") == {"deep": [1, 2]},
   "an unknown node field was dropped on save")
ck(C.node(back, a["id"]).get("color") == "3", "the node colour was dropped on save")
ck(C.stamps(back) == (3, 2), "the round trip changed the counts: %r" % (C.stamps(back),))

# it is real JSON on disk, with the Arabic intact
raw = open(path, encoding="utf-8").read()
parsed = json.loads(raw)
ck(parsed["nodes"][0]["text"] == "الفكرة الأولى", "the Arabic text did not survive on disk")
ck("\u0627\u0644" in raw, "the file on disk is escaped instead of readable Arabic")

# a file that is not JSON raises instead of silently becoming an empty board
bad = os.path.join(tmp, "bad.canvas")
open(bad, "w", encoding="utf-8").write("{not json")
try:
    C.load(bad)
    ck(False, "a broken canvas file loaded as if it were empty")
except ValueError:
    ck(True, "a broken canvas file raises instead of loading as an empty board")

# a board that is a list, not an object, is refused too
bad2 = os.path.join(tmp, "bad2.canvas")
open(bad2, "w", encoding="utf-8").write("[1, 2, 3]")
try:
    C.load(bad2)
    ck(False, "a canvas that is a list loaded as a board")
except ValueError:
    ck(True, "a canvas that is a list is refused as a board")

# moving a node, and the problems the board can name
C.move(back, b["id"], 900, 120)
ck(C.node(back, b["id"])["x"] == 900, "the move did not take")
try:
    C.move(back, "nope", 0, 0)
    ck(False, "moving a node that is not there did not raise")
except KeyError:
    ck(True, "moving a node that is not there raises")

ck(C.problems(back) == [], "a good board reported problems: %r" % C.problems(back))
back["nodes"].append({"id": "x", "type": "text", "x": 0, "y": 0})
back["edges"].append({"id": "e9", "fromNode": "x", "toNode": "gone"})
probs = C.problems(back)
ck(any("gone" in p for p in probs), "an arrow to a missing node was not reported: %r" % probs)
back["nodes"].append({"id": "x", "type": "text"})
ck(any("share the id" in p for p in C.problems(back)), "a duplicate id was not reported")
back["nodes"].append({"id": "y", "type": "movie"})
ck(any("unknown type" in p for p in C.problems(back)), "an unknown node type was not reported")
back["nodes"].append({"id": "z", "type": "file"})
ck(any("file with no file" in p for p in C.problems(back)), "a file card with no file was not reported")

# removing a node takes its arrows with it
doc2 = C.blank()
n1 = C.add_text(doc2, "one")
n2 = C.add_text(doc2, "two")
n3 = C.add_text(doc2, "three")
C.connect(doc2, n1["id"], n2["id"])
C.connect(doc2, n2["id"], n3["id"])
ck(C.stamps(doc2) == (3, 2), "setup counted %r" % (C.stamps(doc2),))
ck(C.remove_node(doc2, n2["id"]) is True, "removing a node said it was not there")
ck(C.stamps(doc2) == (2, 0), "removing the middle node left %r" % (C.stamps(doc2),))
ck(C.remove_node(doc2, n2["id"]) is False, "removing it twice said it worked again")

# the backup keeps what was there before a save
C.save(path, doc, backup=True)
ck(os.path.exists(path + ".bak"), "no backup was written")
ck(json.loads(open(path + ".bak", encoding="utf-8").read())["view"] == {"zoom": 1.25},
   "the backup does not hold the previous board")

ck(C.default_name().endswith(".canvas"), "a new board would be named %r" % C.default_name())

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
