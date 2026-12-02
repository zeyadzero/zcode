"""Debug panel (3.48): real DAP sessions against real debug adapters.

The editor's gutter breakpoints (3.24.5) are collected and sent through DAP
setBreakpoints before launch. Python debugging runs through debugpy's adapter
(optional: pip install debugpy) - when it is missing the panel says so plainly
and Start falls back to the terminal debugger (pdb / bash -x / dlv / gdb).
Nothing is simulated: every stack frame and variable comes from the adapter.
"""
from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QTreeWidget, QTreeWidgetItem, QSplitter,
)
from .i18n import T, set_textT
from .panels import OutputBox
from .dap import DAPClient, DAPError, python_adapter_cmd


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

        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.start_btn = QPushButton("start | ابدأ")
        self.start_btn.setObjectName("accent")
        self.start_btn.clicked.connect(self.start)
        row.addWidget(self.start_btn)
        self._step_buttons = []
        for label, cmd in (("continue | كمّل", "continue"), ("pause | وقّف", "pause"),
                           ("over | فوق", "next"), ("into | جوّا", "stepIn"),
                           ("out | برّا", "stepOut")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: self._step(c))
            b.setEnabled(False)
            row.addWidget(b)
            self._step_buttons.append(b)
        stop = QPushButton("stop | إيقاف")
        stop.clicked.connect(self.stop)
        row.addWidget(stop)
        row.addStretch(1)
        lay.addLayout(row)

        split = QSplitter(Qt.Horizontal)
        left = QVBoxLayout()
        split_left = QWidget(); split_left.setLayout(left)
        left.addWidget(QLabel("call stack | الاستدعاءات:"))
        self.stack = QListWidget()
        self.stack.currentRowChanged.connect(self._frame_picked)
        left.addWidget(self.stack, 1)
        split.addWidget(split_left)
        rightw = QVBoxLayout()
        split_right = QWidget(); split_right.setLayout(rightw)
        rightw.addWidget(QLabel("variables | المتغيرات:"))
        self.vars = QTreeWidget()
        self.vars.setHeaderLabels(["name | الاسم", "value | القيمة"])
        self.vars.itemExpanded.connect(self._expand_var)
        rightw.addWidget(self.vars, 1)
        split.addWidget(split_right)
        split.setSizes([300, 400])
        lay.addWidget(split, 1)

        self.out = OutputBox()
        self.out.setMaximumHeight(90)
        lay.addWidget(self.out)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        if python_adapter_cmd() is None:
            set_textT(self.note,
                      "Python debugging needs debugpy: pip install debugpy. Until then Start uses the terminal "
                      "debugger (pdb / bash -x / gdb). | تصحيح بايثون محتاج debugpy: pip install debugpy. "
                      "لحد ما يتسطب، ابدأ هيستخدم ديبجر الطرفية (pdb / bash -x / gdb).")

    # ---------------- session lifecycle ----------------
    def start(self):
        ed = self.mw.current_editor()
        if not ed or not ed.file_path:
            self.out.setPlainText(T("save the file first | احفظ الملف الأول"))
            return
        path = ed.file_path
        cmd = python_adapter_cmd()
        if cmd is None or not path.lower().endswith(".py"):
            # honest fallback: the terminal debugger we already had
            self.out.setPlainText(T(
                "no DAP adapter for this file - using the terminal debugger | "
                "مفيش محوّل DAP للملف ده - هنستخدم ديبجر الطرفية"))
            self.mw.debug_current()
            return
        self.stop()
        self.mw.save_current()
        lines = [l + 1 for l in ed.breakpoint_lines()]  # scintilla is 0-based
        try:
            self.client = DAPClient(cmd, on_event=self._bridge.event.emit)
            self.client.initialize()
            # debugpy: launch response is deferred, and setBreakpoints is only
            # accepted after the adapter's 'initialized' event - so launch is
            # async and the rest of the handshake happens in _on_event.
            self._pending_launch = (path, lines)
            self.client.request_async("launch",
                                      {"program": path, "stopOnEntry": False,
                                       "console": "internalConsole", "justMyCode": True})
        except DAPError as ex:
            self.out.setPlainText(T("debug session failed | فشلت جلسة التصحيح") + ": " + str(ex))
            self.client = None
            return
        self.out.setPlainText(
            T("debugging | تصحيح") + ": " + path +
            (T(" - %d breakpoint(s) | - %d نقطة توقف" % (len(lines), len(lines))) if lines else ""))
        for b in self._step_buttons:
            b.setEnabled(True)

    def stop(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None
        for b in self._step_buttons:
            b.setEnabled(False)
        self.stack.clear()
        self.vars.clear()
        self._clear_current_line()

    def _step(self, command):
        if self.client is None:
            return
        try:
            args = {} if command == "pause" else {"threadId": self._thread_id()}
            self.client.request(command, args)
            if command == "continue":
                self.out.setPlainText(T("running... | شغّال..."))
        except DAPError as ex:
            self.out.setPlainText(str(ex))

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
                if lines:
                    self.client.set_breakpoints(path, lines)
                self.client.request("configurationDone")
            except DAPError as ex:
                self.out.setPlainText(str(ex))
        elif name == "stopped":
            self._refresh_stack(body.get("threadId") or self._thread_id())
        elif name == "output":
            if body.get("category") == "telemetry":
                return  # adapter internals (ptvsd/debugpy banners), not the program's output
            text = (body.get("output") or "").rstrip()
            if text:
                self.out.setPlainText(self.out.toPlainText() + ("\n" if self.out.toPlainText() else "") + text)
        elif name in ("terminated", "exited"):
            self.out.setPlainText(T("debug session ended | انتهت جلسة التصحيح"))
            for b in self._step_buttons:
                b.setEnabled(False)
            self._clear_current_line()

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
        self.vars.clear()
        try:
            for sc in self.client.scopes(fr["id"]):
                node = QTreeWidgetItem(self.vars, [sc.get("name", "?"), ""])
                node.setData(0, Qt.UserRole, sc.get("variablesReference", 0))
                node.setChildIndicatorPolicy(
                    QTreeWidgetItem.ShowIndicator if sc.get("variablesReference") else QTreeWidgetItem.DontShowIndicator)
        except DAPError:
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
