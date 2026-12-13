"""Kubernetes context bar (3.67.1): always shows where you are (context,
cluster, user, namespace) and lets you switch context or namespace from a
menu. Reads the kubeconfig directly (no kubectl needed to look); switching
runs `kubectl config use-context` / `set-context --current --namespace`."""
import os
import re
import shutil
import subprocess
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QLabel, QPushButton, QMenu,
                             QInputDialog, QMessageBox)

from .i18n import T, set_textT
from . import confirm


def kubeconfig_paths(env=None):
    env = os.environ if env is None else env
    raw = env.get("KUBECONFIG")
    if raw:
        return [p for p in raw.split(os.pathsep) if p]
    return [os.path.join(os.path.expanduser("~"), ".kube", "config")]


def read_kube(paths=None):
    """{'current': str, 'contexts': [{'name','cluster','user','namespace'}], 'error': str|None}"""
    import yaml
    out = {"current": "", "contexts": [], "error": None}
    seen = set()
    for p in (paths or kubeconfig_paths()):
        try:
            with open(p, "r", encoding="utf-8") as f:
                doc = yaml.safe_load(f) or {}
        except FileNotFoundError:
            continue
        except Exception as ex:
            out["error"] = "%s: %s" % (p, ex)
            continue
        if not out["current"]:
            out["current"] = doc.get("current-context") or ""
        for c in doc.get("contexts") or []:
            n = c.get("name")
            if not n or n in seen:
                continue
            seen.add(n)
            ctx = c.get("context") or {}
            out["contexts"].append({"name": n, "cluster": ctx.get("cluster", ""),
                                    "user": ctx.get("user", ""), "namespace": ctx.get("namespace") or "default"})
    if not out["contexts"] and not out["error"]:
        out["error"] = "no kubeconfig contexts found | لم يُعثر على أي سياق في ملف kubeconfig"
    return out


def describe(state):
    """One-line summary: context / cluster / namespace."""
    cur = state.get("current")
    if not cur:
        return "⎈ no context"
    c = next((x for x in state["contexts"] if x["name"] == cur), {})
    return "⎈ %s · cluster %s · ns %s" % (cur, c.get("cluster") or "?", c.get("namespace") or "default")


class ContextBar(QWidget):
    state_changed = pyqtSignal(str)    # one-line summary for the status bar
    context_changed = pyqtSignal()     # context or namespace was switched

    def __init__(self, which=shutil.which, paths=None, parent=None):
        super().__init__(parent)
        self.which = which
        self._paths = paths
        self.state = {"current": "", "contexts": [], "error": None}
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 4, 6, 4)
        self.label = QLabel()
        self.label.setObjectName("k8sWhere")
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(self.label, 1)
        self.ctx_btn = QPushButton("Switch context | تبديل context")
        self.ctx_btn.setObjectName("accent")
        self.ctx_btn.clicked.connect(self.show_contexts)
        row.addWidget(self.ctx_btn)
        self.ns_btn = QPushButton(T("Namespace | النيمسبيس"))
        self.ns_btn.clicked.connect(self.show_namespaces)
        row.addWidget(self.ns_btn)
        self._timer = QTimer(self, interval=15000)   # picks up changes made in a terminal
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    # ---- state ----
    def refresh(self):
        self.state = read_kube(self._paths)
        if self.state.get("error") and not self.state["contexts"]:
            # the pair goes ON the widget, so a later language switch re-picks it; a plain
            # setText(T(...)) would freeze whichever side was current when the timer fired
            pair = "⎈ " + self.state["error"]
            text = T(pair)
            set_textT(self.label, pair)
        else:
            pair = describe(self.state)
            text = T(pair)
            set_textT(self.label, pair)
        self.ctx_btn.setEnabled(bool(self.state["contexts"]))
        self.ns_btn.setEnabled(bool(self.state["current"]))
        self.state_changed.emit(pair)   # the pair, so the status bar can re-translate it too

    def current(self):
        return self.state.get("current", "")

    def current_namespace(self):
        c = next((x for x in self.state["contexts"] if x["name"] == self.current()), {})
        return c.get("namespace") or "default"

    # ---- kubectl ----
    def _kubectl(self, args, timeout=8):
        exe = self.which("kubectl")
        if not exe:
            raise RuntimeError(T("kubectl is not installed | kubectl غير مثبّت"))
        env = dict(os.environ)
        if self._paths:
            env["KUBECONFIG"] = os.pathsep.join(self._paths)
        r = subprocess.run([exe] + args, capture_output=True, text=True, timeout=timeout, env=env)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or "kubectl failed").strip())
        return r.stdout

    def use_context(self, name):
        self._kubectl(["config", "use-context", name])
        self.refresh()
        self.context_changed.emit()

    def set_namespace(self, ns):
        self._kubectl(["config", "set-context", "--current", "--namespace=" + ns])
        self.refresh()
        self.context_changed.emit()

    def list_namespaces(self):
        out = self._kubectl(["get", "namespaces", "-o", "name"], timeout=10)
        return sorted(l.split("/", 1)[-1].strip() for l in out.splitlines() if l.strip())

    # ---- menus ----
    def show_contexts(self):
        self.refresh()
        self._build_contexts_menu().exec_(
            self.ctx_btn.mapToGlobal(self.ctx_btn.rect().bottomLeft()))

    def _build_contexts_menu(self):
        """Row 162: built here, shown by show_contexts, so a rig can press the real actions."""
        m = QMenu(self)
        for c in self.state["contexts"]:
            mark = "✓ " if c["name"] == self.state["current"] else "   "
            a = m.addAction("%s%s   [%s · ns %s] | %s%s   [%s · نطاق %s]" % (mark, c["name"], c["cluster"], c["namespace"], mark, c["name"], c["cluster"], c["namespace"]))
            a.triggered.connect(lambda _=False, n=c["name"]: self._pick_context(n))
        return m

    def _pick_context(self, name):
        if name == self.current():
            return
        try:
            self.use_context(name)
        except Exception as ex:
            confirm.notice(self, "Switch failed | فشل التبديل", str(ex))

    def show_namespaces(self):
        try:
            names = self.list_namespaces()
        except Exception as ex:
            names = []
            err = str(ex)
        else:
            err = ""
        if not names:
            ns, ok = QInputDialog.getText(self, "Namespace | النيمسبيس",
                                          (err + "\n" if err else "") + "namespace:", text=self.current_namespace())
            if ok and ns.strip():
                self._pick_ns(ns.strip())
            return
        self._build_namespaces_menu(names).exec_(
            self.ns_btn.mapToGlobal(self.ns_btn.rect().bottomLeft()))

    def _build_namespaces_menu(self, names):
        """Row 162: the namespace menu, built apart from the click that shows it."""
        m = QMenu(self)
        cur = self.current_namespace()
        for n in names:
            a = m.addAction(("✓ " if n == cur else "   ") + n)
            a.triggered.connect(lambda _=False, x=n: self._pick_ns(x))
        return m

    def _pick_ns(self, ns):
        try:
            self.set_namespace(ns)
        except Exception as ex:
            confirm.notice(self, "Switch failed | فشل التبديل", str(ex))
