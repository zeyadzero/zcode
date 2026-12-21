"""3.12.0 i18n consistency: after apply_language, no widget may show mixed AR+EN
or long untranslated English in AR mode / any Arabic in EN mode.
Allowlisted technical tokens are fine (Docker, SQL, Ctrl+Enter...)."""
import os, re, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-i18n-"))
from PyQt5.QtWidgets import (QApplication, QLabel, QAbstractButton, QGroupBox,
                             QTabWidget, QComboBox, QTreeWidget, QListWidget,
                             QTableWidget, QLineEdit, QDockWidget)
app = QApplication.instance() or QApplication([])
from zcode.i18n import apply_language, AR_RE

ALLOW = re.compile(
    r"(?<![\w.])(?:Role|role|context|Namespace|Collection|collection|Postmortem|post-mortem|RDAP|Token|tokens|Secret|Debug|whois|Commits|Commit|Tag|Hooks|Hook|Worktrees|semver|db|log|oneline|graph|Microsoft|Virtual|Hosts|hosts|Secrets|env|zssh|zeroshell|Role|Buildah|Skopeo|Minikube|kind|k3s|Argo|CD|Rollouts|Workflows|OpenTofu|KVM|LXC|UFW|APT|DEB|RPM|oc|docker\.io|C\#|Docker|requirements\.yml|kubeadm-config\.yaml|requirements|yml|kubeadm|control|plane|worker|workers|HA|Flannel|containerd|CRI|MD5|SHA|VPC|S3|AMI|CIDR|Nginx|ufw|htop|vim|curl|git|become|init|plan|apply|Git|GitHub|K8s|Kubernetes|SQL|SQLite|Redis|Mongo|MySQL|Postgre|Postman|"
    r"Ctrl|Alt|Shift|Enter|URL|HTTP|HTTPS|GET|POST|PUT|PATCH|DELETE|JSON|YAML|XML|CSV|API|CLI|GUI|IDE|SDK|"
    r"PNG|PDF|SVG|HTML|CSS|JS|TS|Node|npm|CI|CD|IaC|AWS|Azure|GCP|Terraform|Ansible|"
    r"Jenkins|Mermaid|example\.com|root|ubuntu|ed25519|EdDSA|HMAC|PEM|JWT|exp|iat|nbf|now|logs|tail|openssl|ssh-keygen|ssh-add|ssh-copy-id|scp|HS|RS|ES|PS|Linux|Ubuntu|Debian|RedHat|RHEL|SSH|NFS|Samba|LVM|PC|IP|MAC|ARP|"
    r"VLAN|DHCP|RIP|NAT|DNS|TCP|UDP|PK|HEAD|README|bash|zsh|shell|tty|PID|UUID|"
    r"kustomization|yaml|Helm|helm|kustomize|Kustomize|kubectl|YAML|URL|OCI|oci|a2enmod|a2dismod|a2ensite|php|static|proxy|redirect|upstream|conf|Apache|httpd|apache2|TLS|sites-available|nginx|or|viewer|tigervnc-viewer|freerdp[0-9]-x11|RDP|VNC|NLA|TLS|xfreerdp3?|freerdp[0-9]*|rdesktop|Remmina|remmina|TigerVNC|tigervnc|krdc|vncviewer|PID|stdin|sudo|x11|MD|Dockerfile|multi|stage|Go|C#|console|Program|cs|Z Code|Z Draw|Net Lab|Zeyad|Link|Runbook|Cron|AppArmor|SELinux|systemd|journald|"
    r"netplan|NetworkManager|apt|dpkg|dnf|rpm|ufw|nftables|firewalld|pip|PyQt|kubectl|"
    r"yyyy|mm|dd|hh|net|Kubernetes|devicon|konpa|Apache|MIT|CC0|community|icons|brands|simple|"
    r"Tab|Esc|Del|Ins|Home|End|PgUp|PgDn|Backspace|Enter|Space|F[0-9]+|"
    r"sudo|install|regex|playbook|python|app|tier|alpine|slim|golang|nginx|web|MB|GB|devops|"
    r"\.NET|dotnet-sdk-8\.0|dotnet|webapp|az|Run|DOTNETCORE|App Service|App|Service|SDK|SKU|aka\.ms|portal|azure|Azure|MyApp|dotnet run|"
    r"compose|Deployment|Ingress|ConfigMap|HPA|Actions|EC2|ss|tulpn|prune|stash|journalctl|systemctl|restic|borg|bak|hadolint|syft|sops|ansible-vault|gitleaks|SecScan|INSERT|SELECT|UPDATE|DELETE|Kafka|RabbitMQ|kafka-python|pika|ER|Toolbox|Diff|epoch|cron|TOML|Scaffold|LIKE|Dashboards|Import|New|PromQL|Grafana|Prometheus|certbot|wireguard-tools|dry-run|jsonschema|iptables|nft -c|check file|nft|venv|--user|user|gcloud|Google Cloud|Google|Azure|azure|cloud\.google\.com|aka\.ms|installazurecli|sdk|docs|az|traefik\.yml|traefik|Traefik|haproxy\.cfg|haproxy|routers|services|offline|docker run|docker|run|dynamic\.yml|chmod|pods|namespaces|pop|tail|get|py|register|yml|"
    r"crontab|python[0-9.]*|pyqt[0-9.]*|qtwebengine|Rust|Markdown|Makefile|awscli|kubeconfig|router|switch|cable|traffic|ping|traceroute|iperf3?|hping3?|curl|eth0|shutdown|ps|df|ls|sync|def|register|add_tab|MyWidget|widget|"
    r"Unlicense|ecceman|affinity|icons?|symbols?|domain|public|"
    r"cmd|current_editor|open_path|run_in_terminal|address|interface|runbooks|"
    r"configure|apply|la|en|all|io|SYN|make|audit|policy|EC2|S3|build|dev|preview|Access|Point|pkt|TODO|FIXME|hello_plugin|vsix|Aa|JWT|paste|result|"
    r"Qt|WebEngine|ERD|network|style|blue|Developed by Eng. Zeyad Hossam|"
    r"Packet Tracer|Cisco|draw\.io|Visio|Jupyter|ipynb|compose|Swarm|Podman|VM|"
    r"virtualbox|libvirt|vmware|hyperv|vagrant|Vagrantfile|CRITICAL|HIGH|MEDIUM|LOW|UNKNOWN|trivy|sonar-scanner|SonarQube|Sonar|Vault|HashiCorp|ok|id|no|ms|ad-hoc|pod|pods|targets|SELinux|AppArmor|OpenSSL|GPG|mount|RAID|swap|commit|volumes|Compose|Swarm|registry|daemon|Quadlet|routes|SCC|operators|GitOps|workflows|playbooks|roles|Galaxy|Vault|state|workspaces|modules|REST|pipelines|agents|Alertmanager|Loki|ELK|exporters|HAProxy|PostgreSQL|MongoDB|GitLab|Flux|Tekton|Packer|Skaffold|Nexus|QEMU|VirtualBox|cloud-init|LXD|firewall|ssh|Elasticsearch|Kibana|Logstash|Rancher|Consul|Nomad|etcd|Zabbix|Nagios|Cilium|Calico|MetalLB|Istio|Linkerd|Envoy|Caddy|Postgres|MariaDB|DynamoDB|MinIO|Kafka|RabbitMQ|Celery|Gradle|Maven|Trivy|Grype|Cosign|Syft|Sops|Helmfile|Pulumi|Crossplane|Atlantis|Spinnaker|Groovy|Kotlin|Scala|Elixir|Erlang|Haskell|OCaml|Julia|Zig|Swift|Dart|Flutter|React|Vue|Angular|Vite|Webpack|Babel|ESLint|Prettier|Jest|Mocha|Cypress|Playwright|hadolint|iproute|ss|dig|nslookup|traceroute|mtr|systemctl|journalctl|sysctl|modprobe|lsblk|blkid|fdisk|parted|mdadm|zfs|btrfs|xfs|ext4|autofs|multipath|iSCSI|CIFS|rsync|borg|restic|tar|zip|gzip|zstd|openssl|gpg|sshd|sshd_config|nginx|httpd|php-fpm|postgres|mysql|mongo|redis-cli|memcached|rabbitmqctl|kafkacat|jq|yq|terraform|terragrunt|opentofu|pulumi|ansible-playbook|ansible-galaxy|vagrant|packer|kubectl|kubeadm|kubelet|k9s|helmfile|argocd|flux|tekton|jenkins|sonar|nexus|harbor|quay|gitlab-runner|gh|glab|act|pre-commit|gitleaks|trufflehog|semgrep|bandit|pylint|flake8|mypy|black|isort|ruff|pyright|gopls|rust-analyzer|clangd|shellcheck|shfmt|bat|eza|fzf|rg|fd|tmux|screen|htop|btop|glances|ncdu|iotop|iftop|nethogs|vnstat|smem|strace|ltrace|perf|gdb|lldb|valgrind|perf-tools|bpftrace|bpftool|tcpdump|wireshark|tshark|nmap|netcat|socat|iperf3|speedtest|bandwhich|bmon|nload|ethtool|iwconfig|nmcli|resolvectl|systemd-resolve|ufw|firewalld|nftables|iptables|fail2ban|apparmor|selinux|auditd|aide|rkhunter|chkrootkit|lynis|clamav|osquery|suricata|snort|zeek|wazuh|falco|trivy|grype|syft|cosign|notation|vault|consul|nomad|etcdctl|minio|mc|restic|duplicity|rclone|borgbackup|velero|kasten|kustomize|kubeval|conftest|opa|kyverno|gatekeeper|fluxcd|flagger|argo-rollouts|spinnaker|kyverno|tektoncd|knative|keda|karpenter|cluster-autoscaler|metrics-server|ingress-nginx|cert-manager|external-dns|sealed-secrets|longhorn|rook|ceph|gluster|openebs|portworx|virt-manager|qemu-system-x86_64|virsh|cloud-init|cloud-init|multipass|lxd|lxc|incus|proxmox|docker-compose|compose|buildx|buildkit|containerd|ctr|crictl|crio|skopeo|buildah|podman|kind|k3d|k3s|minikube|microk8s|talos|rancher|k9s|octant|lens|kubectx|kubens|stern|kubetail|v?\d+\.\d+)(?![\w#])", re.I)

