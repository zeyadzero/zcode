"""Certbot + openssl tools + WireGuard tabs for the Crypto panel.

All real commands: certbot obtains/renews through the app terminal (it needs
root and asks its own questions), openssl runs via CmdRunner with the exact
command visible, WireGuard key generation uses the real `wg` tool with an
honest hint when it is missing. Nothing stores private keys beyond the files
the user chooses to write.
"""
import os
import shutil
import subprocess
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QPlainTextEdit, QComboBox, QFileDialog, QMessageBox, QCheckBox,
)
from .i18n import T
from .panels import CmdRunner, OutputBox
from . import icons
from . import confirm
_confirm_mod = confirm   # a parameter called `confirm` shadows the module below


class CertbotPage(CmdRunner):
    """Real certbot: issue (dry-run first), renew, list certs."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Runs the real certbot. Issue needs root + a domain pointing at this machine. Dry-run proves the flow without touching real certs. | "
            "يشغّل certbot الحقيقي. الإصدار يتطلب root ونطاقًا يشير إلى هذا الجهاز. dry-run يتحقق من الإعداد دون المساس بشهادات حقيقية."))
        row = QHBoxLayout()
        row.addWidget(QLabel("domain | الدومين:"))
        self.domain = QLineEdit("example.com")
        row.addWidget(self.domain, 1)
        row.addWidget(QLabel("email | الإيميل:"))
        self.email = QLineEdit()
        self.email.setPlaceholderText("admin@example.com")
        row.addWidget(self.email, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("method | الطريقة:"))
        self.method = QComboBox()
        self.method.addItems(["standalone", "webroot"])
        row.addWidget(self.method)
        self.webroot = QLineEdit("/var/www/html")
        row.addWidget(self.webroot, 1)
        self.dry = QCheckBox("dry-run | تجربة")
        self.dry.setChecked(True)
        row.addWidget(self.dry)
        lay.addLayout(row)
        row = QHBoxLayout()
        issue = QPushButton("Issue cert | أصدر شهادة")
        issue.setObjectName("accent")
        issue.clicked.connect(self._issue)
        renew = QPushButton(T("renew --dry-run | تجربة تجديد بلا تنفيذ"))
        renew.clicked.connect(lambda: self._run(["certbot", "renew", "--dry-run"]))
        certs = QPushButton("certificates | الشهادات")
        certs.clicked.connect(lambda: self._run(["certbot", "certificates"]))
        for b in (issue, renew, certs):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        if shutil.which("certbot") is None:
            self.out.setPlainText(
                "certbot is part of the Z Code package: reinstall Z Code (with recommended packages) to get it. | "
                "certbot يأتي مع حزمة Z Code: أعد تثبيت Z Code (مع الحزم الموصى بها) وسيُثبَّت.")

    def _run(self, args, confirm=False):
        if shutil.which(args[0]) is None:
            self.out.setPlainText(T("%s not installed | %s غير مثبّت" % (args[0], args[0])))
            return
        if confirm:
            r = _confirm_mod.ask(
                self, T("confirm | تأكيد"),
                T("Run for real (no dry-run)? | تشغيل حقيقي (من غير dry-run)؟")
                + "\n\n$ " + " ".join(args))
            if not r:
                return
        self.run(args, on_done=lambda out, code: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + out))

    def _issue(self):
        d = self.domain.text().strip()
        if not d or "." not in d:
            self.out.setPlainText(T("enter a real domain | اكتب دومين حقيقي"))
            return
        args = ["certbot", "certonly", "--non-interactive", "--agree-tos",
                "-d", d]
        if self.email.text().strip():
            args += ["-m", self.email.text().strip()]
        else:
            args += ["--register-unsafely-without-email"]
        if self.method.currentText() == "standalone":
            args += ["--standalone"]
        else:
            args += ["--webroot", "-w", self.webroot.text().strip()]
        if self.dry.isChecked():
            args += ["--dry-run"]
            self._run(args)
        else:
            self._run(args, confirm=True)


def openssl_modulus_hash(kind, path):
    """MD5 of a cert/key modulus - matching pairs share it. None on error."""
    prog = {"cert": ["openssl", "x509", "-noout", "-modulus", "-in", path],
            "key": ["openssl", "rsa", "-noout", "-modulus", "-in", path],
            "csr": ["openssl", "req", "-noout", "-modulus", "-in", path]}[kind]
    try:
        out = subprocess.run(prog, capture_output=True, text=True,
                             timeout=10).stdout
        h = subprocess.run(["openssl", "md5"], input=out,
                           capture_output=True, text=True,
                           timeout=10).stdout.strip()
        return h if out.strip() else None
    except Exception:
        return None


class OpenSSLPage(CmdRunner):
    """openssl toolkit: self-signed cert, CSR, key gen, cert/key match."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("CN | الاسم:"))
        self.cn = QLineEdit("example.local")
        row.addWidget(self.cn, 1)
        row.addWidget(QLabel("days | الأيام:"))
        self.days = QLineEdit("365")
        self.days.setMaximumWidth(70)
        row.addWidget(self.days)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.workdir = QLineEdit(os.path.expanduser("~"))
        row.addWidget(self.workdir, 1)
        pick = QPushButton("...")
        pick.clicked.connect(self._pick)
        row.addWidget(pick)
        lay.addLayout(row)
        row = QHBoxLayout()
        for label, fn in (("self-signed cert | شهادة ذاتية", self._selfsigned),
                          ("key + CSR | مفتاح وطلب", self._csr),
                          ("match cert/key | تطابق", self._match)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, T("folder | مجلد"))
        if d:
            self.workdir.setText(d)

    def _cn(self):
        cn = self.cn.text().strip()
        if not cn:
            self.out.setPlainText(T("enter a CN | اكتب اسم"))
            return None
        return cn

    def _days(self):
        try:
            d = int(self.days.text())
            return max(1, min(d, 8250))
        except ValueError:
            return 365

    def _selfsigned(self):
        cn = self._cn()
        if not cn:
            return
        cwd = self.workdir.text().strip()
        key, crt = os.path.join(cwd, cn + ".key"), os.path.join(cwd, cn + ".crt")
        if os.path.exists(key) or os.path.exists(crt):
            self.out.setPlainText(T("refused: files exist | مرفوض: الملفات موجودة"))
            return
        args = ["openssl", "req", "-x509", "-newkey", "rsa:2048",
                "-keyout", key, "-out", crt, "-days", str(self._days()),
                "-nodes", "-subj", "/CN=%s" % cn]
        self.run(args, on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + o +
            ("\n" + T("wrote %s and %s | تمت كتابة %s و %s" % (key, crt, key, crt)) if c == 0 else "")))

    def _csr(self):
        cn = self._cn()
        if not cn:
            return
        cwd = self.workdir.text().strip()
        key, csr = os.path.join(cwd, cn + ".key"), os.path.join(cwd, cn + ".csr")
        if os.path.exists(key) or os.path.exists(csr):
            self.out.setPlainText(T("refused: files exist | مرفوض: الملفات موجودة"))
            return
        args = ["openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes",
                "-keyout", key, "-out", csr, "-subj", "/CN=%s" % cn]
        self.run(args, on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + o +
            ("\n" + T("wrote %s and %s | تمت كتابة %s و %s" % (key, csr, key, csr)) if c == 0 else "")))

    def _match(self):
        cert = QFileDialog.getOpenFileName(
            self, "cert", "", "certs (*.crt *.pem *.cer)")[0]
        if not cert:
            return
        key = QFileDialog.getOpenFileName(
            self, "key", "", "keys (*.key *.pem)")[0]
        if not key:
            return
        hc = openssl_modulus_hash("cert", cert)
        hk = openssl_modulus_hash("key", key)
        if not hc or not hk:
            self.out.setPlainText(T("could not read one of the files | تعذّرت قراءة أحد الملفات"))
            return
        same = hc == hk
        m = T("MATCH | متطابقين") if same else T("DO NOT MATCH | غير متطابقين")
        self.out.setPlainText(T(
            "cert md5: %s\nkey  md5: %s\n%s | الشهادة md5: %s\nالمفتاح  md5: %s\n%s"
            % (hc, hk, m, hc, hk, m)))


