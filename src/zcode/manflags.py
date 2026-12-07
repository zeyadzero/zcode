# -*- coding: utf-8 -*-
"""Explain a shell command from the machine's own documentation.

Nothing here is a hardcoded table: every explanation comes from `man -P cat <cmd>`
or, when the command has no man page, from `<cmd> --help`, and each answer carries
the line of the page it was read from. A flag that is not on that page is reported
as not found instead of being guessed.

Used by the Command explainer tool; kept separate so it can be driven without a UI.
"""
import re
import shlex
import shutil
import subprocess

_CACHE = {}          # command -> (source_text, kind) where kind is "man" or "--help"
_TIMEOUT = 6

# "-r, --recursive" / "--recursive" / "-r" at the start of a definition line, then the text
_OPT_LINE = re.compile(r"^\s{0,10}((?:-[A-Za-z0-9?],?\s*)*--?[A-Za-z0-9][\w-]*"
                       r"(?:[= ][A-Za-z0-9_.\[\]<>|-]*)?(?:\s*,\s*--?[A-Za-z0-9][\w-]*)*)\s{1,}(.*)$")
_FLAG = re.compile(r"--?[A-Za-z0-9][\w-]*")


def _run(argv):
    """stdout, or stderr when the tool writes its help there (ssh, many others do)."""
    try:
        p = subprocess.run(argv, capture_output=True, timeout=_TIMEOUT,
                           env={"LC_ALL": "C", "LANG": "C", "PATH": "/usr/local/bin:/usr/bin:/bin"})
        out = p.stdout.decode("utf-8", "replace")
        return out if out.strip() else p.stderr.decode("utf-8", "replace")
    except Exception:
        return ""


def _clean(text):
    """man -P cat keeps the bold/underline overstrike (\bX), which would split the flags."""
    return re.sub(r".\x08", "", text)


def doc_text(cmd):
    """(text, source) for a command, from its man page or its own --help."""
    if cmd in _CACHE:
        return _CACHE[cmd]
    text, src = "", ""
    if shutil.which(cmd) and shutil.which("man"):
        text = _run(["man", "-P", "cat", cmd])
        src = "man %s" % cmd
        if re.search(r"No manual entry|No such file or directory|^man: ", text.strip()[:200], re.M):
            text, src = "", ""        # man is installed but this page is not on the machine
    text = _clean(text)
    if not text.strip():
        text = _clean(_run([cmd, "--help"]))
        src = "%s --help" % cmd
    if not text.strip():
        text, src = "", ""
    _CACHE[cmd] = (text, src)
    return _CACHE[cmd]


def options(cmd):
    """{flag: {"text": description, "line": line number}} parsed from that command's own page."""
    text, _src = doc_text(cmd)
    out = {}
    if not text:
        return out
    lines = text.splitlines()
    only_flags = re.compile(r"^\s{2,12}((?:--?[A-Za-z0-9][\w-]*(?:[= ]\S+)?(?:,\s*)?)+)\s*$")
    for i, line in enumerate(lines):
        m = only_flags.match(line)
        if m and _FLAG.search(m.group(1)):
            heads = m.group(1)
            body = []
            j = i + 1
            while j < len(lines) and lines[j].strip() and not only_flags.match(lines[j]):
                body.append(lines[j].strip())
                j += 1
            desc = " ".join(body).strip()
            if desc:
                for flag in _FLAG.findall(heads):
                    out.setdefault(flag, {"text": desc, "line": i + 1})
            continue
        m = _OPT_LINE.match(line)
        if not m:
            continue
        heads, desc = m.group(1), m.group(2).strip()
        if not desc or desc.startswith("-"):
            continue
        for flag in _FLAG.findall(heads):
            out.setdefault(flag, {"text": desc, "line": i + 1})
        j = i + 1
        while j < len(lines) and lines[j].startswith((" " * 12, "\t")) and lines[j].strip():
            j += 1
        if j > i + 1:
            more = " ".join(x.strip() for x in lines[i + 1:j])
            for flag in _FLAG.findall(heads):
                out[flag]["text"] = (out[flag]["text"] + " " + more).strip()
    return out


def split_stages(cmdline):
    """Split on unquoted pipes into [(command, [tokens])]."""
    stages = []
    try:
        lex = shlex.shlex(cmdline, posix=True, punctuation_chars="|")
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = cmdline.split()
    cur = []
    for t in tokens:
        if t == "|":
            if cur:
                stages.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        stages.append(cur)
    return stages


def explain(cmdline):
    """One record per pipe stage: the command, each flag with the line it came from,
    the plain arguments, and the flags that are not on the page at all."""
    out = []
    for tokens in split_stages(cmdline):
        if not tokens:
            continue
        cmd = tokens[0]
        opts = options(cmd)
        text, src = doc_text(cmd)
        rec = {"cmd": cmd, "source": src, "has_doc": bool(text), "flags": [],
               "args": [], "not_found": [], "note": ""}
        if text and not opts:
            # some tools print only a usage synopsis from --help (ssh does): say that,
            # rather than letting an empty list read as "this command has no options"
            rec["note"] = ("this machine has no man page for %s and its --help carries only a usage "
                           "synopsis, so there are no per-flag descriptions to quote" % cmd)
        for tok in tokens[1:]:
            if tok.startswith("-") and len(tok) > 1:
                base = tok.split("=", 1)[0]
                hit = opts.get(base)
                if hit:
                    rec["flags"].append({"flag": base, "text": hit["text"],
                                         "line": hit["line"], "from": src})
                elif re.fullmatch(r"-[A-Za-z0-9]{2,}", base):
                    # a cluster like -czf: explain each letter the page does have
                    parts = ["-" + ch for ch in base[1:]]
                    got = [(p, opts[p]) for p in parts if p in opts]
                    if got:
                        for p, h in got:
                            rec["flags"].append({"flag": p, "text": h["text"],
                                                 "line": h["line"], "from": src,
                                                 "cluster": base})
                        missing = [p for p in parts if p not in opts]
                        if missing:
                            rec["not_found"].extend(missing)
                    else:
                        rec["not_found"].append(base)
                else:
                    rec["not_found"].append(base)
            else:
                rec["args"].append(tok)
        out.append(rec)
    return out
