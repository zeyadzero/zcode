"""Mini Emmet-style abbreviation expansion for HTML/Vue/XML.
Subset: tag, tag#id, tag.class, tag.class1.class2, .class (=> div),
child >, sibling +, multiply *N. Unknown/unsafe input returns None."""
import re

_ELEM_RE = re.compile(r"^([a-zA-Z][\w-]*)?((?:[#.][\w-]+)*)(\[\w[\w-]*(=['\"]?)[^]'\"]*\4\])?(\*(\d+))?$")


class _Node:
    __slots__ = ("tag", "ident", "classes", "children", "count")

    def __init__(self, tag, ident, classes, count):
        self.tag = tag
        self.ident = ident
        self.classes = classes
        self.children = []
        self.count = count


def _parse_elem(spec):
    m = _ELEM_RE.match(spec)
    if not m or not (m.group(1) or m.group(2)):
        return None
    tag = m.group(1) or "div"
    ident = ""
    classes = []
    for part in re.findall(r"([#.])([\w-]+)", m.group(2) or ""):
        if part[0] == "#":
            ident = part[1]
        else:
            classes.append(part[1])
    count = int(m.group(6) or 1)
    if count < 1 or count > 200:
        return None
    return _Node(tag, ident, classes, count)


def _parse_group(spec):
    """One > level: siblings split by +."""
    sibs = []
    for piece in spec.split("+"):
        n = _parse_elem(piece.strip())
        if n is None:
            return None
        sibs.append(n)
    return sibs


def _render(node):
    attrs = ""
    if node.ident:
        attrs += ' id="%s"' % node.ident
    if node.classes:
        attrs += ' class="%s"' % " ".join(node.classes)
    inner = "".join(_render(c) for c in node.children)
    one = "<%s%s>%s</%s>" % (node.tag, attrs, inner, node.tag)
    return one * node.count


def expand(abbrev):
    """Expand an abbreviation to HTML, or None when it is not a valid one."""
    abbrev = abbrev.strip()
    if not abbrev or len(abbrev) > 200 or not re.search(r"[.#>*+]", abbrev):
        return None
    levels = abbrev.split(">")
    if any(not lv.strip() for lv in levels):
        return None
    return _expand_levels(levels)


def _expand_levels(levels):
    groups = []
    for level in levels:
        g = _parse_group(level.strip())
        if g is None:
            return None
        groups.append(g)
    for i in range(len(groups) - 2, -1, -1):
        for sib in groups[i]:
            sib.children = [c for c in groups[i + 1]]
    return "".join(_render(n) for n in groups[0])
