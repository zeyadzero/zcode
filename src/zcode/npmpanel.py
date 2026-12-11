"""Web dev panel: package.json scripts runner, project scaffolding, dev server + preview."""
import json
import os
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QListWidget, QListWidgetItem, QFileDialog, QLineEdit,
                             QComboBox, QInputDialog)
from PyQt5.QtCore import Qt
from .i18n import T

SCAFFOLDS = [
    ("Node API (simple) | Node API (بسيط)", None),  # generated locally, no network
    ("React (Vite)", "npm create vite@latest {name} -- --template react"),
    ("Next.js", "npx create-next-app@latest {name}"),
    ("Angular", "npx @angular/cli new {name}"),
    ("Express", "npm init -y && npm install express"),
]

NODE_API_FILES = {
    "package.json": '{\n  "name": "{name}",\n  "version": "1.0.0",\n  "main": "server.js",\n  "scripts": {\n    "start": "node server.js",\n    "dev": "node server.js"\n  }\n}\n',
    "server.js": 'const http = require("http");\nconst port = process.env.PORT || 3000;\nhttp.createServer((req, res) => {\n  res.writeHead(200, {"Content-Type": "application/json"});\n  res.end(JSON.stringify({ ok: true, path: req.url }));\n}).listen(port, () => console.log("listening on " + port));\n',
    ".gitignore": "node_modules/\n.env\n",
    "README.md": "# {name}\n\nnpm start\n",
}


def scaffold_node_api(dest, name):
    os.makedirs(dest, exist_ok=True)
    for fn, content in NODE_API_FILES.items():
        with open(os.path.join(dest, fn), "w", encoding="utf-8") as f:
            f.write(content.replace("{name}", name))


def read_scripts(project_dir):
    try:
        with open(os.path.join(project_dir, "package.json"), encoding="utf-8") as f:
            pkg = json.load(f)
        return pkg.get("name", ""), pkg.get("scripts", {})
    except Exception:
        return "", {}


class NpmPanel(QWidget):
    """Needs get_cwd, run_in_terminal(cmd, cwd), open_preview(url) callables."""
    def __init__(self, get_cwd, run_in_terminal=None, open_preview=None, parent=None):
        super().__init__()
        self.get_cwd = get_cwd
        self.run_in_terminal = run_in_terminal or (lambda cmd, cwd=None: None)
        self.open_preview = open_preview or (lambda url: None)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText("مجلد المشروع | project dir")
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        reloadb = QPushButton("قراءة | load")
        reloadb.clicked.connect(self.load)
        for x in (self.dir, pick, reloadb):
            row.addWidget(x)
        row.setStretch(0, 1)
        lay.addLayout(row)
        self.pkg_name = QLabel("")
        lay.addWidget(self.pkg_name)
        lay.addWidget(QLabel("scripts - double-click to run | السكربتات - انقر مرتين للتشغيل"))
        self.scripts = QListWidget()
        self.scripts.itemDoubleClicked.connect(self._run_script)
        lay.addWidget(self.scripts, 1)
        row2 = QHBoxLayout()
        for label, fn in (("npm install", lambda: self._term("npm install")),
                          (T("dev + preview | تطوير ومعاينة"), self._dev),
                          (T("build | بناء"), lambda: self._run_named("build"))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row2.addWidget(b)
        lay.addLayout(row2)
        lay.addWidget(QLabel("مشروع جديد | new project:"))
        row3 = QHBoxLayout()
        self.scaffold = QComboBox()
        for name, _cmd in SCAFFOLDS:
            self.scaffold.addItem(name)
        go = QPushButton("إنشاء | create")
        go.setObjectName("accent")
        go.clicked.connect(self._scaffold)
        row3.addWidget(self.scaffold, 1)
        row3.addWidget(go)
        lay.addLayout(row3)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "المشروع | project", self.dir.text() or self.get_cwd())
        if d:
            self.dir.setText(d)
            self.load()

    def load(self):
        d = self.dir.text().strip() or self.get_cwd()
        name, scripts = read_scripts(d)
        self.pkg_name.setText(name or T("لا يوجد package.json | no package.json"))
        self.scripts.clear()
        for k, v in scripts.items():
            it = QListWidgetItem("%s  →  %s" % (k, v))
            it.setData(Qt.UserRole, k)
            self.scripts.addItem(it)

    def _term(self, cmd):
        self.run_in_terminal(cmd, self.dir.text().strip() or self.get_cwd())
        self.status.setText(T("يعمل في الطرفية | running: ") + cmd)

    def _run_script(self, item):
        self._term("npm run " + item.data(Qt.UserRole))

    def _run_named(self, name):
        self._term("npm run " + name)

    def _dev(self):
        self._term("npm run dev")
        self.open_preview("http://localhost:3000")
        self.status.setText(T("npm run dev في الطرفية + معاينة على :3000 | dev server + preview on :3000"))

    def _scaffold(self):
        name, ok = QInputDialog.getText(self, "اسم المشروع | project name", "name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        idx = self.scaffold.currentIndex()
        label, cmd = SCAFFOLDS[idx]
        parent = self.dir.text().strip() or self.get_cwd()
        dest = os.path.join(parent, name)
        if cmd is None:
            scaffold_node_api(dest, name)
            self.dir.setText(dest)
            self.load()
            self.status.setText(T("أُنشئ محليًا دون إنترنت ✓ | created locally, no network: ") + dest)
            from .savefeedback import saved
            saved(self, dest, status=self.status)
        else:
            self._term(cmd.replace("{name}", name))
            self.status.setText(T("يُنزَّل من npm (يتطلب إنترنت) | needs network: ") + cmd.replace("{name}", name))
