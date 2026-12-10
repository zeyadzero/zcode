"""Bucket every composed English fragment that is still glued to a value.

The audit counts 248 of them. The question Main asked at 10:05 is which of them
are interface and which are values: a generated nginx.conf line, a SQL clause or a
shell command must stay English, a label a person reads must not.

This prints a bucket for each one, and prints every fragment it could not place so
the leftover is read by eye instead of being counted as "work". Nothing is hidden:
the total, the buckets and the unplaced list all come from the same scan.
"""
import importlib.util
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

RULES = [
    ("sql", re.compile(r"^(EXPLAIN|SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|"
                       r"\s*DEFAULT|USING|CONSTRAINT|ON |\s*AND |\s*USING)", re.I)),
    ("http", re.compile(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|Basic|Bearer)\s*$|^/[\w./?=&%:+-]*$")),
    ("config", re.compile(r"(server_name|ServerName|ServerAlias|DocumentRoot|Directory |ErrorLog|"
                          r"ProxyPass|Redirect permanent|SSLCertificate|ssl_certificate|fastcgi_pass|"
                          r"proxy_pass|SetHandler|^\s*root |bind |balance |default_backend|"
                          r"server %s|rule:|entryPoints|targets|scrape_interval|job_name|"
                          r"ListenPort|Endpoint|PrivateKey|PublicKey|UserKnownHostsFile|"
                          r"Address =|vpc_id|ec_paramgen_curve|criSocket|kubernetesVersion|"
                          r"podSubnet|serviceSubnet|ansible_|become:|hosts:|^\s*- name:|^name:|"
                          r"^image:|^namespace:|^user:|^ssh:|^dir:|^style:|^log: |^compiler: |"
                          r"^venv:|^parent:|^JWT:|^YAML:|^Dockerfile:|sonar\.|traefik\.yml|"
                          r"dynamic\.yml|ZR_LOG|ZR_PY|^# |^\s*- url:|%s-svc|ZCODE_OFF)")),
    ("command", re.compile(r"^(cat|ping|sudo|helm|pip install|npm run|ssh-add|iptables-|docker login|"
                           r"ls |traceroute|CMD |git |export |\$ |ansible|vagrant|if |get |curl|"
                           r"chmod|systemctl|kubectl)")),
    ("path", re.compile(r"^(assets/|editor/|queues/|shortcut/|devcmd/|zcode-|file://|sqlite:///|/api/|"
                        r"/dashboard|/service/|/sec:|/size:|/size: |class=|id=|<path|<span|<b>|"
                        r"endobj|%s/bin/)")),
    ("brand", re.compile(r"^(Z Code|Link —|kubectl:|ansible\.builtin\.:)")),
]

# read by eye and placed here, one reason each
BY_HAND = {
    "  ok  ": "log line inside the query box (status word)", 
    "  ERR %s -> %s": "log line inside the query box",
    "  (exit %s)": "log line inside the debug console",
    "  (snippet)": "completion popup suffix",
    "  |  UTC ": "timezone label, no English frame",
    "    %s%s  %s  (line %d)": "explanation row format, frame already Arabic",
    "PK: ": "tree item prefix, PK is the technical name",
    "GET ": "http log line",
    "$ vagrant ": "prefilled command",
    "ping ": "prefilled command",
    "traceroute ": "prefilled command",
    "Link — ": "product name, stays Latin by his rule",
    "  ·  kubectl: ": "tool name, stays Latin by his rule",
    "Z Code - ": "window title, brand",
    "- name:": "yaml key",
    "name:": "yaml key",
    "image:": "dockerfile key",
    "user:": "yaml key",
    "ansible.builtin.:": "collection name",
    "# step :  /": "script comment",
    "# traefik.yml\n": "generated file header",
    "\n# dynamic.yml\n": "generated file header",
    "JWT:\n": "config text",
    "CMD ": "dockerfile instruction",
    "ListenPort = ": "config text",
    "Endpoint = SERVER_IP:": "config text",
    "'    %s%s  %s  (line %d)'": "format",
}


def load():
    spec = importlib.util.spec_from_file_location("aud", os.path.join(ROOT, "tools", "i18n_audit.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    aud = load()
    rows = aud.scan_composed()
    uniq = {}
    for r in rows:
        uniq.setdefault(r["text"], r)
    buckets = {}
    left = []
    for text, r in uniq.items():
        if text in BY_HAND:
            buckets.setdefault("by hand: " + BY_HAND[text].split(",")[0], []).append(text)
            continue
        for name, rx in RULES:
            if rx.search(text.strip()) or rx.search(text):
                buckets.setdefault(name, []).append(text)
                break
        else:
            left.append((r["file"], r["line"], text))
    total = len(rows)
    print("composed occurrences: %d | unique texts: %d" % (total, len(uniq)))
    placed = sum(len(v) for v in buckets.values())
    print("placed: %d unique | unplaced: %d unique" % (placed, len(left)))
    for name in sorted(buckets):
        print("  %-24s %3d" % (name, len(buckets[name])))
    if left:
        print("\n-- unplaced (read these) --")
        for f, ln, t in sorted(left):
            print("  %-28s %-5d %r" % (os.path.basename(f), ln, t))


if __name__ == "__main__":
    main()
