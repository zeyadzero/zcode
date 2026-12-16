"""K8s Live: k9s-style pods view (logs/exec/port-forward) + secrets/configmap <-> .env diff.
Wraps the existing K8s (resources) panel as one tab. Real kubectl only; destructive
and long-running actions confirm first or run in the terminal. Nothing is stored."""
import base64
import json
import os
import shutil
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QTableWidget, QTableWidgetItem,
                             QComboBox, QSpinBox, QMessageBox, QCheckBox, QListWidget,
                             QFormLayout, QScrollArea)
from PyQt5.QtCore import Qt, QTimer, QProcess, pyqtSignal

from .i18n import T
from PyQt5.QtGui import QFont
from .panels import CmdRunner, OutputBox, K8sPanel, _which
from . import confirm


def parse_pods(out):
    """kubectl get pods -o wide -> list of dicts."""
    pods = []
    lines = [l for l in out.splitlines() if l.strip()]
    if len(lines) < 2 or not lines[0].startswith("NAME"):
        return pods
    for line in lines[1:]:
        parts = line.split()
        if len(parts) >= 5:
            pods.append({"name": parts[0], "ready": parts[1], "status": parts[2],
                         "restarts": parts[3], "age": parts[4],
                         "ip": parts[5] if len(parts) > 5 else "",
                         "node": parts[6] if len(parts) > 6 else ""})
    return pods


def decode_secret(out):
    """kubectl get secret X -o json -> {key: decoded value} ({} on error)."""
    try:
        doc = json.loads(out)
    except Exception:
        return {}
    data = doc.get("data") or {}
    res = {}
    for k, v in data.items():
        try:
            res[k] = base64.b64decode(v).decode("utf-8", "replace")
        except Exception:
            res[k] = "<binary>"
    # stringData is already plain
    for k, v in (doc.get("stringData") or {}).items():
        res[k] = v
    return res


def parse_env(text):
    """.env file -> {key: value} (comments and blanks skipped)."""
    res = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        res[k.strip()] = v.strip().strip('"').strip("'")
    return res


def diff_env(k8s, env):
    """-> (only_k8s, only_env, different) key lists."""
    only_k8s = sorted(set(k8s) - set(env))
    only_env = sorted(set(env) - set(k8s))
    different = sorted(k for k in set(k8s) & set(env) if k8s[k] != env[k])
    return only_k8s, only_env, different


