#!/usr/bin/env python3
"""A mind map: one topic in the middle, its branches around it, arrows between.

Row 41 / Miro's last item. Measured, not eyeballed: every branch sits at the same
distance from the topic (the radius), no two branches land on the same point, each
branch has exactly one arrow and it points away from the topic. The measurement is
then run on a deliberately broken map (radius 0) and has to go red, so the numbers
below are not a check that can never fail.
"""
import json
import math
import os
import sys

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import canvasdoc

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def mid(n):
    return (n["x"] + n["width"] / 2.0, n["y"] + n["height"] / 2.0)


def measure(doc, centre_id):
    """Distance of each branch from the topic, and how many sit on the same point."""
    nodes = {n["id"]: n for n in doc["nodes"]}
    c = mid(nodes[centre_id])
    dists, spots = [], {}
    for n in doc["nodes"]:
        if n["id"] == centre_id:
            continue
        m = mid(n)
        dists.append(round(math.hypot(m[0] - c[0], m[1] - c[1]), 2))
        spots[(n["x"], n["y"])] = spots.get((n["x"], n["y"]), 0) + 1
    return dists, spots


TOPIC = "خطة الشهر"
BRANCHES = ["الشغل", "البيت", "الصحة", "المصاريف"]
R = 360

doc = canvasdoc.blank()
centre, made = canvasdoc.mindmap(doc, TOPIC, BRANCHES, 40, 40, radius=R)
ck(len(doc["nodes"]) == 5, "five cards: the topic and four branches")
ck(len(made) == 4, "four branches made")
ck([n["text"] for n in made] == BRANCHES, "the branches keep the order they were written in")
ck(centre["text"] == TOPIC, "the topic is the middle card")
ck(len(doc["edges"]) == 4, "four arrows")

dists, spots = measure(doc, centre["id"])
ck(all(abs(d - R) <= 1 for d in dists), "every branch is the radius away from the topic: %r" % (dists,))
ck(len(spots) == 4, "no two branches on the same point: %r" % (spots,))
ck(all(v == 1 for v in spots.values()), "each point holds one card")

out = [e for e in doc["edges"] if e.get("fromNode") == centre["id"]]
ck(len(out) == 4, "all four arrows start at the topic")
ck(sorted(e["toNode"] for e in out) == sorted(n["id"] for n in made),
   "one arrow to each branch, none twice")
ck(all(isinstance(n["x"], int) and isinstance(n["y"], int) for n in doc["nodes"]),
   "positions are whole numbers, so a save does not move anything")

# a branch above the topic gets its arrow from the topic's top-ish side
top = [n for n in made if n["text"] == "الشغل"][0]
ck(top["y"] + top["height"] / 2 < centre["y"], "the first branch is above the topic")

# what is on the board is what a saved file holds
tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "mm_4011.zcanvas")
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(doc, f, ensure_ascii=False)
back = canvasdoc.load(tmp)
ck([(n["id"], n["x"], n["y"]) for n in back["nodes"]] ==
   [(n["id"], n["x"], n["y"]) for n in doc["nodes"]], "saving and reading back keeps every position")
os.unlink(tmp)

# the guard can go red: a map with no radius puts every branch on the topic
flat = canvasdoc.blank()
c2, _ = canvasdoc.mindmap(flat, TOPIC, BRANCHES, 40, 40, radius=0)
d2, s2 = measure(flat, c2["id"])
ck(not all(abs(d - R) <= 1 for d in d2), "radius 0 is caught by the distance check: %r" % (d2,))
ck(len(s2) == 1, "radius 0 stacks all four on one point, and the spread check sees it")

if fails:
    print("smoke_4011_mindmap: %d checks, %d failed" % (checks, len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("smoke_4011_mindmap: %d checks, all green" % checks)
