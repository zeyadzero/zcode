#!/usr/bin/env python3
"""Smoke: Harbor + Nexus registry browsers (3.45)."""
import json
import os
import sys
import tempfile

home = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication, QLineEdit  # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards  # noqa: E402
install_guards()
import zcode.registrypanel as rp  # noqa: E402

PASS = []
FAIL = []


def check(name, cond):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name)


# 1. parsers against fixture payloads via a stubbed _get_json (no network)
HARBOR_PROJECTS = [
    {"name": "library", "repo_count": 12, "metadata": {"public": "true"}},
    {"name": "team", "repo_count": 3, "metadata": {"public": "false"}},
]
HARBOR_REPOS = [
    {"name": "library/nginx", "pull_count": 99, "artifact_count": 4},
    {"name": "library/redis", "pull_count": 5, "artifact_count": 1},
]
NEXUS_REPOS = [
    {"name": "docker-hosted", "format": "docker", "type": "hosted"},
    {"name": "maven-proxy", "format": "maven2", "type": "proxy"},
]
NEXUS_COMPONENTS = {"items": [
    {"name": "com.acme/app", "version": "1.2.3"},
    {"name": "com.acme/lib", "version": "0.9"},
]}

responses = {}


def fake_get_json(url, user=None, pw=None, timeout=15):
    check("basic auth header sent", user == "admin" and pw == "s3cret")
    for key, val in responses.items():
        if key in url:
            return val
    raise AssertionError("unexpected URL " + url)


rp._get_json_orig = rp._get_json
rp._get_json = fake_get_json
try:
    responses.clear()
    responses["projects"] = HARBOR_PROJECTS
    rows = rp.harbor_projects("http://hb.local/", "admin", "s3cret")
    check("harbor projects parsed", rows == [("library", 12, "yes"), ("team", 3, "no")])

    responses.clear()
    responses["repositories"] = HARBOR_REPOS
    rows = rp.harbor_repos("http://hb.local", "admin", "s3cret", "library")
    check("harbor repos parsed", rows == [("nginx", 99, 4), ("redis", 5, 1)])

    responses.clear()
    responses["repositories"] = NEXUS_REPOS
    rows = rp.nexus_repositories("http://nx.local", "admin", "s3cret")
    check("nexus repos parsed", rows == [("docker-hosted", "docker", "hosted"),
                                          ("maven-proxy", "maven2", "proxy")])

    responses.clear()
    responses["components"] = NEXUS_COMPONENTS
    rows = rp.nexus_components("http://nx.local", "admin", "s3cret", "maven-proxy")
    check("nexus components parsed", rows == [("com.acme/app", "1.2.3"),
                                               ("com.acme/lib", "0.9")])
finally:
    rp._get_json = rp._get_json_orig

# 2. URL quoting in repo/component fetches
seen = []


def spy_get_json(url, user=None, pw=None, timeout=15):
    seen.append(url)
    return {"items": []} if "components" in url else []


rp._get_json = spy_get_json
try:
    rp.harbor_repos("http://hb.local", "u", "p", "my proj")
    check("harbor project quoted", seen[-1].endswith("/api/v2.0/projects/my%20proj/repositories"))
    rp.nexus_components("http://nx.local", "u", "p", "my repo")
    check("nexus repo quoted", "repository=my%20repo" in seen[-1])
finally:
    rp._get_json = rp._get_json_orig

# 3. UI wiring: password echoes dots, never persisted
tabs = rp.RegistriesTabs(run_in_terminal=None)
check("harbor password masked", tabs.harbor.pw.echoMode() == QLineEdit.Password)
check("nexus password masked", tabs.nexus.pw.echoMode() == QLineEdit.Password)
check("two inner tabs", tabs.tabs.count() == 2)

# 4. empty URL is refused with a hint, no fetch attempted
tabs.harbor.connect()
check("empty url refused", "URL" in tabs.harbor.status.text())

# 5. bare host gets http:// prefix
tabs.harbor.url.setText("harbor.local:8080")
c = tabs.harbor._creds()
check("http prefix added", c and c[0] == "http://harbor.local:8080")

# 6. docker login composes the host and stays in-dialog without a terminal
tabs.harbor.url.setText("https://harbor.example.com")
tabs.harbor._login()
check("login command", tabs.harbor.status.text() == "$ docker login harbor.example.com")

# 7. with a terminal callback, login routes there and says nothing is stored
sent = []
tabs2 = rp.RegistriesTabs(run_in_terminal=lambda c: sent.append(c))
tabs2.nexus.url.setText("nexus.example:8081")
tabs2.nexus._login()
check("login routed", sent == ["docker login nexus.example:8081"])
check("login honesty", "nothing is stored" in tabs2.nexus.status.text()
      or "مش بتتخزن" in tabs2.nexus.status.text() or "مفيش حاجة بتتخزن" in tabs2.nexus.status.text())

# 8. _done renders rows and the note; error path shows honestly
tabs.harbor._done(([("library", 12, "yes")], "1 project"))
check("done renders", tabs.harbor.table.rowCount() == 1
      and tabs.harbor.table.item(0, 0).text() == "library")
tabs.harbor._done(ConnectionError("refused"))
check("error honest", "refused" in tabs.harbor.status.text())

# 9. selecting a project arms the repo drill-down, connect again fetches repos
tabs.harbor._done(([("library", 12, "yes")], "1 project"))
tabs.harbor.table.selectRow(0)
check("drill-down armed", tabs.harbor._project == "library"
      and "connect again" in tabs.harbor.status.text())

print("PASS: %d  FAIL: %d" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
