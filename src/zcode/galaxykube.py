"""Ansible Galaxy helper (search/install roles + collections, requirements.yml, role init)
and kubeadm helper (config generator, init / join / token steps). Commands are shown and sent
to the app terminal; nothing privileged runs silently."""
import os
import re
import shlex
import shutil
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QComboBox,
                             QPushButton, QPlainTextEdit, QListWidget, QFileDialog, QApplication, QCheckBox)
from .i18n import T

NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def valid_role(name):
    """namespace.name (e.g. geerlingguy.docker) or a plain role name."""
    return bool(NAME_RE.match(name or ""))


def valid_collection(name):
    return bool(re.match(r"^[A-Za-z0-9_]+\.[A-Za-z0-9_]+$", name or ""))


def requirements_yaml(entries):
    """entries: list of (kind 'role'|'collection', name, version)."""
    roles = [e for e in entries if e[0] == "role"]
    cols = [e for e in entries if e[0] == "collection"]
    L = ["---"]
    def block(title, items):
        L.append(title + ":")
        for _k, n, v in items:
            L.append(f"  - name: {n}")
            if v:
                L.append(f'    version: "{v}"')
    if roles:
        block("roles", roles)
    if cols:
        block("collections", cols)
    if not roles and not cols:
        L.append("roles: []")
    return "\n".join(L) + "\n"


def galaxy_cmd(action, name="", file="requirements.yml", path="."):
    if action == "search":
        return ["ansible-galaxy", "search", name]
    if action == "role":
        return ["ansible-galaxy", "role", "install", name]
    if action == "collection":
        return ["ansible-galaxy", "collection", "install", name]
    if action == "requirements":
        return ["sh", "-c", "ansible-galaxy role install -r %s; ansible-galaxy collection install -r %s" % (
            shlex.quote(file), shlex.quote(file))]
    if action == "init":
        return ["ansible-galaxy", "role", "init", "--init-path", path, name]
    raise ValueError(action)


def kubeadm_config(version="v1.30.0", pod_cidr="10.244.0.0/16", svc_cidr="10.96.0.0/12",
                   endpoint="", runtime="unix:///run/containerd/containerd.sock", node_name=""):
    L = ["apiVersion: kubeadm.k8s.io/v1beta3", "kind: InitConfiguration", "nodeRegistration:",
         f"  criSocket: {runtime}"]
    if node_name:
        L.append(f"  name: {node_name}")
    L += ["---", "apiVersion: kubeadm.k8s.io/v1beta3", "kind: ClusterConfiguration",
          f"kubernetesVersion: {version}"]
    if endpoint:
        L.append(f"controlPlaneEndpoint: {endpoint}:6443")
    L += ["networking:", f"  podSubnet: {pod_cidr}", f"  serviceSubnet: {svc_cidr}"]
    return "\n".join(L) + "\n"


KUBEADM_STEPS = (
    ("Control plane: init | عقدة التحكم: بدء", "sudo kubeadm init --config kubeadm-config.yaml"),
    ("Control plane: kubectl access | عقدة التحكم: صلاحية kubectl",
     "mkdir -p $HOME/.kube && sudo cp -i /etc/kubernetes/admin.conf $HOME/.kube/config && sudo chown $(id -u):$(id -g) $HOME/.kube/config"),
    ("Control plane: network add-on (Flannel) | عقدة التحكم: إضافة الشبكة (Flannel)",
     "kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml"),
    ("Control plane: print a join command | عقدة التحكم: اطبع أمر الانضمام",
     "sudo kubeadm token create --print-join-command"),
    ("Control plane: list tokens | عقدة التحكم: اعرض التوكنات", "sudo kubeadm token list"),
    ("Worker: join | عقدة العمل: انضمام",
     "sudo kubeadm join <control-plane-ip>:6443 --token <token> --discovery-token-ca-cert-hash sha256:<hash>"),
    ("Any node: reset | أي عقدة: إعادة ضبط", "sudo kubeadm reset -f"),
)


