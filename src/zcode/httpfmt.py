"""HTTP client file formats: Postman Collection v2.1 JSON and .http/.rest files.
Requests are plain dicts: {name, method, url, headers: [(k, v)], body}."""
import json
import re

SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"


def requests_to_postman(requests, name="Z Code collection"):
    items = []
    for r in requests:
        req = {"method": r.get("method", "GET"),
               "header": [{"key": k, "value": v} for k, v in r.get("headers", [])],
               "url": {"raw": r.get("url", "")}}
        if r.get("body"):
            req["body"] = {"mode": "raw", "raw": r["body"]}
        items.append({"name": r.get("name") or r.get("url", "request"), "request": req})
    return json.dumps({"info": {"name": name, "schema": SCHEMA}, "item": items},
                      indent=2, ensure_ascii=False)


def _flatten(items, prefix=""):
    out = []
    for it in items:
        if "item" in it:  # folder
            out.extend(_flatten(it["item"], prefix + it.get("name", "") + "/"))
            continue
        req = it.get("request", {})
        url = req.get("url", "")
        if isinstance(url, dict):
            url = url.get("raw", "")
        headers = [(h.get("key", ""), h.get("value", "")) for h in req.get("header", [])]
        body = ""
        b = req.get("body", {})
        if isinstance(b, dict):
            body = b.get("raw", "")
        out.append({"name": prefix + it.get("name", ""), "method": req.get("method", "GET"),
                    "url": url, "headers": headers, "body": body})
    return out


def postman_to_requests(text):
    doc = json.loads(text)
    if "item" not in doc:
        raise ValueError("not a postman collection")
    return _flatten(doc["item"])


def requests_to_httpfile(requests):
    parts = []
    for r in requests:
        lines = ["###", "### %s" % (r.get("name") or r.get("url", "request")),
                 "%s %s" % (r.get("method", "GET"), r.get("url", ""))]
        for k, v in r.get("headers", []):
            lines.append("%s: %s" % (k, v))
        if r.get("body"):
            lines.append("")
            lines.append(r["body"])
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


_REQ_LINE = re.compile(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+(\S+)", re.I)
_HDR_LINE = re.compile(r"^([\w-]+)\s*:\s*(.*)$")


def httpfile_to_requests(text):
    """Parse .http/.rest: ### name separators, METHOD url, Header: lines, body after blank."""
    reqs = []
    name = None
    cur = None
    in_body = False
    for raw in text.splitlines():
        line = raw.rstrip("\n")
        if line.strip().startswith("###"):
            if cur:
                reqs.append(cur)
                cur = None
            name = line.strip().lstrip("#").strip() or None
            in_body = False
            continue
        if line.strip().startswith("@"):  # variable definition
            continue
        m = _REQ_LINE.match(line.strip())
        if m and not in_body:
            if cur:
                reqs.append(cur)
            cur = {"name": name, "method": m.group(1).upper(), "url": m.group(2),
                   "headers": [], "body": ""}
            name = None
            in_body = False
            continue
        if cur is None:
            continue
        if not in_body and not line.strip():
            in_body = True
            continue
        if not in_body:
            h = _HDR_LINE.match(line.strip())
            if h:
                cur["headers"].append((h.group(1), h.group(2)))
        else:
            cur["body"] += (("\n" if cur["body"] else "") + line)
    if cur:
        reqs.append(cur)
    for r in reqs:
        r["body"] = r["body"].strip()
    return reqs
