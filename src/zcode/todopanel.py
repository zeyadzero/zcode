"""TODO tree: scan the workspace for TODO/FIXME/HACK/XXX; double-click jumps."""
import os
import re
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTreeWidget,
                                QTreeWidgetItem, QLabel, QToolBar, QAction, QSizePolicy, QToolButton)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from .i18n import T, set_textT

RX = re.compile(r"\b(TODO|FIXME|HACK|XXX|BUG)\b[:\s]?(.*)")
SKIP = (".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build")
EXTS = (".py", ".js", ".ts", ".go", ".c", ".cpp", ".cc", ".h", ".hpp", ".cs", ".sh",
        ".java", ".rs", ".rb", ".php", ".yaml", ".yml", ".html", ".css", ".sql", ".md")


def scan_todos(root, max_hits=2000):
    hits = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for fn in files:
            if not fn.lower().endswith(EXTS):
                continue
            fp = os.path.join(dirpath, fn)
            try:
                with open(fp, encoding="utf-8", errors="ignore") as f:
                    for i, line in enumerate(f, 1):
                        m = RX.search(line)
                        if m:
                            hits.append((fp, i, m.group(1), m.group(2).strip() or line.strip()))
                            if len(hits) >= max_hits:
                                return hits
            except OSError:
                continue
    return hits


class _ScanWorker(QThread):
    """Row 308: the scan leaves the main thread.

    scan_todos walks the whole project and runs ~340k regex calls on it, and it
    used to run inside the window build, so the window could not paint until it
    was done. A thread means the window paints first and the list fills when the
    answers are in; the panel says it is scanning in the meantime, because an
    empty panel that fills a second later reads as a bug.
    """

    done = pyqtSignal(list)

    def __init__(self, root, parent=None):
        super().__init__(parent)
        self.root = root

    def run(self):
        try:
            hits = scan_todos(self.root)
        except Exception:
            hits = []
        self.done.emit(hits)


class TodoPanel(QWidget):
    def __init__(self, get_cwd, open_at_line, parent=None):
        super().__init__()
        self.get_cwd = get_cwd
        self.open_at_line = open_at_line
        lay = QVBoxLayout(self)
        # Row 430: the rescan control belongs in the tab's toolbar. As a button in a row with
        # the count label it sat flush against the right-aligned text and read as if it covered
        # it (owner, 17 Dec 13:34). The count label keeps a row of its own.
        bar = QToolBar()
        bar.setObjectName("todoBar")
        bar.setStyleSheet("QToolBar{background:transparent;border:none;}")
        bar.setMovable(False)
        bar.setFloatable(False)
        self.act_rescan = QAction("مسح المشروع | rescan", self)
        self.act_rescan.setObjectName("todoRescan")
        self.act_rescan.triggered.connect(self.scan)
        # a compact tool button, not a stretched bar-wide box (the app stylesheet stretches a
        # lone toolbar action across the row, which read as a banner over the content)
        _btn = QToolButton()
        _btn.setDefaultAction(self.act_rescan)
        _btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        _btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        bar.addWidget(_btn)
        _sp = QWidget()
        _sp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar.addWidget(_sp)
        lay.addWidget(bar)
        self.count = QLabel("")
        self.count.setContentsMargins(6, 0, 6, 0)
        lay.addWidget(self.count)
        hint = QLabel("Scans the project for TODO/FIXME comments; double-click a note to jump to it. | "
                      "يفحص المشروع بحثًا عن تعليقات TODO/FIXME؛ انقر مرتين على أي ملاحظة للانتقال إليها.")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        lay.addWidget(hint)
        self.tree = QTreeWidget()
        # Row 428: the number comes first and the column is widened to its contents. In an RTL
        # window Qt elides the TAIL of a cell, and the tail was the line number - the one value
        # this column exists for (the 17 Dec 13:23 frame showed "...README.md" for line 26).
        self.tree.setHeaderLabels(["Tag | الوسم", "Ln · File | سطر · ملف", "Text | النص"])
        self.tree.setColumnWidth(0, 60)
        self.tree.itemDoubleClicked.connect(self._jump)
        lay.addWidget(self.tree, 1)
        self._worker = None
        self._root = None
        # Row 415: the scan runs in a QThread. An app that quits while it is still walking the
        # project destroys a live QThread and Qt aborts the process at exit - after the window
        # closed and after smoke_boot printed OK, so the gate went red on a passing test. The
        # scan at exit named it: "1 thread(s) still running at exit: _ScanWorker".
        _app = QApplication.instance()
        if _app is not None:
            _app.aboutToQuit.connect(self.shutdown)
        self.scan()   # says "open a project first" or "scanning", never an empty final table

    def shutdown(self):
        """Wait for the scan so the process can exit cleanly (row 415)."""
        w = getattr(self, "_worker", None)
        try:
            if w is not None and w.isRunning():
                w.wait(5000)
        except RuntimeError:
            pass                      # the C++ object is already gone

    def scan(self):
        root = self.get_cwd()
        if not root or not os.path.isdir(root):
            # no project open: say so, the way the Git panel does
            self.tree.clear()
            set_textT(self.count, "open a project first - File > Open folder | "
                                  "افتح مشروع الأول - File > Open folder")
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self._root = root
        self.tree.clear()
        set_textT(self.count, "scanning... | جارٍ الفحص...")
        w = _ScanWorker(root, self)
        w.done.connect(self._fill)
        w.finished.connect(self._scan_finished)
        w.finished.connect(w.deleteLater)
        self._worker = w
        w.start()

    def _scan_finished(self):
        """Row 317: keep the handle honest. `deleteLater` frees the C++ object
        when the thread ends, and `self._worker` still pointed at it, so the
        rescan button raised "wrapped C/C++ object of type _ScanWorker has been
        deleted" instead of scanning again."""
        self._worker = None

    def _fill(self, hits):
        root = self._root
        self.tree.clear()
        for fp, ln, tag, text in hits:
            it = QTreeWidgetItem([tag, "%d · %s" % (ln, os.path.relpath(fp, root)), text[:140]])
            it.setData(0, Qt.UserRole, (fp, ln))
            self.tree.addTopLevelItem(it)
        if hits:
            # Row 428: fit the column to what it paints, header included. A fixed 104px column
            # elided "README.md:26" (needs 133px) and its own header (needs 146px).
            fm = self.tree.fontMetrics()
            need = fm.horizontalAdvance(self.tree.headerItem().text(1))
            for i in range(self.tree.topLevelItemCount()):
                need = max(need, fm.horizontalAdvance(self.tree.topLevelItem(i).text(1)))
            self.tree.setColumnWidth(1, max(self.tree.columnWidth(1), need + 16))
            set_textT(self.count, "%d notes | الملاحظات: %d" % (len(hits), len(hits)))
        else:
            set_textT(self.count,
                      "0 notes - no TODO/FIXME in %s | لا ملاحظات - لا يوجد TODO/FIXME في %s"
                      % (root, root))

    def _jump(self, item, _c=0):
        data = item.data(0, Qt.UserRole)
        if data:
            self.open_at_line(data[0], data[1])
