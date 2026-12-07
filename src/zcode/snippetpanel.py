"""Snippet library: per-language ready snippets; double-click inserts at the cursor.
Insertion follows the completion contract: SCI_INSERTTEXT + GOTOPOS, never hijacks Tab."""
import os
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox,
    QTreeWidget, QTreeWidgetItem, QLabel, QTabWidget, QLineEdit, QPushButton,
    QPlainTextEdit, QFileDialog, QApplication)
from PyQt5.QtCore import Qt
from .i18n import T, plural_pair
from . import icons

SNIPPETS = {
    "python": [
        ("def", "دالة | function", "def {name}({args}):\n    pass\n"),
        ("class", "كلاس | class", "class {Name}:\n    def __init__(self):\n        pass\n"),
        ("main", "main guard", 'if __name__ == "__main__":\n    main()\n'),
        ("try", "try/except", "try:\n    pass\nexcept Exception as e:\n    print(e)\n"),
        ("with", "with open", 'with open("file.txt") as f:\n    data = f.read()\n'),
        ("for", "for loop", "for i in range(10):\n    print(i)\n"),
        ("flask", "Flask app", "from flask import Flask\napp = Flask(__name__)\n\n@app.route('/')\ndef home():\n    return 'ok'\n\napp.run(debug=True)\n"),
        ("argparse", "argparse", "import argparse\np = argparse.ArgumentParser()\np.add_argument('--name', default='z')\nargs = p.parse_args()\n"),
    ],
    "js": [
        ("fn", "دالة | function", "function {name}(args) {\n}\n"),
        ("arrow", "arrow", "const {name} = (args) => {\n};\n"),
        ("fetch", "fetch json", "const res = await fetch(url);\nconst data = await res.json();\n"),
        ("express", "Express server", "const express = require('express');\nconst app = express();\napp.use(express.json());\napp.get('/', (req, res) => res.json({ ok: true }));\napp.listen(3000);\n"),
        ("react", "React component", "export default function {Name}() {\n  return <div>{Name}</div>;\n}\n"),
    ],
    "bash": [
        ("if", "if", "if [ -f file ]; then\n  echo yes\nfi\n"),
        ("for", "for", "for f in *.log; do\n  echo $f\ndone\n"),
        ("strict", "strict mode", "set -euo pipefail\n"),
        ("fn", "دالة | function", "my_func() {\n  echo \"$1\"\n}\n"),
    ],
    "go": [
        ("main", "main", "package main\n\nimport \"fmt\"\n\nfunc main() {\n\tfmt.Println(\"hi\")\n}\n"),
        ("err", "if err", "if err != nil {\n\treturn err\n}\n"),
        ("http", "http server", "http.HandleFunc(\"/\", func(w http.ResponseWriter, r *http.Request) {\n\tfmt.Fprintln(w, \"ok\")\n})\nhttp.ListenAndServe(\":8080\", nil)\n"),
    ],
    "cpp": [
        ("main", "main", "#include <iostream>\n\nint main() {\n    std::cout << \"hi\" << std::endl;\n    return 0;\n}\n"),
        ("for", "for", "for (int i = 0; i < n; i++) {\n}\n"),
    ],
    "sql": [
        ("table", "create table", "CREATE TABLE {name} (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL\n);\n"),
        ("select", "select join", "SELECT a.*, b.name\nFROM a\nJOIN b ON b.id = a.b_id\nWHERE a.id = ?;\n"),
    ],
    "html": [
        ("page", "صفحة | page", "<!doctype html>\n<html>\n<head><meta charset=\"utf-8\"><title>page</title></head>\n<body>\n\n</body>\n</html>\n"),
        ("form", "form", "<form method=\"post\">\n  <input name=\"name\" required>\n  <button type=\"submit\">send</button>\n</form>\n"),
    ],
    "yaml": [
        ("k8sdep", "k8s deployment", "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: app\nspec:\n  replicas: 2\n  selector:\n    matchLabels:\n      app: app\n  template:\n    metadata:\n      labels:\n        app: app\n    spec:\n      containers:\n      - name: app\n        image: app:latest\n        ports:\n        - containerPort: 8080\n"),
        ("gha", "GitHub Action", "name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: make test\n"),
    ],
    "dockerfile": [
        ("python", "python image", "FROM python:3.12-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nCMD [\"python\", \"app.py\"]\n"),
        ("node", "node image", "FROM node:20-alpine\nWORKDIR /app\nCOPY package*.json ./\nRUN npm ci --omit=dev\nCOPY . .\nEXPOSE 3000\nCMD [\"node\", \"server.js\"]\n"),
    ],
}


class SnippetPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        self.insert_snippet = None  # callable(lang_key, trigger, body)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("اللغة | lang:"))
        self.lang = QComboBox()
        self.lang.addItems(sorted(SNIPPETS))
        self.lang.currentTextChanged.connect(self._fill)
        row.addWidget(self.lang, 1)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Trigger | الاختصار", "Description | الوصف"])
        self.tree.itemDoubleClicked.connect(self._insert)
        lay.addWidget(self.tree, 1)
        lay.addWidget(QLabel("انقر مرتين للإدخال عند المؤشر | double-click to insert at cursor"))
        self._fill(self.lang.currentText())

    def _fill(self, lang):
        self.tree.clear()
        for trig, label, body in SNIPPETS.get(lang, []):
            it = QTreeWidgetItem([trig, label])
            it.setData(0, Qt.UserRole, (lang, trig, body))
            self.tree.addTopLevelItem(it)

    def _insert(self, item, _c=0):
        data = item.data(0, Qt.UserRole)
        if data and self.insert_snippet:
            self.insert_snippet(*data)


TEMPLATES = {
    "python-cli": {
        "desc": "Python CLI package (argparse, tests, pyproject)",
        "files": {
            "pyproject.toml": '[project]\nname = "app"\nversion = "0.1.0"\n[project.scripts]\napp = "app.main:main"\n',
            "app/__init__.py": "",
            "app/main.py": 'import argparse\n\n\ndef main():\n    p = argparse.ArgumentParser(prog="app")\n    p.add_argument("--name", default="world")\n    a = p.parse_args()\n    print(f"hello {a.name}")\n\n\nif __name__ == "__main__":\n    main()\n',
            "tests/test_main.py": 'from app.main import main\n\n\ndef test_runs():\n    main()\n',
            "README.md": "# app\n\nA small CLI.\n",
        },
    },
    "flask-api": {
        "desc": "Flask JSON API with health + blueprint",
        "files": {
            "requirements.txt": "flask>=3\n",
            "app.py": 'from flask import Flask, jsonify\n\napp = Flask(__name__)\n\n\n@app.get("/health")\ndef health():\n    return jsonify(ok=True)\n\n\nif __name__ == "__main__":\n    app.run(debug=True)\n',
            "README.md": "# flask-api\n\nRun: `flask --app app run`\n",
        },
    },
    "node-express": {
        "desc": "Express server with router + middleware",
        "files": {
            "package.json": '{\n  "name": "server",\n  "scripts": {"start": "node server.js"},\n  "dependencies": {"express": "^4"}\n}\n',
            "server.js": 'const express = require("express");\nconst app = express();\napp.use(express.json());\napp.get("/health", (req, res) => res.json({ ok: true }));\napp.listen(3000);\n',
            "README.md": "# server\n\n`npm install && npm start`\n",
        },
    },
    "docker-web": {
        "desc": "Dockerized static site (nginx) + compose",
        "files": {
            "Dockerfile": "FROM nginx:alpine\nCOPY html /usr/share/nginx/html\n",
            "compose.yaml": "services:\n  web:\n    build: .\n    ports: [\"8080:80\"]\n",
            "html/index.html": "<!doctype html>\n<h1>hello</h1>\n",
            "README.md": "# docker-web\n\n`docker compose up --build`\n",
        },
    },
}


CHEATSHEET_AR = [
    ("git", [
        ("git status", "حالة الملفات المتغيرة"),
        ("git add -A", "جهّز كل التغييرات (منطقة التجهيز)"),
        ("git commit -m \"msg\"", "احفظ التغييرات برسالة"),
        ("git pull --rebase", "حدّث من الريموت بدون merge commit"),
        ("git log --oneline -10", "آخر 10 Commits باختصار"),
        ("git stash / git stash pop", "خبّي التغييرات مؤقتًا وارجعها"),
        ("git checkout -b feature", "اعمل برانش جديد وانتقل له"),
    ]),
    ("docker", [
        ("docker ps -a", "كل الكونتينرات حتى الموقوفة"),
        ("docker logs -f NAME", "تابع السجل مباشرةً"),
        ("docker exec -it NAME sh", "ادخل إلى الحاوية عبر shell"),
        ("docker compose up -d", "شغّل كل الخدمات في الخلفية"),
        ("docker system prune", "نضّف الصور والكونتينرات المعلقة"),
    ]),
    ("linux", [
        ("df -h", "مساحة الأقراص بشكل مقروء"),
        ("du -sh * | sort -h", "أكبر المجلدات في المكان الحالي"),
        ("ss -tulpn", "المنافذ المفتوحة للاستماع والبرامج التي تستخدمها"),
        ("journalctl -u SVC -f", "سجل خدمة systemd مباشرةً"),
        ("chmod 644 file", "صلاحيات قراءة للكل وكتابة للمالك"),
        ("tar -xzf f.tar.gz", "فك ضغط أرشيف"),
    ]),
    ("sql", [
        ("SELECT ... LIMIT 10", "أول 10 صفوف فقط"),
        ("WHERE col LIKE 'a%'", "بحث يبدأ بحرف"),
        ("GROUP BY col + COUNT(*)", "عدّ الصفوف لكل قيمة"),
        ("JOIN b ON b.id = a.b_id", "ربط جدولين"),
        ("EXPLAIN QUERY PLAN ...", "شوف الخطة قبل التنفيذ"),
    ]),
]


