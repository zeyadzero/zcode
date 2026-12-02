"""HAProxy + Traefik tabs for the Network panel (3.44).

Real tools only: HAProxy configs are generated from the form and validated
with the real `haproxy -c -f` when the binary is installed; Traefik static
and dynamic YAML are generated from the form (traefik has no offline
validator, so the page says that plainly). Nothing runs privileged and no
credentials are involved.
"""
import os
import shutil
import tempfile
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QTabWidget, QCheckBox, QPlainTextEdit, QFileDialog,
)
from .i18n import T
from .panels import CmdRunner, OutputBox


def _have(tool):
    return shutil.which(tool) is not None


class HAProxyPage(CmdRunner):
    """Real HAProxy: build haproxy.cfg, validate with haproxy -c when present."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Builds a real haproxy.cfg and validates it with the real haproxy binary when installed (haproxy -c). Saving writes the file where you choose. | "
            "بيبني haproxy.cfg حقيقي وبيتحقق منه بـ haproxy الحقيقي لو متسطب (haproxy -c). الحفظ بيكتب الملف في المكان اللي تختاره."))
        row = QHBoxLayout()
        row.addWidget(QLabel("mode | الوضع:"))
        self.mode = QComboBox()
        self.mode.addItems(["http", "tcp"])
        row.addWidget(self.mode)
        row.addWidget(QLabel("frontend port | منفذ الواجهة:"))
        self.fport = QLineEdit("80")
        self.fport.setFixedWidth(70)
        row.addWidget(self.fport)
        row.addWidget(QLabel("balance | التوزيع:"))
        self.balance = QComboBox()
        self.balance.addItems(["roundrobin", "leastconn", "source"])
        row.addWidget(self.balance)
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("frontend | الواجهة:"))
        self.fname = QLineEdit("web_front")
        row.addWidget(self.fname)
        row.addWidget(QLabel("backend | الخلفية:"))
        self.bname = QLineEdit("web_back")
        row.addWidget(self.bname)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(QLabel("servers (name host:port, one per line) | السيرفرات (اسم مضيف:منفذ، واحد في كل سطر):"))
        self.servers = QPlainTextEdit("app1 127.0.0.1:8001\napp2 127.0.0.1:8002")
        self.servers.setMaximumHeight(80)
        lay.addWidget(self.servers)
        row = QHBoxLayout()
        gen = QPushButton("generate config | ولّد الإعداد")
        gen.setObjectName("accent")
        gen.clicked.connect(self._generate)
        val = QPushButton("validate (haproxy -c) | تحقق")
        val.clicked.connect(self._validate)
        save = QPushButton("save… | احفظ…")
        save.clicked.connect(self._save)
        for b in (gen, val, save):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        if not _have("haproxy"):
            self.out.setPlainText(T(
                "haproxy is not on this machine. The config still generates; to validate it, add haproxy from your system software center (Z Code does not install it because it would start a service). | "
                "haproxy مش موجود على الجهاز. الإعداد بيتولّد عادي؛ عشان تتحقق منه ضيف haproxy من مركز البرامج (Z Code مبيسطّبهوش عشان بيشغّل خدمة لوحده)."))

    def config_text(self):
        """Compose the haproxy.cfg text from the form (unit-testable)."""
        mode = self.mode.currentText()
        lines = [
            "global",
            "    log /dev/log local0",
            "    maxconn 2048",
            "",
            "defaults",
            "    log global",
            "    mode %s" % mode,
            "    option %s" % ("httplog" if mode == "http" else "tcplog"),
            "    timeout connect 5s",
            "    timeout client 30s",
            "    timeout server 30s",
            "",
            "frontend %s" % self.fname.text().strip(),
            "    bind *:%s" % self.fport.text().strip(),
            "    default_backend %s" % self.bname.text().strip(),
            "",
            "backend %s" % self.bname.text().strip(),
            "    balance %s" % self.balance.currentText(),
        ]
        for ln in self.servers.toPlainText().splitlines():
            parts = ln.split()
            if len(parts) == 2 and ":" in parts[1]:
                lines.append("    server %s %s check" % (parts[0], parts[1]))
        if mode == "http":
            lines.append("    option httpchk GET /")
        return "\n".join(lines) + "\n"

    def _generate(self):
        self.out.setPlainText(self.config_text())

    def _validate(self):
        cfg = self.config_text()
        if not _have("haproxy"):
            self.out.setPlainText(T(
                "haproxy not installed - showing the config instead. | haproxy مش متسطب - بنعرض الإعداد بدل التحقق.")
                + "\n\n" + cfg)
            return
        fd, path = tempfile.mkstemp(suffix=".cfg", prefix="haproxy-")
        with os.fdopen(fd, "w") as f:
            f.write(cfg)
        args = ["haproxy", "-c", "-f", path]
        self.run(args, on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + o +
            ("\n" + (T("config valid | الإعداد سليم") if c == 0
                     else T("config has errors | في الإعداد غلط")))))

    def _save(self):
        f, _ = QFileDialog.getSaveFileName(self, T("save haproxy.cfg | احفظ haproxy.cfg"),
                                           "haproxy.cfg")
        if not f:
            return
        with open(f, "w") as fh:
            fh.write(self.config_text())
        self.out.setPlainText(T("wrote %s | اتكتب %s" % (f, f)) +
                              "\n" + T("deploy with: sudo cp %s /etc/haproxy/haproxy.cfg && sudo systemctl reload haproxy | انشره بـ: sudo cp %s /etc/haproxy/haproxy.cfg && sudo systemctl reload haproxy" % (f, f)))


class TraefikPage(CmdRunner):
    """Real Traefik: static + dynamic YAML generation, docker run composer."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Builds real Traefik static (traefik.yml) and dynamic (routers/services) config. Traefik has no offline validator, so the page says what it generated instead of pretending to check it. | "
            "بيبني إعداد Traefik الحقيقي الثابت (traefik.yml) والديناميكي (routers/services). مفيش تحقق offline في Traefik، فالصفحة بتقول بوضوح إيه اللي اتولّد من غير ما تدّعي إنها فحصته."))
        row = QHBoxLayout()
        row.addWidget(QLabel("entrypoints | المداخل:"))
        self.ep_web = QCheckBox("web :80")
        self.ep_web.setChecked(True)
        self.ep_tls = QCheckBox("websecure :443")
        row.addWidget(self.ep_web)
        row.addWidget(self.ep_tls)
        self.dashboard = QCheckBox("dashboard | لوحة التحكم")
        row.addWidget(self.dashboard)
        row.addWidget(QLabel("provider | المزوّد:"))
        self.provider = QComboBox()
        self.provider.addItems(["docker", "file"])
        row.addWidget(self.provider)
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("router | الراوتر:"))
        self.rname = QLineEdit("myapp")
        row.addWidget(self.rname)
        row.addWidget(QLabel("host | المضيف:"))
        self.rhost = QLineEdit("app.example.com")
        row.addWidget(self.rhost)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(QLabel("backend URLs (one per line) | عناوين الخلفية (واحد في كل سطر):"))
        self.urls = QPlainTextEdit("http://127.0.0.1:8001\nhttp://127.0.0.1:8002")
        self.urls.setMaximumHeight(70)
        lay.addWidget(self.urls)
        row = QHBoxLayout()
        gen = QPushButton("generate YAML | ولّد YAML")
        gen.setObjectName("accent")
        gen.clicked.connect(self._generate)
        dk = QPushButton("docker run command | أمر docker run")
        dk.clicked.connect(self._docker)
        save = QPushButton("save… | احفظ…")
        save.clicked.connect(self._save)
        for b in (gen, dk, save):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)

    def static_yaml(self):
        lines = ["entryPoints:"]
        if self.ep_web.isChecked():
            lines += ["  web:", "    address: \":80\""]
        if self.ep_tls.isChecked():
            lines += ["  websecure:", "    address: \":443\""]
        lines += ["", "providers:"]
        if self.provider.currentText() == "docker":
            lines += ["  docker:", "    exposedByDefault: false"]
        else:
            lines += ["  file:", "    filename: /etc/traefik/dynamic.yml",
                      "    watch: true"]
        if self.dashboard.isChecked():
            lines += ["", "api:", "  dashboard: true"]
        return "\n".join(lines) + "\n"

    def dynamic_yaml(self):
        rname = self.rname.text().strip() or "myapp"
        host = self.rhost.text().strip() or "app.example.com"
        eps = []
        if self.ep_web.isChecked():
            eps.append("web")
        if self.ep_tls.isChecked():
            eps.append("websecure")
        lines = [
            "http:",
            "  routers:",
            "    %s:" % rname,
            "      rule: \"Host(`%s`)\"" % host,
            "      entryPoints: [%s]" % ", ".join(eps),
            "      service: %s-svc" % rname,
            "",
            "  services:",
            "    %s-svc:" % rname,
            "      loadBalancer:",
            "        servers:",
        ]
        for ln in self.urls.toPlainText().splitlines():
            u = ln.strip()
            if u.startswith("http"):
                lines.append("          - url: \"%s\"" % u)
        return "\n".join(lines) + "\n"

    def _generate(self):
        self.out.setPlainText("# traefik.yml\n" + self.static_yaml() +
                              "\n# dynamic.yml\n" + self.dynamic_yaml())

    def _docker(self):
        cmd = ("docker run -d --name traefik -p 80:80 -p 443:443 "
               "-v $PWD/traefik.yml:/etc/traefik/traefik.yml "
               "-v $PWD/dynamic.yml:/etc/traefik/dynamic.yml "
               "-v /var/run/docker.sock:/var/run/docker.sock:ro "
               "traefik:latest")
        self.out.setPlainText(T(
            "Save both files first, then: | احفظ الملفين الأول، وبعدين:") + "\n\n$ " + cmd)

    def _save(self):
        d = QFileDialog.getExistingDirectory(self, T("folder | مجلد"))
        if not d:
            return
        with open(os.path.join(d, "traefik.yml"), "w") as f:
            f.write(self.static_yaml())
        with open(os.path.join(d, "dynamic.yml"), "w") as f:
            f.write(self.dynamic_yaml())
        self.out.setPlainText(T(
            "wrote traefik.yml and dynamic.yml in %s | اتكتب traefik.yml و dynamic.yml في %s" % (d, d)))


class ProxyTabs(QWidget):
    """Inner tab set: HAProxy / Traefik."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.haproxy = HAProxyPage()
        self.traefik = TraefikPage()
        self.tabs.addTab(self.haproxy, "HAProxy")
        self.tabs.addTab(self.traefik, "Traefik")
