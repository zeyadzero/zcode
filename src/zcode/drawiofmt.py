"""Diagram file formats for Z Draw: native .zdraw (JSON), draw.io .drawio/.xml
from .i18n import T
(mxGraph XML, both plain and deflate+base64 compressed variants), and Mermaid
.mmd flowchart import. Pure functions over the Z Draw model dict:
{"items": [{kind,label,x,y,w,h,color,layer,group,icon}], "edges": [{a,b,label,style,color}]}
Coordinates: Z Draw items are center-based; mxGraph geometry is top-left based.
"""
from .i18n import T   # every message in this module goes through T()
import base64
import re
import urllib.parse
import zlib
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, unescape

# drawio shape style per Z Draw kind
_KIND_STYLE = {
    "ellipse": "ellipse",
    "diamond": "rhombus",
    "database": "shape=cylinder3",
    "cache": "shape=cylinder3",
    "cloud": "cloud",
    "service": "rounded=1",
    "container": "rounded=1",
    "pod": "rounded=1",
    "vpc": "rounded=1",
    "subnet": "rounded=0",
    "text": "text",
}
_STYLE_KIND = [
    ("rhombus", "diamond"),
    ("cylinder3", "database"),
    ("cloud", "cloud"),
    ("ellipse", "ellipse"),
    ("text", "text"),
]

_EDGE_STYLE = {"straight": "", "ortho": "edgeStyle=orthogonalEdgeStyle;", "curved": "curved=1;"}