def wg_keypair():
    """Generate a real WireGuard keypair with the wg tool. (priv, pub) or None."""
    if shutil.which("wg") is None:
        return None
    priv = subprocess.run(["wg", "genkey"], capture_output=True, text=True,
                          timeout=10).stdout.strip()
    pub = subprocess.run(["wg", "pubkey"], input=priv, capture_output=True,
                         text=True, timeout=10).stdout.strip()
    return (priv, pub) if priv and pub else None


class WireGuardPage(QWidget):
    """WireGuard: real keypair via `wg`, wg0.conf builder for server/client."""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        if wg_keypair is None:
            pass
        row = QHBoxLayout()
        gen = QPushButton("Generate keypair | ولّد مفاتيح")
        gen.clicked.connect(self._gen)
        row.addWidget(gen)
        row.addWidget(QLabel("mode | الوضع:"))
        self.mode = QComboBox()
        self.mode.addItems(["server", "client"])
        row.addWidget(self.mode)
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(T("address: | العنوان:")))
        self.addr = QLineEdit("10.0.0.1/24")
        row.addWidget(self.addr)
        row.addWidget(QLabel("listen port: | منفذ الاستماع:"))
        self.port = QLineEdit("51820")
        self.port.setMaximumWidth(80)
        row.addWidget(self.port)
        row.addWidget(QLabel("peer pubkey: | مفتاح الطرف:"))
        self.peer = QLineEdit()
        row.addWidget(self.peer, 1)
        lay.addLayout(row)
        build = QPushButton("Build wg0.conf | أنشئ wg0.conf")
        build.clicked.connect(self._build)
        lay.addWidget(build)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        wgq = QPushButton(T("wg show | حالة WireGuard"))
        wgq.clicked.connect(lambda: self._term and self._term(["wg", "show"]))
        row.addWidget(wgq)
        row.addStretch(1)
        lay.addLayout(row)
        if shutil.which("wg") is None:
            self.status.setText(
                "wireguard-tools is not installed (sudo apt install wireguard-tools) | "
                "wireguard-tools غير مثبّت (sudo apt install wireguard-tools)")
            from .cliwidgets import install_button
            self.install_btn = install_button("sudo apt install wireguard-tools", self)
            row.insertWidget(0, self.install_btn)
        self.priv = ""
        self.pub = ""

    def _gen(self):
        kp = wg_keypair()
        if kp is None:
            self.status.setText(T("wg tool not available | أداة wg غير متاحة"))
            return
        self.priv, self.pub = kp
        self.status.setText(T("public key | المفتاح العام: ") + self.pub)

    def _build(self):
        if not self.priv:
            self.status.setText(T("generate a keypair first | ولّد مفاتيح أولًا"))
            return
        lines = ["[Interface]",
                 "PrivateKey = " + self.priv,
                 "Address = " + self.addr.text().strip()]
        if self.mode.currentText() == "server":
            lines.append("ListenPort = " + self.port.text().strip())
        peer = self.peer.text().strip()
        if peer:
            lines += ["", "[Peer]", "PublicKey = " + peer,
                      "AllowedIPs = 10.0.0.0/24"]
            if self.mode.currentText() == "client":
                lines.append("Endpoint = SERVER_IP:" + self.port.text().strip())
                lines.append("PersistentKeepalive = 25")
        self.out.setPlainText("\n".join(lines) + "\n")
        self.status.setText(T(
            "save as /etc/wireguard/wg0.conf, chmod 600 | احفظها في /etc/wireguard/wg0.conf بصلاحيات 600"))