class LivePage(CmdRunner):
    """Pods table with refresh + logs/describe/exec/delete per selected pod."""

    term_command = pyqtSignal(str)

    def __init__(self, which=shutil.which):
        super().__init__()
        self.which = which
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("namespace | النيمسبيس:"))
        self.ns = QLineEdit("default")
        top.addWidget(self.ns, 1)
        self.auto = QCheckBox("auto refresh 5s | تحديث تلقائي")
        self.auto.toggled.connect(self._auto)
        top.addWidget(self.auto)
        rb = QPushButton("Refresh | تحديث")
        rb.setObjectName("accent")
        rb.clicked.connect(self.refresh)
        top.addWidget(rb)
        lay.addLayout(top)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Name | الاسم", "Ready | جاهز", "Status | الحالة",
                                              "Restarts | إعادة تشغيل", "Age | العمر"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)

        brow = QHBoxLayout()
        for label, fn in (("Logs | السجلات", self.logs),
                          ("Describe | وصف", self.describe),
                          ("Exec shell | إزالة", self.exec_shell),
                          ("Delete pod | حذف البود", self.delete_pod)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            brow.addWidget(b)
        lay.addLayout(brow)
        self.out = OutputBox()
        self.out.setFont(QFont("Monospace", 9))
        lay.addWidget(self.out, 1)
        self._timer = QTimer(self, interval=5000)
        self._timer.timeout.connect(self.refresh)
        self.refresh()

    def _auto(self, on):
        self._timer.start() if on else self._timer.stop()

    def _ns(self):
        return self.ns.text().strip() or "default"

    def refresh(self):
        if not self.which("kubectl"):
            self.out.setPlainText(T("kubectl is not installed | kubectl غير مثبّت"))
            return
        self.run(["kubectl", "get", "pods", "-n", self._ns(), "-o", "wide"],
                 on_done=self._fill)

    def _fill(self, out, code):
        if code != 0:
            self.out.setPlainText(out or "kubectl error | خطأ")
            return
        pods = parse_pods(out)
        self._pods = pods
        self.table.setRowCount(len(pods))
        for i, p in enumerate(pods):
            for j, key in enumerate(("name", "ready", "status", "restarts", "age")):
                self.table.setItem(i, j, QTableWidgetItem(p[key]))

    def _sel(self):
        r = self.table.currentRow()
        if 0 <= r < len(getattr(self, "_pods", [])):
            return self._pods[r]["name"]
        return None

    def logs(self):
        n = self._sel()
        if n:
            self.run(["kubectl", "logs", "--tail", "200", n, "-n", self._ns()],
                     on_done=lambda o, c: self.out.setPlainText(o))

    def describe(self):
        n = self._sel()
        if n:
            self.run(["kubectl", "describe", "pod", n, "-n", self._ns()],
                     on_done=lambda o, c: self.out.setPlainText(o))

    def exec_shell(self):
        n = self._sel()
        if n:
            self.term_command.emit("kubectl exec -it %s -n %s -- sh" % (n, self._ns()))

    def delete_pod(self):
        n = self._sel()
        if not n:
            return
        r = confirm.ask(
            self, "Delete pod | حذف البود",
            "This runs: kubectl delete pod %s -n %s | سينفّذ: الأمر أعلاه. سيُحذف Pod" % (n, self._ns()))
        if r:
            self.run(["kubectl", "delete", "pod", n, "-n", self._ns()],
                     on_done=lambda o, c: (self.out.setPlainText(o), self.refresh()))


class PortForwardPage(QWidget):
    """Start/stop local port-forwards. Long-running kubectl processes, killed on Stop."""

    def __init__(self, which=shutil.which):
        super().__init__()
        self.which = which
        self._procs = []  # (QProcess, label)
        lay = QVBoxLayout(self)
        note = QLabel(
            "Forward a local port to a pod or service. The forward runs until you stop it here or close "
            "Z Code; it never touches your kubeconfig. | "
            "اربط منفذًا محليًا بـ Pod أو Service. يبقى الربط قائمًا حتى توقفه هنا أو تغلق Z Code.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        form = QFormLayout()
        self.ns = QLineEdit("default")
        form.addRow("namespace | النيمسبيس", self.ns)
        self.kind = QComboBox()
        self.kind.addItems(["pod", "svc", "deploy"])
        form.addRow("type | النوع", self.kind)
        self.name = QLineEdit()
        self.name.setPlaceholderText("name | الاسم")
        form.addRow("name | الاسم", self.name)
        self.lport = QSpinBox()
        self.lport.setRange(1, 65535)
        self.lport.setValue(8080)
        form.addRow("local port | المنفذ المحلي", self.lport)
        self.rport = QSpinBox()
        self.rport.setRange(1, 65535)
        self.rport.setValue(80)
        form.addRow("remote port | منفذ الهدف", self.rport)
        lay.addLayout(form)
        sb = QPushButton("Start forward | بدء الربط")
        sb.setObjectName("accent")
        sb.clicked.connect(self.start)
        lay.addWidget(sb)
        lay.addWidget(QLabel("Active forwards | الوصلات النشطة:"))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        stop = QPushButton("Stop selected | إيقاف المحدد")
        stop.clicked.connect(self.stop_sel)
        lay.addWidget(stop)
        self.out = OutputBox()
        self.out.setMaximumHeight(90)
        lay.addWidget(self.out)

    def start(self):
        if not self.which("kubectl"):
            self.out.setPlainText(T("kubectl is not installed | kubectl غير مثبّت"))
            return
        name = self.name.text().strip()
        if not name:
            self.out.setPlainText(T("type the pod/service name first | اكتب الاسم أولًا"))
            return
        args = ["kubectl", "port-forward", "-n", self.ns.text().strip() or "default",
                "%s/%s" % (self.kind.currentText(), name),
                "%d:%d" % (self.lport.value(), self.rport.value()),
                "--address", "127.0.0.1"]
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        label = "localhost:%d -> %s/%s:%d" % (self.lport.value(), self.kind.currentText(),
                                              name, self.rport.value())
        proc.finished.connect(lambda *_a, p=proc, lb=label: self._ended(p, lb))
        proc.start(args[0], args[1:])
        self._procs.append((proc, label))
        self.list.addItem(label)
        self.out.setPlainText(T("started | بدأ: ") + " ".join(args))

    def _ended(self, proc, label):
        self._procs = [(p, l) for p, l in self._procs if p is not proc]
        try:
            for i in range(self.list.count()):
                if self.list.item(i).text() == label:
                    self.list.takeItem(i)
                    break
        except RuntimeError:
            pass  # widget already gone (app closing)

    def stop_sel(self):
        r = self.list.currentRow()
        if r < 0:
            return
        label = self.list.item(r).text()
        for proc, lb in list(self._procs):
            if lb == label:
                proc.kill()
        self._ended(None, label)
        self.out.setPlainText(T("stopped | تم الإيقاف: ") + label)


class SecretsEnvPage(CmdRunner):
    """Decode a secret/configmap and diff it against the project's .env file."""

    def __init__(self, get_cwd, which=shutil.which):
        super().__init__()
        self.which = which
        self.get_cwd = get_cwd
        lay = QVBoxLayout(self)
        note = QLabel(
            "Decode a Secret or ConfigMap and diff it against the project .env. Values are masked until "
            "you press Show. | فك ترميز Secret أو ConfigMap وقارنه بملف إعدادات المشروع. القيم مخفية إلى أن تنقر زر أظهر.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItems(["secret", "configmap"])
        form.addRow("type | النوع", self.kind)
        self.name = QLineEdit()
        form.addRow("name | الاسم", self.name)
        self.ns = QLineEdit("default")
        form.addRow("namespace | النيمسبيس", self.ns)
        lay.addLayout(form)
        row = QHBoxLayout()
        fetch = QPushButton("Fetch & diff | جلب ومقارنة")
        fetch.setObjectName("accent")
        fetch.clicked.connect(self.fetch)
        row.addWidget(fetch)
        self.show_vals = QCheckBox("Show values | إظهار القيم")
        self.show_vals.toggled.connect(lambda _on: self._render())
        row.addWidget(self.show_vals)
        row.addStretch(1)
        lay.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Key | المفتاح", "cluster | الكلاستر", ".env"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

    def _env_path(self):
        root = self.get_cwd() or os.getcwd()
        return os.path.join(root, ".env")

    def fetch(self):
        if not self.which("kubectl"):
            self.summary.setText(T("kubectl is not installed | kubectl غير مثبّت"))
            return
        name = self.name.text().strip()
        if not name:
            self.summary.setText(T("type the name first | اكتب الاسم أولًا"))
            return
        self.run(["kubectl", "get", self.kind.currentText(), name,
                  "-n", self.ns.text().strip() or "default", "-o", "json"],
                 on_done=self._got)

    def _got(self, out, code):
        if code != 0:
            self.summary.setText(T("kubectl error | خطأ") + ": " + out.strip()[:150])
            return
        self._k8s = decode_secret(out)
        try:
            self._env = parse_env(open(self._env_path(), encoding="utf-8").read())
            self._env_missing = False
        except OSError:
            self._env = {}
            self._env_missing = True
        self._render()

    def _render(self):
        k8s = getattr(self, "_k8s", {})
        env = getattr(self, "_env", {})
        show = self.show_vals.isChecked()
        mask = lambda v: v if show else ("•" * min(len(v), 12))

        def cell(v, present):
            if not present:
                return "—"
            return mask(v) if v else "(empty) | (فارغ)"

        only_k8s, only_env, different = diff_env(k8s, env)
        keys = sorted(set(k8s) | set(env))
        self.table.setRowCount(len(keys))
        for i, k in enumerate(keys):
            self.table.setItem(i, 0, QTableWidgetItem(k))
            self.table.setItem(i, 1, QTableWidgetItem(cell(k8s.get(k, ""), k in k8s)))
            self.table.setItem(i, 2, QTableWidgetItem(cell(env.get(k, ""), k in env)))
            if k in different:
                for j in range(3):
                    it = self.table.item(i, j)
                    it.setForeground(Qt.red if not show else Qt.darkYellow)
        parts = []
        if only_k8s:
            parts.append(T("only in cluster | في العنقود فقط") + ": " + ", ".join(only_k8s))
        if only_env:
            parts.append(T("only in .env | في .env فقط") + ": " + ", ".join(only_env))
        if different:
            parts.append(T("different values | قيم مختلفة") + ": " + ", ".join(different))
        if getattr(self, "_env_missing", False):
            parts.append("no .env in the project folder | لا يوجد .env في مجلد المشروع")
        self.summary.setText("\n".join(parts) if parts else T("in sync ✓ | متطابقين ✓"))


class K8sLivePanel(QWidget):
    def __init__(self, get_cwd, pick_dir=None, which=shutil.which, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        from .kubectx import ContextBar
        self.ctxbar = ContextBar(which)
        lay.addWidget(self.ctxbar)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.resources = K8sPanel(get_cwd, pick_dir)
        self.live = LivePage(which)
        self.pf = PortForwardPage(which)
        self.secrets = SecretsEnvPage(get_cwd, which)
        self.ctxbar.context_changed.connect(self._ctx_switched)
        self.tabs.addTab(self.resources, T("Resources | الموارد"))
        self.tabs.addTab(self.live, T("Live | مباشر"))
        self.tabs.addTab(self.pf, T("Port-forward | إعادة توجيه المنافذ"))
        self.tabs.addTab(self.secrets, T("Secrets⇄.env | أسرار⇄.env"))
        from .galaxykube import KubeadmPage
        self.kubeadm = KubeadmPage(run_in_terminal=run_in_terminal, get_cwd=get_cwd)
        self.tabs.addTab(self.kubeadm, "kubeadm")


def _ctx_switched(self):
    """After a context or namespace switch the live views follow it."""
    try:
        self.live.ns.setText(self.ctxbar.current_namespace())
        self.pf.ns.setText(self.ctxbar.current_namespace())
        self.secrets.ns.setText(self.ctxbar.current_namespace())
        self.live.refresh()
    except Exception:
        pass


K8sLivePanel._ctx_switched = _ctx_switched
