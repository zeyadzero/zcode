import os
import sys, sys, tempfile, time, json, stat
home = tempfile.mkdtemp(prefix="zc-ch-"); os.environ["XDG_CONFIG_HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from zcode import helmpanel as H
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

fails = []
def chk(c, m):
    if not c: fails.append(m); print("FAIL", m)
def pump(s=.3, cond=None):
    t = time.time()
    while time.time() - t < (4 if cond else s):
        app.processEvents(); time.sleep(.01)
        if cond and cond(): return True
    return cond() if cond else True
# validators + builders
chk(H.valid_name("my-app.1") and not H.valid_name("a;b") and not H.valid_name("-x") and not H.valid_name("a b"), "names")
chk(H.valid_chart("bitnami/nginx") and H.valid_chart("oci://ghcr.io/x/y") and not H.valid_chart("a/b;c") and not H.valid_chart("../x"), "charts")
chk(H.valid_url("https://charts.bitnami.com/bitnami") and not H.valid_url("file:///etc/passwd") and not H.valid_url("https://x;rm"), "urls")
chk(H.helm_cmd("install", name="r1", chart="bitnami/nginx", ns="web", dry=True) == ["install", "r1", "bitnami/nginx", "-n", "web", "--create-namespace", "--dry-run"], "install args")
chk(H.helm_cmd("upgrade", name="r1", chart="bitnami/nginx", ns="web")[:3] == ["upgrade", "--install", "r1"], "upgrade args")
chk(H.helm_cmd("install", name="r1; rm -rf /", chart="a/b", ns="web") is None, "install injection rejected")
chk(H.helm_cmd("rollback", name="r", ns="n", rev="x") is None and H.helm_cmd("rollback", name="r", ns="n", rev=2) == ["rollback", "r", "2", "-n", "n"], "rollback")
chk(H.helm_cmd("list", ns="*") == ["list", "-o", "json", "-A"] and H.helm_cmd("list", ns="web") == ["list", "-o", "json", "-n", "web"], "list args")
chk(H.helm_cmd("search-repo", q="nginx ingress") == ["search", "repo", "nginx", "ingress", "-o", "json"] and H.helm_cmd("search-repo", q="a;b") is None, "search")
chk(H.helm_cmd("repo-add", name="x", url="javascript:alert(1)") is None, "repo url")
# parsers
chk(H.parse_releases(json.dumps([{"name": "a", "namespace": "n", "revision": "3", "status": "deployed", "chart": "c-1", "app_version": "1.0"}])) == [("a", "n", "3", "deployed", "c-1", "1.0")], "releases parse")
chk(H.parse_releases("not json") == [] and H.parse_repos("{}") == [], "bad json tolerated")
chk(H.parse_search(json.dumps([{"name": "r/c", "version": "1", "app_version": "2", "description": "d"}])) == [("r/c", "1", "2", "d")], "search parse")
kz = "resources:\n- deploy.yaml\n- ../base\npatches:\n- path: p.yaml\n- patch: |-\n    - op: add\nnamespace: prod\nimages:\n- name: x\n"
res, pat, ex = H.parse_kustomization(kz)
chk(res == ["deploy.yaml", "../base"] and pat[0] == "p.yaml" and len(pat) == 2 and ex.get("namespace") == "prod", "kustomization parse %s %s %s" % (res, pat, ex))
chk(H.parse_kustomization(":\n- [") == ([], [], {}), "bad yaml tolerated")
# layout on disk
chart = os.path.join(home, "mychart"); os.makedirs(chart)
open(chart + "/Chart.yaml", "w").write("name: mychart\nversion: 0.2.1\n")
kd = os.path.join(home, "kdir"); os.makedirs(kd); open(kd + "/kustomization.yaml", "w").write(kz)
chk(H.chart_info(chart) == ("mychart", "0.2.1"), "chart info")
chk(H.kustomize_cmd("build", kd, True) == ("kustomize", ["build", kd]) and H.kustomize_cmd("build", kd, False) == ("kubectl", ["kustomize", kd]), "build cmd + fallback")
chk(H.kustomize_cmd("apply", home) is None, "no kustomization -> none")
# stub CLIs on PATH
bd = os.path.join(home, "bin"); os.makedirs(bd)
def stub(n, body):
    p = os.path.join(bd, n); open(p, "w").write("#!/bin/sh\n" + body + "\n"); os.chmod(p, 0o755)
log = os.path.join(home, "calls.log")
stub("helm", 'echo "helm $*" >> %s\ncase "$1" in version) echo v3.15.0;; list) echo \'[{"name":"web","namespace":"prod","revision":"4","status":"deployed","chart":"nginx-1.0","app_version":"1.25"}]\';; repo) [ "$2" = list ] && echo \'[{"name":"bitnami","url":"https://charts.bitnami.com/bitnami"}]\';; search) echo \'[{"name":"bitnami/nginx","version":"15","app_version":"1.25","description":"web server"}]\';; lint) echo "1 chart(s) linted, 0 chart(s) failed";; template) echo "kind: Deployment";; esac' % log)
stub("kubectl", 'echo "kubectl $*" >> %s\ncase "$1" in config) echo kind-dev;; kustomize) echo "kind: Kustomized";; apply) echo applied;; esac' % log)
os.environ["PATH"] = bd + ":" + os.environ["PATH"]
calls = lambda: open(log).read() if os.path.isfile(log) else ""
asked = []
QMessageBox.question = staticmethod(lambda *a, **k: (asked.append(a[2]), QMessageBox.Yes)[1])
p = H.ChartsPanel(lambda: home, lambda f: None)
h, k = p.helm, p.kustomize
chk(pump(cond=lambda: h.rel.topLevelItemCount() == 1 and h.repos.topLevelItemCount() == 1), "releases and repos listed via stub helm")
chk("v3.15.0" in h.status.text() and "kind-dev" in h.status.text(), "status shows helm version and kube context: " + h.status.text())
it = h.rel.topLevelItem(0); h.rel.setCurrentItem(it)
h.uninstall(); pump(.8)
chk(asked and "kind-dev" in asked[-1] and "helm uninstall web -n prod" in asked[-1], "uninstall confirm shows context and exact command")
chk("helm uninstall web -n prod" in calls(), "uninstall ran after confirm")
QMessageBox.question = staticmethod(lambda *a, **k: (asked.append(a[2]), QMessageBox.No)[1])
n = calls().count("rollback"); h.rollback(); pump(.5); chk(calls().count("rollback") == n, "declined rollback runs nothing")
h.q.setText("nginx"); h.search("search-repo"); chk(pump(cond=lambda: h.found.topLevelItemCount() == 1), "search results")
h.found.setCurrentItem(h.found.topLevelItem(0)); h.i_name.setText("w1"); h.i_ns.setText("web"); h.i_dry.setChecked(True)
n = len(asked); h.install("install"); pump(.8)
chk(len(asked) == n and "helm install w1 bitnami/nginx -n web --create-namespace --dry-run" in calls(), "dry-run install needs no confirm")
h.i_dry.setChecked(False); h.install("install"); pump(.6); chk(len(asked) == n + 1 and "--dry-run" not in asked[-1], "real install asks first")
h.c_dir.setText(chart); h.c_name.setText("rel1"); h.chart_action("lint"); pump(.8)
chk("linted" in h.out.toPlainText(), "lint output"); h.chart_action("template"); chk(pump(cond=lambda: "Deployment" in h.out.toPlainText()), "template output")
chk("mychart 0.2.1" in h.c_info.text(), "chart info label")
k.dir.setText(kd); pump(.3)
chk(k.tree.topLevelItemCount() >= 4, "kustomization tree (%d)" % k.tree.topLevelItemCount())
k.act("build"); chk(pump(cond=lambda: "Kustomized" in k.out.toPlainText()), "build via kubectl fallback (no kustomize stub)")
QMessageBox.question = staticmethod(lambda *a, **kw: (asked.append(a[2]), QMessageBox.No)[1])
k.act("apply"); pump(.5); chk("kubectl apply -k" not in calls(), "declined apply runs nothing")
k.act("dry-run"); pump(.8); chk("--dry-run=client" in calls(), "dry-run apply runs without confirm")
# not installed
os.environ["PATH"] = "/nonexistent"
# _which_or_local also looks in ~/.local/bin (the Tool Installer's folder), and this box has
# helm there, so an empty HOME is what makes "not installed" true
os.environ["HOME"] = tempfile.mkdtemp()
p2 = H.ChartsPanel(lambda: home, None, which=lambda b: None)
chk("not installed" in p2.helm.status.text() and not p2.helm._cluster_btns[0].isEnabled(), "helm missing state")
chk("not installed" in p2.kustomize.status.text(), "kustomize missing state")
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
