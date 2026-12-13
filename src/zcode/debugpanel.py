"""Debug panel (3.48): real DAP sessions against real debug adapters.

The editor's gutter breakpoints (3.24.5) are collected and sent through DAP
setBreakpoints before launch. Python debugging runs through debugpy's adapter
(bundled with Z Code) - when it is missing the panel says so plainly
and Start falls back to the terminal debugger (pdb / bash -x / dlv / gdb).
Nothing is simulated: every stack frame and variable comes from the adapter.
"""
import os

from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QTreeWidget, QTreeWidgetItem, QSplitter, QLineEdit,
)
from .i18n import T, set_textT
from .hint import need, say
from .panels import OutputBox
from .dap import DAPClient, DAPError, python_adapter_cmd, js_adapter_cmd, JS_EXT, c_adapter_cmd, C_EXT, java_adapter_cmd, JAVA_EXT, php_adapter_cmd, PHP_EXT, bash_adapter_cmd, BASH_EXT, go_adapter_cmd, rust_adapter_cmd, RUST_EXT, csharp_adapter_cmd, CSHARP_EXT, ruby_adapter_cmd, RUBY_EXT, kotlin_adapter_cmd, KOTLIN_EXT, perl_adapter_cmd, PERL_EXT, lua_adapter_cmd, LUA_EXT, r_adapter_cmd, R_EXT, sql_adapter_cmd, SQL_EXT, ps_adapter_cmd, PS_EXT
from .goadapter import GO_EXT


class _Bridge(QObject):
    """Adapter events land on the reader thread; hop them to the UI thread."""
    event = pyqtSignal(str, dict)


