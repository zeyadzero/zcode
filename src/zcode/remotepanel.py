"""Remote tab: pick SSH / Docker / Podman / Kubernetes, browse the remote
folders, open a file into the editor and save it back."""
import posixpath
import threading

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from . import remotefs
from .i18n import T, set_textT


class WorkspacePanel(QWidget):
    open_remote = pyqtSignal(object, str, str)     # Target, path, content
    _done = pyqtSignal(object, object)             # callback, result-or-exception

    def __init__(self):
        super().__init__()
        self.target = None
        self.cwd = "/"
        self.run_in_terminal = None
        self._done.connect(lambda cb, res: cb(res))
        lay = QVBoxLayout(self)
        hint = QLabel("Work on files inside a server, a container or a pod as if they were local: "
                      "pick the kind, connect, double-click a file to edit it, Ctrl+S saves it back. "
                      "Uses your own ssh / docker / podman / kubectl; passwords are never stored. | "
                      "اشتغل على ملفات جوه سيرفر أو كونتينر أو pod كأنها عندك: اختار النوع، اتصل، "
                      "دوس مرتين على ملف يتفتح للتعديل، و Ctrl+S بيحفظه مكانه. بيستخدم ssh و docker و "
                      "podman و kubectl بتوعك؛ مفيش باسورد بيتخزن.")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)

        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItem("SSH server | سيرفر SSH", "ssh")
        self.kind.addItem("Docker container | كونتينر Docker", "docker")
        self.kind.addItem("Podman container | كونتينر Podman", "podman")
        self.kind.addItem("Kubernetes pod | Pod كوبرنيتس", "k8s")
        self.kind.currentIndexChanged.connect(self._kind_changed)
        row.addWidget(self.kind)
        self.stack = QStackedWidget()
        row.addWidget(self.stack, 1)
        lay.addLayout(row)

        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # ssh
        self.user = QLineEdit(); self.user.setPlaceholderText("user | المستخدم")
        self.host = QLineEdit(); self.host.setPlaceholderText("host | الهوست")
        self.port = QLineEdit(); self.port.setPlaceholderText("22"); self.port.setMaximumWidth(60)
        self.key = QLineEdit(); self.key.setPlaceholderText("~/.ssh/id_ed25519")
        for x in (self.user, self.host, self.port, self.key):
            r.addWidget(x)
        self.stack.addWidget(w)
        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # docker / podman
        self.cont = QComboBox(); self.cont.setEditable(True)
        self.cont.lineEdit().setPlaceholderText("container name | اسم الكونتينر")
        r.addWidget(self.cont, 1)
        self.stack.addWidget(w)
        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # k8s
        self.ns = QLineEdit(); self.ns.setPlaceholderText("namespace | النيم سبيس"); self.ns.setMaximumWidth(160)
        self.pod = QComboBox(); self.pod.setEditable(True)
        self.pod.lineEdit().setPlaceholderText("pod | الـ pod")
        self.kc = QLineEdit(); self.kc.setPlaceholderText("container (optional) | كونتينر (اختياري)")
        r.addWidget(self.ns); r.addWidget(self.pod, 1); r.addWidget(self.kc)
        self.stack.addWidget(w)

        btns = QHBoxLayout()
        self.list_btn = QPushButton("List running | اعرض الشغال")
        self.list_btn.clicked.connect(self.refresh_targets)
        self.connect_btn = QPushButton("Connect | اتصل")
        self.connect_btn.clicked.connect(self.connect_target)
        self.term_btn = QPushButton("Shell in terminal | طرفية")
        self.term_btn.clicked.connect(self.open_shell)
        for b in (self.list_btn, self.connect_btn, self.term_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)

        prow = QHBoxLayout()
        self.up_btn = QPushButton("↑")
        self.up_btn.setMaximumWidth(40)
        self.up_btn.clicked.connect(self.go_up)
        self.path = QLineEdit()
        self.path.returnPressed.connect(lambda: self.browse(self.path.text().strip() or "/"))
        self.reload_btn = QPushButton("Reload | تحديث")
        self.reload_btn.clicked.connect(lambda: self.browse(self.cwd))
        self.new_btn = QPushButton("New file | ملف جديد")
        self.new_btn.clicked.connect(self.new_file)
        prow.addWidget(self.up_btn); prow.addWidget(self.path, 1)
        prow.addWidget(self.reload_btn); prow.addWidget(self.new_btn)
        lay.addLayout(prow)

        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        self.list.itemDoubleClicked.connect(self._open_item)
        lay.addWidget(self.list, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self._kind_changed()

    # ---- plumbing
    def _bg(self, fn, done):
        def work():
            try:
                res = fn()
            except Exception as ex:      # shown to the user, never swallowed
                res = ex
            self._done.emit(done, res)
        threading.Thread(target=work, daemon=True).start()

    def _say(self, text):
        self.status.setText(text)

    def _kind_changed(self):
        k = self.kind.currentData()
        self.stack.setCurrentIndex(0 if k == "ssh" else (2 if k == "k8s" else 1))
        self.list_btn.setVisible(k != "ssh")

    def current_target(self):
        k = self.kind.currentData()
        if k == "ssh":
            return remotefs.Target("ssh", host=self.host.text().strip(), user=self.user.text().strip(),
                                   port=self.port.text().strip(), key=self.key.text().strip())
        if k == "k8s":
            return remotefs.Target("k8s", pod=self.pod.currentText().strip(), namespace=self.ns.text().strip(),
                                   k8s_container=self.kc.text().strip())
        return remotefs.Target(k, container=self.cont.currentText().strip())

    # ---- actions
    def refresh_targets(self):
        k = self.kind.currentData()
        self._say(T("looking... | بدوّر..."))

        def done(res):
            if isinstance(res, Exception):
                self._say(T("could not list | مقدرتش أعرض") + ": " + str(res))
                return
            box = self.pod if k == "k8s" else self.cont
            box.clear()
            box.addItems(res)
            self._say(T("%d running | %d شغّال" % (len(res), len(res))))
        self._bg(lambda: remotefs.list_targets(k, self.ns.text().strip()), done)

    def connect_target(self):
        t = self.current_target()
        if not t.valid():
            self._say(T("fill in the target first | املا الهدف الأول"))
            return
        self.target = t
        self._say(T("connecting to %s... | بتصل بـ %s..." % (t.label(), t.label())))

        def done(res):
            if isinstance(res, Exception):
                self._say(T("connection failed | فشل الاتصال") + ": " + str(res))
                self.target = None
                return
            self.browse(res)
        self._bg(lambda: remotefs.home(t), done)

    def browse(self, path):
        t = self.target
        if t is None:
            self._say(T("connect first | اتصل الأول"))
            return

        def done(res):
            if isinstance(res, Exception):
                self._say(T("cannot open the folder | مش قادر أفتح الفولدر") + ": " + str(res))
                return
            self.cwd = path
            self.path.setText(path)
            self.list.clear()
            for name, is_dir in res:
                it = QListWidgetItem(("📁 " if False else "") + name + ("/" if is_dir else ""))
                it.setData(Qt.UserRole, (name, is_dir))
                self.list.addItem(it)
            self._say("%s  %s  (%d)" % (t.label(), path, len(res)))
        self._bg(lambda: remotefs.listdir(t, path), done)

    def go_up(self):
        self.browse(posixpath.dirname(self.cwd.rstrip("/")) or "/")

    def _open_item(self, item):
        name, is_dir = item.data(Qt.UserRole)
        p = posixpath.join(self.cwd, name)
        if is_dir:
            self.browse(p)
            return
        t = self.target
        self._say(T("opening %s... | بفتح %s..." % (name, name)))

        def done(res):
            if isinstance(res, Exception):
                self._say(T("cannot open | مش قادر أفتح") + " %s: %s" % (name, res))
                return
            self._say("")
            self.open_remote.emit(t, p, res)
        self._bg(lambda: remotefs.read_file(t, p), done)

    def new_file(self):
        if self.target is None:
            self._say(T("connect first | اتصل الأول"))
            return
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Z Code", T("New file name | اسم الملف الجديد"))
        if ok and name.strip():
            self.create_file(name.strip())

    def create_file(self, name):
        t = self.target
        p = posixpath.join(self.cwd, name)

        def done(res):
            if isinstance(res, Exception):
                self._say(T("cannot create | مش قادر أنشئ") + ": " + str(res))
                return
            self.browse(self.cwd)
            self.open_remote.emit(t, p, "")
        self._bg(lambda: remotefs.write_file(t, p, ""), done)

    def open_shell(self):
        t = self.current_target()
        if not t.valid():
            self._say(T("fill in the target first | املا الهدف الأول"))
            return
        if self.run_in_terminal:
            self.run_in_terminal(t.shell_command())
