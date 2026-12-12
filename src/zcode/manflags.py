# -*- coding: utf-8 -*-
"""Explain a shell command from the machine's own documentation.

Nothing here is a hardcoded table: every explanation comes from `man -P cat <cmd>`
or, when the command has no man page, from `<cmd> --help`, and each answer carries
the line of the page it was read from. A flag that is not on that page is reported
as not found instead of being guessed.

Used by the Command explainer tool; kept separate so it can be driven without a UI.
"""
import os
import re
import shlex
import shutil
import subprocess

_CACHE = {}
_BUILTINS = None          # command -> [(source_text, "man <cmd>" | "<cmd> --help")]
_TIMEOUT = 6
_HELP_TIMEOUT = 3    # --help is small; the page is the one that can be long

# "-r, --recursive" / "--recursive" / "-r" at the start of a definition line, then the text
_OPT_LINE = re.compile(r"^\s{0,10}((?:-[A-Za-z0-9?],?\s*)*--?[A-Za-z0-9][\w-]*"
                       r"(?:[= ][A-Za-z0-9_.\[\]<>|-]*)?(?:\s*,\s*--?[A-Za-z0-9][\w-]*)*)\s{1,}(.*)$")
_FLAG = re.compile(r"--?[A-Za-z0-9][\w-]*")
# a line that starts a new flag head ("-t, --tabs", "--sparse", "-d DELIMITER"): a description
# must stop here instead of swallowing the next flag's line (row 216)
# Row 216: a description line can start with a dash ("-1 means unlimited") and the old
# head pattern read it as the next flag, so the line was dropped. A dash followed by a
# digit is not a flag head here; every real head on this machine starts with a letter.
_HEAD_START = re.compile(r"^\s{0,24}(?:-[A-Za-z0-9?],?\s*)?--?(?!\d)[A-Za-z0-9][\w-]*")
# a section title inside a help page ("Short options:\t\tGNU long options: (extensions)") is
# not the description of the flag above it: gawk's --assign carried that line as its text
# (row 212, measured 12 Dec 10:08)
_SECTION_HEAD = re.compile(r"^\s*[A-Z][\w ]{0,40}:")


def _run(argv, timeout=_TIMEOUT):
    """stdout, or stderr when the tool writes its help there (ssh, many others do)."""
    try:
        p = subprocess.run(argv, capture_output=True, timeout=timeout,
                           env={"LC_ALL": "C", "LANG": "C", "PATH": "/usr/local/bin:/usr/bin:/bin"})
        out = p.stdout.decode("utf-8", "replace")
        return out if out.strip() else p.stderr.decode("utf-8", "replace")
    except Exception:
        return ""


def _clean(text):
    """man -P cat keeps the bold/underline overstrike (\bX), which would split the flags."""
    return re.sub(r".\x08", "", text)


def _run_man(cmd):
    """(text, ok) from man, and ok is False unless man both exited 0 and printed a page.
    man's own "No manual entry" goes to stderr, and man will happily show a FILE as if it
    were a manual page, so the exit code and stderr are checked before stdout is trusted."""
    try:
        # MANPATH is passed through: a page that lives outside the default tree is still the
        # machine's own page, and dropping the variable made those pages invisible (row 199)
        env = {"LC_ALL": "C", "LANG": "C", "PATH": "/usr/local/bin:/usr/bin:/bin"}
        for var in ("MANPATH", "MANWIDTH", "MANOPT"):
            if os.environ.get(var):
                env[var] = os.environ[var]
        p = subprocess.run(["man", "-P", "cat", cmd], capture_output=True, timeout=_TIMEOUT,
                           env=env)
    except Exception:
        return "", False
    err = p.stderr.decode("utf-8", "replace")
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode != 0 or re.search(r"No manual entry|No such file or directory|^man: ", err, re.M):
        return "", False
    if re.search(r"No manual entry|No such file or directory|^man: ", out.strip()[:200], re.M):
        return "", False
    return _clean(out), bool(out.strip())


def resolve(cmd):
    """The path of a real command on this machine, or '' when the name is not a command at all.
    A path is never resolved: man would show the file itself as if it were a manual page."""
    if not cmd or "/" in cmd:
        return ""
    return shutil.which(cmd) or ""


