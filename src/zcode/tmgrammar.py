"""TextMate-lite: a small interpreter for TextMate grammar JSON (the format VS Code extensions ship).

Supported: top-level `patterns`, `repository` with `include` (#name, $self, $base), `match` rules with `name`,
`captures`, `begin`/`end` rules with `name`, `contentName`, `beginCaptures`, `endCaptures`, `captures`, nested
`patterns`, back-references to begin groups in `end`, multi-line state kept per line.
NOT supported (counted in `Grammar.skipped` and shown to the user): `injections`, embedded languages via another
scopeName, `while` rules, Oniguruma-only regex syntax that Python's `re` cannot compile (the rule is skipped,
the rest of the grammar still works). Highlighting quality therefore matches the simple grammars, not every
VS Code grammar."""
import json
import re
from .i18n import T

# Oniguruma -> Python re, the common differences only
def _conv(rx):
    rx = rx.replace("\\h", "[0-9a-fA-F]").replace("\\H", "[^0-9a-fA-F]")
    rx = re.sub(r"\(\?<([A-Za-z_]\w*)>", r"(?P<\1>", rx)
    rx = rx.replace("\\G", "").replace("\\A", "^").replace("\\z", "$").replace("\\Z", "$")
    rx = re.sub(r"\[\[:(\w+):\]\]", lambda m: {"alpha": "[A-Za-z]", "digit": "[0-9]", "alnum": "[A-Za-z0-9]",
                                               "space": r"\s", "upper": "[A-Z]", "lower": "[a-z]",
                                               "word": r"\w"}.get(m.group(1), m.group(0)), rx)
    rx = re.sub(r"\[:(alpha|digit|alnum|space|upper|lower|word):\]",
                lambda m: {"alpha": "A-Za-z", "digit": "0-9", "alnum": "A-Za-z0-9", "space": r"\s",
                           "upper": "A-Z", "lower": "a-z", "word": r"\w"}[m.group(1)], rx)
    rx = re.sub(r"(?<!\\)([*+?}])\+", r"\1", rx)      # possessive quantifier -> greedy
    rx = rx.replace("(?>", "(?:")
    return rx


class Rule:
    __slots__ = ("name", "content", "match", "begin", "end", "caps", "bcaps", "ecaps", "patterns", "end_src")


class Grammar:
    def __init__(self, data):
        self.scope = data.get("scopeName", "")
        self.repo = data.get("repository") or {}
        self.skipped = []
        if data.get("injections") or data.get("injectionSelector"):
            self.skipped.append("injections")
        self._cache = {}
        self.top = self._compile_list(data.get("patterns") or [], depth=0)

    def _rx(self, src, flags=0):
        try:
            return re.compile(_conv(src), flags | re.MULTILINE)
        except re.error:
            self.skipped.append(T("regex غير مدعوم | regex: ") + src[:40])
            return None

    def _compile_list(self, pats, depth):
        out = []
        for p in pats:
            if depth > 12:
                break
            inc = p.get("include")
            if inc:
                if inc in ("$self", "$base"):
                    out.extend(self.top if hasattr(self, "top") else [])
                elif inc.startswith("#"):
                    key = inc[1:]
                    if key in self._cache:
                        out.extend(self._cache[key])
                    elif key in self.repo:
                        self._cache[key] = []          # recursion guard
                        got = self._compile_list([self.repo[key]], depth + 1)
                        self._cache[key] = got
                        out.extend(got)
                else:
                    if T("اللغة المدمجة | embedded language: ") + inc not in self.skipped:
                        self.skipped.append(T("اللغة المدمجة | embedded language: ") + inc)
                continue
            if "while" in p:
                self.skipped.append("while rule")
                continue
            r = Rule()
            r.name = p.get("name")
            r.content = p.get("contentName")
            r.caps = p.get("captures")
            r.bcaps = p.get("beginCaptures") or p.get("captures")
            r.ecaps = p.get("endCaptures") or p.get("captures")
            r.match = r.begin = r.end = None
            r.end_src = None
            if "match" in p:
                r.match = self._rx(p["match"])
                if r.match is None:
                    continue
            elif "begin" in p and "end" in p:
                r.begin = self._rx(p["begin"])
                if r.begin is None:
                    continue
                r.end_src = p["end"]
            elif p.get("patterns"):
                out.extend(self._compile_list(p["patterns"], depth + 1))
                continue
            else:
                continue
            r.patterns = self._compile_list(p.get("patterns") or [], depth + 1) if r.begin else []
            out.append(r)
        return out

    def tokenize(self, text, depth_limit=2000000):
        """-> list of (start, end, scope) over `text` (absolute offsets), later spans win."""
        spans = []
        stack = []     # (rule, end_regex, name)
        pos, n = 0, min(len(text), depth_limit)
        while pos < n:
            ln_end = text.find("\n", pos)
            ln_end = n if ln_end < 0 else ln_end
            i = pos
            guard = 0
            while i <= ln_end and guard < 4000:
                guard += 1
                cur_rules = stack[-1][0].patterns if stack else self.top
                best = None
                for r in cur_rules:
                    rx = r.match or r.begin
                    m = rx.search(text, i, ln_end)
                    if m and (best is None or m.start() < best[1].start()):
                        best = (r, m)
                        if m.start() == i:
                            break
                endm = None
                if stack:
                    endm = stack[-1][1].search(text, i, ln_end)
                    if endm and (best is None or endm.start() <= best[1].start()):
                        s = stack.pop()
                        rule = s[0]
                        if rule.name:
                            spans.append((s[2], endm.end(), rule.name))
                        elif rule.content:
                            pass
                        self._caps(spans, endm, rule.ecaps)
                        i = max(endm.end(), i + (0 if endm.end() > endm.start() else 1))
                        if endm.end() == endm.start() and i > ln_end:
                            break
                        continue
                if best is None:
                    break
                r, m = best
                if r.match is not None:
                    if r.name and m.end() > m.start():
                        spans.append((m.start(), m.end(), r.name))
                    self._caps(spans, m, r.caps)
                    i = m.end() if m.end() > m.start() else m.start() + 1
                else:
                    end_src = r.end_src
                    for gi in range(1, (m.re.groups or 0) + 1):
                        end_src = end_src.replace("\\%d" % gi, re.escape(m.group(gi) or ""))
                    erx = self._rx(end_src)
                    if erx is None:
                        i = m.end() if m.end() > m.start() else m.start() + 1
                        continue
                    self._caps(spans, m, r.bcaps)
                    stack.append((r, erx, m.start()))
                    if r.content:
                        spans.append((m.end(), m.end(), r.content))
                    i = m.end() if m.end() > m.start() else m.start() + 1
            pos = ln_end + 1
        # unclosed block at EOF: colour to the end
        for rule, _e, start in stack:
            if rule.name:
                spans.append((start, n, rule.name))
        return spans

    @staticmethod
    def _caps(spans, m, caps):
        if not caps:
            return
        for k, v in caps.items():
            try:
                gi = int(k)
            except ValueError:
                continue
            if gi <= (m.re.groups or 0) and m.group(gi) is not None and v.get("name"):
                spans.append((m.start(gi), m.end(gi), v["name"]))


def load(path):
    from .themeimport import parse_jsonc
    with open(path, encoding="utf-8") as f:
        return Grammar(parse_jsonc(f.read()))
