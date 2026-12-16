"""Crypto tab: JWT studio (all JWS algorithms), SSH key manager, certificate inspector.
JWT HMAC is pure stdlib; RSA/ECDSA/EdDSA and key generation use the openssl CLI.
SSH key generation uses ssh-keygen. Passphrases are never stored anywhere."""
import json
import os
import shutil
import subprocess
import time
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
                             QPlainTextEdit, QPushButton, QLabel, QLineEdit,
                             QComboBox, QSpinBox, QListWidget, QFileDialog,
                             QMessageBox, QFormLayout, QCheckBox)
from PyQt5.QtCore import Qt, QThread, QTimer, QProcess, pyqtSignal
from PyQt5.QtGui import QFont
from .panels import CmdRunner, OutputBox, _which
from .hint import need, say
from . import jwtlib
from .i18n import T, set_textT
from . import confirm


def _mono(placeholder=""):
    e = QPlainTextEdit()
    e.setFont(QFont("Monospace", 9))
    if placeholder:
        e.setPlaceholderText(placeholder)
    return e


class _GenKeyThread(QThread):
    done = pyqtSignal(str, str, str)  # alg, private, public-or-error

    def __init__(self, alg, parent=None):
        super().__init__(parent)
        self.alg = alg

    def run(self):
        try:
            priv, pub = jwtlib.gen_keypair(self.alg)
            self.done.emit(self.alg, priv, pub)
        except Exception as e:
            self.done.emit(self.alg, "", T("ERROR: | خطأ: ") + str(e))


