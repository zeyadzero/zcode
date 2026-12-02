"""Symbol outline for the current file: functions/classes/sections per language."""
import re
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QTreeWidget, QTreeWidgetItem,
                             QLabel, QStackedLayout)
from PyQt5.QtCore import Qt

PATTERNS = {
    "python": [
        ("class", re.compile(r"^(\s*)class\s+(\w+)")),
        ("def", re.compile(r"^(\s*)(?:async\s+)?def\s+(\w+)")),
    ],
    "js": [
        ("class", re.compile(r"^(\s*)class\s+(\w+)")),
        ("func", re.compile(r"^(\s*)(?:export\s+)?(?:async\s+)?function\s+(\w+)")),
        ("func", re.compile(r"^(\s*)(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>")),
        ("func", re.compile(r"^(\s*)(\w+)\s*\([^)]*\)\s*\{")),  # methods
    ],
    "go": [
        ("func", re.compile(r"^func\s+(?:\([^)]*\)\s+)?(\w+)")),
        ("type", re.compile(r"^type\s+(\w+)\s+(?:struct|interface)")),
    ],
    "rust": [
        ("type", re.compile(r"^\s*(?:pub\s+)?(?:struct|enum|trait|impl)\s+(\w+)")),
        ("func", re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)")),
    ],
    "bash": [
        ("func", re.compile(r"^(\w+)\s*\(\)\s*\{")),
        ("func", re.compile(r"^function\s+(\w+)")),
    ],
    "cpp": [
        ("class", re.compile(r"^\s*(?:class|struct)\s+(\w+)")),
        ("func", re.compile(r"^\s*[\w:*&<>~]+\s+(\w+)\s*\([^;]*\)\s*(?:const)?\s*\{")),
    ],
    "csharp": [
        ("class", re.compile(r"^\s*(?:public|private|internal|static|\s)*\s*(?:class|interface)\s+(\w+)")),
        ("func", re.compile(r"^\s*(?:public|private|protected|internal|static|async|virtual|override|\s)+\s*[\w<>\[\],.?]+\s+(\w+)\s*\([^;]*\)\s*$")),
    ],
    "sql": [("stmt", re.compile(r"^\s*(CREATE\s+(?:TABLE|VIEW|INDEX)\s+\w+)", re.I))],
    "yaml": [
        ("key", re.compile(r"^(\s*)([A-Za-z0-9_.\-]+)\s*:(?=\s|$)")),
    ],
    "json": [
        ("key", re.compile(r"^(\s*)\"([^\"]+)\"\s*:")),
    ],
    "toml": [
        ("section", re.compile(r"^\s*\[+\s*([^\]]+?)\s*\]+")),
        ("key", re.compile(r"^(\s*)([A-Za-z0-9_.\-]+)\s*=")),
    ],
    "markdown": [
        ("heading", re.compile(r"^(#{1,6})\s+(.+?)\s*$")),
    ],
    "dockerfile": [
        ("stage", re.compile(r"^FROM\s+\S+(?:\s+[Aa][Ss]\s+(\w+))?", re.M)),
        ("step", re.compile(r"^(EXPOSE|CMD|ENTRYPOINT|HEALTHCHECK)\b(.*)")),
    ],
    "terraform": [
        ("block", re.compile(r"^(resource|variable|output|provider|module|data|locals)\s*(?:\"([^\"]+)\")?(?:\s+\"([^\"]+)\")?")),
    ],
    "nginx": [
        ("block", re.compile(r"^(\s*)(server|location\s+\S+|events|http|upstream\s+\S+|stream)\s*\{")),
    ],
    "makefile": [
        ("target", re.compile(r"^([A-Za-z0-9_.\-]+)\s*:(?!=)")),
    ],
    "html": [
        ("tag", re.compile(r"""^\s*<(\w+)[^>]*\sid=["']([^"']+)["']""")),
        ("heading", re.compile(r"^\s*<(h[1-6])[^>]*>(.*?)</", re.I)),
    ],
    "css": [
        ("rule", re.compile(r"^([^{}@/][^{}]*)\{")),
        ("rule", re.compile(r"^@(?:media|supports|keyframes)\s+([^\{]+)\{")),
    ],
}

