"""Dashboard start tab | لوحة البداية: recent projects, docker/git status, tip of the day."""
import os
import subprocess
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QScrollArea, QFrame)

TIPS = [
    ("docker system prune removes stopped images and containers - run it once in a while to free up space.",
     "docker system prune بيمسح الصور والكونتينرات الواقفة — شغله كل فترة يوفرلك مساحة."),
    ("git stash saves your work temporarily without a commit, and git stash pop brings it back.",
     "git stash بيحفظ شغلك مؤقتا من غير كوميت، وgit stash pop بيرجعه."),
    ("In Z Code: Ctrl+P opens any file by name, and Ctrl+Shift+P opens the command palette.",
     "في Z Code: Ctrl+P يفتح أي ملف بالاسم، وCtrl+Shift+P يفتح لوحة الأوامر."),
    ("journalctl -u service-name -f follows a systemd service log live.",
     "journalctl -u اسم-الخدمة -f بيتابع لوج خدمة systemd لايف."),
    ("chmod 600 on .env files and keys - never skip it.",
     "chmod 600 على ملفات .env والمفاتيح — متهملهاش أبدا."),
    ("ss -tulpn shows which ports are listening and which program holds each one.",
     "ss -tulpn بيقولك إيه المنافذ اللي شغالة وإيه البرنامج اللي ماسكها."),
    ("docker logs -f --tail 100 container-name: last 100 lines plus live follow.",
     "docker logs -f --tail 100 اسم-الكونتينر: آخر 100 سطر ومتابعة لايف."),
    ("kubectl get pods -A lists all pods in all namespaces.",
     "kubectl get pods -A بيجيب كل الـ pods في كل الـ namespaces."),
    ("git log --oneline --graph draws the commit tree nicely.",
     "git log --oneline --graph بيرسم شجرة الكوميتات بشكل جميل."),
    ("Ctrl+D in the Z Code terminal closes the tab, and Ctrl+Shift+T opens a new one.",
     "Ctrl+D في طرفية Z Code يقفل التبويب، وCtrl+Shift+T يفتح تاب جديد."),
]


class _Probe(QThread):
    done = pyqtSignal(str, str)  # docker status, git status

    def __init__(self, project):
        super().__init__()
        self.project = project

    def _cmd(self, args, cwd=None):
        try:
            p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=2)
            return p.stdout.strip(), p.returncode
        except Exception:
            return "", 1

    def run(self):
        out, code = self._cmd(["docker", "info", "--format", "{{.ContainersRunning}}"])
        docker = (f"Docker: {out} running | Docker: {out} كونتينر شغال"
                  if code == 0 else "Docker: not running | Docker: مش شغال")
        git = "⎇ Git: no project open | ⎇ Git: مفيش مشروع مفتوح"
        if self.project and os.path.isdir(self.project):
            br, c1 = self._cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=self.project)
            st, c2 = self._cmd(["git", "status", "--porcelain"], cwd=self.project)
            if c1 == 0:
                n = len([l for l in st.splitlines() if l.strip()])
                git = (f"⎇ Git: {br} — {n} changes | ⎇ Git: {br} — {n} تعديل" if n
                       else f"⎇ Git: {br} — clean | ⎇ Git: {br} — نظيف")
            else:
                git = "⎇ Git: not a repo | ⎇ Git: مش repo"
        self.done.emit(docker, git)


class Dashboard(QWidget):
    def minimumSizeHint(self):      # never force the window taller than a small screen
        from PyQt5.QtCore import QSize
        return QSize(200, 100)

    def __init__(self, open_folder, recents_getter):
        super().__init__()
        self.open_folder = open_folder
        self.recents_getter = recents_getter
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        page.setWidget(inner)
        outer.addWidget(page)
        root = QVBoxLayout(inner)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)
        title = QLabel("Welcome to Z Code | أهلا بيك في Z Code")
        f = QFont(); f.setPointSize(20); f.setBold(True)
        title.setFont(f)
        title.setWordWrap(True)
        root.addWidget(title)
        sub = QLabel("آخر مشاريعك، وحالة Docker وGit، ونصيحة اليوم | your projects at a glance")
        sub.setObjectName("hint")
        sub.setWordWrap(True)
        root.addWidget(sub)

        self.docker_lbl = QLabel("Docker: …")
        self.git_lbl = QLabel("⎇ Git: …")
        for l in (self.docker_lbl, self.git_lbl):
            l.setObjectName("welcomeCard")
            l.setWordWrap(True)
            root.addWidget(l)

        day = __import__("datetime").date.today().timetuple().tm_yday
        en_tip, ar_tip = TIPS[day % len(TIPS)]
        tip = QLabel("tip: " + en_tip + " | نصيحة اليوم: " + ar_tip)
        tip.setWordWrap(True)
        tip.setObjectName("welcomeTip")
        root.addWidget(tip)

        root.addWidget(QLabel("آخر المشاريع | recent projects:"))
        self.scroll = QScrollArea()
        self.scroll.setMinimumHeight(120)
        self.scroll.setWidgetResizable(True)
        self.listw = QWidget()
        self.listlay = QVBoxLayout(self.listw)
        self.listlay.setSpacing(6)
        self.scroll.setWidget(self.listw)
        root.addWidget(self.scroll, 1)
        self.rebuild()

    def rebuild(self):
        while self.listlay.count():
            it = self.listlay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        roots = []
        for path in self.recents_getter():
            d = path if os.path.isdir(path) else os.path.dirname(path)
            if d and d not in roots:
                roots.append(d)
        if not roots:
            self.listlay.addWidget(QLabel("لسه مفيش مشاريع | no projects yet"))
        for d in roots[:10]:
            b = QPushButton(" " + d)
            from .fileicons import file_icon
            b.setIcon(file_icon(d, is_dir=os.path.isdir(d), size=18))
            b.setStyleSheet("text-align:left; padding:8px;")
            b.clicked.connect(lambda _c, p=d: self.open_folder(p))
            self.listlay.addWidget(b)
        self.listlay.addStretch(1)
        project = roots[0] if roots else None
        self._probe = _Probe(project)
        self._probe.done.connect(self._fill)
        self._probe.finished.connect(self._probe.deleteLater)
        self._probe.start()

    def _fill(self, docker, git):
        from .i18n import set_textT
        set_textT(self.docker_lbl, docker)
        set_textT(self.git_lbl, git)