class JwtStudio(QWidget):
    """Decode, verify, edit claims, and sign JWTs with any JWS algorithm."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        note = QLabel(
            "Every JWS algorithm, including strong ones: HS/RS/ES/PS (256/384/512) and EdDSA. "
            "HMAC runs locally in pure Python; the rest use your openssl. Keys never leave this machine. | "
            "كل الخوارزميات بما فيها القوية: HS/RS/ES/PS وEdDSA. "
            "يعمل HMAC محليًا ببايثون فقط، وغيره يستخدم openssl الموجود عندك. المفاتيح لا تغادر الجهاز.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        steps = QLabel(
            "How to make a JWT: 1) pick an algorithm. 2) press Generate (HS = random secret, others = key pair). "
            "3) edit the claims JSON (exp +1h adds an expiry). 4) press Sign: the token appears in the Token box. "
            "To check a token: paste it, paste the key, press Verify. | "
            "كيف تنشئ JWT: 1) اختر الخوارزمية. 2) انقر زر توليد (النوع الأول يولّد سرًا عشوائيًا، والبقية تولّد زوج مفاتيح). 3) عدّل البيانات (زر انتهاء يضيف مدة صلاحية). 4) انقر زر توقيع: يظهر Token في خانته. للتحقق: الصق Token والمفتاح وانقر زر تحقق."
            )
        steps.setWordWrap(True)
        lay.addWidget(steps)

        alrow = QHBoxLayout()
        alrow.addWidget(QLabel("Algorithm | الخوارزمية:"))
        self.alg = QComboBox()
        self.alg.addItems(jwtlib.ALGS)
        self.alg.currentTextChanged.connect(self._alg_changed)
        alrow.addWidget(self.alg)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        alrow.addWidget(self.status, 1)
        lay.addLayout(alrow)

        lay.addWidget(QLabel("Token | التوكن:"))
        self.token = _mono("paste a JWT to decode/verify | الصق توكن للفك/التحقق…")
        lay.addWidget(self.token, 2)
        trow = QHBoxLayout()
        for label, fn in (("Decode | فك الترميز", self.decode),
                          ("Verify | تحقّق", self.verify)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            trow.addWidget(b)
        self.exp_lbl = QLabel("")
        self.exp_lbl.setWordWrap(True)
        trow.addWidget(self.exp_lbl, 1)
        lay.addLayout(trow)

        lay.addWidget(QLabel("Payload claims (JSON) | البيانات:"))
        self.claims = _mono()
        self.claims.setPlainText('{"sub": "123"}')
        lay.addWidget(self.claims, 2)
        crow = QHBoxLayout()
        for label, fn in (("exp +15m | exp +15 د", lambda: self._set_claim("exp", 900)),
                          ("exp +1h | exp +ساعة", lambda: self._set_claim("exp", 3600)),
                          ("iat now | iat الآن", lambda: self._set_claim("iat", 0)),
                          ("nbf now | nbf الآن", lambda: self._set_claim("nbf", 0))):
            b = QPushButton(T(label))
            b.clicked.connect(fn)
            crow.addWidget(b)
        crow.addStretch(1)
        lay.addLayout(crow)

        lay.addWidget(QLabel("Key - secret or PEM | المفتاح - سر أو PEM:"))
        self.key = _mono("HS: any secret - RS/ES/PS/EdDSA: PEM private to sign, public to verify | "
                         "HS: أي سر - RS/ES/PS/EdDSA: مفتاح PEM الخاص للتوقيع والعام للتحقق")
        lay.addWidget(self.key, 2)
        krow = QHBoxLayout()
        self.gen = QPushButton("Generate key pair | توليد مفتاح")
        self.gen.setObjectName("genbtn")
        self.gen.clicked.connect(self.generate)
        krow.addWidget(self.gen)
        self.show_pub = QCheckBox("keep private key visible | إظهار المفتاح الخاص")
        self.show_pub.setChecked(True)
        krow.addWidget(self.show_pub)
        signb = QPushButton("Sign → token | توقيع")
        signb.setObjectName("accent")
        signb.clicked.connect(self.sign)
        krow.addWidget(signb)
        cpt = QPushButton("Copy token | نسخ Token")
        cpt.clicked.connect(self.copy_token)
        krow.addWidget(cpt)
        krow.addStretch(1)
        lay.addLayout(krow)
        self.out = OutputBox()
        self.out.setFont(QFont("Monospace", 9))
        self.out.setMinimumHeight(90)
        lay.addWidget(self.out, 2)
        self._alg_changed(self.alg.currentText())

    def _alg_changed(self, alg):
        from .i18n import set_textT
        if alg.startswith("HS"):
            set_textT(self.gen, "Generate secret | ولّد سر")
            self.gen.setEnabled(True)
            self.gen.setToolTip(T("Random 256-bit secret | سر عشوائي 256 بت"))
        else:
            set_textT(self.gen, "Generate key pair | توليد مفتاح")
            self.gen.setEnabled(True)
            self.gen.setToolTip("")

    def _set_claim(self, name, delta):
        try:
            p = json.loads(self.claims.toPlainText() or "{}")
        except Exception as e:
            self.status.setText(T("claims JSON error | خطأ في الجيسون: ") + str(e)[:100])
            return
        p[name] = int(time.time()) + delta
        self.claims.setPlainText(json.dumps(p, ensure_ascii=False, indent=2))

    def decode(self):
        t = self.token.toPlainText().strip()
        if not need(self, t, "Paste a token first. | الصق Token أولًا."):
            return
        try:
            header, payload, _sig, _si = jwtlib.decode(t)
        except Exception as e:
            self.out.setPlainText("")
            self.status.setText(T("invalid token ✗ | توكن غلط ✗ ") + str(e)[:120])
            return
        self.alg.setCurrentText(header.get("alg", self.alg.currentText()))
        self.claims.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))
        self.out.setPlainText(json.dumps({"header": header}, ensure_ascii=False, indent=2))
        parts = []
        for _claim, text, bad in jwtlib.expiry_info(payload):
            parts.append(("⚠ " if bad else "✓ ") + text)
        self.exp_lbl.setText("  ".join(parts))
        self.status.setText(T("decoded ✓ (signature not verified yet) | تم فك الترميز ✓ (التوقيع لم يُتحقق منه بعد)"))

    def verify(self):
        t = self.token.toPlainText().strip()
        if not need(self, t, "Paste a token first. | الصق Token أولًا."):
            return
        try:
            header, payload, sig, si = jwtlib.decode(t)
        except Exception as e:
            self.status.setText(T("invalid token ✗ | توكن غلط ✗ ") + str(e)[:120])
            return
        alg = header.get("alg", "")
        if alg not in jwtlib.ALGS:
            self.status.setText(T("unknown alg | خوارزمية غير مدعومة: ") + alg)
            return
        k = self.key.toPlainText().strip()
        if not k:
            self.status.setText(T("paste the secret or public key first | الصق السر أو المفتاح العام أولًا"))
            return
        try:
            ok, err = jwtlib.verify(alg, si, sig, k)
        except Exception as e:
            ok, err = False, str(e)
        self.decode()
        self.status.setText((T("VALID signature ✓ | توقيع سليم ✓") if ok
                             else T("INVALID ✗ | غير سليم ✗ ") + err[:120]))

    def generate(self):
        alg = self.alg.currentText()
        if alg.startswith("HS"):
            self.key.setPlainText(jwtlib.gen_secret())
            self.out.setPlainText("random secret generated in the Key box - use the same value to sign and verify | "
                                  "تم توليد سر عشوائي في حقل المفتاح. استخدم القيمة نفسها للتوقيع والتحقق")
            self.status.setText(T("secret generated ✓ | تم توليد السر ✓"))
            return
        if _which("openssl") is None:
            self.status.setText(T("openssl was not found on this machine; the Z Code package depends on it, "
                                "reinstall Z Code | openssl غير موجود، وحزمة Z Code تعتمد عليه. أعد تثبيت Z Code"))
            return
        self.status.setText(T("generating… | جارٍ التوليد…"))
        self.gen.setEnabled(False)
        self._gen_thread = _GenKeyThread(alg, self)
        self._gen_thread.done.connect(self._gen_done)
        self._gen_thread.finished.connect(self._gen_thread.deleteLater)
        self._gen_thread.start()

    def _gen_done(self, alg, priv, pub):
        self.gen.setEnabled(True)
        if not priv:
            self.status.setText(T("key generation failed | فشل توليد المفتاح: ") + pub[:150])
            return
        self.key.setPlainText(priv if self.show_pub.isChecked() else pub)
        self.out.setPlainText("PRIVATE KEY (sign with this, keep it secret) | المفتاح الخاص (للتوقيع، احتفظ به سرًا):\n" + priv +
                              "\nPUBLIC KEY (share / verify with this) | المفتاح العام (للتحقق والمشاركة):\n" + pub)
        self.status.setText(
            T("generated ✓ private key in the key box, public key below - save them yourself, Z Code keeps nothing | "
            "تم توليد المفتاحين ✓ الخاص في حقل المفتاح والعام بالأسفل. احفظهما بنفسك. لا يحفظ Z Code شيئًا."))

    def copy_token(self):
        from PyQt5.QtWidgets import QApplication
        t = self.token.toPlainText().strip()
        if not t:
            self.status.setText(T("no token yet: press Sign first | لا يوجد Token بعد: انقر زر توقيع أولًا"))
            return
        QApplication.clipboard().setText(t)
        self.status.setText(T("token copied ✓ | تم نسخ Token ✓"))

    def sign(self):
        alg = self.alg.currentText()
        k = self.key.toPlainText().strip()
        if not k:
            self.status.setText(T("type a secret or paste a private key first | اكتب سرًّا أو الصق مفتاحًا خاصًا أولًا"))
            return
        try:
            payload = json.loads(self.claims.toPlainText() or "{}")
        except Exception as e:
            self.status.setText(T("claims JSON error | خطأ في الجيسون: ") + str(e)[:100])
            return
        try:
            tok = jwtlib.encode_and_sign(alg, payload, k)
        except Exception as e:
            self.status.setText(T("sign failed | فشل التوقيع: ") + str(e)[:150])
            return
        self.token.setPlainText(tok)
        self.out.setPlainText("JWT:\n" + tok)
        self.status.setText(T("signed ✓ the token is in the Token box (and below) | تم التوقيع ✓ ستجد Token في خانته (وبالأسفل)"))
        for _c, text, bad in jwtlib.expiry_info(payload):
            self.exp_lbl.setText(("⚠ " if bad else "✓ ") + text)
            break


class SshKeysTab(CmdRunner):
    """List, generate and inspect SSH keys. Passphrases go to ssh-keygen over
    stdin only and are cleared right after - never written anywhere."""

    term_command = pyqtSignal(str)  # wired by mainwindow to run in the terminal

    def __init__(self):
        super().__init__()
        self.ssh_dir = os.path.expanduser("~/.ssh")
        lay = QVBoxLayout(self)
        note = QLabel(
            "Generate and manage SSH keys with ssh-keygen. Passphrases are passed to ssh-keygen directly "
            "and never stored. ssh-add / ssh-copy-id run in the terminal so the password prompt stays there. | "
            "ولّد وأدِر مفاتيح SSH بأداة ssh-keygen. تُمرَّر عبارة المرور إلى ssh-keygen مباشرة ولا تُخزَّن أبدًا. يعمل ssh-add و ssh-copy-id في الطرفية ليُطلب منك إدخال كلمة المرور هناك."
            )
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)

        lay.addWidget(QLabel("Your keys (~/.ssh) | مفاتيحك:"))
        self.keys = QListWidget()
        self.keys.itemClicked.connect(lambda _i: self.fingerprint())
        lay.addWidget(self.keys, 1)
        krow = QHBoxLayout()
        for label, fn in (("Refresh | تحديث", self.refresh),
                          ("Fingerprint + art | البصمة", self.fingerprint),
                          ("Copy public key | انسخ العام", self.copy_pub),
                          ("Add to ssh-agent | ضيف للوكيل", self.agent_add),
                          ("Fix permissions | ظبط الصلاحيات", self.fix_perms),
                          ("Delete | حذف", self.delete_key)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            krow.addWidget(b)
        lay.addLayout(krow)

        lay.addWidget(QLabel(
            "Steps: pick type + file name, optional passphrase, press Generate; the fingerprint and public key "
            "appear in the box at the bottom. Then Copy to server. | "
            "الخطوات: اختر النوع واسم الملف وعبارة المرور (اختيارية) وانقر ولّد؛ تظهر البصمة والمفتاح العام في الصندوق بالأسفل. بعدها انسخه إلى خادم."
            ))
        lay.itemAt(lay.count() - 1).widget().setWordWrap(True)
        sep = QLabel("Generate a new key | ولّد مفتاح جديد:")
        lay.addWidget(sep)
        form = QFormLayout()
        self.k_type = QComboBox()
        self.k_type.addItems(["ed25519", "rsa", "ecdsa"])
        self.k_type.currentTextChanged.connect(self._type_changed)
        form.addRow("Type | النوع", self.k_type)
        self.k_bits = QSpinBox()
        self.k_bits.setRange(256, 8192)
        self.k_bits.setValue(4096)
        self.k_bits.setEnabled(False)
        form.addRow("Bits (rsa: 2048-8192, ecdsa: 256/384/521) | البتات", self.k_bits)
        self.k_name = QLineEdit("id_ed25519")
        form.addRow("File name | اسم الملف", self.k_name)
        self.k_comment = QLineEdit(os.environ.get("USER", "user") + "@z-code")
        form.addRow("Comment | تعليق", self.k_comment)
        self.k_pass = QLineEdit()
        self.k_pass.setEchoMode(QLineEdit.Password)
        self.k_pass.setPlaceholderText("empty = no passphrase | فاضي = من غير باسفراز")
        form.addRow("Passphrase | باسفراز", self.k_pass)
        self.k_pass2 = QLineEdit()
        self.k_pass2.setEchoMode(QLineEdit.Password)
        form.addRow("Repeat | تاني", self.k_pass2)
        lay.addLayout(form)
        grow = QHBoxLayout()
        gb = QPushButton("Generate | توليد")
        gb.setObjectName("accent")
        gb.clicked.connect(self.generate)
        grow.addWidget(gb)
        cp = QPushButton("Copy to server (ssh-copy-id) | نسخ إلى خادم")
        cp.clicked.connect(self.copy_id)
        grow.addWidget(cp)
        self.c_target = QLineEdit()
        self.c_target.setPlaceholderText("user@host -p 22 | المستخدم@المضيف")
        grow.addWidget(self.c_target, 1)
        lay.addLayout(grow)

        self.out = OutputBox()
        self.out.setFont(QFont("Monospace", 9))
        self.out.setMinimumHeight(110)
        lay.addWidget(self.out, 1)
        self.refresh()

    def _type_changed(self, t):
        self.k_bits.setEnabled(t != "ed25519")
        if t == "rsa":
            self.k_bits.setRange(2048, 8192)
            self.k_bits.setValue(4096)
        elif t == "ecdsa":
            self.k_bits.setRange(0, 8192)
            self.k_bits.setValue(256)
        self.k_name.setText("id_" + t)

    def refresh(self):
        self.keys.clear()
        if not os.path.isdir(self.ssh_dir):
            return
        for f in sorted(os.listdir(self.ssh_dir)):
            full = os.path.join(self.ssh_dir, f)
            if f.endswith(".pub"):
                continue
            if os.path.isfile(full) and os.path.isfile(full + ".pub"):
                self.keys.addItem(f)

    def _sel(self):
        it = self.keys.currentItem()
        return os.path.join(self.ssh_dir, it.text()) if it else None

    def fingerprint(self):
        path = self._sel()
        if not path:
            self.out.setPlainText(T("pick a key first | اختر مفتاحًا أولًا"))
            return
        self.run(["ssh-keygen", "-lf", path + ".pub"],
                 on_done=lambda o, c: self.run(
                     ["ssh-keygen", "-lvf", path + ".pub"],
                     on_done=lambda o2, c2: self.out.setPlainText(o + "\n" + o2)))

    def copy_pub(self):
        path = self._sel()
        if not path:
            return
        try:
            pub = open(path + ".pub").read().strip()
        except OSError as e:
            self.out.setPlainText(str(e))
            return
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(pub)
        self.out.setPlainText("public key copied to clipboard | تم نسخ المفتاح العام ✓\n\n" + pub)

    def agent_add(self):
        path = self._sel()
        if path:
            self.term_command.emit("ssh-add " + path)

    def copy_id(self):
        path = self._sel()
        target = self.c_target.text().strip()
        if path and target:
            cmd = "ssh-copy-id -i %s.pub %s" % (path, target)
            self.term_command.emit(cmd)
        else:
            self.out.setPlainText(T("pick a key and type user@host first | اختر مفتاحًا واكتب المستخدم@المضيف"))

    def fix_perms(self):
        path = self._sel()
        if not path:
            return
        os.chmod(path, 0o600)
        if os.path.isfile(path + ".pub"):
            os.chmod(path + ".pub", 0o644)
        self.out.setPlainText(T("permissions fixed: 600 private, 644 public ✓ | تم ضبط الصلاحيات ✓"))

    def delete_key(self):
        path = self._sel()
        if not path:
            return
        r = confirm.ask(
            self, "Delete key | امسح المفتاح",
            "This runs: rm %s %s.pub - there is no undo | سينفّذ حذفًا نهائيًا: %s" % (path, path, path))
        if r:
            for p in (path, path + ".pub"):
                if os.path.isfile(p):
                    os.unlink(p)
            self.refresh()
            self.out.setPlainText(T("deleted | تم الحذف"))

    def generate(self):
        name = self.k_name.text().strip()
        if not name:
            self.out.setPlainText(T("type a file name first (e.g. id_ed25519) | اكتب اسم ملف أولًا (مثلًا id_ed25519)"))
            return
        if "/" in name or name.startswith("."):
            self.out.setPlainText(T("file name only, no folders | اسم الملف فقط دون مسار"))
            return
        if shutil.which("ssh-keygen") is None:
            self.out.setPlainText("ssh-keygen not found; the Z Code package depends on openssh-client, reinstall Z Code | "
                                  "ssh-keygen غير موجود. أعد تثبيت Z Code")
            return
        os.makedirs(self.ssh_dir, mode=0o700, exist_ok=True)
        path = os.path.join(self.ssh_dir, name)
        if os.path.exists(path):
            r = confirm.ask(
                self, "Overwrite? | استبدال؟",
                "%s exists - this runs ssh-keygen with OVERWRITE, old key is lost | "
                "الملف موجود وسيُستبدل نهائيًا: %s" % (path, path))
            if not r:
                return
        p1, p2 = self.k_pass.text(), self.k_pass2.text()
        if p1 != p2:
            self.out.setPlainText(T("passphrases do not match | عبارتا المرور غير متطابقتين"))
            return
        args = ["ssh-keygen", "-q", "-t", self.k_type.currentText(),
                "-f", path, "-C", self.k_comment.text().strip()]
        if not p1:
            args += ["-N", ""]
        if self.k_type.currentText() != "ed25519":
            args += ["-b", str(self.k_bits.value())]
        if os.path.exists(path):
            os.unlink(path)
            if os.path.exists(path + ".pub"):
                os.unlink(path + ".pub")
        # passphrase goes over stdin (ssh-keygen reads it when there is no tty),
        # never in argv, never stored
        stdin = (p1 + "\n" + p1 + "\n") if p1 else "\n\n"
        self.k_pass.clear()
        self.k_pass2.clear()
        def done(o, c):
            try:
                self.refresh()
            except Exception:
                pass
            if c == 0:
                os.chmod(path, 0o600)
                try:
                    pub = open(path + ".pub").read().strip()
                except OSError:
                    pub = ""
                try:
                    fp = subprocess.run(["ssh-keygen", "-lf", path + ".pub"],
                                        capture_output=True, text=True, timeout=10).stdout.strip()
                except subprocess.TimeoutExpired:
                    fp = T("(no fingerprint in 10s) | (البصمة ما وصلتش في 10 ثواني)")
                # one pair for the header and one for the footer; the field lines between
                # them are file contents, not UI text (row 253)
                self.out.setPlainText(
                    T("key generated ✓ permissions 600 ✓ | تم إنشاء المفتاح ✓ الصلاحيات 600 ✓")
                    + "\n\n"
                    + "Private: %s\nPublic: %s.pub\nFingerprint: %s\n\n" % (path, path, fp)
                    + T("Public key (paste into the server's authorized_keys or use the "
                        "Copy to server button) | المفتاح العام (الصقه في authorized_keys على السيرفر "
                        "أو استخدم زر النسخ للسيرفر):")
                    + "\n%s" % pub)
                from .savefeedback import saved
                saved(self, path, what=T("key created | تم إنشاء المفتاح"))
            else:
                self.out.setPlainText(T("ssh-keygen failed | فشل ssh-keygen: ") + o)
        self.out.setPlainText(T("generating… | جارٍ التوليد…"))
        self.run(args, input_text=stdin, on_done=done, no_tty=True)
        # never leave "generating…" on screen: a stuck ssh-keygen is killed after 60 s
        proc = self.proc
        def _watchdog(pr=proc):
            try:
                if pr is not None and pr.state() != QProcess.NotRunning:
                    pr.kill()
                    self.out.setPlainText("ssh-keygen did not finish in 60 s and was stopped | "
                                          "ssh-keygen ماخلصش في 60 ثانية واتوقف")
            except RuntimeError:
                pass
        QTimer.singleShot(60000, _watchdog)


class CertInspector(CmdRunner):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        note = QLabel(
            "Inspect TLS certificates: fetch from a live server with openssl, or open a .crt/.pem file. "
            "Expiry is highlighted. | "
            "افحص شهادات TLS: احضرها من خادم حي عبر openssl أو افتح ملفًا. يُظلَّل تاريخ الانتهاء.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        self.host = QLineEdit()
        self.host.setPlaceholderText("example.com | مثال: example.com")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(443)
        fetch = QPushButton("Fetch & inspect | جلب وفحص")
        fetch.setObjectName("accent")
        fetch.clicked.connect(self.fetch_cert)
        op = QPushButton("Open file | افتح ملف")
        op.clicked.connect(self.open_file)
        row.addWidget(self.host, 1)
        row.addWidget(self.port)
        row.addWidget(fetch)
        row.addWidget(op)
        lay.addLayout(row)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        self.out = OutputBox()
        self.out.setFont(QFont("Monospace", 9))
        lay.addWidget(self.out, 1)

    def fetch_cert(self):
        host = self.host.text().strip()
        if not host:
            return
        port = str(self.port.value())
        self.summary.setText(T("connecting… | جارٍ الاتصال…"))
        def got_pem(out, code):
            cert = ""
            start = out.find("-----BEGIN CERTIFICATE-----")
            end = out.find("-----END CERTIFICATE-----")
            if start >= 0 and end > start:
                cert = out[start:end + len("-----END CERTIFICATE-----")] + "\n"
            if not cert:
                self.summary.setText(T("no certificate returned | لم تُرجَع أي شهادة"))
                self.out.setPlainText(out)
                return
            self._show_pem(cert.encode())
        self.run(["openssl", "s_client", "-connect", host + ":" + port,
                  "-servername", host], input_text="\n", on_done=got_pem, replace=True)

    def open_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Certificate file", os.path.expanduser("~"),
                                           "Certificates (*.crt *.pem *.cer *.der);;All (*)")
        if not f:
            return
        try:
            data = open(f, "rb").read()
        except OSError as e:
            self.summary.setText(str(e))
            return
        if b"-----BEGIN" not in data:  # probably DER
            self.run(["openssl", "x509", "-inform", "DER", "-in", f, "-noout", "-text"],
                     on_done=self._show_text, replace=True)
        else:
            self._show_pem(data)

    def _show_pem(self, pem_bytes):
        import tempfile
        fd, path = tempfile.mkstemp(prefix="zcode-cert-", suffix=".pem")
        with os.fdopen(fd, "wb") as fh:
            fh.write(pem_bytes)
        def done(out, code, p=path):
            os.unlink(p)
            self._show_text(out, code)
        self.run(["openssl", "x509", "-in", path, "-noout", "-text", "-dates",
                  "-fingerprint", "-sha256"], on_done=done, replace=True)

    def _show_text(self, out, code):
        if code != 0:
            self.summary.setText(T("openssl could not read it | openssl تعذّرت قراءته"))
            self.out.setPlainText(out)
            return
        self.out.setPlainText(out)
        lines = {}
        for line in out.splitlines():
            ls = line.strip()
            if ls.startswith("Subject:"):
                lines["subject"] = ls[8:].strip()
            elif ls.startswith("Issuer:"):
                lines["issuer"] = ls[7:].strip()
            elif ls.startswith("notBefore="):
                lines["from"] = ls[10:]
            elif ls.startswith("notAfter="):
                lines["to"] = ls[9:]
        days = ""
        try:
            import datetime
            na = lines.get("to", "")
            dt = datetime.datetime.strptime(na, "%b %d %H:%M:%S %Y %Z")
            left = (dt - datetime.datetime.utcnow()).days
            days = ("⚠ EXPIRES IN %d DAYS" % left) if left < 30 else ("✓ %d days left" % left)
        except Exception:
            pass
        set_textT(self.summary, "Subject: %s\nIssuer: %s\nValid: %s → %s  %s | الموضوع: %s\nالمُصدر: %s\nصالح: %s → %s  %s" % (
            lines.get("subject", "?"), lines.get("issuer", "?"),
            lines.get("from", "?"), lines.get("to", "?"), days,
            lines.get("subject", "?"), lines.get("issuer", "?"),
            lines.get("from", "?"), lines.get("to", "?"), days))


class CryptoPanel(QWidget):
    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.jwt = JwtStudio()
        self.ssh = SshKeysTab()
        self.certs = CertInspector()
        self.tabs.addTab(self.jwt, "JWT")
        self.tabs.addTab(self.ssh, T("SSH Keys | مفاتيح"))
        self.tabs.addTab(self.certs, T("Certificates | شهادات"))
        from .certpanel import CertbotPage, OpenSSLPage, WireGuardPage
        self.certbot = CertbotPage()
        self.openssl = OpenSSLPage()
        self.wireguard = WireGuardPage(run_in_terminal)
        self.tabs.addTab(self.certbot, "Certbot")
        self.tabs.addTab(self.openssl, "OpenSSL")
        self.tabs.addTab(self.wireguard, "WireGuard")
