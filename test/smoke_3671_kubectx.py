"""3.67.1: Kubernetes context bar: lists contexts from a real kubeconfig, shows
context/cluster/namespace, switches context and namespace (stub kubectl that edits
the file like the real one), and the live views follow."""
import os, sys, tempfile, shutil
home = tempfile.mkdtemp(prefix="zc-3671-k-")
os.environ["HOME"] = home
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)
cfg = os.path.join(home, "kubeconfig")
open(cfg, "w").write("""apiVersion: v1
kind: Config
current-context: kind-dev
clusters:
- name: kind-dev
  cluster: {server: "https://127.0.0.1:6443"}
- name: prod-eks
  cluster: {server: "https://prod.example:443"}
contexts:
- name: kind-dev
  context: {cluster: kind-dev, user: u1}
- name: prod
  context: {cluster: prod-eks, user: u2, namespace: payments}
users:
- name: u1
  user: {}
- name: u2
  user: {}
""")
from zcode import kubectx
os.environ["KUBECONFIG"] = cfg
st = kubectx.read_kube()
check("reads both contexts", [c["name"] for c in st["contexts"]] == ["kind-dev", "prod"])
check("current context", st["current"] == "kind-dev")
check("default namespace when none set", st["contexts"][0]["namespace"] == "default" and st["contexts"][1]["namespace"] == "payments")
check("describe shows context, cluster, ns", kubectx.describe(st) == "⎈ kind-dev · cluster kind-dev · ns default")
check("multiple KUBECONFIG files are read", len(kubectx.kubeconfig_paths({"KUBECONFIG": "/a:/b"})) == 2)
check("missing kubeconfig is reported, not a crash", "no kubeconfig" in (kubectx.read_kube(["/nonexistent"])["error"] or ""))
stub = "/tmp/kt/bin/kubectl"
w = kubectx.ContextBar(which=lambda n: stub if n == "kubectl" else None)
seen = []
w.state_changed.connect(seen.append)
changed = []
w.context_changed.connect(lambda: changed.append(1))
check("bar label shows where you are", "kind-dev" in w.label.text() and "ns default" in w.label.text())
w.use_context("prod")
check("switch context: label follows", "prod" in w.label.text() and "payments" in w.label.text())
check("switch context: kubeconfig really changed", kubectx.read_kube()["current"] == "prod")
check("switch emits signals", changed and seen and "prod" in seen[-1])
w.set_namespace("kube-system")
check("switch namespace: label follows", "ns kube-system" in w.label.text() and w.current_namespace() == "kube-system")
check("namespaces listed", w.list_namespaces() == ["default", "kube-system", "prod"])
try:
    w.use_context("nope"); ok = False
except RuntimeError as ex:
    ok = "no context" in str(ex)
check("bad context gives a clear error and state is kept", ok and w.current() == "prod")
nk = kubectx.ContextBar(which=lambda n: None)
try:
    nk.use_context("kind-dev"); ok = False
except RuntimeError as ex:
    ok = "kubectl" in str(ex)
check("without kubectl: contexts still listed, switching explains why", ok and len(nk.state["contexts"]) == 2)
# inside the real K8s panel
from zcode.k8slive import K8sLivePanel
os.environ["PATH"] = "/tmp/kt/bin:" + os.environ["PATH"]
p = K8sLivePanel(lambda: home)
check("K8s tab has the bar above its sub-tabs", hasattr(p, "ctxbar") and "prod" in p.ctxbar.label.text())
p.ctxbar.use_context("kind-dev")
check("live/port-forward/secrets namespace fields follow the switch",
      p.live.ns.text() == "default" and p.pf.ns.text() == "default" and p.secrets.ns.text() == "default")
if os.environ.get("ZC_SHOT"):
    p.resize(900, 520); p.show(); app.processEvents(); p.grab().save(os.environ["ZC_SHOT"])
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