class TemplatesPage(QWidget):
    """Curated built-in starter templates; scaffold writes real files."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Curated starter templates, written to a folder you pick. | "
            "قوالب بداية جاهزة تُكتب في مجلد تختاره."))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["template | قالب", "files | ملفات"])
        for key, tpl in TEMPLATES.items():
            it = QTreeWidgetItem([key, tpl["desc"]])
            it.setData(0, Qt.UserRole, key)
            for path in tpl["files"]:
                it.addChild(QTreeWidgetItem([path, ""]))
            self.tree.addTopLevelItem(it)
        self.tree.itemSelectionChanged.connect(self._preview)
        lay.addWidget(self.tree, 1)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        lay.addWidget(self.preview, 1)
        row = QHBoxLayout()
        self.dest = QLineEdit()
        self.dest.setPlaceholderText("target folder | مجلد الهدف")
        b = QPushButton("...")
        b.clicked.connect(self._pick)
        go = QPushButton("Scaffold | إنشاء")
        go.clicked.connect(self.scaffold)
        row.addWidget(self.dest, 1)
        row.addWidget(b)
        row.addWidget(go)
        lay.addLayout(row)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self):
        p = QFileDialog.getExistingDirectory(self, T("target folder | مجلد الهدف"))
        if p:
            self.dest.setText(p)

    def _current(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        it = items[0]
        while it.parent():
            it = it.parent()
        return it.data(0, Qt.UserRole), it

    def _preview(self):
        cur = self._current()
        if not cur:
            return
        key, _ = cur
        files = TEMPLATES[key]["files"]
        self.preview.setPlainText("\n\n".join(
            "=== %s ===\n%s" % (p, c) for p, c in files.items()))

    def scaffold(self):
        cur = self._current()
        dest = self.dest.text().strip()
        if not cur or not dest:
            self.status.setText(T("pick a template and a folder | اختر قالب ومجلد"))
            return
        key, _ = cur
        written = []
        for rel, content in TEMPLATES[key]["files"].items():
            full = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(full) or dest, exist_ok=True)
            if os.path.exists(full):
                self.status.setText(T("refused: %s exists | مرفوض: %s موجود" % (rel, rel)))
                return
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            written.append(rel)
        self.status.setText(T("wrote %s | تمت كتابة %s" % (plural_pair(len(written),"file")[0], plural_pair(len(written),"file",oblique=True)[1])))
        from .savefeedback import saved
        saved(self, dest, status=self.status)


class CheatSheetPage(QWidget):
    """Arabic cheat-sheet: common commands with Arabic explanations."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("search... | ابحث...")
        self.filter.textChanged.connect(self._fill)
        row.addWidget(self.filter, 1)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["command | الأمر", "explanation | الشرح"])
        self.tree.setColumnWidth(0, 300)
        self.tree.itemDoubleClicked.connect(self._copy)
        lay.addWidget(self.tree, 1)
        lay.addWidget(QLabel("double-click copies the command | انقر مرتين لنسخ الأمر"))
        self._fill("")

    def _fill(self, text):
        self.tree.clear()
        text = text.strip().lower()
        for group, rows in CHEATSHEET_AR:
            matches = [(c, d) for c, d in rows
                       if not text or text in c.lower() or text in d]
            if not matches:
                continue
            root = QTreeWidgetItem([group, ""])
            for cmd, desc in matches:
                it = QTreeWidgetItem([cmd, desc])
                it.setData(0, Qt.UserRole, cmd)
                root.addChild(it)
            self.tree.addTopLevelItem(root)
            root.setExpanded(True)

    def _copy(self, item, _c=0):
        cmd = item.data(0, Qt.UserRole)
        if cmd:
            QApplication.clipboard().setText(cmd)


