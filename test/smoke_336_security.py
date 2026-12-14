"""3.36.0 Docker+Security: pure parsers (docker history, hub search, hadolint,
syft, pip/npm/cargo audit, gitleaks), page construction with injected fakes,
tab wiring. Offscreen-safe."""
import os
import sys
import tempfile
import time

os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode.dockerx import (parse_docker_history, parse_hub_search, hub_search_url,
                           valid_image_ref, LayersPage, RegistryPage)
from zcode.secpanel import (SecurityTabsPanel, SecretsPage, VaultPage, SBOMPage,
                            DepAuditPage, TrivyPage, HadolintPage,
                            parse_hadolint, parse_syft_table, parse_pip_audit,
                            parse_npm_audit, parse_cargo_audit, parse_gitleaks_json,
                            valid_rel_target)

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# --- docker history parser ---
hist = "a1b2c3d4e5f6\t12.5MB\t/bin/sh -c #(nop) COPY file:abc in /app\n0e0e0e\t0B\t/bin/sh -c apt-get update\n"
rows = parse_docker_history(hist)
check("history rows", len(rows) == 2)
check("history fields", rows[0][0] == "a1b2c3d4e5f6" and rows[0][1] == "12.5MB"
      and "COPY" in rows[0][2])
check("history junk skipped", parse_docker_history("garbage line\n") == [])

# --- hub search ---
url = hub_search_url("nginx")
check("hub url", url.startswith("https://hub.docker.com/v2/search/repositories/?")
      and "query=nginx" in url)
hub_json = '{"results":[{"repo_name":"library/nginx","short_description":"Official build","star_count":19000,"pull_count":1000000,"is_official":true},{"repo_name":"user/x","short_description":"","star_count":0,"pull_count":5,"is_official":false}]}'
res = parse_hub_search(hub_json)
check("hub rows", len(res) == 2)
check("hub fields", res[0]["name"] == "library/nginx" and res[0]["official"] is True
      and res[0]["stars"] == 19000)
check("hub bad json", parse_hub_search("{nope") == [])

# --- image ref validation ---
check("img ref ok", valid_image_ref("nginx:alpine") and valid_image_ref("user/img_1.2"))
check("img ref bad", not valid_image_ref("") and not valid_image_ref("a b; rm -rf /")
      and not valid_image_ref("--evil"))

# --- hadolint parser ---
hd = "Dockerfile:3 DL3008 warning: Pin versions in apt-get install\nDockerfile:9 SC2086 info: Double quote\n"
hr = parse_hadolint(hd)
check("hadolint rows", len(hr) == 2)
check("hadolint fields", hr[0][1] == 3 and hr[0][2] == "DL3008" and hr[0][3] == "warning")

# --- syft parser ---
sy = "NAME                    VERSION   TYPE\nflask                   2.3.2     python\nopenssl                 3.0.9     deb\n"
sr = parse_syft_table(sy)
check("syft rows", len(sr) == 2 and sr[0] == ("flask", "2.3.2", "python"))
check("syft empty", parse_syft_table("") == [])

# --- pip-audit parser ---
pa = "Name     Version  ID             Fix Versions\nflask    2.3.2    PYSEC-1  2.3.3\n"
pr = parse_pip_audit(pa)
check("pip-audit rows", len(pr) == 1 and pr[0][0] == "flask" and pr[0][2] == "PYSEC-1")

# --- npm audit parser (v7 + v6) ---
n7 = '{"vulnerabilities":{"lodash":{"severity":"high","range":"<4.17.21","via":[{"title":"Prototype Pollution"}]}}}'
nr = parse_npm_audit(n7)
check("npm v7", len(nr) == 1 and nr[0][0] == "lodash" and nr[0][2] == "high")
n6 = '{"advisories":{"1":{"module_name":"minimist","severity":"low","title":"Proto"}}}'
check("npm v6", len(parse_npm_audit(n6)) == 1)

# --- cargo audit parser ---
ca = '{"vulnerabilities":{"list":[{"advisory":{"id":"RUSTSEC-1","title":"Bug"},"package":{"name":"time","version":"0.1.0"},"versions":{"patched":["0.2.0"]}}]}}'
cr = parse_cargo_audit(ca)
check("cargo audit", len(cr) == 1 and cr[0][0] == "time" and cr[0][2] == "RUSTSEC-1")