fails = []
FULL_OK = {"Developed by Eng. Zeyad Hossam"}
DATA_KINDS = {"tree", "list", "cell"}  # tree/list items can be user data (queries, paths, projects)
def collect(root):
    texts = []
    for w in root.findChildren(QLabel):
        texts.append(("label", w.text()))
    for w in root.findChildren(QAbstractButton):
        texts.append(("button", w.text()))
    for w in root.findChildren(QGroupBox):
        texts.append(("group", w.title()))
    for w in root.findChildren(QDockWidget):
        texts.append(("dock", w.windowTitle()))
    for w in root.findChildren(QLineEdit):
        texts.append(("placeholder", w.placeholderText()))
    for tw in root.findChildren(QTabWidget):
        for i in range(tw.count()):
            texts.append(("tab", tw.tabText(i)))
    for cb in root.findChildren(QComboBox):
        for i in range(cb.count()):
            texts.append(("combo", cb.itemText(i)))
    for tw in root.findChildren(QTreeWidget):
        for i in range(tw.topLevelItemCount()):
            for c in range(tw.topLevelItem(i).columnCount()):
                texts.append(("tree", tw.topLevelItem(i).text(c)))
    for lw in root.findChildren(QListWidget):
        if lw.property("i18n_data"):
            continue   # template-library names and file names are shipped data
        for i in range(lw.count()):
            texts.append(("list", lw.item(i).text()))
    for tb in root.findChildren(QTableWidget):
        for i in range(tb.columnCount()):
            it = tb.horizontalHeaderItem(i)
            if it:
                texts.append(("header", it.text()))
        for r in range(min(tb.rowCount(), 100)):
            for c in range(tb.columnCount()):
                it = tb.item(r, c)
                if it:
                    texts.append(("cell", it.text()))
    for tw in root.findChildren(QTreeWidget):
        hi = tw.headerItem()
        if hi is not None:
            for c in range(tw.columnCount()):
                texts.append(("treeheader", hi.text(c)))
    from PyQt5.QtWidgets import QAction
    for a in root.findChildren(QAction):
        texts.append(("action", a.text()))
    return texts