class GalaxyPage(QWidget):
    def __init__(self, run_in_terminal=None, get_cwd=None, which=shutil.which):
        super().__init__()
        self._term, self._cwd, self._which = run_in_terminal, get_cwd, which
        lay = QVBoxLayout(self)
        hint = QLabel("Ansible Galaxy: search or install a role or collection, collect them in requirements.yml, or scaffold a new role. "
                      "Commands run in the terminal so you see everything. | "
                      "Galaxy: ابحث عن role أو collection أو ثبّته، واجمعها في requirements.yml، أو أنشئ role جديدًا. الأوامر تعمل في الطرفية لتشاهد كل شيء.")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        self.name = QLineEdit(); self.name.setPlaceholderText("geerlingguy.docker | community.general")
        lay.addWidget(self.name)
        row = QHBoxLayout()
        self.b_search = QPushButton("Search | بحث"); self.b_role = QPushButton("Install role | تثبيت Role")
        self.b_col = QPushButton("Install collection | تثبيت Collection")
        for b in (self.b_search, self.b_role, self.b_col):
            row.addWidget(b)
        row.addStretch(1); lay.addLayout(row)
        r2 = QHBoxLayout()
        self.kind = QComboBox(); self.kind.addItem("role | رول", "role"); self.kind.addItem("collection | كوليكشن", "collection")
        self.ver = QLineEdit(); self.ver.setPlaceholderText("version (optional) | الإصدار (اختياري)")
        self.b_add = QPushButton("Add to requirements | إضافة إلى requirements")
        for w in (self.kind, self.ver, self.b_add):
            r2.addWidget(w)
        lay.addLayout(r2)
        self.items = QListWidget(); lay.addWidget(self.items, 1)
        r3 = QHBoxLayout()
        self.b_rm = QPushButton("Remove selected | إزالة المحدد")
        self.b_save = QPushButton("Save requirements.yml | حفظ requirements.yml")
        self.b_inst = QPushButton("Install requirements.yml | تثبيت من requirements.yml")
        for b in (self.b_rm, self.b_save, self.b_inst):
            r3.addWidget(b)
        lay.addLayout(r3)
        r4 = QHBoxLayout()
        self.role_name = QLineEdit(); self.role_name.setPlaceholderText("new role name | اسم الرول الجديد")
        self.b_init = QPushButton("Create role scaffold | إنشاء هيكل Role")
        r4.addWidget(self.role_name, 1); r4.addWidget(self.b_init); lay.addLayout(r4)
        self.status = QLabel(""); self.status.setWordWrap(True); lay.addWidget(self.status)
        self.entries = []
        self.b_search.clicked.connect(lambda: self._run("search"))
        self.b_role.clicked.connect(lambda: self._run("role"))
        self.b_col.clicked.connect(lambda: self._run("collection"))
        self.b_add.clicked.connect(self.add_entry)
        self.b_rm.clicked.connect(self.remove_entry)
        self.b_save.clicked.connect(lambda: self.save_requirements())
        self.b_inst.clicked.connect(lambda: self._run("requirements"))
        self.b_init.clicked.connect(lambda: self._run("init"))

    def _dir(self):
        return (self._cwd() if self._cwd else None) or os.getcwd()

    def _say(self, en, ar):
        from .i18n import set_textT
        set_textT(self.status, "%s | %s" % (en, ar))

    def add_entry(self):
        n, k = self.name.text().strip(), self.kind.currentData()
        ok = valid_collection(n) if k == "collection" else valid_role(n)
        if not ok:
            self._say("Enter a valid name first (a collection needs namespace.name).", "اكتب اسمًا صحيحًا أولًا (يجب أن يكون collection بصيغة namespace.name).")
            return
        self.entries.append((k, n, self.ver.text().strip()))
        self.items.addItem("%s: %s %s" % (k, n, self.ver.text().strip()))
        self.name.clear()

    def remove_entry(self):
        r = self.items.currentRow()
        if r >= 0:
            self.items.takeItem(r); self.entries.pop(r)

    def requirements_text(self):
        return requirements_yaml(self.entries)

    def save_requirements(self, path=None):
        path = path or os.path.join(self._dir(), "requirements.yml")
        if not self.entries:
            self._say("Add at least one role or collection first.", "أضف role أو collection واحدًا على الأقل أولًا.")
            return None
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.requirements_text())
        self._say("Saved " + path, "تم الحفظ " + path)
        from .savefeedback import saved
        saved(self, path)
        return path

    def command_for(self, action):
        n = self.name.text().strip()
        if action in ("search",) and not n:
            return None
        if action == "role" and not valid_role(n):
            return None
        if action == "collection" and not valid_collection(n):
            return None
        if action == "init":
            n = self.role_name.text().strip()
            if not valid_role(n) or "." in n[:1]:
                return None
            return galaxy_cmd("init", n, path=self._dir())
        if action == "requirements":
            f = os.path.join(self._dir(), "requirements.yml")
            if not os.path.exists(f):
                return None
            return galaxy_cmd("requirements", file=f)
        return galaxy_cmd(action, n)

    def _run(self, action):
        cmd = self.command_for(action)
        if cmd is None:
            self._say("Fill the name first (or save requirements.yml first).", "اكتب الاسم أولًا (أو احفظ requirements.yml أولًا).")
            return
        if self._which("ansible-galaxy") is None and cmd[0] == "ansible-galaxy":
            self._say("ansible-galaxy comes with the ansible package, which Z Code installs as a recommended package: reinstall Z Code to get it.",
                      "ansible-galaxy يأتي مع حزمة ansible التي يثبّتها Z Code كحزمة موصى بها: أعد تثبيت Z Code وسيُثبَّت.")
            return
        self.last_cmd = cmd
        if self._term:
            self._term(cmd)
        self._say("Sent to terminal: " + " ".join(shlex.quote(c) for c in cmd[:6]),
                  "أُرسل إلى الطرفية: " + " ".join(shlex.quote(c) for c in cmd[:6]))


