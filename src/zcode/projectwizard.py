"""New Project wizard: pick a project type, name, folder -> real runnable scaffold.
All templates are plain text written directly - no network, no package installs."""
import os

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QLineEdit, QPushButton, QListWidget, QListWidgetItem,
                             QFileDialog, QCheckBox, QDialogButtonBox, QWidget)

from .i18n import T

# each template: label pair, description pair, files {path: content}, main file
_PY_MAIN = '''"""{name} - entry point."""
import argparse


def main():
    p = argparse.ArgumentParser(description="{name}")
    p.add_argument("--verbose", "-v", action="store_true", help="more output")
    p.parse_args()
    print("hello from {name}")


if __name__ == "__main__":
    main()
'''

_ICON_FILE = {"python-cli": "x.py", "python-package": "x.py", "flask": "x.py", "fastapi": "x.py",
              "node-cli": "package.json", "express": "package.json", "static-site": "x.html",
              "bash": "x.sh", "c": "x.c", "go": "x.go", "rust": "x.rs", "docker-app": "Dockerfile"}
_TEMPLATES = [
    {
        "id": "python-cli",
        "label": "Python CLI | أداة بايثون",
        "desc": "command-line app with argparse | تطبيق سطر أوامر بـ argparse",
        "main": "main.py",
        "files": {
            "README.md": "# {name}\n\nPython command-line app.\n\nRun: `python3 main.py`\n",
            "main.py": _PY_MAIN,
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n",
        },
    },
    {
        "id": "python-package",
        "label": "Python package | مكتبة بايثون",
        "desc": "pyproject + src layout + tests | حزمة قابلة للتثبيت باختبارات",
        "main": "src/{name}/__init__.py",
        "files": {
            "README.md": "# {name}\n\nPython package.\n\nInstall locally: `pip install -e .`\n",
            "pyproject.toml": "[build-system]\nrequires = [\"setuptools>=61\"]\nbuild-backend = \"setuptools.build_meta\"\n\n[project]\nname = \"{name}\"\nversion = \"0.1.0\"\ndescription = \"{name}\"\nrequires-python = \">=3.9\"\n",
            "src/{name}/__init__.py": '"""{name}."""\n__version__ = "0.1.0"\n',
            "tests/test_smoke.py": "def test_import():\n    import {modname}\n    assert {modname}.__version__\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\ndist/\n*.egg-info/\n",
        },
    },
    {
        "id": "flask",
        "label": "Flask web app | تطبيق ويب Flask",
        "desc": "app.py + templates + static | تطبيق ويب بقوالب جاهزة",
        "main": "app.py",
        "files": {
            "README.md": "# {name}\n\nFlask web app.\n\nRun: `pip install flask && python3 app.py` then open http://127.0.0.1:5000\n",
            "app.py": "from flask import Flask, render_template\n\napp = Flask(__name__)\n\n\n@app.route(\"/\")\ndef index():\n    return render_template(\"index.html\", name=\"{name}\")\n\n\nif __name__ == \"__main__\":\n    app.run(debug=True)\n",
            "templates/index.html": "<!doctype html>\n<meta charset=\"utf-8\">\n<title>{name}</title>\n<link rel=\"stylesheet\" href=\"/static/style.css\">\n<h1>{name}</h1>\n<p>Your Flask app is running.</p>\n",
            "static/style.css": "body {{ font-family: sans-serif; margin: 2em; }}\n",
            "requirements.txt": "flask>=3\n",
            ".gitignore": "__pycache__/\n.venv/\n",
        },
    },
    {
        "id": "fastapi",
        "label": "FastAPI service | خدمة FastAPI",
        "desc": "REST API with uvicorn | واجهة REST جاهزة",
        "main": "main.py",
        "files": {
            "README.md": "# {name}\n\nFastAPI service.\n\nRun: `pip install fastapi uvicorn && uvicorn main:app --reload` then open http://127.0.0.1:8000/docs\n",
            "main.py": "from fastapi import FastAPI\n\napp = FastAPI(title=\"{name}\")\n\n\n@app.get(\"/\")\ndef root():\n    return {{\"app\": \"{name}\", \"ok\": True}}\n\n\n@app.get(\"/health\")\ndef health():\n    return {{\"status\": \"up\"}}\n",
            "requirements.txt": "fastapi>=0.110\nuvicorn[standard]\n",
            ".gitignore": "__pycache__/\n.venv/\n",
        },
    },
    {
        "id": "node-cli",
        "label": "Node CLI | أداة Node",
        "desc": "package.json + index.js | أداة سطر أوامر Node.js",
        "main": "index.js",
        "files": {
            "README.md": "# {name}\n\nNode.js command-line app.\n\nRun: `node index.js`\n",
            "package.json": "{{\n  \"name\": \"{name}\",\n  \"version\": \"0.1.0\",\n  \"private\": true,\n  \"main\": \"index.js\",\n  \"scripts\": {{ \"start\": \"node index.js\" }}\n}}\n",
            "index.js": "#!/usr/bin/env node\nconst args = process.argv.slice(2);\nconsole.log(\"hello from {name}\", args.join(\" \"));\n",
            ".gitignore": "node_modules/\n",
        },
    },
    {
        "id": "express",
        "label": "Express API | خادم Express",
        "desc": "server.js + routes | خادم REST بـ Express",
        "main": "server.js",
        "files": {
            "README.md": "# {name}\n\nExpress API server.\n\nRun: `npm install && npm start` then open http://127.0.0.1:3000\n",
            "package.json": "{{\n  \"name\": \"{name}\",\n  \"version\": \"0.1.0\",\n  \"private\": true,\n  \"scripts\": {{ \"start\": \"node server.js\" }},\n  \"dependencies\": {{ \"express\": \"^4\" }}\n}}\n",
            "server.js": "const express = require(\"express\");\nconst app = express();\napp.use(express.json());\n\napp.get(\"/\", (_req, res) => res.json({{ app: \"{name}\", ok: true }}));\napp.get(\"/health\", (_req, res) => res.json({{ status: \"up\" }}));\n\nconst port = process.env.PORT || 3000;\napp.listen(port, () => console.log(`{name} on :${{port}}`));\n",
            ".gitignore": "node_modules/\n",
        },
    },
    {
        "id": "static-site",
        "label": "Static website | موقع ثابت",
        "desc": "HTML + CSS + JS | صفحة ويب بدون خادم",
        "main": "index.html",
        "files": {
            "README.md": "# {name}\n\nStatic website. Open index.html in a browser, or serve: `python3 -m http.server`\n",
            "index.html": "<!doctype html>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>{name}</title>\n<link rel=\"stylesheet\" href=\"style.css\">\n<h1>{name}</h1>\n<p>Edit index.html and app.js to start.</p>\n<script src=\"app.js\"></script>\n",
            "style.css": "body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 40rem; }}\n",
            "app.js": "console.log(\"{name} ready\");\n",
        },
    },
    {
        "id": "bash",
        "label": "Bash tool | أداة Bash",
        "desc": "main.sh + Makefile | سكربت صدفة منظم",
        "main": "main.sh",
        "files": {
            "README.md": "# {name}\n\nBash tool.\n\nRun: `./main.sh` or `make run`\n",
            "main.sh": "#!/usr/bin/env bash\nset -euo pipefail\n\necho \"hello from {name}\"\n",
            "Makefile": "run:\n\t./main.sh\n",
        },
    },
    {
        "id": "c",
        "label": "C program | برنامج C",
        "desc": "main.c + Makefile | برنامج سي مع بناء",
        "main": "main.c",
        "files": {
            "README.md": "# {name}\n\nC program.\n\nBuild + run: `make run`\n",
            "main.c": "#include <stdio.h>\n\nint main(void) {{\n    printf(\"hello from {name}\\n\");\n    return 0;\n}}\n",
            "Makefile": "CC ?= cc\nCFLAGS ?= -O2 -Wall\n\n{name}: main.c\n\t$(CC) $(CFLAGS) -o {name} main.c\n\nrun: {name}\n\t./{name}\n\nclean:\n\trm -f {name}\n",
            ".gitignore": "{name}\n*.o\n",
        },
    },
    {
        "id": "go",
        "label": "Go program | برنامج Go",
        "desc": "go.mod + main.go | برنامج جو جاهز",
        "main": "main.go",
        "files": {
            "README.md": "# {name}\n\nGo program.\n\nRun: `go run .`\n",
            "go.mod": "module {name}\n\ngo 1.21\n",
            "main.go": "package main\n\nimport \"fmt\"\n\nfunc main() {{\n\tfmt.Println(\"hello from {name}\")\n}}\n",
        },
    },
    {
        "id": "rust",
        "label": "Rust program | برنامج Rust",
        "desc": "Cargo.toml + src/main.rs | مشروع راست بالشحن",
        "main": "src/main.rs",
        "files": {
            "README.md": "# {name}\n\nRust program.\n\nRun: `cargo run`\n",
            "Cargo.toml": "[package]\nname = \"{name}\"\nversion = \"0.1.0\"\nedition = \"2021\"\n",
            "src/main.rs": "fn main() {{\n    println!(\"hello from {name}\");\n}}\n",
            ".gitignore": "target/\n",
        },
    },
    {
        "id": "docker-app",
        "label": "Docker app | تطبيق Docker",
        "desc": "Dockerfile + app | تطبيق جاهز للحاوية",
        "main": "Dockerfile",
        "files": {
            "README.md": "# {name}\n\nDockerized app.\n\nBuild: `docker build -t {name} .`  Run: `docker run --rm {name}`\n",
            "Dockerfile": "FROM python:3.12-slim\nWORKDIR /app\nCOPY main.py .\nCMD [\"python3\", \"main.py\"]\n",
            "main.py": 'print("hello from {name} (in a container)")\n',
            ".dockerignore": ".git\n",
        },
    },
]


