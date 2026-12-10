"""Language servers dialog: one row per server with its real state, version and the features the
running server actually advertises. A language is never shown as supported unless its server runs."""
import re
import threading
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
                             QPushButton, QPlainTextEdit, QLabel, QHeaderView, QAbstractItemView)
from .i18n import T, set_textT, log_text
from . import lspregistry as R
from .cliwidgets import install_button

FEATURES = (("completionProvider", "completion | إكمال"), ("hoverProvider", "hover | تلميح"),
            ("definitionProvider", "definition | التعريف"), ("referencesProvider", "references | المراجع"),
            ("documentFormattingProvider", "format | تنسيق"), ("renameProvider", "rename | إعادة تسمية"))

STATE_TXT = {"running": "Running | يعمل", "starting": "Starting | جارٍ التشغيل",
             "failed": "Failed to start | فشل التشغيل",
             "installed": "Installed, not started | مثبّت، لم يبدأ",
             "missing": "Not installed | غير مثبّت",
             "installing": "Installing | جارٍ التثبيت"}


class LspManagerDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._i18n_title = "Language servers | خوادم اللغة"
        self.setWindowTitle(T(self._i18n_title))
        self.resize(1120, 680)
        self.busy = set()
        lay = QVBoxLayout(self)
        self.note = QLabel()
        set_textT(self.note, "Z Code lists a language as supported only while its server is running. "
                   "Install puts the server in your user folder, no root needed. | "
                   "تُعدّ اللغة مدعومة فقط أثناء عمل خادمها. التثبيت يضع الخادم في مجلد المستخدم دون صلاحيات root.")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            T("Server | الخادم"), T("Languages | اللغات"), T("State | الحالة"),
            T("Version | الإصدار"), T("Features (from the running server) | الميزات (من الخادم الشغّال)")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        h = self.table.horizontalHeader()
        self.table.verticalHeader().hide()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.Stretch)
        lay.addWidget(self.table, 5)
        row = QHBoxLayout()
        self.btn_start = QPushButton("Start | تشغيل")
        self.btn_install = QPushButton("Install | تثبيت")
        self.btn_remove = QPushButton("Remove | إزالة")
        self.btn_close = QPushButton("Close | إغلاق")
        for b, pair, f in ((self.btn_start, "Start | تشغيل", self._start),
                           (self.btn_install, "Install | تثبيت", self._install),
                           (self.btn_remove, "Remove | إزالة", self._remove),
                           (self.btn_close, "Close | إغلاق", self.accept)):
            set_textT(b, pair)
            b.clicked.connect(f)
            row.addWidget(b)
        row.insertStretch(3)
        self._apt_row = row
        lay.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 2)
        self.keys = list(R.SERVERS)
        br = win._lsp_bridge
        br.state.connect(self._refresh)
        br.logline.connect(lambda _l: self.log.appendPlainText(log_text(_l)))
        self.table.itemSelectionChanged.connect(self._sel)
        self._fill()
        self.finished.connect(self._bye)

    def _bye(self, _r):
        br = self.win._lsp_bridge
        for sig, slot in ((br.state, self._refresh), (br.logline, lambda _l: self.log.appendPlainText(log_text(_l)))):
            try:
                sig.disconnect(slot)
            except TypeError:
                pass

    def _state_of(self, key):
        c = self.win._lsp_clients.get(key)
        if key in self.busy:
            return "installing", ""
        if c not in (None, False) and c.ready:
            return "running", ""
        st = self.win._lsp_state.get(key)
        if st and st[0] in ("starting", "failed"):
            return st
        return ("installed", "") if R.installed(key) else ("missing", R.SERVERS[key]["hint"])

    def _fill(self):
        self.table.setRowCount(len(self.keys))
        for r, k in enumerate(self.keys):
            for c in range(5):
                if not self.table.item(r, c):
                    self.table.setItem(r, c, QTableWidgetItem())
        self._refresh()

    def _refresh(self, *_):
        for r, k in enumerate(self.keys):
            rec = R.SERVERS[k]
            state, detail = self._state_of(k)
            cl = self.win._lsp_clients.get(k)
            live = cl not in (None, False) and cl.ready
            feats = ", ".join(T(n) for key, n in FEATURES if cl.supports(key)) if live else "-"
            ver = R.version_of(k) if state in ("running", "installed") else ""
            ver = ver or "-"
            txt = T(STATE_TXT[state])
            if state == "failed" and detail:
                txt += ": " + detail[:90]
            for c, v in enumerate((rec["name"], ", ".join(sorted(rec["langs"])), txt, ver, feats)):
                self.table.item(r, c).setText(v)
            # the install command is a tooltip on the state cell and goes to the log when selected
            self.table.item(r, 2).setToolTip(rec["hint"] if state == "missing" else "")
        self._sel()

    def _key(self):
        r = self.table.currentRow()
        return self.keys[r] if 0 <= r < len(self.keys) else None

    def _apt_slot(self):
        """Offer the selected server's apt line as a button while it is missing (row 71).

        The panel's own Install downloads a release, so the apt line a record carries
        in `hint` was only a tooltip: whoever wanted the distro package retyped it.
        Only a hint that is a single `sudo apt install ...` line gets a button, and
        install_button refuses anything else rather than offer a line that would fail.
        """
        k = self._key()
        rec = R.SERVERS.get(k) if k else None
        hint = (rec or {}).get("hint", "").strip()
        want = ""
        if k and hint.startswith("sudo apt install") and self._state_of(k)[0] == "missing":
            want = hint
        if want == getattr(self, "_apt_hint", None):
            if getattr(self, "_apt_btn", None) is not None:
                self._apt_btn.setVisible(bool(want))
            return
        self._apt_hint = want
        old = getattr(self, "_apt_btn", None)
        if old is not None:
            self._apt_row.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
            self._apt_btn = None
        if want:
            b = install_button(want, self)
            # the panel already has an Install button that downloads a release, so this
            # one has to say which install it is (row 71)
            set_textT(b, "Install from apt | ثبّت من apt")
            self._apt_row.insertWidget(3, b)   # after Remove, before the stretch: with the actions
            self._apt_btn = b

    def _sel(self):
        self._apt_slot()
        k = self._key()
        if not k:
            for b in (self.btn_start, self.btn_install, self.btn_remove):
                b.setEnabled(False)
            return
        st = self._state_of(k)[0]
        if st == "missing" and getattr(self, "_hinted", None) != k:
            self._hinted = k
            self.log.appendPlainText(R.SERVERS[k]["name"] + ": " + R.SERVERS[k]["hint"])
        self.btn_start.setEnabled(st in ("installed", "failed"))
        self.btn_install.setEnabled(st in ("missing", "failed") and k not in self.busy
                                    and not R.SERVERS[k].get("bundled"))
        self.btn_remove.setEnabled(st in ("installed", "running") and not R.SERVERS[k].get("bundled"))

    def _say(self, line):
        self.win._lsp_bridge.logline.emit(line)

    def _start(self):
        k = self._key()
        if not k:
            return
        for e in self.win._all_editors():
            if e.file_path and k in [x for x in R.keys_for_language(e.lang)]:
                self.win._lsp_clients.pop(k, None)
                self.win._lsp_state_set(k, "starting")
                self.win._lsp_client_for(e)
                self._say("starting %s for %s" % (R.SERVERS[k]["name"], e.file_path))
                return
        self._say(T("Open a file of this language first, the server starts for a project file. | "
                    "افتح ملفًا بهذه اللغة أولًا، يبدأ الخادم لملف داخل مشروع."))

    def _install(self):
        self._job(self._key(), R.install, "installing")

    def _remove(self):
        k = self._key()
        c = self.win._lsp_clients.pop(k, None)
        if c not in (None, False):
            try:
                c.stop()
            except Exception:
                pass
        self.win._lsp_state.pop(k, None)
        self._job(k, R.uninstall, "removing")

    def _job(self, key, fn, what):
        if not key or key in self.busy:
            return
        self.busy.add(key)
        self._refresh()
        br = self.win._lsp_bridge

        def run():
            ok, msg = fn(key, lambda l: br.logline.emit(l))
            br.logline.emit(("OK: " if ok else "FAILED: ") + msg)
            self.busy.discard(key)
            self.win._lsp_told.discard(key)
            br.state.emit(key)
        threading.Thread(target=run, daemon=True).start()
