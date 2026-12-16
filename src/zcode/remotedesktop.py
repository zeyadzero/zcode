"""Remote Desktop / VNC launcher.

A launcher and profile manager over the REAL clients (FreeRDP xfreerdp/xfreerdp3,
rdesktop, Remmina, TigerVNC vncviewer, KRDC).  The remote screen is drawn by
the external client in its own window; Z Code does not implement RDP or VNC.

Profiles (host, port, user, domain, resolution, security, clipboard, shared
folders, client) are saved as JSON.  Passwords are NEVER saved: they are asked
per session, kept in memory only, and handed to the client over stdin (FreeRDP
"/args-from:stdin", rdesktop "-p -"), never on a command line.  Remmina and the
VNC viewers ask for their own password in their own window.
"""
import json
import os
import shutil
import time

from PyQt5.QtCore import Qt, QProcess, QTimer, QProcessEnvironment, QSize
from PyQt5.QtNetwork import QTcpSocket
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QCheckBox, QSpinBox,
                             QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem,
                             QSplitter, QMessageBox, QInputDialog, QFileDialog,
                             QPlainTextEdit, QHeaderView, QFrame)

from .i18n import T, set_textT
from .hint import need, say
from . import confirm

RDP_CLIENTS = ("xfreerdp3", "xfreerdp", "rdesktop", "remmina")
VNC_CLIENTS = ("vncviewer", "xtigervncviewer", "remmina", "krdc")
INSTALL_HINT = ("Install one: sudo apt install freerdp2-x11, remmina, rdesktop or tigervnc-viewer. | "
                "ثبّت أحدها بالأمر: sudo apt install freerdp2-x11 أو remmina أو rdesktop أو tigervnc-viewer.")
RESOLUTIONS = ["Client default | افتراضي", "Fullscreen | ملء الشاشة",
               "Dynamic (resizable) | متغير", "1280x720", "1366x768", "1600x900",
               "1920x1080", "2560x1440"]
SECURITY = ["Auto | تلقائي", "NLA", "TLS", "RDP"]
DEFAULT_PORT = {"rdp": 3389, "vnc": 5900}


def config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "zcode", "remote_profiles.json")


def new_profile(**kw):
    p = {"name": "", "protocol": "rdp", "host": "", "port": 3389, "user": "",
         "domain": "", "resolution": "client", "security": "auto",
         "clipboard": True, "ignore_cert": False, "drives": [], "client": "auto"}
    p.update(kw)
    return p


def sanitize(p):
    """Profiles never carry secrets, whatever the caller passed in."""
    q = new_profile()
    q.update({k: v for k, v in p.items() if k in q})
    return q