class ReadmePage(QWidget):
    """Generate a README.md draft from a real project folder."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        _h = QLabel("Pick a project folder first, then Generate writes the draft and "
                    "Write README.md saves it. | اختر مجلد المشروع الأول، وبعدها Generate "
                    "بيكتب المسودة وWrite README.md بيحفظها.")
        _h.setWordWrap(True)
        _h.setObjectName("hint")
        lay.addWidget(_h)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("project folder | مجلد المشروع")
        b = QPushButton("...")
        b.clicked.connect(self._pick)
        go = QPushButton("Generate | إنشاء")
        go.clicked.connect(self.generate)
        row.addWidget(self.folder, 1)
        row.addWidget(b)
        row.addWidget(go)
        lay.addLayout(row)
        self.out = QPlainTextEdit()
        lay.addWidget(self.out, 1)
        row = QHBoxLayout()
        save = QPushButton("Write README.md | كتابة README.md")
        save.clicked.connect(self.save)
        row.addStretch(1)
        row.addWidget(save)
        lay.addLayout(row)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self):
        p = QFileDialog.getExistingDirectory(self, T("project folder | مجلد المشروع"))
        if p:
            self.folder.setText(p)

    def generate(self):
        root = self.folder.text().strip()
        if not os.path.isdir(root):
            self.status.setText(T("pick a folder | اختر مجلد"))
            return
        name = os.path.basename(root.rstrip("/"))
        langs, files = {}, []
        for dirpath, dirs, fns in os.walk(root):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".venv", "venv")]
            depth = dirpath[len(root):].count(os.sep)
            if depth > 2:
                continue
            for fn in fns:
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                files.append(rel)
                ext = os.path.splitext(fn)[1].lower()
                langs[ext] = langs.get(ext, 0) + 1
        top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6]
        tree = "\n".join("  " + f for f in sorted(files)[:40])
        if len(files) > 40:
            tree += "\n  ... (%d more)" % (len(files) - 40)
        has_req = os.path.exists(os.path.join(root, "requirements.txt"))
        has_pkg = os.path.exists(os.path.join(root, "package.json"))
        has_pypr = os.path.exists(os.path.join(root, "pyproject.toml"))
        install = []
        if has_req:
            install.append("pip install -r requirements.txt")
        if has_pypr:
            install.append("pip install .")
        if has_pkg:
            install.append("npm install")
        doc = [
            "# %s" % name, "",
            T("## Overview | نظرة عامة"), "",
            T("(describe what this project does) | (اشرح ما يفعله هذا المشروع)"), "",
            "## Layout", "", "```", tree, "```", "",
            T("## Main file types | أنواع الملفات الأساسية"), "",
        ]
        doc += ["- `%s` (%d)" % (e or "(none)", n) for e, n in top]
        if install:
            doc += ["", "## Setup", "", "```sh"] + install + ["```"]
        doc += ["", "---", T("Generated by Z Code | أُنشئ بواسطة Z Code")]
        self.out.setPlainText("\n".join(doc))
        self.status.setText(T("draft ready | المسودة جاهزة"))

    def save(self):
        root = self.folder.text().strip()
        text = self.out.toPlainText()
        if not os.path.isdir(root) or not text.strip():
            return
        path = os.path.join(root, "README.md")
        if os.path.exists(path):
            self.status.setText(T("README.md exists, not overwriting | README.md موجود، لن يُستبدل"))
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        from .savefeedback import saved
        saved(self, path, status=self.status)


class SnippetTabsPanel(QWidget):
    """Snippets tab: library + Arabic cheat-sheet + README gen."""

    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.library = SnippetPanel(parent)
        self.cheatsheet = CheatSheetPage()
        self.readme = ReadmePage()
        self.tabs.addTab(self.library, icons.icon("snippet"), "Library | مكتبة")
        self.tabs.addTab(self.cheatsheet, icons.icon("cheatsheet"), "Cheat-sheet | شيت")
        self.tabs.addTab(self.readme, icons.icon("doc"), "README")
        lay.addWidget(self.tabs)

    @property
    def insert_snippet(self):
        return self.library.insert_snippet

    @insert_snippet.setter
    def insert_snippet(self, fn):
        self.library.insert_snippet = fn
