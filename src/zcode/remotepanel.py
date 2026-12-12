"""Remote tab: pick SSH / Docker / Podman / Kubernetes, browse the remote
folders, open a file into the editor and save it back."""
import posixpath
import threading

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtCore import QRect
from PyQt5.QtGui import QPalette
from PyQt5.QtWidgets import QApplication, QStyle, QStyleOptionViewItem
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QStackedWidget, QStyledItemDelegate, QVBoxLayout, QWidget)

from . import remotefs
from .i18n import T, set_textT
from . import confirm
_confirm_mod = confirm   # a parameter called `confirm` shadows the module below


class _MetaDelegate(QStyledItemDelegate):
    """Size and modified date at the trailing edge of every remote row. The name is
    elided to the room that is left, so a long name never prints over the columns.
    QStyledItemDelegate.paint re-reads the item text from the model, which is why this
    paints the row itself instead of handing a shortened text to the base class."""

    def paint(self, p, opt, idx):
        o = QStyleOptionViewItem(opt)
        self.initStyleOption(o, idx)
        style = (o.widget.style() if o.widget is not None else QApplication.style())
        style.drawPrimitive(QStyle.PE_PanelItemViewItem, o, p, o.widget)
        size = idx.data(Qt.UserRole + 3) or ""
        when = idx.data(Qt.UserRole + 4) or ""
        meta = "  ".join(x for x in (size, when) if x)
        r = QRect(o.rect)
        x = r.left() + 4
        icon = idx.data(Qt.DecorationRole)
        if icon is not None:
            sz = o.decorationSize
            if sz.isValid() and sz.width() > 0:
                icon.paint(p, QRect(x, r.center().y() - sz.height() // 2, sz.width(), sz.height()))
                x += sz.width() + 6
        meta_w = (o.fontMetrics.width(meta) + 14) if meta else 0
        room = max(10, r.right() - x - meta_w - 4)
        p.save()
        sel = bool(o.state & QStyle.State_Selected)
        p.setPen(o.palette.color(QPalette.HighlightedText if sel else QPalette.Text))
        p.drawText(QRect(x, r.top(), room, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   o.fontMetrics.elidedText(o.text, Qt.ElideMiddle, room))
        if meta:
            p.setPen(o.palette.color(QPalette.Disabled, QPalette.Text))
            p.drawText(QRect(r.right() - meta_w, r.top(), meta_w - 6, r.height()),
                       Qt.AlignRight | Qt.AlignVCenter, meta)
        p.restore()


class WorkspacePanel(QWidget):
    open_remote = pyqtSignal(object, str, str)     # Target, path, content
    _done = pyqtSignal(object, object)             # callback, result-or-exception

    def __init__(self):
        super().__init__()
        self.target = None
        self.cwd = "/"
        self.run_in_terminal = None
        self._done.connect(lambda cb, res: cb(res))
        lay = QVBoxLayout(self)
        hint = QLabel("Work on files inside a server, a container or a pod as if they were local: "
                      "pick the kind, connect, double-click a file to edit it, Ctrl+S saves it back. "
                      "Uses your own ssh / docker / podman / kubectl; passwords are never stored. | "
                      "اعمل على ملفات داخل خادم أو حاوية أو Pod كأنها على جهازك: اختر النوع ثم اتصل. انقر مرتين على ملف لفتحه للتعديل، و Ctrl+S يحفظه في مكانه. يستخدم ssh و docker و podman و kubectl الموجودة لديك، ولا تُخزَّن أي كلمة مرور."
                      )
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)

        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItem("SSH server | خادم SSH", "ssh")
        self.kind.addItem("Docker container | كونتينر Docker", "docker")
        self.kind.addItem("Podman container | كونتينر Podman", "podman")
        self.kind.addItem("Kubernetes pod | Pod كوبرنيتس", "k8s")
        self.kind.currentIndexChanged.connect(self._kind_changed)
        row.addWidget(self.kind)
        self.stack = QStackedWidget()
        row.addWidget(self.stack, 1)
        lay.addLayout(row)

        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # ssh
        self.user = QLineEdit(); self.user.setPlaceholderText("user | المستخدم")
        self.host = QLineEdit(); self.host.setPlaceholderText("host | المضيف")
        self.port = QLineEdit(); self.port.setPlaceholderText("22"); self.port.setMaximumWidth(60)
        self.key = QLineEdit(); self.key.setPlaceholderText("~/.ssh/id_ed25519")
        for x in (self.user, self.host, self.port, self.key):
            r.addWidget(x)
        self._password = ""  # memory only; set via the Password button, never saved
        self.pw_btn = QPushButton("Password… | كلمة المرور…")
        self.pw_btn.setToolTip("Ask once and use password auth for this session (key/agent still tried first). "
                               "Nothing is stored. | كلمة مرور لهذه الجلسة فقط، لا تُخزَّن")
        self.pw_btn.clicked.connect(self.ask_password)
        r.addWidget(self.pw_btn)
        self.stack.addWidget(w)
        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # docker / podman
        self.cont = QComboBox(); self.cont.setEditable(True)
        self.cont.lineEdit().setPlaceholderText("container name | اسم الكونتينر")
        r.addWidget(self.cont, 1)
        self.stack.addWidget(w)
        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 0)   # k8s
        self.ns = QLineEdit(); self.ns.setPlaceholderText("namespace | النيمسبيس"); self.ns.setMaximumWidth(160)
        self.pod = QComboBox(); self.pod.setEditable(True)
        self.pod.lineEdit().setPlaceholderText("pod | الـ pod")
        self.kc = QLineEdit(); self.kc.setPlaceholderText("container (optional) | كونتينر (اختياري)")
        r.addWidget(self.ns); r.addWidget(self.pod, 1); r.addWidget(self.kc)
        self.stack.addWidget(w)

        btns = QHBoxLayout()
        self.list_btn = QPushButton("List running | عرض العناصر العاملة")
        self.list_btn.clicked.connect(self.refresh_targets)
        self.connect_btn = QPushButton("Connect | اتصال")
        self.connect_btn.clicked.connect(self.connect_target)
        self.root_btn = QPushButton("Root | الجذر")
        self.root_btn.setCheckable(True)
        self.root_btn.setToolTip("Run every command as root (docker -u 0) or through sudo -n on SSH. "
                                 "Dangerous: off on every new connection. | "
                                 "كل الأوامر بصلاحية root (docker -u 0) أو sudo -n على SSH. تحذير: يعود الوضع مقفلًا مع كل اتصال")
        self.root_btn.toggled.connect(self._root_toggled)
        self.term_btn = QPushButton("Shell in terminal | الطرفية")
        self.term_btn.clicked.connect(self.open_shell)
        for b in (self.list_btn, self.connect_btn, self.root_btn, self.term_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)

        prow = QHBoxLayout()
        self.up_btn = QPushButton("↑")
        self.up_btn.setMaximumWidth(40)
        self.up_btn.clicked.connect(self.go_up)
        self.path = QLineEdit()
        self.path.returnPressed.connect(lambda: self.browse(self.path.text().strip() or "/"))
        self.reload_btn = QPushButton("Reload | إعادة تحميل")
        self.reload_btn.clicked.connect(lambda: self.browse(self.cwd))
        self.new_btn = QPushButton("New file | ملف جديد")
        self.new_btn.clicked.connect(self.new_file)
        prow.addWidget(self.up_btn); prow.addWidget(self.path, 1)
        prow.addWidget(self.reload_btn); prow.addWidget(self.new_btn)
        lay.addLayout(prow)
        orow = QHBoxLayout()
        self.dir_btn = QPushButton("New folder | مجلد جديد")
        self.dir_btn.clicked.connect(self.new_folder)
        self.ren_btn = QPushButton("Rename | إعادة تسمية")
        self.ren_btn.clicked.connect(self.rename_selected)
        self.del_btn = QPushButton("Delete | حذف")
        # clicked emits a bool, and delete_selected(confirm=True) would take it as confirm=False -
        # the Delete button used to delete with no question at all. Bind it explicitly.
        self.del_btn.clicked.connect(lambda: self.delete_selected())
        self.up_file_btn = QPushButton("Upload | رفع")
        self.up_file_btn.clicked.connect(self.upload)
        self.down_btn = QPushButton("Download | تنزيل")
        self.down_btn.clicked.connect(self.download)
        for b in (self.dir_btn, self.ren_btn, self.del_btn, self.up_file_btn, self.down_btn):
            orow.addWidget(b)
        orow.addStretch(1)
        lay.addLayout(orow)

        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        self.list.setItemDelegate(_MetaDelegate(self.list))
        self.list.itemDoubleClicked.connect(self._open_item)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.keyPressEvent_orig = self.list.keyPressEvent
        self.list.keyPressEvent = self._list_key
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.mode_lbl = QLabel("")
        lay.addWidget(self.mode_lbl)
        self.writable = None          # None = unknown, True/False after the folder was checked
        self._raw = ""
        self.details_btn = QPushButton("Details | تفاصيل")
        self.details_btn.setCheckable(True)
        self.details_btn.setMaximumWidth(120)
        self.details_btn.hide()
        self.details = QLabel("")
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.details.hide()
        self.details_btn.toggled.connect(self.details.setVisible)
        lay.addWidget(self.details_btn)
        lay.addWidget(self.details)
        self._kind_changed()

    # ---- plumbing
    def _bg(self, fn, done):
        def work():
            try:
                res = fn()
            except Exception as ex:      # shown to the user, never swallowed
                res = ex
            self._done.emit(done, res)
        threading.Thread(target=work, daemon=True).start()

    def _say(self, text):
        # A second click on the same missing precondition used to look like a
        # dead button: the line already said this. Mark the repeat so the user
        # sees the click landed, then drop the mark after a moment.
        if self.status.text() == text:
            self.status.setText("⚠ " + text)
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(2500, lambda t=text: self.status.text() == "⚠ " + t and self.status.setText(t))
        else:
            self.status.setText(text)
        self._raw = ""
        self.details_btn.hide(); self.details.hide(); self.details_btn.setChecked(False)

    def _why(self, ex):
        raw = str(ex)
        low = raw.lower()
        who = (self.target.user if self.target is not None and getattr(self.target, "user", "") else "")
        if "permission denied" in low or "read-only file system" in low or "operation not permitted" in low:
            return T("this folder is read-only for the user the connection runs as; try /tmp or the home folder | "
                     "هذا المجلد للقراءة فقط للمستخدم المتصل به. جرّب /tmp أو المجلد الرئيسي")
        if "password is required" in low:
            return T("sudo needs a password on this server | الخادم طالب كلمة المرور لـ sudo")
        if "no such file" in low or "not found" in low:
            return T("it does not exist (any more) | غير موجود (أو حُذف)")
        if "file exists" in low or "already exists" in low:
            return T("something with that name already exists | يوجد عنصر بالاسم نفسه")
        if "timed out" in low:
            return T("the server did not answer in time | الخادم ماردش في الوقت")
        if "not installed" in low:
            return raw
        return T("the server refused it | الخادم رفض")

    def _fail(self, what, path, ex):
        """One plain sentence with the path and the reason; the raw command output sits behind Details."""
        self.status.setText("%s %s: %s" % (what, path, self._why(ex)))
        self._raw = str(ex)
        self.details.setText(self._raw)
        self.details_btn.show()
        self.details_btn.setChecked(False)
        self.details.hide()

    def _need_write(self, what):
        """Checked BEFORE offering an action that writes: says so instead of failing later."""
        if self.writable is False:
            self._fail(what, self.cwd, "Permission denied")
            self.details_btn.hide()
            return False
        return True

    def _kind_changed(self):
        k = self.kind.currentData()
        self.stack.setCurrentIndex(0 if k == "ssh" else (2 if k == "k8s" else 1))
        self.list_btn.setVisible(k != "ssh")
        # the switch is per connection and its wording depends on the kind:
        # Sudo on ssh, Root on a container. Reset it here so it is right before
        # the first connect too, not only after one.
        self._fresh_connection()

    def current_target(self):
        k = self.kind.currentData()
        if k == "ssh":
            return remotefs.Target("ssh", host=self.host.text().strip(), user=self.user.text().strip(),
                                   port=self.port.text().strip(), key=self.key.text().strip(),
                                   password=self._password)
        if k == "k8s":
            return remotefs.Target("k8s", pod=self.pod.currentText().strip(), namespace=self.ns.text().strip(),
                                   k8s_container=self.kc.text().strip())
        return remotefs.Target(k, container=self.cont.currentText().strip())

    def ask_password(self):
        from PyQt5.QtWidgets import QInputDialog, QLineEdit as _LE
        pw, ok = QInputDialog.getText(self, "SSH password | كلمة المرور SSH",
                                      "Password for %s@%s (kept in memory only, never saved) | "
                                      "كلمة مرور %s@%s (في الذاكرة فقط، لا تُخزَّن)"
                                      % (self.user.text().strip(), self.host.text().strip(),
                                         self.user.text().strip(), self.host.text().strip()),
                                      _LE.Password)
        if ok:
            self._password = pw
            set_textT(self.pw_btn, ("Password ✓ | كلمة المرور ✓" if pw else "Password… | كلمة المرور…"))
            self._say("password auth on for this session - nothing stored | كلمة المرور مفعّلة لهذه الجلسة فقط"
                      if pw else "password cleared - key/agent auth | تم مسح كلمة المرور. المصادقة بالمفتاح أو agent")

    # ---- actions
    def refresh_targets(self):
        k = self.kind.currentData()
        self._say(T("looking... | بدوّر..."))

        def done(res):
            if isinstance(res, Exception):
                self._say(T("could not list | مقدرتش أعرض") + ": " + str(res))
                return
            box = self.pod if k == "k8s" else self.cont
            box.clear()
            box.addItems(res)
            self._say(T("%d running | الشغّالة: %d" % (len(res), len(res))))
        self._bg(lambda: remotefs.list_targets(k, self.ns.text().strip()), done)

    def _show_mode(self):
        t = self.target
        if t is None:
            self.mode_lbl.setText("")
            return
        m = t.mode()
        if t.elevated:
            self.mode_lbl.setText(T("⚠ connected as ROOT - every action runs with full rights | "
                                    "⚠ متصل كـ ROOT - كل أمر بصلاحيات كاملة"))
            self.mode_lbl.setStyleSheet("color:#ff5555;font-weight:bold;")
        else:
            self.mode_lbl.setText(T("connected as | متصل كـ") + " " + m)
            self.mode_lbl.setStyleSheet("")

    def _root_toggled(self, on):
        t = self.target
        if t is None:
            return
        if t.kind == "k8s":
            self._say(T("root mode is not available for pods | وضع root غير متاح لـ Pods"))
            self.root_btn.blockSignals(True); self.root_btn.setChecked(False); self.root_btn.blockSignals(False)
            return

        def apply(msg):
            if msg:
                t.elevated = False
                self.root_btn.blockSignals(True); self.root_btn.setChecked(False); self.root_btn.blockSignals(False)
                self._show_mode()
                self._say(T("cannot switch to root: | تعذّر التحويل إلى root:") + " " + msg)
                return
            t.elevated = bool(on)
            self._show_mode()
            self.browse(self.cwd or "/")

        if on and t.kind == "ssh":
            self._bg(lambda: remotefs.sudo_check(t), lambda r: apply(str(r) if r else ""))
        else:
            if t.kind in ("docker", "podman") and on:
                def chk():
                    t.elevated = True
                    try:
                        remotefs.run(t, "true")
                        return ""
                    except Exception as ex:
                        return str(ex)
                    finally:
                        t.elevated = False
                self._bg(chk, lambda r: apply(str(r) if r else ""))
            else:
                apply("")

    def _fresh_connection(self):
        self.root_btn.blockSignals(True); self.root_btn.setChecked(False); self.root_btn.blockSignals(False)
        set_textT(self.root_btn, "Sudo | سودو" if self.kind.currentData() == "ssh" else "Root | الجذر")

    def connect_target(self):
        self._fresh_connection()
        t = self.current_target()
        if not t.valid():
            self._say(T("fill in the target first | املأ الهدف أولًا"))
            return
        self.target = t
        self._say(T("connecting to %s... | جارٍ الاتصال بـ %s…" % (t.label(), t.label())))

        def done(res):
            if isinstance(res, Exception):
                self._say(T("connection failed | فشل الاتصال") + ": " + str(res))
                self.target = None
                return
            path, w = res
            self._show_mode()
            self.browse(path)
            if not w:
                self._ro_notice = True
        def probe():
            if t.kind in ("docker", "podman"):
                t.user_name = remotefs.container_user(t)
            return remotefs.start_dir(t)
        self._bg(probe, done)

    def browse(self, path):
        t = self.target
        if t is None:
            self._say(T("connect first | اتصل أولًا"))
            return

        def done(res):
            if isinstance(res, Exception):
                self._fail(T("cannot open the folder | تعذّر فتح المجلد"), path, res)
                return
            self.cwd = path
            self.path.setText(path)
            self.list.clear()
            # folders first, then names, like every other file list in the app: the remote
            # listing came back in the server's own order, so a folder could sit under files
            res = sorted(res, key=lambda r: (not r[1], str(r[0]).lower()))
            for row in res:
                name, is_dir = row[0], row[1]
                size = row[2] if len(row) > 2 else ""
                when = row[3] if len(row) > 3 else ""
                it = QListWidgetItem(name + ("/" if is_dir else ""))
                try:
                    from .fileicons import file_icon
                    it.setIcon(file_icon(name, is_dir=is_dir, theme=getattr(self.window(), "mode", "Z Dark")))
                except Exception:
                    pass
                it.setData(Qt.UserRole, (name, is_dir))
                it.setToolTip(name)
                it.setData(Qt.UserRole + 3, size)
                it.setData(Qt.UserRole + 4, when)
                self.list.addItem(it)
            if not res:
                ph = QListWidgetItem(T("(empty folder) | (مجلد فاضي)"))
                ph.setFlags(Qt.NoItemFlags)
                self.list.addItem(ph)
            self._say("%s  %s  (%d)" % (t.label(), path, len(res)))
            self.writable = None
            here = path

            def wdone(w):
                if here != self.cwd:
                    return
                self.writable = (w is True)
                tip = "" if self.writable else T("read-only folder for this user | مجلد للقراءة فقط لهذا المستخدم")
                for b_ in (self.new_btn, self.dir_btn, self.up_file_btn, self.ren_btn, self.del_btn):
                    b_.setToolTip(tip)
                if not self.writable:
                    why = T("read-only: the connected user cannot write here; try /tmp or the home folder | "
                            "للقراءة فقط: المستخدم المتصل لا يستطيع الكتابة هنا. جرّب /tmp أو المجلد الرئيسي")
                    if getattr(self, "_ro_notice", False):
                        self.status.setText(self.status.text() + "   [" + why + "]")
                        self._ro_notice = False
                    else:
                        self.status.setText(self.status.text() + "   [" + T("read-only | للقراءة فقط") + "]")
            self._bg(lambda: remotefs.writable(t, here), wdone)
        self._bg(lambda: remotefs.listdir(t, path), done)

    def go_up(self):
        self.browse(posixpath.dirname(self.cwd.rstrip("/")) or "/")

    def _open_item(self, item):
        name, is_dir = item.data(Qt.UserRole)
        p = posixpath.join(self.cwd, name)
        name = posixpath.basename(name)
        if is_dir:
            self.browse(p)
            return
        t = self.target
        self._say(T("opening %s... | بفتح %s..." % (name, name)))

        def done(res):
            if isinstance(res, Exception):
                self._fail(T("cannot open | تعذّر الفتح"), p, res)
                return
            self._say("")
            self.open_remote.emit(t, p, res)
        self._bg(lambda: remotefs.read_file(t, p), done)

    def new_file(self):
        if self.target is None:
            self._say(T("connect first | اتصل أولًا"))
            return
        if not self._need_write(T("cannot create a file in | تعذّر إنشاء ملف في")):
            return
        from PyQt5.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Z Code", T("New file name | اسم الملف الجديد"))
        if ok and name.strip():
            self.create_file(name.strip())

    def create_file(self, name):
        t = self.target
        p = posixpath.join(self.cwd, name)

        def done(res):
            if isinstance(res, Exception):
                self._fail(T("cannot create | تعذّر الإنشاء"), p, res)
                return
            self.browse(self.cwd)
            self.open_remote.emit(t, p, "")
        self._bg(lambda: remotefs.write_file(t, p, ""), done)

    def open_shell(self):
        t = self.current_target()
        if not t.valid():
            self._say(T("fill in the target first | املأ الهدف أولًا"))
            return
        if self.run_in_terminal:
            self.run_in_terminal(t.shell_command())

    # ---- expandable tree (3.65.1): folders open in place with Right / Left or the menu
    def _list_key(self, ev):
        it = self.list.currentItem()
        if it is not None and it.data(Qt.UserRole) and it.data(Qt.UserRole)[1]:
            if ev.key() == Qt.Key_Right and not it.data(Qt.UserRole + 1):
                self.toggle_current(); return
            if ev.key() == Qt.Key_Left and it.data(Qt.UserRole + 1):
                self.toggle_current(); return
        self.list.keyPressEvent_orig(ev)

    def toggle_current(self):
        it = self.list.currentItem()
        if it is None or not self._need_target():
            return
        rel, is_dir = it.data(Qt.UserRole)
        if not is_dir:
            return
        row = self.list.row(it)
        depth = it.data(Qt.UserRole + 2) or 0
        if it.data(Qt.UserRole + 1):                     # collapse
            while row + 1 < self.list.count() and (self.list.item(row + 1).data(Qt.UserRole + 2) or 0) > depth:
                self.list.takeItem(row + 1)
            it.setData(Qt.UserRole + 1, False)
            return
        t, p = self.target, posixpath.join(self.cwd, rel)

        def done(res):
            if isinstance(res, Exception):
                self._say(T("cannot open the folder | تعذّر فتح المجلد") + ": " + str(res))
                return
            try:
                if self.list.row(it) < 0 or it.data(Qt.UserRole + 1):
                    return
            except RuntimeError:        # the list was refreshed while we were listing
                return
            at = self.list.row(it) + 1
            for row in res:
                name, d = row[0], row[1]
                child = QListWidgetItem("    " * (depth + 1) + name + ("/" if d else ""))
                child.setData(Qt.UserRole, (posixpath.join(rel, name), d))
                child.setToolTip(name)
                child.setData(Qt.UserRole + 3, row[2] if len(row) > 2 else "")
                child.setData(Qt.UserRole + 4, row[3] if len(row) > 3 else "")
                child.setData(Qt.UserRole + 2, depth + 1)
                try:
                    from .fileicons import file_icon
                    child.setIcon(file_icon(name, is_dir=d, theme=getattr(self.window(), "mode", "Z Dark")))
                except Exception:
                    pass
                self.list.insertItem(at, child); at += 1
            it.setData(Qt.UserRole + 1, True)
        self._bg(lambda: remotefs.listdir(t, p), done)

    # ---- file operations (3.64)
    def _selected(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _menu(self, pos):
        self._build_menu().exec_(self.list.mapToGlobal(pos))

    def _build_menu(self):
        """Row 162: built here, shown by _menu, so a rig can press the real actions."""
        from PyQt5.QtWidgets import QMenu
        m = QMenu(self)
        for label, fn in (("Open | فتح", lambda: self._open_item(self.list.currentItem())),
                          ("Expand / collapse | افتح / اقفل المجلد", self.toggle_current),
                          ("New folder | مجلد جديد", self.new_folder),
                          ("Rename | إعادة تسمية", self.rename_selected),
                          ("Delete | حذف", self.delete_selected),
                          ("Download | تنزيل", self.download),
                          ("Copy path | نسخ المسار", self.copy_path)):
            m.addAction(label).triggered.connect(lambda _=False, f=fn: f())
        return m

    def copy_path(self):
        sel = self._selected()
        if sel:
            from PyQt5.QtWidgets import QApplication
            QApplication.clipboard().setText(posixpath.join(self.cwd, sel[0]))

    def _need_target(self):
        if self.target is None:
            self._say(T("connect first | اتصل أولًا"))
            return False
        return True

    def _after(self, ok_msg, err_msg, path=None):
        def done(res):
            if isinstance(res, Exception):
                self._fail(err_msg, path or self.cwd, res)
                return
            self._say(ok_msg)
            self.browse(self.cwd)
        return done

    def new_folder(self, name=None):
        if not self._need_target() or not self._need_write(T("cannot create a folder in | تعذّر إنشاء مجلد في")):
            return
        if not name:
            from PyQt5.QtWidgets import QInputDialog
            name, ok = QInputDialog.getText(self, "Z Code", T("New folder name | اسم المجلد الجديد"))
            if not ok or not name.strip():
                return
        t, p = self.target, posixpath.join(self.cwd, name.strip())
        self._bg(lambda: remotefs.make_dir(t, p), self._after(T("folder created | تم إنشاء المجلد"),
                                                             T("cannot create | تعذّر الإنشاء"), p))

    def rename_selected(self, new=None):
        sel = self._selected()
        if not sel or not self._need_target() or not self._need_write(T("cannot rename in | تعذّرت إعادة التسمية في")):
            return
        if not new:
            from PyQt5.QtWidgets import QInputDialog
            new, ok = QInputDialog.getText(self, "Z Code", T("New name | الاسم الجديد"), text=posixpath.basename(sel[0]))
            if not ok or not new.strip() or new.strip() == posixpath.basename(sel[0]):
                return
        t = self.target
        old = posixpath.join(self.cwd, sel[0])
        dst = posixpath.join(posixpath.dirname(old), new.strip())

        def work():
            if remotefs.exists(t, dst):
                raise remotefs.RemoteError(T("a file with that name already exists | يوجد عنصر بالاسم نفسه"))
            remotefs.rename_path(t, old, dst)
        self._bg(work, self._after(T("renamed | تمت إعادة التسمية"), T("cannot rename | تعذّرت إعادة التسمية"), old))

    def delete_selected(self, confirm=True):
        sel = self._selected()
        if not sel or not self._need_target() or not self._need_write(T("cannot delete in | تعذّر الحذف في")):
            return
        if confirm:
            from PyQt5.QtWidgets import QMessageBox
            nm = posixpath.basename(sel[0])
            r = _confirm_mod.ask(self, "Z Code", T("Delete %s from %s? This cannot be undone. | "
                                                       "حذف %s من %s؟ لا يمكن التراجع." % (nm, self.target.label(),
                                                                                    nm, self.target.label())))
            if not r:
                return
        t, p = self.target, posixpath.join(self.cwd, sel[0])
        if p.rstrip("/") in ("", "/"):
            return
        self._bg(lambda: remotefs.remove_path(t, p), self._after(T("deleted | تم الحذف"),
                                                                T("cannot delete | تعذّر الحذف"), p))

    def upload(self, local=None):
        if not self._need_target() or not self._need_write(T("cannot upload to | تعذّر الرفع إلى")):
            return
        if not local:
            from PyQt5.QtWidgets import QFileDialog
            local, _ = QFileDialog.getOpenFileName(self, "Z Code", "")
            if not local:
                return
        import os
        t, p = self.target, posixpath.join(self.cwd, os.path.basename(local))

        def work():
            with open(local, "rb") as f:
                remotefs.write_bytes(t, p, f.read())
        self._bg(work, self._after(T("uploaded | تم الرفع"), T("cannot upload | تعذّر الرفع"), p))

    def download(self, local_dir=None):
        sel = self._selected()
        if not sel or sel[1] or not self._need_target():
            if sel and sel[1]:
                self._say(T("pick a file, not a folder | اختر ملفًا وليس مجلدًا"))
            return
        if not local_dir:
            from PyQt5.QtWidgets import QFileDialog
            local_dir = QFileDialog.getExistingDirectory(self, "Z Code", "")
            if not local_dir:
                return
        import os
        t, p = self.target, posixpath.join(self.cwd, sel[0])
        dst = os.path.join(local_dir, posixpath.basename(sel[0]))
        if os.path.exists(dst):
            from .danger import ask
            if not ask(self, "overwrite | استبدال",
                       "%s already exists and will be overwritten by the download. | "
                       "%s موجود وسيُكتب فوقه بالملف المنزَّل." % (dst, dst)):
                return

        def work():
            data = remotefs.read_bytes(t, p)
            with open(dst, "wb") as f:
                f.write(data)
            return dst

        def done(res):
            if isinstance(res, Exception):
                self._fail(T("cannot download | تعذّر التنزيل"), p, res)
            else:
                self._say(T("saved to | تم الحفظ في") + " " + res)
                from .savefeedback import saved
                saved(self, res)
        self._bg(work, done)


class SSHBrowser(WorkspacePanel):
    """3.90.4: the file browser under the SSH Connect form. Same actions as the Workspace tab
    (new file, new folder, rename, delete, upload, download, open, save back with Ctrl+S) but the
    server comes from the SSH form above instead of its own fields."""

    def __init__(self):
        super().__init__()
        lay = self.layout()
        for i in range(lay.count()):          # hint, kind row, connect buttons: not needed here
            it = lay.itemAt(i)
            if i > 2:
                break
            if it.widget() is not None:
                it.widget().hide()
            elif it.layout() is not None:
                lo = it.layout()
                for j in range(lo.count()):
                    w = lo.itemAt(j).widget()
                    if w is not None:
                        w.hide()
        self.kind.setCurrentIndex(0)
        self.pass_btn = QPushButton("Password… | كلمة المرور…")
        self.pass_btn.clicked.connect(self._pw)
        self.shell_hook = None
        # put the password button next to Reload
        pl = self.reload_btn.parentWidget().layout() if self.reload_btn.parentWidget() else None
        self.layout().itemAt(3).layout().insertWidget(2, self.pass_btn)
        self._form = None
        self.reload_btn.setText('⟳'); self.reload_btn.setMaximumWidth(40); self.reload_btn.setToolTip('Reload | تحديث')
        self.layout().itemAt(4).layout().insertWidget(0, self.new_btn)   # row 1 is too narrow for it
        self.reload_btn.clicked.disconnect()
        self.reload_btn.clicked.connect(lambda: self.browse(self.cwd) if self.target else self.connect_here())

    def bind_form(self, getter):
        """getter() -> (user, host, port, key) from the SSH form."""
        self._form = getter

    def _sync(self):
        if self._form:
            u, h, p, k = self._form()
            self.user.setText(u); self.host.setText(h)
            self.port.setText("" if str(p) == "22" else str(p)); self.key.setText(k)

    def stale(self):
        """True when nothing is connected yet or the SSH form now names another server."""
        if self.target is None:
            return True
        self._sync()
        n = self.current_target()
        return (n.host, n.user, n.port, n.key) != (self.target.host, self.target.user, self.target.port, self.target.key)

    def _pw(self):
        self._sync()
        self.ask_password()
        self.pass_btn.setText(self.pw_btn.text())

    def connect_here(self, path=""):
        """List the server's files (called by the form's List button)."""
        self._sync()
        self._fresh_connection()
        t = self.current_target()
        if not t.valid():
            self._say(T("fill in the target first | املأ الهدف أولًا"))
            return
        self.target = t
        self._say(T("connecting to %s... | جارٍ الاتصال بـ %s..." % (t.label(), t.label())))
        if path and path not in ("~",):
            self.browse(path)
            return

        def done(res):
            if isinstance(res, Exception):
                self._say(T("connection failed | فشل الاتصال") + ": " + str(res))
                self.target = None
                return
            path, w = res
            self._show_mode()
            self.browse(path)
        self._bg(lambda: remotefs.start_dir(t), done)
