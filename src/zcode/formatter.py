"""Format Document (3.55): real formatters only.

json/xml use the standard library; html and css use small pure-Python
re-indenters (no dependency); python uses black or ruff when installed
(otherwise only whitespace is normalised and the status line says so);
every other type gets trailing-whitespace trim + one final newline.
format_text() returns (new_text, note) and never raises on bad input: a
document that cannot be parsed comes back unchanged with a plain reason.
"""
import json
import os
import re
import shutil
import subprocess

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr", "!doctype"}
RAW = {"script", "style", "pre", "textarea"}
_TAG = re.compile(r"<!--.*?-->|<[^>]+>|[^<]+", re.S)


def _tidy(text):
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).rstrip("\n") + "\n"


def format_css(text, indent="  "):
    text = re.sub(r"/\*.*?\*/", lambda m: "\x00" + m.group(0).replace("\n", "\x01") + "\x00", text, flags=re.S)
    out, depth, buf = [], 0, ""
    i = 0
    paren = 0
    quote = None
    def flush():
        nonlocal buf
        t = buf.strip()
        buf = ""
        return t
    while i < len(text):
        c = text[i]
        if quote:
            buf += c
            if c == quote and text[i - 1] != "\\":
                quote = None
        elif c in "\"'":
            quote = c
            buf += c
        elif c == "(":
            paren += 1; buf += c
        elif c == ")":
            paren -= 1; buf += c
        elif c == "{" and paren == 0:
            sel = re.sub(r"\s*,\s*", ", ", re.sub(r"\s+", " ", flush()))
            out.append(indent * depth + sel + " {")
            depth += 1
        elif c == "}" and paren == 0:
            t = flush()
            if t:
                out.append(indent * depth + _decl(t) + ";")
            depth = max(0, depth - 1)
            out.append(indent * depth + "}")
        elif c == ";" and paren == 0:
            t = flush()
            if t:
                out.append(indent * depth + _decl(t) + ";")
        else:
            buf += c
        i += 1
    t = flush()
    if t:
        out.append(indent * depth + t)
    res = "\n".join(out)
    res = res.replace("\x00", "").replace("\x01", "\n")
    # blank line between top-level rules
    res = re.sub(r"\n}\n(?=\S)", "\n}\n\n", res)
    return _tidy(res)


def _decl(t):
    t = re.sub(r"\s+", " ", t)
    if t.startswith("@") or ":" not in t:
        return t
    k, _, v = t.partition(":")
    return k.strip() + ": " + v.strip()


def format_html(text, indent="  "):
    out, depth = [], 0
    raw_until = None
    for m in _TAG.finditer(text):
        tok = m.group(0)
        if raw_until:
            out.append(tok if not out else out.pop() + tok) if not tok.lower().startswith("</" + raw_until) else None
            if tok.lower().startswith("</" + raw_until):
                depth = max(0, depth - 1)
                out.append(indent * depth + tok.strip())
                raw_until = None
            continue
        if not tok.startswith("<"):
            t = re.sub(r"\s+", " ", tok).strip()
            if t:
                out.append(indent * depth + t)
            continue
        if tok.startswith("<!--"):
            out.append(indent * depth + tok.strip())
            continue
        name = re.match(r"</?\s*([A-Za-z0-9!\-]+)", tok)
        name = name.group(1).lower() if name else ""
        if tok.startswith("</"):
            depth = max(0, depth - 1)
            out.append(indent * depth + tok.strip())
        elif name in VOID or tok.endswith("/>"):
            out.append(indent * depth + re.sub(r"\s+", " ", tok.strip()))
        else:
            out.append(indent * depth + re.sub(r"\s+", " ", tok.strip()))
            depth += 1
            if name in RAW:
                raw_until = name
                out.append("")  # raw body accumulates here
    # rejoin inline text that is a lone short child: <h1>Title</h1>
    joined = []
    i = 0
    while i < len(out):
        if (i + 2 < len(out) and out[i + 1].strip() and not out[i + 1].strip().startswith("<")
                and out[i + 2].strip().startswith("</") and out[i].strip().startswith("<")
                and not out[i].strip().startswith("</") and out[i].strip().endswith(">")
                and len(out[i].strip() + out[i + 1].strip() + out[i + 2].strip()) < 100
                and re.match(r"</?\s*([A-Za-z0-9]+)", out[i].strip()).group(1).lower() ==
                re.match(r"</?\s*([A-Za-z0-9]+)", out[i + 2].strip()).group(1).lower()):
            joined.append(out[i] + out[i + 1].strip() + out[i + 2].strip())
            i += 3
        else:
            joined.append(out[i])
            i += 1
    return _tidy("\n".join(joined))


def format_json(text):
    return json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n"


def format_xml(text):
    from xml.dom import minidom
    dom = minidom.parseString(text.encode("utf-8"))
    pretty = dom.toprettyxml(indent="  ")
    lines = [l for l in pretty.split("\n") if l.strip()]
    if text.lstrip().startswith("<?xml") is False and lines and lines[0].startswith("<?xml"):
        lines = lines[1:]
    return "\n".join(lines) + "\n"


def format_python(text, path=None):
    import sys
    from .drivers import available, child_env
    cands = []
    if available("black"):
        cands.append(("black", [sys.executable, "-m", "black", "-q", "-"]))
    if shutil.which("ruff"):
        cands.append(("ruff", ["ruff", "format", "-"]))
    for exe, argv in cands:
        if True:
            try:
                r = subprocess.run(argv, input=text, capture_output=True, text=True, timeout=30, env=child_env())
                if r.returncode == 0 and r.stdout.strip():
                    return r.stdout, exe
                return text, "%s could not format this file: %s" % (exe, (r.stderr or "").strip().splitlines()[-1:] or "error")
            except (OSError, subprocess.SubprocessError) as e:
                return text, "%s failed: %s" % (exe, e)
    return _tidy(text), "whitespace only"


def format_text(text, path):
    ext = os.path.splitext(path or "")[1].lower()
    try:
        if ext in (".json",):
            return format_json(text), "json"
        if ext in (".xml", ".svg", ".xsd", ".xsl"):
            return format_xml(text), "xml"
        if ext in (".html", ".htm"):
            return format_html(text), "html"
        if ext in (".css",):
            return format_css(text), "css"
        if ext in (".py", ".pyw"):
            return format_python(text, path)
        if ext in (".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh"):
            return format_cfamily(text)
    except Exception as e:
        return text, "not formatted: %s" % str(e).splitlines()[0][:100]
    return _tidy(text), "whitespace only"


def _clang_format_bin():
    """Bundled clang-format first (the package installs it), then the system one."""
    import shutil as _sh
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bin", "clang-format")
    if os.path.isfile(here) and os.access(here, os.X_OK):
        return here
    return _sh.which("clang-format")


def format_cfamily(text):
    """Real clang-format (LLVM style default) for C/C++/headers. Bundled in the
    package, so there is no manual install; without any binary the text comes
    back with an honest note instead of a fake reformat."""
    import subprocess
    b = _clang_format_bin()
    if not b:
        return text, "clang-format not found"
    r = subprocess.run([b, "--style=LLVM"], input=text.encode(),
                       capture_output=True, timeout=20)
    if r.returncode != 0 or not r.stdout:
        return text, "clang-format: " + (r.stderr.decode(errors="replace").splitlines() or ["failed"])[0][:80]
    return r.stdout.decode(), "clang-format"