_KIND_LABEL = {"class": "class", "def": "def", "func": "fn", "type": "type",
               "stmt": "sql", "key": "", "section": "§", "heading": "#",
               "stage": "stage", "step": "", "block": "", "target": "make",
               "tag": "<>", "rule": "css", "var": "var"}


def _rows_for(lang, text):
    pats = PATTERNS.get(lang)
    if not pats:
        return []
    rows = []
    for i, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        for kind, rx in pats:
            m = rx.match(line)
            if not m:
                continue
            g = m.groups()
            if lang == "markdown":
                indent, name = len(g[0]) - 1, g[1]
            elif lang == "dockerfile" and kind == "stage":
                name = g[0] or line.strip()[5:].split()[0]
                indent = 0
            elif lang == "dockerfile":
                name = (g[0] + " " + (g[1] or "").strip())[:60]
                indent = 1
            elif lang == "terraform":
                bits = [x for x in g[1:] if x]
                name = g[0] + (" " + " ".join(bits) if bits else "")
                indent = 0
            elif lang == "nginx":
                indent, name = len(g[0].replace("\t", "    ")) // 4, g[1]
            elif lang == "html" and kind == "tag":
                name = "<%s id=%s>" % (g[0], g[1])
                indent = 0
            elif lang == "html":
                name = re.sub(r"<[^>]+>", "", g[1]).strip()[:60] or g[0]
                indent = int(g[0][1]) - 1
            elif lang == "css":
                name = g[0].strip()[:60]
                indent = 0
            elif lang == "makefile":
                name = g[0]
                indent = 0
            elif lang == "toml" and kind == "section":
                name = "[" + g[0] + "]"
                indent = 0
            elif len(g) == 2 and g[0] is not None and g[1] is not None and kind in ("key", "class", "def", "func") and g[0].startswith((" ", "\t")):
                indent, name = len(g[0].replace("\t", "    ")) // (2 if lang in ("yaml", "json") else 4), g[1]
            elif len(g) == 2:
                indent, name = 0, g[1] if g[1] is not None else g[0]
            else:
                indent, name = 0, g[0]
            rows.append((indent, kind, name.strip(), i))
            break
    return rows


def outline(lang, text):
    """Return [(indent_level, kind, name, line0)]."""
    return _rows_for(lang, text or "")


class OutlinePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedLayout()
        lay.addLayout(self.stack)
        self.hint = QLabel(
            "No symbols here. Open a code file (Python, JS, Go, Rust, shell, C/C++, C#, SQL, "
            "YAML, JSON, Markdown, Dockerfile, Terraform, nginx, Makefile, HTML, CSS) and its "
            "functions, classes and sections show up here; click one to jump to it. | "
            "مفيش رموز هنا. افتح ملف كود (Python أو JS أو Go أو Rust أو شل أو C/C++ أو C# أو SQL "
            "أو YAML أو JSON أو Markdown أو Dockerfile أو Terraform أو nginx أو Makefile أو HTML أو CSS) "
            "والدوال والكلاسات والأقسام بتاعته هتظهر هنا؛ دوس على أي واحد عشان تروح له.")
        self.hint.setWordWrap(True)
        self.hint.setObjectName("hint")
        self.hint.setAlignment(Qt.AlignTop)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.stack.addWidget(self.hint)
        self.stack.addWidget(self.tree)
        self.stack.setCurrentWidget(self.hint)
        self._jump = None  # callable(path, line)

    def set_symbols(self, path, rows):
        self.tree.clear()
        if not rows:
            self.stack.setCurrentWidget(self.hint)
            return
        self.stack.setCurrentWidget(self.tree)
        stack = []
        for indent, kind, name, ln in rows:
            label = ((_KIND_LABEL.get(kind) or "") + " " + name).strip()
            it = QTreeWidgetItem([label])
            it.setData(0, Qt.UserRole, (path, ln + 1))
            it.setToolTip(0, "%s %s — line %d" % (kind, name, ln + 1))
            while len(stack) > indent:
                stack.pop()
            if stack:
                stack[-1].addChild(it)
            else:
                self.tree.addTopLevelItem(it)
            stack = (stack[:indent] + [it])
        self.tree.expandAll()