def doc_texts(cmd):
    """[(text, source)] for a command: its man page first, then its own --help.
    Both are kept because neither is complete - a page laid out in Debian's two-line
    style hides flags that --help lists, and --help often carries no prose where the
    page does (row 215). The pair is cached per command, so the probes are paid once."""
    if cmd in _CACHE:
        return _CACHE[cmd]
    out = []
    path = resolve(cmd)
    if path and shutil.which("man"):
        text, ok = _run_man(cmd)
        if ok:
            out.append((text, "man %s" % cmd))
    if path:
        help_text = _clean(_run([path, "--help"], timeout=_HELP_TIMEOUT))
        if help_text.strip():
            out.append((help_text, "%s --help" % cmd))
    if not out and cmd in _shell_builtins():
        # row 199: a shell builtin has no binary, no man page and no --help, so `cd` used to
        # come back "not found" and got no explanation at all. The shell can explain its own
        # builtins -- `help cd` -- so ask it instead of hardcoding a table.
        btext = _clean(_run(["bash", "-c", "help %s" % _shquote(cmd)], timeout=_HELP_TIMEOUT))
        if btext.strip():
            out.append((btext, "help %s" % cmd))
    _CACHE[cmd] = out
    return out


def _shquote(s):
    return "'" + str(s).replace("'", "'\\''") + "'"


def _shell_builtins():
    """Names the shell answers `help` for, asked once and cached."""
    global _BUILTINS
    if _BUILTINS is None:
        names = set()
        text = _run(["bash", "-c", "enable -a"], timeout=_HELP_TIMEOUT)
        for line in (text or "").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].startswith("enable"):
                names.add(parts[1])
        _BUILTINS = names
    return _BUILTINS


def doc_text(cmd):
    """(text, source) of the first source that answered - the man page when there is one.
    Nothing is read for a name that is not installed and for anything with a slash in it."""
    texts = doc_texts(cmd)
    return texts[0] if texts else ("", "")


def _parse(text):
    """{flag: {"text": description, "line": line number}} parsed from one page's text."""
    out = {}
    if not text:
        return out
    lines = text.splitlines()
    only_flags = re.compile(r"^\s{1,12}((?:--?[A-Za-z0-9][\w-]*(?:[= ]\S+)?(?:,\s*)?\s*)+)\s*$")
    for i, line in enumerate(lines):
        m = only_flags.match(line)
        if m and _FLAG.search(m.group(1)):
            heads = m.group(1)
            body = []
            j = i + 1
            while j < len(lines) and lines[j].strip() and not only_flags.match(lines[j]):
                if _HEAD_START.match(lines[j]) or _SECTION_HEAD.match(lines[j]):
                    break
                body.append(lines[j].strip())
                j += 1
            desc = " ".join(body).strip()
            # row 212: a page whose flags carry no prose still lists flags. gawk prints two
            # columns of them ("-f progfile   --file=progfile") and nothing after, and the old
            # `if desc:` threw every one of those away - 2 flags of about 30. A flag with no
            # description is still a flag the user can type, so it is kept with an empty text.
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
            if _HEAD_START.match(lines[j]):
                break
            j += 1
        if j > i + 1:
            more = " ".join(x.strip() for x in lines[i + 1:j])
            for flag in _FLAG.findall(heads):
                out[flag]["text"] = (out[flag]["text"] + " " + more).strip()
    return out


def options(cmd):
    """{flag: {"text", "line", "src"}} from every source, the man page winning: a flag the
    page explains keeps the page's wording, and --help only fills what the page missed, so
    the list never shows a flag twice and never mixes the two sources' prose (row 215)."""
    out = {}
    for text, src in doc_texts(cmd):
        for flag, d in _parse(text).items():
            if flag in out:
                continue
            d = dict(d)
            d["src"] = src
            out[flag] = d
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
               "args": [], "not_found": [], "note": "", "missing_cmd": not bool(resolve(cmd))}
        if not resolve(cmd):
            if "/" in cmd:
                rec["note"] = ("this is a path, not a command on PATH: %s - only commands are "
                               "explained, a file is never read as if it were its own manual page" % cmd)
            else:
                rec["note"] = ("this machine has no such command: %s - check the name, or install it" % cmd)
        elif not text and not opts:
            rec["note"] = ("this machine has no manual page for %s and its --help printed nothing, "
                           "so there is nothing to quote" % cmd)
        elif text and not opts:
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