def load_profiles(path=None):
    try:
        with open(path or config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return [sanitize(x) for x in data if isinstance(x, dict)]
    except (OSError, ValueError):
        return []


def save_profiles(profiles, path=None):
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump([sanitize(p) for p in profiles], f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def detect_clients(which=shutil.which):
    return {c: which(c) for c in dict.fromkeys(RDP_CLIENTS + VNC_CLIENTS)}


def pick_client(protocol, wanted, found):
    order = RDP_CLIENTS if protocol == "rdp" else VNC_CLIENTS
    if wanted and wanted != "auto":
        return wanted if wanted in order and found.get(wanted) else None
    for c in order:
        if found.get(c):
            return c
    return None


def _size(res):
    r = (res or "client").lower()
    if "x" in r and r.replace("x", "").isdigit():
        return r
    return None


def needs_password(client):
    """True when Z Code must collect and pipe a password (otherwise the client asks)."""
    return client in ("xfreerdp3", "xfreerdp", "rdesktop")


def build_command(p, client, found=None):
    """-> (exe_name, args, stdin_prefix_kind).  No password is ever in args;
    the caller sends it via stdin for clients that need_password()."""
    host, port = p["host"].strip(), int(p.get("port") or DEFAULT_PORT[p["protocol"]])
    user, dom = p.get("user", "").strip(), p.get("domain", "").strip()
    res = p.get("resolution", "client")
    if p["protocol"] == "rdp":
        if client in ("xfreerdp3", "xfreerdp"):
            a = ["/v:%s:%d" % (host, port)]
            if user:
                a.append("/u:" + user)
            if dom:
                a.append("/d:" + dom)
            if res == "fullscreen":
                a.append("/f")
            elif res == "dynamic":
                a += ["/dynamic-resolution", "/smart-sizing"]
            elif _size(res):
                a.append("/size:" + _size(res))
            a.append("+clipboard" if p.get("clipboard", True) else "-clipboard")
            for d in p.get("drives", []):
                a.append("/drive:%s,%s" % (os.path.basename(d.rstrip("/")) or "share", d))
            sec = p.get("security", "auto")
            if sec in ("nla", "tls", "rdp"):
                a.append("/sec:" + sec)
            if p.get("ignore_cert"):
                a.append("/cert:ignore")
            return client, ["/args-from:stdin"] + a, "freerdp"
        if client == "rdesktop":
            a = []
            if user:
                a += ["-u", user]
            if dom:
                a += ["-d", dom]
            if res == "fullscreen":
                a.append("-f")
            elif _size(res):
                a += ["-g", _size(res)]
            if p.get("clipboard", True):
                a += ["-r", "clipboard:PRIMARYCLIPBOARD"]
            for d in p.get("drives", []):
                a += ["-r", "disk:%s=%s" % (os.path.basename(d.rstrip("/")) or "share", d)]
            a += ["-p", "-", "%s:%d" % (host, port)]
            return client, a, "line"
        if client == "remmina":
            who = (user + "@") if user else ""
            return client, ["-c", "rdp://%s%s:%d" % (who, host, port)], None
    else:
        if client in ("vncviewer", "xtigervncviewer"):
            a = []
            if res == "fullscreen":
                a.append("-FullScreen")
            a.append("%s::%d" % (host, port))
            return client, a, None
        if client == "remmina":
            return client, ["-c", "vnc://%s:%d" % (host, port)], None
        if client == "krdc":
            return client, ["vnc://%s:%d" % (host, port)], None
    return None, [], None


def stdin_payload(kind, password):
    if kind == "freerdp":
        return "/p:%s\n" % password
    if kind == "line":
        return password + "\n"
    return ""


def validate(p):
    errs = []
    h = p.get("host", "").strip()
    if not h or any(c in h for c in " \t\n/\\'\"`$;|&<>"):
        errs.append("Host is empty or has invalid characters. | المضيف فارغ أو به رموز غير صحيحة.")
    try:
        if not 1 <= int(p.get("port", 0)) <= 65535:
            raise ValueError
    except (TypeError, ValueError):
        errs.append("Port must be 1-65535. | يجب أن يكون المنفذ رقمًا بين 1 و 65535.")
    for k in ("user", "domain"):
        if any(c in p.get(k, "") for c in "\n\r\0"):
            errs.append("%s has invalid characters. | %s يحتوي على رموز غير صحيحة." % (k, k))
    return errs



class _ElidedLabel(QLabel):
    """One line, cut with an ellipsis when the card is too narrow.

    A wrapped host:port reads as two machines' worth of text; the card keeps it on
    one line and elides the tail instead."""

    def __init__(self, text="", parent=None):
        super().__init__("", parent)
        self._full = text
        self.setWordWrap(False)
        self.setText(text)

    def setText(self, text):
        self._full = text or ""
        self._apply()

    def _apply(self):
        fm = self.fontMetrics()
        super().setText(fm.elidedText(self._full, Qt.ElideRight, max(40, self.width())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._apply()


class _DeviceCard(QFrame):
    """One saved machine as a card: name, host, user, state and its own Connect button.

    Same language as the Hub tiles - a bordered block you act on directly, instead of
    a list row you have to select and then reach for a button somewhere else.
    """

    def __init__(self, profile, state, on_connect, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.setFrameShape(QFrame.StyledPanel)
        self.setObjectName("devcard")
        self.setMinimumWidth(250)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.name = QLabel(profile.get("name") or profile.get("host") or "")
        f = self.name.font()
        f.setBold(True)
        self.name.setFont(f)
        col.addWidget(self.name)
        target = "%s · %s:%s" % (str(profile.get("protocol", "")).upper(),
                                 profile.get("host", ""), profile.get("port", ""))
        self.target = _ElidedLabel(target)
        self.target.setObjectName("hint")   # one line: host:port elides, never wraps
        col.addWidget(self.target)
        user = profile.get("user") or "—"
        self.who = _ElidedLabel()
        set_textT(self.who, "user: %s | المستخدم: %s" % (user, user))
        self.who.setObjectName("hint")
        col.addWidget(self.who)
        lay.addLayout(col, 1)
        right = QVBoxLayout()
        right.setSpacing(4)
        self.state = QLabel()
        self.state.setObjectName("hint")
        self.state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        right.addWidget(self.state)
        self.btn = QPushButton()
        set_textT(self.btn, "Connect | اتصال")
        self.btn.clicked.connect(on_connect)
        right.addWidget(self.btn)
        lay.addLayout(right)
        self.set_state(state)

    def set_state(self, state):
        set_textT(self.state, state)


class RemotePanel(QWidget):
    def __init__(self, parent=None, cfg_path=None, ask_password=None, which=shutil.which):
        super().__init__(parent)
        self._cfg = cfg_path
        self._which = which
        self._ask_password = ask_password or self._prompt_password
        self.profiles = load_profiles(self._cfg)
        self.sessions = []          # dicts: proc, name, client, started
        self._build()
        self._refresh_clients()
        self._reload_list()

    # ---------------- UI ----------------
    def _build(self):
        lay = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setObjectName("hint")
        # the install button shares the status row: this panel's split fills the window,
        # so a row of its own would land under the bottom edge (row 71)
        status_row = QHBoxLayout()
        status_row.addWidget(self.status, 1)
        from .cliwidgets import install_button
        self.install_btn = install_button("sudo apt install freerdp2-x11", self)
        self.install_btn.setVisible(False)
        status_row.addWidget(self.install_btn)
        lay.addLayout(status_row)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(QLabel("Saved connections | الاتصالات المحفوظة"))
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._load_form)
        self.list.setSpacing(4)
        self.list.setUniformItemSizes(True)
        ll.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.btn_new = QPushButton("New | جديد")
        self.btn_new.clicked.connect(self._new)
        self.btn_del = QPushButton("Delete | حذف")
        self.btn_del.clicked.connect(self._delete)
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_del)
        ll.addLayout(row)
        split.addWidget(left)
        split.setSizes([330, 800])   # cards need room for host:port and the button
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        self.f_name = QLineEdit()
        self.f_proto = QComboBox()
        self.f_proto.addItems(["RDP", "VNC"])
        self.f_proto.currentIndexChanged.connect(self._proto_changed)
        self.f_host = QLineEdit()
        self.f_port = QSpinBox()
        self.f_port.setRange(1, 65535)
        self.f_port.setValue(3389)
        self.f_user = QLineEdit()
        self.f_domain = QLineEdit()
        self.f_res = QComboBox()
        self.f_res.addItems(RESOLUTIONS)
        self.f_sec = QComboBox()
        self.f_sec.addItems(SECURITY)
        self.f_client = QComboBox()
        self.f_clip = QCheckBox("Share clipboard | مشاركة الحافظة")
        self.f_clip.setChecked(True)
        self.f_cert = QCheckBox("Ignore certificate errors (unsafe) | تجاهل أخطاء الشهادة (غير آمن)")
        form.addRow("Name | الاسم", self.f_name)
        form.addRow("Protocol | البروتوكول", self.f_proto)
        form.addRow("Host | المضيف", self.f_host)
        form.addRow("Port | المنفذ", self.f_port)
        form.addRow("User | المستخدم", self.f_user)
        form.addRow("Domain | الدومين", self.f_domain)
        form.addRow("Screen | الشاشة", self.f_res)
        form.addRow("Security | الأمان", self.f_sec)
        form.addRow("Client | عميل", self.f_client)
        form.addRow("", self.f_clip)
        form.addRow("", self.f_cert)
        rl.addLayout(form)
        rl.addWidget(QLabel("Shared folders (RDP) | مجلدات مشاركة"))
        self.f_drives = QListWidget()
        self.f_drives.setMaximumHeight(70)
        rl.addWidget(self.f_drives)
        dr = QHBoxLayout()
        self.btn_adddrv = QPushButton("Add folder | إضافة مجلد")
        self.btn_adddrv.clicked.connect(self._add_drive)
        self.btn_rmdrv = QPushButton("Remove | إزالة")
        self.btn_rmdrv.clicked.connect(self._rm_drive)
        dr.addWidget(self.btn_adddrv)
        dr.addWidget(self.btn_rmdrv)
        dr.addStretch(1)
        rl.addLayout(dr)
        self.preview = QLabel()
        self.preview.setObjectName("hint")
        self.preview.setWordWrap(True)
        self.preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rl.addWidget(self.preview)
        br = QHBoxLayout()
        self.btn_save = QPushButton("Save | حفظ")
        self.btn_save.clicked.connect(self._save)
        self.btn_test = QPushButton("Test reachability | اختبار الاتصال")
        self.btn_test.clicked.connect(self._test)
        self.btn_connect = QPushButton("Connect | اتصال")
        self.btn_connect.clicked.connect(self.connect_current)
        for b in (self.btn_save, self.btn_test, self.btn_connect):
            br.addWidget(b)
        rl.addLayout(br)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Session | الجلسة", "Client | عميل", "PID | المعرّف", "Started | وقت البدء"])
        self.tree.setRootIsDecorated(False)
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tree.setMaximumHeight(110)
        rl.addWidget(self.tree)
        self.btn_disc = QPushButton("Disconnect selected | فصل")
        self.btn_disc.clicked.connect(self.disconnect_selected)
        rl.addWidget(self.btn_disc)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        rl.addWidget(self.log, 1)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        for w in (self.f_name, self.f_host, self.f_user, self.f_domain):
            w.textChanged.connect(self._update_preview)
        for w in (self.f_res, self.f_sec, self.f_client, self.f_proto):
            w.currentIndexChanged.connect(self._update_preview)
        self.f_port.valueChanged.connect(self._update_preview)
        self.f_clip.toggled.connect(self._update_preview)
        self.f_cert.toggled.connect(self._update_preview)

    def _say(self, text):
        self.log.appendPlainText(T(text))

    # ---------------- clients ----------------
    def _refresh_clients(self):
        self.found = detect_clients(self._which)
        have = [c for c, p in self.found.items() if p]
        if have:
            names = ", ".join(have)
            set_textT(self.status, "Installed clients: %s (the remote screen opens in the client's own window) | "
                      "البرامج المثبّتة: %s (الشاشة البعيدة تفتح في نافذة البرنامج نفسه)" % (names, names))
        else:
            set_textT(self.status, "No RDP/VNC client found. " + INSTALL_HINT)
        self.install_btn.setVisible(not have)
        self._fill_clients()
        self._sync_states()

    def _fill_clients(self):
        proto = "rdp" if self.f_proto.currentIndex() == 0 else "vnc"
        cur = self.f_client.currentText()
        self.f_client.blockSignals(True)
        self.f_client.clear()
        self.f_client.addItem("auto")
        for c in (RDP_CLIENTS if proto == "rdp" else VNC_CLIENTS):
            self.f_client.addItem(c if self.found.get(c) else c + T(" (غير مثبّت) | (not installed)"))
        i = self.f_client.findText(cur)
        self.f_client.setCurrentIndex(max(0, i))
        self.f_client.blockSignals(False)

    def _proto_changed(self):
        proto = "rdp" if self.f_proto.currentIndex() == 0 else "vnc"
        if self.f_port.value() in DEFAULT_PORT.values():
            self.f_port.setValue(DEFAULT_PORT[proto])
        self._fill_clients()
        rdp = proto == "rdp"
        for w in (self.f_user, self.f_domain, self.f_sec, self.f_cert, self.f_drives,
                  self.btn_adddrv, self.btn_rmdrv):
            w.setEnabled(rdp)

    # ---------------- profiles ----------------
    def _res_key(self, text):
        t = text.split(" | ")[0]
        return {"Client default": "client", "Fullscreen": "fullscreen",
                "Dynamic (resizable)": "dynamic"}.get(t, t)

    def _res_text(self, key):
        for i in range(self.f_res.count()):
            if self._res_key(self.f_res.itemText(i)) == key:
                return i
        return 0

    def form_profile(self):
        client = self.f_client.currentText().split(" ")[0]
        return new_profile(
            name=self.f_name.text().strip(), protocol="rdp" if self.f_proto.currentIndex() == 0 else "vnc",
            host=self.f_host.text().strip(), port=self.f_port.value(), user=self.f_user.text().strip(),
            domain=self.f_domain.text().strip(), resolution=self._res_key(self.f_res.currentText()),
            security=self.f_sec.currentText().split(" | ")[0].lower().replace("auto", "auto"),
            clipboard=self.f_clip.isChecked(), ignore_cert=self.f_cert.isChecked(),
            drives=[self.f_drives.item(i).text() for i in range(self.f_drives.count())],
            client=client)

    def _load_form(self, row):
        if not 0 <= row < len(self.profiles):
            return
        p = self.profiles[row]
        self.f_name.setText(p["name"])
        self.f_proto.setCurrentIndex(0 if p["protocol"] == "rdp" else 1)
        self.f_host.setText(p["host"])
        self.f_port.setValue(int(p["port"]))
        self.f_user.setText(p["user"])
        self.f_domain.setText(p["domain"])
        self.f_res.setCurrentIndex(self._res_text(p["resolution"]))
        self.f_sec.setCurrentIndex(max(0, [s.split(" | ")[0].lower() for s in SECURITY].index(p["security"])
                                       if p["security"] in [s.split(" | ")[0].lower() for s in SECURITY] else 0))
        self.f_clip.setChecked(bool(p["clipboard"]))
        self.f_cert.setChecked(bool(p["ignore_cert"]))
        self.f_drives.clear()
        for d in p["drives"]:
            self.f_drives.addItem(d)
        self._fill_clients()
        i = self.f_client.findText(p["client"])
        self.f_client.setCurrentIndex(max(0, i))
        self._update_preview()

    def _device_state(self, p, running):
        """What the card says about this machine right now, in words."""
        if (p.get("name") or p.get("host")) in running:
            return "running | يعمل"
        clients = RDP_CLIENTS if p.get("protocol") == "rdp" else VNC_CLIENTS
        if not any(self.found.get(c) for c in clients):
            return "no client installed | لا يوجد برنامج مثبّت"
        return "ready | جاهز"

    def _sync_states(self):
        running = {s.get("name") for s in self.sessions}
        for card, p in getattr(self, "_cards", []):
            card.set_state(self._device_state(p, running))

    def _connect_row(self, row):
        self.list.setCurrentRow(row)
        self.connect_current()

    def _reload_list(self, select=None):
        self.list.blockSignals(True)
        self.list.clear()
        self._cards = []
        running = {s.get("name") for s in self.sessions}
        for p in self.profiles:
            it = QListWidgetItem()
            it.setSizeHint(QSize(0, 84))
            self.list.addItem(it)
            row = self.list.count() - 1
            card = _DeviceCard(p, self._device_state(p, running),
                               lambda _=False, r=row: self._connect_row(r))
            self.list.setItemWidget(it, card)
            self._cards.append((card, p))
        self.list.blockSignals(False)
        if self.profiles:
            self.list.setCurrentRow(select if select is not None else 0)
            self._load_form(self.list.currentRow())
        self._update_preview()

    def _new(self):
        self.list.blockSignals(True)
        self.list.clearSelection()
        self.list.setCurrentRow(-1)
        self.list.blockSignals(False)
        for w in (self.f_name, self.f_host, self.f_user, self.f_domain):
            w.clear()
        self.f_drives.clear()
        self.f_proto.setCurrentIndex(0)
        self.f_port.setValue(3389)
        self.f_host.setFocus()

    def _save(self):
        p = self.form_profile()
        errs = validate(p)
        if errs:
            self._say(errs[0])
            return False
        if not p["name"]:
            p["name"] = p["host"]
        row = self.list.currentRow()
        same = [i for i, q in enumerate(self.profiles) if q["name"] == p["name"]]
        if same:
            row = same[0]
            self.profiles[row] = p
        else:
            self.profiles.append(p)
            row = len(self.profiles) - 1
        save_profiles(self.profiles, self._cfg)
        self._reload_list(row)
        self._say("Saved. Passwords are never saved. | تم الحفظ. كلمات المرور لا تُحفظ.")
        return True

    def _delete(self):
        row = self.list.currentRow()
        if not need(self, 0 <= row < len(self.profiles),
                    "Pick a saved connection to delete. | اختر اتصالًا محفوظًا لحذفه."):
            return
        if not confirm.ask(self, "Z Code", "Delete this saved connection? | حذف هذا الاتصال؟"):
            return
        del self.profiles[row]
        save_profiles(self.profiles, self._cfg)
        self._reload_list(min(row, len(self.profiles) - 1) if self.profiles else None)

    def _add_drive(self):
        d = QFileDialog.getExistingDirectory(self, "Share a folder | شارك مجلد")
        if d:
            self.f_drives.addItem(d)
            self._update_preview()

    def _rm_drive(self):
        if not need(self, self.f_drives.selectedItems(),
                    "Pick a drive in the list first. | اختر قرصًا من القائمة أولًا."):
            return
        for it in self.f_drives.selectedItems():
            self.f_drives.takeItem(self.f_drives.row(it))
        self._update_preview()

    # ---------------- run ----------------
    def command_for(self, p):
        client = pick_client(p["protocol"], p.get("client", "auto"), self.found)
        if client is None:
            return None, [], None
        return build_command(p, client, self.found)

    def _update_preview(self, *_):
        p = self.form_profile()
        if not p["host"]:
            self.preview.setText("")
            return
        exe, args, kind = self.command_for(p)
        if exe is None:
            self.preview.setText("")
            return
        cmd = exe + " " + " ".join(args)
        if kind:
            set_textT(self.preview, cmd + "   [password is asked at connect, sent over stdin] | " +
                      cmd + "   [كلمة المرور تُطلب وقت الاتصال وتُرسل عبر stdin]")
        else:
            self.preview.setText(cmd)

    def _prompt_password(self, who):
        pw, ok = QInputDialog.getText(self, "Z Code",
                                      T("Password for %s (not saved) | كلمة المرور لـ %s (مبيتحفظش)" % (who, who)),
                                      QLineEdit.Password)
        return pw if ok else None

    def connect_current(self):
        p = self.form_profile()
        errs = validate(p)
        if errs:
            self._say(errs[0])
            return None
        self._refresh_clients()
        client = pick_client(p["protocol"], p.get("client", "auto"), self.found)
        if client is None:
            self._say("No client found for %s. %s" % (p["protocol"].upper(), INSTALL_HINT))
            return None
        exe, args, kind = build_command(p, client, self.found)
        pw = ""
        if needs_password(client):
            who = (p["user"] + "@" if p["user"] else "") + p["host"]
            pw = self._ask_password(who)
            if pw is None:
                self._say("Cancelled. | أُلغيت العملية.")
                return None
        proc = QProcess(self)
        proc.setProgram(self.found[client])
        proc.setArguments(args)
        sess = {"proc": proc, "name": p["name"] or p["host"], "client": client,
                "started": time.strftime("%H:%M:%S")}
        proc.errorOccurred.connect(lambda e, s=sess: self._say("%s: could not start (%s). | %s: مفتحش (%s)." % (
            s["client"], e, s["client"], e)))
        proc.finished.connect(lambda code, _st, s=sess: self._ended(s, code))
        proc.readyReadStandardError.connect(lambda pr=proc: self._client_output(pr))
        proc.readyReadStandardOutput.connect(lambda pr=proc: self._client_output(pr))
        proc.start()
        if kind:
            proc.write(stdin_payload(kind, pw).encode())
        proc.closeWriteChannel()
        pw = None
        self.sessions.append(sess)
        self._refresh_sessions()
        self._say("Started %s for %s. | %s اشتغل لـ %s." % (client, sess["name"], client, sess["name"]))
        return sess

    def _client_output(self, proc):
        for data in (bytes(proc.readAllStandardError()), bytes(proc.readAllStandardOutput())):
            t = data.decode("utf-8", "replace").strip()
            if t:
                self.log.appendPlainText(t)

    def _ended(self, sess, code):
        self._say("%s for %s ended (exit %d). | %s لـ %s خلص (كود %d)." % (
            sess["client"], sess["name"], code, sess["client"], sess["name"], code))
        self.sessions = [s for s in self.sessions if s is not sess]
        self._refresh_sessions()

    def _refresh_sessions(self):
        self._sync_states()
        self.tree.clear()
        for s in self.sessions:
            it = QTreeWidgetItem([s["name"], s["client"], str(int(s["proc"].processId())), s["started"]])
            it.setData(0, Qt.UserRole, id(s))
            self.tree.addTopLevelItem(it)

    def disconnect_selected(self):
        it = self.tree.currentItem()
        if not need(self, it is not None,
                    "Pick an open session to disconnect. | اختر جلسة مفتوحة لفصلها."):
            return
        for s in self.sessions:
            if id(s) == it.data(0, Qt.UserRole):
                s["proc"].terminate()
                QTimer.singleShot(3000, lambda pr=s["proc"]: pr.kill() if pr.state() != QProcess.NotRunning else None)

    def _test(self):
        p = self.form_profile()
        errs = validate(p)
        if errs:
            self._say(errs[0])
            return
        sock = QTcpSocket(self)
        t = QTimer(self)
        t.setSingleShot(True)
        done = []

        def finish(msg):
            if done:
                return
            done.append(1)
            t.stop()
            sock.abort()
            sock.deleteLater()
            self._say(msg)
        sock.connected.connect(lambda: finish("%s:%d is reachable. | %s:%d يستجيب." % (p["host"], p["port"], p["host"], p["port"])))
        sock.errorOccurred.connect(lambda _e: finish("%s:%d is not reachable: %s | %s:%d مبيردش: %s" % (
            p["host"], p["port"], sock.errorString(), p["host"], p["port"], sock.errorString())))
        t.timeout.connect(lambda: finish("%s:%d timed out. | %s:%d انتهى الوقت." % (p["host"], p["port"], p["host"], p["port"])))
        t.start(4000)
        sock.connectToHost(p["host"], p["port"])

    def closeEvent(self, e):
        for s in self.sessions:
            s["proc"].terminate()
        super().closeEvent(e)