class KubeadmPage(QWidget):
    def __init__(self, run_in_terminal=None, get_cwd=None):
        super().__init__()
        self._term, self._cwd = run_in_terminal, get_cwd
        lay = QVBoxLayout(self)
        hint = QLabel("kubeadm: fill the form, copy or save kubeadm-config.yaml, then follow the numbered steps on the control-plane node and the workers. "
                      "Each step has its own Copy / Run in terminal buttons; nothing runs by itself. | "
                      "kubeadm: املأ النموذج، وانسخ kubeadm-config.yaml أو احفظه، ثم اتبع الخطوات بالترتيب على عقدة التحكم وعلى عقد العمل. لكل خطوة زر نسخ وتشغيل في الطرفية، ولا يعمل شيء من تلقاء نفسه.")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        f = QFormLayout()
        self.version = QLineEdit("v1.30.0"); self.pod = QLineEdit("10.244.0.0/16"); self.svc = QLineEdit("10.96.0.0/12")
        self.endpoint = QLineEdit(); self.endpoint.setPlaceholderText("optional, for HA | اختياري، للـ HA")
        self.runtime = QComboBox()
        for lab, v in (("containerd", "unix:///run/containerd/containerd.sock"), ("CRI-O", "unix:///var/run/crio/crio.sock")):
            self.runtime.addItem(lab, v)
        for lab, w in (("Kubernetes version | إصدار Kubernetes", self.version), ("Pod CIDR | شبكة الـ pods", self.pod),
                       ("Service CIDR | شبكة services", self.svc), ("Control-plane endpoint | عنوان عقدة التحكم", self.endpoint),
                       ("Container runtime | مشغّل الحاويات", self.runtime)):
            f.addRow(QLabel(lab), w)
        lay.addLayout(f)
        row = QHBoxLayout()
        self.copy_cfg = QPushButton("Copy config | نسخ الإعداد")
        self.save_cfg = QPushButton("Save kubeadm-config.yaml | حفظ kubeadm-config.yaml")
        row.addWidget(self.copy_cfg); row.addWidget(self.save_cfg); row.addStretch(1); lay.addLayout(row)
        self.out = QPlainTextEdit(); self.out.setReadOnly(True); lay.addWidget(self.out, 1)
        self.steps = QListWidget(); lay.addWidget(self.steps, 1)
        from .i18n import T
        for lab, cmd in KUBEADM_STEPS:
            self.steps.addItem("%s\n    %s" % (T(lab), cmd))
        row2 = QHBoxLayout()
        self.copy_step = QPushButton("Copy step | نسخ الخطوة")
        self.run_step = QPushButton("Run step in terminal | تشغيل الخطوة في الطرفية")
        row2.addWidget(self.copy_step); row2.addWidget(self.run_step); row2.addStretch(1); lay.addLayout(row2)
        self.status = QLabel(""); self.status.setWordWrap(True); lay.addWidget(self.status)
        for w in (self.version, self.pod, self.svc, self.endpoint):
            w.textChanged.connect(self.refresh)
        self.runtime.currentIndexChanged.connect(self.refresh)
        self.copy_cfg.clicked.connect(lambda: QApplication.clipboard().setText(self.out.toPlainText()))
        self.save_cfg.clicked.connect(lambda: self.save())
        self.copy_step.clicked.connect(lambda: QApplication.clipboard().setText(self.current_step()))
        self.run_step.clicked.connect(self.run_current)
        self.refresh()

    def refresh(self):
        self.out.setPlainText(kubeadm_config(self.version.text().strip() or "v1.30.0", self.pod.text().strip(),
                                             self.svc.text().strip(), self.endpoint.text().strip(),
                                             self.runtime.currentData()))

    def save(self, path=None):
        path = path or os.path.join((self._cwd() if self._cwd else None) or os.getcwd(), "kubeadm-config.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.out.toPlainText())
        from .i18n import set_textT
        set_textT(self.status, "Saved %s | تم الحفظ %s" % (path, path))
        from .savefeedback import saved
        saved(self, path, status=self.status)
        return path

    def current_step(self):
        r = self.steps.currentRow()
        return KUBEADM_STEPS[r][1] if r >= 0 else ""

    def run_current(self):
        from .i18n import set_textT
        cmd = self.current_step()
        if not cmd:
            set_textT(self.status, "Pick a step first. | اختر خطوة أولًا.")
            return
        if "<" in cmd:
            set_textT(self.status, "Replace the <placeholders> first: Copy the step, edit it in the terminal. | بدّل <placeholders> أولًا: انسخ الخطوة وعدّلها في الطرفية.")
            return
        if self._term:
            self._term(["sh", "-c", cmd])
        set_textT(self.status, "Sent to terminal. | أُرسل إلى الطرفية.")