class DebugPanel(QWidget):
    def __init__(self, mainwindow):
        super().__init__()
        self.mw = mainwindow
        self.client = None
        self._frames = []
        self._bridge = _Bridge()
        self._bridge.event.connect(self._on_event)
        self._stopped = False
        self._frame_id = None
        self._watches = []
        self._bp_paths = set()
        from .editor import CodeEditor
        CodeEditor.breakpoints_changed = self._bp_changed

        # 3.66.1: scroll instead of squashing, so short docks never clip or overlap the controls
        from PyQt5.QtWidgets import QScrollArea, QFrame
        _outer = QVBoxLayout(self)
        _outer.setContentsMargins(0, 0, 0, 0)
        _sa = QScrollArea()
        _sa.setWidgetResizable(True)
        _sa.setFrameShape(QFrame.NoFrame)
        _body = QWidget()
        _sa.setWidget(_body)
        _outer.addWidget(_sa)
        lay = QVBoxLayout(_body)
        row = QHBoxLayout()
        self.start_btn = QPushButton("start | بدء")
        self.start_btn.setObjectName("accent")
        self.start_btn.clicked.connect(self.start)
        row.addWidget(self.start_btn)
        self._step_buttons = []
        for label, cmd in (("continue | متابعة", "continue"), ("pause | إيقاف مؤقت", "pause"),
                           ("over | تخطٍّ", "next"), ("into | دخول", "stepIn"),
                           ("out | خروج", "stepOut")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: self._step(c))
            b.setEnabled(False)
            row.addWidget(b)
            self._step_buttons.append(b)
        stop = QPushButton("stop | إيقاف")
        stop.clicked.connect(self.stop_action)
        row.addWidget(stop)
        row.addStretch(1)
        lay.addLayout(row)
        from PyQt5.QtWidgets import QCheckBox
        self.entry_chk = QCheckBox("Pause on the first line when there is no breakpoint | أوقف عند أول سطر إن لم توجد نقطة توقف")
        self.entry_chk.setChecked(True)
        lay.addWidget(self.entry_chk)
        # 3.59.2: exception breakpoints - the adapter stops the program when it raises
        from PyQt5.QtCore import QSettings
        self._qset = QSettings("Zeyad", "Z Code")
        self.uncaught_chk = QCheckBox("Stop on an uncaught exception | أوقف عند استثناء غير معالَج")
        self.raised_chk = QCheckBox("Stop on every raised exception (even if caught) | أوقف عند كل استثناء يُطلق حتى لو كان معالَجًا")
        self.uncaught_chk.setChecked(self._qset.value("dbg/uncaught", True, type=bool))
        self.raised_chk.setChecked(self._qset.value("dbg/raised", False, type=bool))
        self.uncaught_chk.toggled.connect(lambda _c=False: self._ex_changed())
        self.raised_chk.toggled.connect(lambda _c=False: self._ex_changed())
        ex_row = QHBoxLayout()
        ex_row.addWidget(self.uncaught_chk)
        ex_row.addWidget(self.raised_chk)
        ex_row.addStretch(1)
        lay.addLayout(ex_row)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        set_textT(self.status, "Press start: the program pauses at the first line (or at your breakpoint). Then use over / into / out to go line by line. | "
                  "انقر زر بدء: يتوقف البرنامج عند أول سطر (أو عند نقطة التوقف). بعدها استخدم أزرار تخطٍّ / دخول / خروج للتنقل سطرًا بسطر.")
        lay.addWidget(self.status)

        split = QSplitter(Qt.Horizontal)
        left = QVBoxLayout()
        split_left = QWidget(); split_left.setLayout(left)
        left.addWidget(QLabel("call stack | الاستدعاءات:"))
        self.stack = QListWidget()
        self.stack.currentRowChanged.connect(self._frame_picked)
        self.stack.setMinimumHeight(60)
        left.addWidget(self.stack, 1)
        # 3.59.3: every breakpoint in the open files, with its condition / log message
        brow = QHBoxLayout()
        brow.addWidget(QLabel("breakpoints | نقاط التوقف:"))
        brow.addStretch(1)
        brm = QPushButton("remove | إزالة")
        brm.clicked.connect(self._bp_remove_selected)
        brall = QPushButton("remove all | حذف الكل")
        brall.clicked.connect(self._bp_remove_all)
        for _b in (brm, brall):
            _b.setMinimumHeight(28)
        brow.addWidget(brm)
        brow.addWidget(brall)
        left.addLayout(brow)
        self.bps = QTreeWidget()
        self.bps.setHeaderLabels(["file:line | الملف", "condition / log | الشرط"])
        self.bps.setMinimumHeight(60)
        self.bps.setRootIsDecorated(False)
        self.bps.itemClicked.connect(self._bp_activate)
        left.addWidget(self.bps, 1)
        split.addWidget(split_left)
        rightw = QVBoxLayout()
        split_right = QWidget(); split_right.setLayout(rightw)
        rightw.addWidget(QLabel("variables | المتغيرات:"))
        self.vars = QTreeWidget()
        self.vars.setHeaderLabels(["name | الاسم", "value | القيمة"])
        self.vars.itemExpanded.connect(self._expand_var)
        rightw.addWidget(self.vars, 1)
        split.addWidget(split_right)
        # watch expressions (3.57): re-evaluated in the selected frame at every stop
        wl = QVBoxLayout()
        split_watch = QWidget(); split_watch.setLayout(wl)
        wl.addWidget(QLabel("watch | مراقبة:"))
        self.watch_in = QLineEdit()
        self.watch_in.setPlaceholderText("expression, Enter to add | اكتب تعبير واضغط Enter")
        self.watch_in.setMinimumHeight(28)
        self.watch_in.returnPressed.connect(self._add_watch)
        wl.addWidget(self.watch_in)
        self.watch = QTreeWidget()
        self.watch.setHeaderLabels(["expression | التعبير", "value | القيمة"])
        self.watch.itemDoubleClicked.connect(lambda it, _c: self._remove_watch(it))
        wl.addWidget(self.watch, 1)
        rm = QLabel("double-click a watch to remove it | انقر مرتين على عنصر مراقبة لحذفه")
        rm.setObjectName("hint")
        wl.addWidget(rm)
        split.addWidget(split_watch)
        split.setSizes([260, 320, 260])
        split.setMinimumHeight(290)
        lay.addWidget(split, 1)

        self.out = OutputBox()
        self.out.setMaximumHeight(90)
        lay.addWidget(self.out)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        # the button shares the note's row rather than sitting under it: this panel's
        # minimum height already fills the window, and a row below was pushed out of
        # sight (row 71). A missing debugger is an install, not a sentence to read.
        self.install_row = QWidget()
        ir = QHBoxLayout(self.install_row)
        ir.setContentsMargins(0, 0, 0, 0)
        ir.addWidget(self.note, 1)
        self.install_btn = QPushButton("Install | تثبيت")
        self.install_btn.clicked.connect(self._open_install_hint)
        ir.addWidget(self.install_btn)
        self.install_btn.setVisible(False)
        # at the top, not under the split: this panel's columns want more height than a
        # normal window gives, and a row at the bottom was pushed out of sight
        lay.insertWidget(0, self.install_row)
        self._install_hint = None
        self.refresh_breakpoints()
        if python_adapter_cmd() is None:
            set_textT(self.note,
                      "The bundled debugpy is missing: reinstall Z Code. Until then Start uses the terminal "
                      "debugger (pdb / bash -x / gdb). | debugpy المدمج ناقص: أعد تثبيت Z Code. إلى أن يُثبَّت، سيستخدم زر بدء مُنقِّح الطرفية (pdb / bash -x / gdb)."
                      )

    # ---------------- session lifecycle ----------------
    def attach_node(self, port=None):
        """Attach to a Node process that was started with --inspect."""
        if port is None:
            from PyQt5.QtWidgets import QInputDialog
            port, ok = QInputDialog.getInt(
                self, T("Attach to Node | اربط مع Node"),
                T("Inspector port of the running node (node --inspect) | "
                  "منفذ inspector لـ node العامل (node --inspect)"), 9229, 1, 65535)
            if not ok:
                return
        self._attach_port = int(port)
        try:
            self.start()
        finally:
            self._attach_port = None

    def _open_install_hint(self):
        if not self._install_hint:
            return
        from .installdialog import InstallDialog
        InstallDialog(self._install_hint, self).exec_()

    def _say(self, text, hint=None):
        """Show a message in the debug output AND the status bar, so a no-op is never silent.

        With a hint, the message also offers the install button, so the user does not have
        to copy a command out of a sentence (row 71)."""
        self.out.setPlainText(text)
        self._install_hint = hint or None
        if hint:
            self.install_btn.setToolTip(hint)
        self.install_btn.setVisible(bool(hint))
        try:
            self.mw.statusBar().showMessage(text.split("\n")[0][:160], 7000)
        except Exception:
            pass

    def start(self):
        ed = self.mw.current_editor()
        if not ed or not ed.file_path:
            self._say(T("save the file first | احفظ الملف أولًا"))
            return
        path = ed.file_path
        ext = os.path.splitext(path)[1].lower()
        if ext in JS_EXT:
            cmd = js_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Node is not installed, so JavaScript cannot be debugged here | "
                    "Node غير مثبّت، لذلك لا يمكن تنقيح JavaScript هنا"))
                return
        elif ext in C_EXT:
            cmd = c_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "gdb is not installed (sudo apt install gdb), so C/C++ cannot be debugged here | "
                    "gdb غير مثبّت (sudo apt install gdb)، لذلك لا يمكن تنقيح C/C++ هنا"),
                    hint="sudo apt install gdb")
                return
        elif ext in JAVA_EXT:
            cmd = java_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Java needs a JDK (sudo apt install default-jdk), so Java cannot be debugged here | "
                    "تصحيح Java يتطلب JDK (sudo apt install default-jdk)"),
                    hint="sudo apt install default-jdk")
                return
        elif ext in GO_EXT:
            cmd = go_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Go debugging needs the Go toolchain (sudo apt install golang) | "
                    "تصحيح Go يتطلب Go (sudo apt install golang)"),
                    hint="sudo apt install golang")
                return
        elif ext in RUST_EXT:
            cmd = rust_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Rust debugging needs the Rust toolchain (rustup / rustc) | "
                    "تصحيح Rust يتطلب أدوات Rust (rustup / rustc)"))
                return
        elif ext in PERL_EXT:
            cmd = perl_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Perl is not installed, so Perl cannot be debugged here | "
                    "Perl غير مثبّت، لذلك لا يمكن تنقيح Perl هنا"))
        elif ext in LUA_EXT:
            cmd = lua_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Lua 5.2+ is not installed, so Lua cannot be debugged here | "
                    "Lua 5.2 أو أحدث غير مثبّتة، لذلك لا يمكن تنقيح Lua هنا"))
                return
        elif ext in R_EXT:
            cmd = r_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "R is not installed, so R cannot be debugged here | "
                    "R غير مثبّتة، لذلك لا يمكن تنقيح R هنا"))
                return
        elif ext in SQL_EXT:
            cmd = sql_adapter_cmd()
        elif ext in PS_EXT:
            cmd = ps_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "PowerShell (pwsh) is not installed, so PowerShell cannot be debugged here | "
                    "PowerShell (pwsh) غير مثبّت، لذلك لا يمكن تنقيح سكربتاته هنا"))
                return
        elif ext in KOTLIN_EXT:
            cmd = kotlin_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "Kotlin debugging needs a JDK (java) on PATH | "
                    "تصحيح Kotlin يتطلب JDK (java) في PATH"))
                return
        elif ext in RUBY_EXT:
            cmd = ruby_adapter_cmd(path)
            if cmd is None:
                self._say(T(
                    "Ruby debugging needs ruby and the debug gem (bundled with Ruby 3.1+; otherwise: gem install debug) | "
                    "تصحيح Ruby يتطلب ruby وحزمة debug (مضمّنة مع Ruby 3.1+؛ للإصدارات الأقدم: gem install debug)"))
                return
        elif ext in CSHARP_EXT:
            cmd = csharp_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "C# debugging needs the .NET SDK (sudo apt install dotnet-sdk-8.0) and a dotnet project (.csproj) | "
                    "تصحيح C# يتطلب .NET SDK (sudo apt install dotnet-sdk-8.0) ومشروع dotnet (ملف .csproj)"),
                    hint="sudo apt install dotnet-sdk-8.0")
                return
        elif ext in BASH_EXT:
            cmd = bash_adapter_cmd()
            if cmd is None:
                self._say(T("bash is not installed | bash غير مثبّت"))
                return
        elif ext in PHP_EXT:
            cmd = php_adapter_cmd()
            if cmd is None:
                self._say(T(
                    "PHP needs php-cli and the Xdebug extension (sudo apt install php-cli php-xdebug) | "
                    "PHP تتطلب php-cli وإضافة Xdebug (sudo apt install php-cli php-xdebug)"),
                    hint="sudo apt install php-cli php-xdebug")
                return
        else:
            cmd = python_adapter_cmd() if ext == ".py" else None
        if getattr(self, "_attach_port", None):
            cmd = js_adapter_cmd()
            if cmd is None:
                self._say(T("Node is not installed | Node غير مثبّت"))
                return
        if cmd is None:
            # honest fallback: the terminal debugger we already had
            self._say(T(
                "no DAP adapter for this file - using the terminal debugger | "
                "لا يوجد محوّل DAP لهذا الملف. سيُستخدم مُنقِّح الطرفية"))
            self.mw.debug_current()
            return
        self.stop()
        self.mw.save_current()
        lines = [l + 1 for l in ed.breakpoint_lines()]  # scintilla is 0-based
        self._all_bps = {}
        self._all_bps_meta = {}
        try:
            for i in range(self.mw.tabs.count()):
                e2 = self.mw.tabs.widget(i)
                fp = getattr(e2, "file_path", None)
                if fp and hasattr(e2, "breakpoint_lines") and e2.breakpoint_lines():
                    self._all_bps[fp] = [l + 1 for l in e2.breakpoint_lines()]
                    if hasattr(e2, "breakpoint_meta"):
                        self._all_bps_meta[fp] = {l + 1: m for l, m in e2.breakpoint_meta().items()}
        except Exception:
            pass
        self._all_bps.setdefault(path, lines) if lines else None
        any_bp = any(self._all_bps.values())
        stop_entry = bool(self.entry_chk.isChecked() and not any_bp)
        try:
            self._gen = getattr(self, "_gen", 0) + 1
            gen = self._gen   # late events of a previous session must not touch this one
            self.client = DAPClient(
                cmd, on_event=lambda n, b, g=gen: self._bridge.event.emit(n, b) if g == self._gen else None)
            self.client.initialize()
            # debugpy: launch response is deferred, and setBreakpoints is only
            # accepted after the adapter's 'initialized' event - so launch is
            # async and the rest of the handshake happens in _on_event.
            self._pending_launch = (path, lines)
            if getattr(self, "_attach_port", None):
                self.client.request_async("attach", {"port": self._attach_port})
            else:
                self.client.request_async("launch",
                                          {"program": path, "stopOnEntry": stop_entry,
                                           "console": "internalConsole", "justMyCode": True})
        except DAPError as ex:
            self._say(T("debug session failed | فشلت جلسة التصحيح") + ": " + str(ex))
            self.client = None
            return
        self._say(
            T("debugging | تصحيح") + ": " + path +
            (T(" - %d breakpoint(s) | - %d نقطة توقف" % (len(lines), len(lines))) if lines else ""))
        self._set_session_ui(True)
        try:
            self.mw.bottom_tabs.setCurrentWidget(self)
        except Exception:
            pass

    def start_or_continue(self):
        """F5: continue a live session, else start one on the current file."""
        if self.client is not None:
            self.step("continue")
        else:
            self.start()

    def stop_action(self):
        """Menu/toolbar Stop: say so when there is nothing to stop."""
        if self.client is None:
            self._say(T("no debug session is running | لا توجد جلسة تنقيح قيد التشغيل"))
            return
        self.stop()

    def restart(self):
        if self.client is not None:
            self.stop()
        self.start()

    def session_active(self):
        return self.client is not None

    def _set_stepping(self, stopped):
        """continue/over/into/out only make sense while paused; pause only while running."""
        for i, b in enumerate(self._step_buttons):
            alive = self.client is not None
            b.setEnabled(alive and (stopped if i != 1 else not stopped))

    def exception_filters(self):
        """The adapter's exception filters that match the two checkboxes."""
        f = []
        if self.uncaught_chk.isChecked():
            f.append("uncaught")
        if self.raised_chk.isChecked():
            f.append("raised")
        return f

    def _ex_changed(self):
        self._qset.setValue("dbg/uncaught", self.uncaught_chk.isChecked())
        self._qset.setValue("dbg/raised", self.raised_chk.isChecked())
        if self.client is not None:
            try:
                self.client.set_exception_breakpoints(self.exception_filters())
            except DAPError as ex:
                self.out.setPlainText(str(ex))

    def _update_status(self, body):
        fr = self._frames[0] if self._frames else {}
        src = (fr.get("source") or {})
        where = "%s:%s" % (src.get("name") or (src.get("path") or "?").rsplit("/", 1)[-1], fr.get("line", "?"))
        reason = {"entry": "first line | أول سطر", "breakpoint": "breakpoint | نقطة توقف",
                  "step": "step | خطوة", "exception": "exception | استثناء", "pause": "pause | إيقاف مؤقت"}.get(
            body.get("reason", ""), body.get("reason", ""))
        txt = body.get("text") or body.get("description") or ""
        set_textT(self.status, "⏸ Paused (%s) at %s in %s() %s | ⏸ واقف (%s) في %s داخل %s() %s" % (
            reason.split(" | ")[0], where, fr.get("name", "?"), txt,
            reason.split(" | ")[-1], where, fr.get("name", "?"), txt))

    def _set_session_ui(self, alive):
        for b in self._step_buttons:
            b.setEnabled(False)
        if alive:
            self._set_stepping(bool(self._stopped))
        tb = getattr(self.mw, "debug_toolbar", None)
        if tb is not None:
            tb.setVisible(bool(alive))
        from .editor import CodeEditor
        CodeEditor.hover_provider = self._hover_value if alive else None

    def stop(self):
        self._gen = getattr(self, "_gen", 0) + 1
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None
        self._drop_temp_bp()
        self._set_session_ui(False)
        self._stopped = False
        self._frame_id = None
        self.stack.clear()
        self.vars.clear()
        self._clear_current_line()
        for i in range(self.watch.topLevelItemCount()):
            self.watch.topLevelItem(i).setText(1, "")

    def step(self, command):
        self._step(command)

    def _step(self, command):
        if self.client is None:
            self._say(T("no debug session - press F5 to start | لا توجد جلسة تنقيح. اضغط F5 للبدء"))
            return
        self._stopped = False
        self._set_stepping(False)
        set_textT(self.status, "Running... | جارٍ التشغيل...")
        self._clear_current_line()
        try:
            args = {} if command == "pause" else {"threadId": self._thread_id()}
            self.client.request(command, args)
            if command == "continue":
                self.out.setPlainText(T("running... | جارٍ التشغيل..."))
        except DAPError as ex:
            self.out.setPlainText(str(ex))

    def run_to_cursor(self):
        """Ctrl+F10: continue and stop on the cursor line, leaving no breakpoint behind."""
        ed = self.mw.current_editor()
        if ed is None or not getattr(ed, "file_path", None):
            self._say(T("open a saved file first | افتح ملفًا محفوظًا أولًا"))
            return False
        line = ed.getCursorPosition()[0]
        if self.client is None or not self._stopped:
            if line not in ed.breakpoint_lines():
                ed.toggle_breakpoint(line)
            self._say(T("no live session - a breakpoint is set on line %d | "
                                    "لا توجد جلسة قيد التشغيل. تم وضع نقطة توقف عند السطر %d" % (line + 1, line + 1)))
            return False
        self._temp_bp = None
        if line not in ed.breakpoint_lines():
            ed.toggle_breakpoint(line)   # pushed through _bp_changed
            self._temp_bp = (ed.file_path, line)
        self._stopped = False
        self._step("continue")
        return True

    def _drop_temp_bp(self):
        """Remove the breakpoint run-to-cursor added, once it has done its job."""
        tb = getattr(self, "_temp_bp", None)
        if not tb:
            return
        self._temp_bp = None
        ed = self._editor_for(tb[0])
        if ed is not None and tb[1] in ed.breakpoint_lines():
            ed.toggle_breakpoint(tb[1])

    def _thread_id(self):
        try:
            th = self.client.threads()
            return th[0]["id"] if th else 1
        except DAPError:
            return 1

    # ---------------- events from the adapter ----------------
    def _on_event(self, name, body):
        if name == "__error__":
            self.out.setPlainText(T("debug adapter error | خطأ في محوّل التصحيح")
                                  + ": " + body.get("message", "?"))
        elif name == "initialized" and getattr(self, "_pending_launch", None):
            path, lines = self._pending_launch
            self._pending_launch = None
            try:
                bps = dict(getattr(self, "_all_bps", {}) or {})
                if lines:
                    bps.setdefault(path, lines)
                metas = getattr(self, "_all_bps_meta", {}) or {}
                for fp, ls in bps.items():
                    if ls:
                        self.client.set_breakpoints(fp, ls, metas.get(fp))
                try:   # 3.59.2: stop on exceptions according to the two switches
                    self.client.set_exception_breakpoints(self.exception_filters())
                except DAPError:
                    pass
                self.client.request("configurationDone")
            except DAPError as ex:
                self.out.setPlainText(str(ex))
        elif name == "stopped":
            self._stopped = True
            self._stop_reason = body.get("reason", "")
            self._refresh_stack(body.get("threadId") or self._thread_id())
            self._set_stepping(True)
            self._update_status(body)
            self._drop_temp_bp()
        elif name == "output":
            if body.get("category") == "telemetry":
                return  # adapter internals (ptvsd/debugpy banners), not the program's output
            text = (body.get("output") or "").rstrip()
            if text:
                self.out.setPlainText(self.out.toPlainText() + ("\n" if self.out.toPlainText() else "") + text)
        elif name in ("terminated", "exited"):
            code = body.get("exitCode") if isinstance(body, dict) else None
            self.out.appendPlainText("\n" + T("debug session ended | انتهت جلسة التصحيح")
                                     + (T("  (exit %s) |  (كود الخروج %s)" % (code, code)) if code is not None else ""))
            set_textT(self.status, "Session ended. Press start to debug again. | انتهت الجلسة. انقر زر بدء للتنقيح من جديد.")
            self._set_session_ui(False)
            self._stopped = False
            self._clear_current_line()
            if name == "terminated" and self.client is not None:
                cl, self.client = self.client, None
                try:
                    cl.disconnect()
                except Exception:
                    pass

    def _refresh_stack(self, thread_id):
        if self.client is None:
            return
        try:
            self._frames = self.client.stack_trace(thread_id)
        except DAPError as ex:
            self.out.setPlainText(str(ex))
            return
        self.stack.clear()
        for fr in self._frames:
            src = (fr.get("source") or {})
            label = src.get("name") or (src.get("path") or "?").rsplit("/", 1)[-1]
            QListWidgetItem("%s  %s:%s" % (fr.get("name", "?"), label, fr.get("line", "?")),
                            self.stack)
        if self._frames:
            self.stack.setCurrentRow(0)
            self._show_frame(0)

    def _frame_picked(self, row):
        if row >= 0:
            self._show_frame(row)

    def _show_frame(self, row):
        if self.client is None or row >= len(self._frames):
            return
        fr = self._frames[row]
        self._frame_id = fr.get("id")
        self._refresh_watches()
        self.vars.clear()
        try:
            for sc in self.client.scopes(fr["id"]):
                node = QTreeWidgetItem(self.vars, [sc.get("name", "?"), ""])
                node.setData(0, Qt.UserRole, sc.get("variablesReference", 0))
                node.setChildIndicatorPolicy(
                    QTreeWidgetItem.ShowIndicator if sc.get("variablesReference") else QTreeWidgetItem.DontShowIndicator)
        except DAPError:
            pass
        # open the locals scope at every stop so a stopped program shows its values at once
        try:
            tops = [self.vars.topLevelItem(i) for i in range(self.vars.topLevelItemCount())]
            pick = [n for n in tops if "local" in n.text(0).lower()] or tops[:1]
            for n in pick[:1]:
                if n.data(0, Qt.UserRole):
                    n.setExpanded(True)
                    self._expand_var(n)
        except Exception:
            pass
        # jump the editor to the stopped line
        src = (fr.get("source") or {}).get("path")
        line = fr.get("line")
        if src and line:
            try:
                self.mw.open_path(src)
                ed = self.mw.current_editor()
                if ed is not None:
                    self._mark_current_line(ed, int(line) - 1)
            except Exception:
                pass

    def _expand_var(self, node):
        if self.client is None or node.childCount() or node.data(0, Qt.UserRole) in (None, 0):
            return
        try:
            for v in self.client.variables(node.data(0, Qt.UserRole)):
                child = QTreeWidgetItem(node, [v.get("name", "?"), v.get("value", "")])
                ref = v.get("variablesReference", 0)
                child.setData(0, Qt.UserRole, ref)
                child.setChildIndicatorPolicy(
                    QTreeWidgetItem.ShowIndicator if ref else QTreeWidgetItem.DontShowIndicator)
        except DAPError:
            pass

    # ---------------- editor current-line marker ----------------
    def _mark_current_line(self, ed, line):
        from .editor import DEBUG_LINE_MARK
        self._clear_current_line()
        ed.SendScintilla(ed.SCI_MARKERADD, line, DEBUG_LINE_MARK)
        ed.setCursorPosition(line, 0)
        ed.ensureLineVisible(line)
        self._marked = (ed, line)

    def _clear_current_line(self):
        marked = getattr(self, "_marked", None)
        if marked:
            ed, line = marked
            try:
                from .editor import DEBUG_LINE_MARK
                ed.SendScintilla(ed.SCI_MARKERDELETE, line, DEBUG_LINE_MARK)
            except Exception:
                pass
            self._marked = None

    # ---------------- breakpoints, watch, hover (3.57) ----------------
    def refresh_breakpoints(self):
        """List every breakpoint in the open files: name, line, condition or log text."""
        self.bps.clear()
        try:
            editors = [self.mw.tabs.widget(i) for i in range(self.mw.tabs.count())]
        except Exception:
            editors = []
        for ed in editors:
            fp = getattr(ed, "file_path", None)
            if not fp or not hasattr(ed, "breakpoint_lines"):
                continue
            metas = ed.breakpoint_meta() if hasattr(ed, "breakpoint_meta") else {}
            for line in ed.breakpoint_lines():
                m = metas.get(line, {}) or {}
                if m.get("condition"):
                    label = "if " + m["condition"]
                elif m.get("logMessage"):
                    label = T("log: | سجل: ") + m["logMessage"]
                else:
                    label = ""
                it = QTreeWidgetItem(["%s:%d" % (fp.rsplit("/", 1)[-1], line + 1), label])
                it.setData(0, Qt.UserRole, (fp, line))
                it.setToolTip(0, fp)
                self.bps.addTopLevelItem(it)

    def _bp_activate(self, item, _col=0):
        """Click a breakpoint: open its file and put the cursor on the line."""
        data = item.data(0, Qt.UserRole) if item is not None else None
        if not data:
            return
        fp, line = data
        try:
            self.mw.open_path(fp)
            ed = self.mw.current_editor()
            if ed is not None:
                ed.setCursorPosition(line, 0)
                ed.setFocus()
        except Exception as ex:
            self.out.setPlainText(str(ex))

    def _editor_for(self, fp):
        try:
            for i in range(self.mw.tabs.count()):
                ed = self.mw.tabs.widget(i)
                if getattr(ed, "file_path", None) == fp:
                    return ed
        except Exception:
            pass
        return None

    def _bp_remove_selected(self):
        it = self.bps.currentItem()
        data = it.data(0, Qt.UserRole) if it is not None else None
        if not need(self, data, "Pick a breakpoint in the list first. | اختر نقطة توقف من القائمة أولًا."):
            return
        ed = self._editor_for(data[0])
        if ed is not None:
            ed.toggle_breakpoint(data[1])
        else:
            self.refresh_breakpoints()

    def _bp_remove_all(self):
        if not need(self, self.bps.topLevelItemCount(),
                    "No breakpoints to remove. | لا توجد نقاط توقف لحذفها."):
            return
        for i in range(self.bps.topLevelItemCount()):
            data = self.bps.topLevelItem(i).data(0, Qt.UserRole)
            if not data:
                continue
            ed = self._editor_for(data[0])
            if ed is not None and data[1] in ed.breakpoint_lines():
                ed.toggle_breakpoint(data[1])
        self.refresh_breakpoints()

    def _bp_changed(self, ed):
        """Gutter / F9 toggle while a session is live: push the file's full set."""
        self.refresh_breakpoints()
        path = getattr(ed, "file_path", None)
        if self.client is None or not path:
            return
        try:
            self.client.set_breakpoints(path, [l + 1 for l in ed.breakpoint_lines()],
                                        {l + 1: m for l, m in ed.breakpoint_meta().items()})
        except DAPError as ex:
            self.out.setPlainText(str(ex))

    def _eval(self, expr, context):
        if self.client is None or not self._stopped or self._frame_id is None:
            return None
        try:
            body = self.client.evaluate(expr, self._frame_id, context)
        except DAPError as ex:
            return "<%s>" % str(ex).splitlines()[0][:120]
        return body.get("result", "")

    def _hover_value(self, expr):
        return self._eval(expr, "hover")

    def _add_watch(self):
        expr = self.watch_in.text().strip()
        if not expr:
            return
        self.watch_in.clear()
        QTreeWidgetItem(self.watch, [expr, ""])
        self._refresh_watches()

    def _remove_watch(self, item):
        self.watch.takeTopLevelItem(self.watch.indexOfTopLevelItem(item))

    def _refresh_watches(self):
        for i in range(self.watch.topLevelItemCount()):
            it = self.watch.topLevelItem(i)
            v = self._eval(it.text(0), "watch")
            it.setText(1, "" if v is None else v)