def scan(root, lang, tag):
    apply_language(root, lang)
    bad = []
    for kind, t in collect(root):
        raw = t or ""
        # a command shown as code is a command, not a prose leak: mark code spans first and
        # take them out before judging the language (parent, 16 Dec 17:26). A command that is
        # NOT inside a code span stays in the text and is flagged as a UI defect.
        _codes = re.findall(r"<code>(.*?)</code>|`([^`]*)`", raw)
        t = re.sub(r"<code>.*?</code>|`[^`]*`", " ", raw)
        t = re.sub(r"<[^>]+>", "", t).strip()
        # Arabic labels wrap Latin technical names in bidi control marks ("\u200eZ\u200e \u200eCode\u200e"),
        # and the marks sit between the letters so the allowlist cannot match "Z Code". Strip them
        # before judging: they are invisible formatting, not text the reader sees.
        t = re.sub("[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]", "", t)
        if not t or len(t) <= 2 or t in FULL_OK:
            continue
        has_ar = bool(AR_RE.search(t))
        t_scan = re.sub(r"\\[A-Za-z]", "", t)  # drop regex escapes like \\d \\w
        t_scan = re.sub(r"/[\w.\-/]+", " ", t_scan)  # drop file paths
        t_scan = ALLOW.sub(" ", t_scan)  # drop allowlisted phrases (multi-word too)
        latin_words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9+.#_-]*", t_scan) if len(w) > 1]
        real_latin = [w for w in latin_words if not ALLOW.search(w)]
        # a filename (package.json, .gitignore, main.rs) or a language/product name is a
        # technical token the reader expects in Latin, not a prose leak
        TECH = set()  # row 315: the tool-name allowlist hid nine mixed labels; filenames are still dropped by the pattern below
        real_latin = [w for w in real_latin
                      if w not in TECH
                      and ("." + w) not in t          # .gitignore, .dockerignore
                      and not re.match(r"^\.?[\w-]+(\.[\w-]+)+$", w)]
        if has_ar and real_latin:
            bad.append((kind, t))  # mixed pair leak - forbidden in BOTH modes
        elif lang == "en" and has_ar:
            bad.append((kind, t))
        elif lang == "ar":
            if has_ar and real_latin:
                bad.append((kind, t))  # mixed
            elif not has_ar and kind not in DATA_KINDS and len(real_latin) >= 3:
                bad.append((kind, t))  # untranslated English sentence
    for kind, t in bad:
        print("FLAG[%s/%s] %s: %s" % (tag, lang, kind, t[:200]))
    return bad

from zcode.mainwindow import MainWindow
w = MainWindow()
if getattr(w, "dash", None) is None and hasattr(w, "_lazy_extras"):
    w._lazy_extras()  # dashboard/plugins land after first show in real runs
app.processEvents()
w.db_panel._reload()
w.netlab_panel.load_demo()
total = 0
total += len(scan(w, "ar", "main"))
total += len(scan(w, "en", "main"))
print("total flagged:", total)
if total:
    fails.append("i18n")
    print("FAIL - i18n mixed strings:", total)
else:
    print("ok - no mixed/untranslated strings in either language")
sys.exit(1 if fails else 0)