# --- gitleaks parser ---
gl = '[{"RuleID":"aws-key","File":"app.py","StartLine":12,"Secret":"AKIA123456789","Description":"AWS key"}]'
gr = parse_gitleaks_json(gl)
check("gitleaks rows", len(gr) == 1 and gr[0][0] == "aws-key" and gr[0][1] == "app.py")
check("gitleaks masked", "AKIA123456789" not in gr[0][3] and "..." in gr[0][3])
check("gitleaks bad", parse_gitleaks_json("not json") == [])

check("rel target", valid_rel_target(".") and not valid_rel_target("-x")
      and not valid_rel_target(""))

# --- pages construct with tools missing (hint branch) ---
none = lambda t: None
term_calls = []
cwd = tempfile.mkdtemp()
sp = SecretsPage(lambda: cwd, which=none)
check("secrets hint branch", sp.table is None)
vp = VaultPage(lambda c: term_calls.append(c), which=none)
sb = SBOMPage(lambda: cwd, which=none)
check("sbom hint branch", sb.table is None)
tv = TrivyPage(lambda: cwd, which=none)
check("trivy hint branch", tv.table is None)
hl = HadolintPage(lambda: cwd, which=none)
check("hadolint hint branch", hl.table is None)

# --- pages construct with tools present (full branch) ---
have = lambda t: "/usr/bin/" + t
sp2 = SecretsPage(lambda: cwd, which=have)
check("secrets full branch", sp2.table is not None)
vp2 = VaultPage(lambda c: term_calls.append(c), which=have)
sb2 = SBOMPage(lambda: cwd, which=have)
check("sbom full branch", sb2.table is not None)
tv2 = TrivyPage(lambda: cwd, which=have)
check("trivy full branch", tv2.table is not None)
hl2 = HadolintPage(lambda: cwd, which=have)
check("hadolint full branch", hl2.table is not None)
da = DepAuditPage(lambda: cwd, which=have)
check("depaudit constructs", da.table is not None)

# --- vault confirm gating: in-place decrypt must NOT run without confirm ---
vp2.file.setText("/nonexistent/secrets.yaml")
vp2._confirm_term(["ansible-vault", "decrypt", vp2._f()])
check("vault refuses missing file", not term_calls)

# --- registry page constructs; pull validates image ref ---
pulled = []
rp = RegistryPage(run_pull=lambda img: pulled.append(img))
rp.q.setText("nginx:alpine; rm -rf /")
rp.pull()
check("registry pull rejects bad ref", not pulled)
rp.q.setText("nginx:alpine")
rp.pull()
check("registry pull ok", pulled == ["nginx:alpine"])

# --- SecScan results are single-language (3.36.0 fix: raw pairs leaked into items) ---
import zcode.i18n as _i18n
from zcode.securityscan import SecurityScanPanel
sc = SecurityScanPanel()
with open(os.path.join(cwd, "Dockerfile"), "w") as f:
    f.write("FROM python:latest\nUSER root\n")
for lang in ("en", "ar"):
    _i18n._CURRENT = lang
    sc.dir.setText(cwd)
    sc.scan()
    # the scan runs in a worker: until it lands the tree is empty and the status reads
    # "scanning…" / "جارٍ المسح…", so wait for the status to change instead of reading in the
    # same tick
    _t0 = time.time()
    while time.time() - _t0 < 25:
        app.processEvents()
        _st = sc.status.text()
        if "scan" not in _st.lower() and "\u0645\u0633\u062d" not in _st:
            break
        time.sleep(0.02)
    app.processEvents()
    texts = [sc.tree.topLevelItem(i).text(2) for i in range(sc.tree.topLevelItemCount())]
    check("secscan items one language (%s)" % lang,
          bool(texts) and all(" | " not in t for t in texts))
    check("secscan status one language (%s)" % lang, " | " not in sc.status.text())
_i18n._CURRENT = "en"

# --- full Security tab wiring ---
panel = SecurityTabsPanel(lambda: cwd, run_in_terminal=lambda c: term_calls.append(c))
names = [panel.tabs.tabText(i) for i in range(panel.tabs.count())]
check("6 sub-tabs", panel.tabs.count() == 6)
check("scanners keep their own four", panel.scanners.count() == 4)
check("sub-tab titles are pairs", all(" | " in n or n in ("SBOM", "Hadolint", "SOPS") for n in names))
check("secscan folded in", panel.secscan is not None and panel.sectools is not None)

print("FAILS:", fails or "none")
print("TOTAL " + ("FAIL" if fails else "PASS"))
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