def _strip_html(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return unescape(s).strip()


def model_to_drawio(model, name="Page-1"):
    """Uncompressed .drawio (valid mxfile; draw.io opens it directly)."""
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for i, it in enumerate(model["items"]):
        cid = "n%d" % i
        style = _KIND_STYLE.get(it.get("kind"), "rounded=0") + ";whiteSpace=wrap;html=1;"
        if it.get("color"):
            style += "fillColor=%s;" % it["color"]
        label = escape(it.get("label", "")).replace("\n", "&lt;br&gt;")
        x = it["x"] - it.get("w", 140) / 2
        y = it["y"] - it.get("h", 64) / 2
        cells.append(
            '<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
            '<mxGeometry x="%.1f" y="%.1f" width="%.1f" height="%.1f" as="geometry"/></mxCell>'
            % (cid, label, escape(style), x, y, it.get("w", 140), it.get("h", 64)))
    for j, e in enumerate(model["edges"]):
        style = _EDGE_STYLE.get(e.get("style", "straight"), "") + "html=1;"
        if e.get("color"):
            style += "strokeColor=%s;" % e["color"]
        cells.append(
            '<mxCell id="e%d" value="%s" style="%s" edge="1" parent="1" source="n%d" target="n%d">'
            '<mxGeometry relative="1" as="geometry"/></mxCell>'
            % (j, escape(e.get("label", "")), escape(style), e["a"], e["b"]))
    model_xml = ('<mxGraphModel><root>%s</root></mxGraphModel>' % "".join(cells))
    # uncompressed draw.io files embed the model as a child element
    return ('<mxfile host="zcode" agent="z-code" version="1.0">'
            '<diagram name="%s">%s</diagram></mxfile>' % (escape(name), model_xml))


def _decode_diagram(text):
    """draw.io compresses the diagram: base64(raw-deflate(urlencode(xml)))."""
    raw = base64.b64decode(re.sub(r"\s", "", text))
    xml = zlib.decompress(raw, -15).decode("utf-8")
    return urllib.parse.unquote(xml)


def drawio_to_model(text):
    """Parse .drawio/.xml (mxfile plain or compressed, or bare mxGraphModel)."""
    text = text.strip()
    if text.startswith("<"):
        root = ET.fromstring(text)
    else:
        raise ValueError("not xml")
    if root.tag == "mxfile":
        diag = root.find("diagram")
        if diag is None:
            raise ValueError("mxfile without diagram")
        child = diag.find("mxGraphModel")
        if child is not None:
            model_el = child  # uncompressed: model embedded as child element
        else:
            inner = (diag.text or "").strip()
            if inner.startswith("<"):
                model_el = ET.fromstring(inner)  # escaped text variant
            else:
                model_el = ET.fromstring(_decode_diagram(inner))  # compressed
    elif root.tag == "mxGraphModel":
        model_el = root
    else:
        raise ValueError(T("unsupported xml root: | جذر XML غير مدعوم: ") + root.tag)
    cells = model_el.findall("./root/mxCell")
    verts = {}
    for c in cells:
        if c.get("vertex") == "1":
            geo = c.find("mxGeometry")
            if geo is None:
                continue
            style = c.get("style", "")
            kind = "rect"
            for token, k in _STYLE_KIND:
                if token in style:
                    kind = k
                    break
            else:
                if "rounded=1" in style:
                    kind = "service"
            m = re.search(r"fillColor=(#[0-9a-fA-F]{3,8})", style)
            verts[c.get("id")] = {
                "kind": kind, "label": _strip_html(c.get("value", "")),
                "x": float(geo.get("x", 0)) + float(geo.get("width", 140)) / 2,
                "y": float(geo.get("y", 0)) + float(geo.get("height", 64)) / 2,
                "w": float(geo.get("width", 140)), "h": float(geo.get("height", 64)),
                "color": m.group(1) if m else "", "layer": "default",
                "group": None, "icon": None}
    items = []
    idx = {}
    for vid, v in verts.items():
        idx[vid] = len(items)
        items.append(v)
    out_edges = []
    for c in cells:
        if c.get("edge") == "1" and c.get("source") in idx and c.get("target") in idx:
            style = c.get("style", "")
            estyle = "ortho" if "orthogonalEdgeStyle" in style else ("curved" if "curved=1" in style else "straight")
            m = re.search(r"strokeColor=(#[0-9a-fA-F]{3,8})", style)
            out_edges.append({"a": idx[c.get("source")], "b": idx[c.get("target")],
                              "label": _strip_html(c.get("value", "")), "style": estyle,
                              "color": m.group(1) if m else ""})
    return {"items": items, "edges": out_edges}


_NODE_RE = re.compile(r"^\s*([\w\u0600-\u06FF]+)\s*"
                      r"(?:(\(\(|[\[\{\(])([^\]\}\)]*)[\]\}\)]*[\]\}]?)?\s*"
                      r"(-->|---|-.->|==>)(?:\|([^|]*)\|)?\s*"
                      r"([\w\u0600-\u06FF]+)\s*"
                      r"(?:(\(\(|[\[\{\(])([^\]\}\)]*)[\]\}\)]*[\]\}]?)?\s*$")


def mmd_to_model(text):
    """Mermaid flowchart (.mmd) import: graph/flowchart lines A[label] -->|edge| B{label}."""
    nodes = {}
    order = []
    edges = []

    def add(nid, label, bracket):
        if nid in nodes:
            if label:
                nodes[nid]["label"] = label
            return
        kind = "rect"
        if bracket == "{":
            kind = "diamond"
        elif bracket == "((":
            kind = "ellipse"
        elif bracket == "(":
            kind = "service"
        nodes[nid] = {"kind": kind, "label": label or nid, "x": 0, "y": 0,
                      "w": 140, "h": 64, "color": "", "layer": "default",
                      "group": None, "icon": None}
        order.append(nid)

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("%%", "graph", "flowchart", "subgraph", "end", "class", "style")):
            continue
        m = _NODE_RE.match(line)
        if not m:
            continue
        a, da, la, arrow, elabel, b, db, lb = m.groups()
        add(a, la, da or "")
        add(b, lb, db or "")
        edges.append((a, b, (elabel or "").strip()))
    # layered layout: BFS depth from roots
    depth = {n: 0 for n in order}
    targets = {b for _a, b, _l in edges}
    for n in order:
        if n not in targets:
            depth[n] = 0
    changed = True
    while changed:
        changed = False
        for a, b, _l in edges:
            if depth.get(a, 0) + 1 > depth.get(b, 0):
                depth[b] = depth.get(a, 0) + 1
                changed = True
    per_level = {}
    for n in order:
        d = depth[n]
        i = per_level.get(d, 0)
        per_level[d] = i + 1
        nodes[n]["x"] = i * 190 - 300
        nodes[n]["y"] = d * 130 - 150
    items = [nodes[n] for n in order]
    idx = {n: i for i, n in enumerate(order)}
    return {"items": items,
            "edges": [{"a": idx[a], "b": idx[b], "label": l, "style": "ortho", "color": ""}
                      for a, b, l in edges]}