def template_ids():
    return [t["id"] for t in _TEMPLATES]


def scaffold(tpl_id, name, root, git_init=False):
    """Write a template to disk. Returns (main_file_path, files_written)."""
    tpl = next(t for t in _TEMPLATES if t["id"] == tpl_id)
    modname = name.replace("-", "_")
    written = []
    for rel, content in tpl["files"].items():
        rel = rel.format(name=name, modname=modname)
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            text = content.format(name=name, modname=modname)
            if rel.lower().endswith((".html", ".htm", ".css")):
                from .formatter import format_text
                text = format_text(text, rel)[0]  # generated markup/styles come out indented
            f.write(text)
        if rel.endswith(".sh"):
            os.chmod(p, 0o755)
        written.append(rel)
    if git_init:
        import subprocess
        subprocess.run(["git", "init", "-q"], cwd=root, capture_output=True)
    return os.path.join(root, tpl["main"].format(name=name, modname=modname)), written


class ProjectWizardDialog(QDialog):
    """Two-step-feel single dialog: type list on the left, details on the right."""

    def __init__(self, parent=None, base_dir=""):
        super().__init__(parent)
        self.setWindowTitle(T("New Project | مشروع جديد"))
        self.resize(640, 420)
        self.result = None  # (tpl_id, name, root, git_init)
        lay = QVBoxLayout(self)

        split = QHBoxLayout()
        self.types = QListWidget()
        self.types.setIconSize(QSize(22, 22))
        for t in _TEMPLATES:
            it = QListWidgetItem(T(t["label"]))
            try:
                from .fileicons import file_icon
                it.setIcon(file_icon(_ICON_FILE.get(t["id"], "x.txt"), is_dir=False,
                                     theme=getattr(parent, "mode", "Z Dark") if parent else "Z Dark", size=22))
            except Exception:
                pass
            it.setData(Qt.UserRole, t["id"])
            self.types.addItem(it)
        self.types.setCurrentRow(0)
        self.types.currentItemChanged.connect(self._type_changed)
        split.addWidget(self.types, 2)

        right = QVBoxLayout()
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        self.desc.setObjectName("hint")
        right.addWidget(self.desc)
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText(T("my-project | اسم المشروع"))
        form.addRow(T("Name | الاسم"), self.name)
        locrow = QHBoxLayout()
        self.loc = QLineEdit(base_dir or os.path.expanduser("~"))
        lb = QPushButton("…")
        lb.setFixedWidth(32)
        lb.clicked.connect(self._pick_dir)
        locrow.addWidget(self.loc, 1)
        locrow.addWidget(lb)
        lw = QWidget(); lw.setLayout(locrow)
        form.addRow(T("Create inside | الفولدر"), lw)
        right.addLayout(form)
        self.git = QCheckBox(T("git init | جهّز مستودع جيت"))
        self.git.setChecked(True)
        right.addWidget(self.git)
        right.addStretch(1)
        split.addLayout(right, 3)
        lay.addLayout(split)

        self.err = QLabel()
        self.err.setObjectName("warn")
        self.err.setWordWrap(True)
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(T("Create | إنشاء"))
        bb.button(QDialogButtonBox.Cancel).setText(T("Cancel | إلغاء"))
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._type_changed()

    def _type_changed(self, *_):
        it = self.types.currentItem()
        if it:
            tpl = next(t for t in _TEMPLATES if t["id"] == it.data(Qt.UserRole))
            self.desc.setText(T(tpl["desc"]))

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, T("Create inside | يتعمل جوه أنهي فولدر"), self.loc.text())
        if d:
            self.loc.setText(d)

    def _accept(self):
        name = self.name.text().strip().replace(" ", "-")
        if not name:
            self.err.setText(T("type a project name first | اكتب اسم المشروع الأول"))
            return
        if not all(c.isalnum() or c in "-_." for c in name):
            self.err.setText(T("letters, digits, - _ . only | حروف وأرقام و- _ . بس"))
            return
        base = self.loc.text().strip()
        root = os.path.join(base, name)
        if os.path.exists(root):
            self.err.setText(root + " " + T("already exists | موجود أصلا"))
            return
        it = self.types.currentItem()
        self.result = (it.data(Qt.UserRole), name, root, self.git.isChecked())
        self.accept()
