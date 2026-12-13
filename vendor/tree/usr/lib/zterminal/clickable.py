# 0.9.173: what a Ctrl+click in the terminal can open.
# Tabby opens URLs, bare IPs and filesystem paths; these are the same three
# kinds. The patterns are plain strings and the matcher is pure Python, so
# test/clickable_test.py can check them without GTK or a display.

import re

URL_RX = r"(https?://[A-Za-z0-9\-._~:/?#@!$&'()*+,;=%]+)"
IP_RX = r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b"
PATH_RX = r"(?:~|\.\.?)?/(?:[A-Za-z0-9._+@%-]+/)*[A-Za-z0-9._+@%-]+"

CLICK_KINDS = (("url", URL_RX), ("ip", IP_RX), ("path", PATH_RX))


def find_clickable(line):
    """Every openable token on one line, in reading order: (kind, text).

    Trailing sentence punctuation is not part of the token, and a path that
    is only a fragment of a URL (http://host/a/b) is dropped, because the URL
    match already covers it.
    """
    hits = []
    for kind, rx in CLICK_KINDS:
        for m in re.finditer(rx, line or ""):
            hits.append((m.start(), m.end(), kind, m.group(0)))
    hits.sort()
    out, url_spans = [], []
    for start, end, kind, text in hits:
        if kind == "url":
            url_spans.append((start, end))
        elif any(a <= start < b for a, b in url_spans):
            continue
        text = text.rstrip(".,;:!?)]}'\"")
        if not text:
            continue
        out.append((kind, text))
    return out
