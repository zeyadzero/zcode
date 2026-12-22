"""Z Code main window."""
import os
import shutil
import subprocess
import threading
from PyQt5.QtCore import QSettings, Qt, QTimer, QProcess, QUrl, QObject, pyqtSignal, QEvent
from PyQt5.QtGui import QIcon, QKeySequence, QPixmap, QColor, QFont
from PyQt5.QtWidgets import (QMainWindow, QTabWidget, QSplitter, QDockWidget,
                             QToolBar, QAction, QFileDialog, QMessageBox,
                             QLabel, QMenu, QInputDialog, QShortcut,
                             QApplication, QWidget, QVBoxLayout, QHBoxLayout, QColorDialog,
                             QLineEdit, QToolButton, QDialog, QScrollArea,
                             QGridLayout, QTreeWidget, QTreeWidgetItem,
                             QListWidget, QListWidgetItem, QPushButton, QFrame)
from .editor import CodeEditor
from .arabicview import ArabicTextEdit, looks_arabic
from .lspclient import LSPClient
from .explorer import short_home, FileExplorer
from .terminal import TerminalTabs
from .scrolltabs import ScrollTabs, LooseTabs
from .panels import DockerPanel, ComposePanel, K8sPanel, SSHPanel, AWSPanel, ToolsPanel
from .gittabs import GitTabsPanel
from .k8slive import K8sLivePanel
from .cryptopanel import CryptoPanel
from .linkpanel import LinkPanel
from .cronpanel import CronPanel
from .runbookpanel import RunbookPanel
from .linuxpanel import LinuxTabsPanel
from .generators import GENERATORS

# row 226: the Generate menu is grouped by what each generator makes, so no menu
# in the bar is taller than a laptop screen. The order here is the order shown.
GEN_GROUPS = (("containers", "Containers | حاويات"),
              ("k8s", "Kubernetes | كوبرنيتس"),
              ("ci", "CI/CD | التكامل"),
              ("cloud", "Cloud and IaC | السحابة"),
              ("system", "System and scripts | النظام"),
              ("languages", "Languages | لغات"),
              ("repo", "Repo files | ملفات الريبو"))

VIEW_GROUPS = (("panels", "Panels | اللوحات"),
               ("display", "Display | العرض"),
               ("navigate", "Navigate | التنقل"),
               ("document", "Document | المستند"),
               ("window", "Window and settings | النافذة والإعدادات"))

_GEN_KEYWORDS = (
    ("docker", "containers"), ("compose", "containers"), ("dockerignore", "containers"),
    ("k8s", "k8s"), ("kubernetes", "k8s"), ("helm", "k8s"),
    ("github actions", "ci"), ("gitlab", "ci"), ("jenkins", "ci"),
    ("terraform", "cloud"), ("ansible", "cloud"),
    ("systemd", "system"), ("bash", "system"), ("cron", "system"), ("makefile", "system"),
    ("python", "languages"), ("rust", "languages"), ("c++", "languages"),
    ("c#", "languages"), ("go main", "languages"), ("node", "languages"),
    ("javascript", "languages"), ("html", "languages"), ("css", "languages"),
    ("nginx", "repo"), ("gitignore", "repo"), ("readme", "repo"), ("package.json", "repo"),
    ("full-stack", "repo"),
)


def generator_group(name):
    """Which group a generator belongs to, from its own name.

    A name that matches nothing lands in the repo group rather than disappearing:
    a new generator must never be unreachable from the menu."""
    low = (name or "").lower()
    for word, group in _GEN_KEYWORDS:
        if word in low:
            return group
    return "repo"
from .preview import WebPreview, HAS_WEBENGINE
from .permspanel import PermsPanel
from .searchpanel import SearchPanel
from .quicktools import QuickTools
from . import gitplus, session as sessionmod, codeshot, plugins as pluginsmod
from .dashboard import Dashboard
from .logtabs import LogsTabsPanel
from .netpanel import NetworkTabsPanel
from .monitor import MonitorTabsPanel
from .snippetpanel import SnippetTabsPanel
from .toolbox import ToolboxPanel
from . import confirm
from .prompanel import MetricsPanel
from .diffpanel import DiffPanel
from .envmanager import EnvManager
from .iacpanel import IaCPanel
from .dockerbuilders import DockerBuilders
from .securityscan import SecurityScanPanel
from .multiserver import MultiServerPanel
from .shelltrace import ShellTracePanel
from .errorpanel import ErrorPanel
from .dbclient import DBPanel
from .httpclient import HttpClient
from .npmpanel import NpmPanel
from .mermaidpanel import MermaidPanel
from .zdraw import DrawPanel
from .netlab import NetLabPanel
from .todopanel import TodoPanel
from .outlinepanel import OutlinePanel, outline
from . import errors as errmod
from .livelint import LintWorker
from .jsontool import JsonYamlTool
from .palette import QuickOpenDialog, CommandPalette
from .theme import qss, THEMES, DEFAULT_THEME, LEGACY, is_dark, set_current


class _LazyToolPage(QWidget):
    """Stands in for a tool page that has not been opened yet (row 313)."""
    def __init__(self, name):
        super().__init__()
        self.zc_lazy_name = name


def _strip_button_rows(page, limit=400):
    """A row of buttons that no longer fits scrolls in its own strip, buttons at full width.

    Row 422 (main, 07:52): row 389 let the buttons shrink to 28 px, so every control sat inside
    the frame with an unreadable label - the same defect in a different dress. The rule is: a
    button never gets narrower than its own label, and a row that cannot fit scrolls instead.
    """
    from PyQt5.QtWidgets import (QScrollArea, QHBoxLayout, QWidget,
                                 QPushButton, QToolButton)
    from PyQt5.QtCore import Qt as _Qt
    btns = (QPushButton, QToolButton)
    strips = 0
    rows = page.findChildren(QHBoxLayout)
    for row in rows:
        items = [row.itemAt(i) for i in range(row.count())]
        ws = [it.widget() for it in items]
        if any(w is None for w in ws):
            continue                      # spacers or a nested layout live here: leave it alone
        bs = [w for w in ws if isinstance(w, btns)]
        if len(bs) < 2:
            continue
        # the buttons must be the tail of the row (Repo architecture: a path field and a skip
        # field, then nine buttons). Any other order is left alone rather than rearranged.
        tail = ws[len(ws) - len(bs):]
        if tail != bs:
            continue
        need = sum(w.sizeHint().width() for w in bs) + 6 * (len(bs) - 1)
        if need <= limit:
            continue
        if len(bs) != len(ws):
            # keep the fields where they are and give the button tail a strip of its own
            holder = QWidget()
            h = QHBoxLayout(holder)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            for w in bs:
                row.removeWidget(w)
                h.addWidget(w)
            strip = QScrollArea()
            strip.setWidgetResizable(True)
            strip.setFrameShape(QScrollArea.NoFrame)
            strip.setVerticalScrollBarPolicy(_Qt.ScrollBarAlwaysOff)
            strip.setHorizontalScrollBarPolicy(_Qt.ScrollBarAsNeeded)
            strip.setWidget(holder)
            strip.setFixedHeight(holder.sizeHint().height()
                                 + strip.horizontalScrollBar().sizeHint().height())
            row.addWidget(strip)
            strips += 1
            continue
        parent = row.parent()
        idx = parent.indexOf(row) if parent is not None else -1
        if idx < 0:
            continue
        parent.takeAt(idx)
        holder = QWidget()
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        for w in ws:
            h.addWidget(w)
        strip = QScrollArea()
        strip.setWidgetResizable(True)
        strip.setFrameShape(QScrollArea.NoFrame)
        strip.setVerticalScrollBarPolicy(_Qt.ScrollBarAlwaysOff)
        strip.setHorizontalScrollBarPolicy(_Qt.ScrollBarAsNeeded)
        strip.setWidget(holder)
        strip.setFixedHeight(holder.sizeHint().height()
                             + strip.horizontalScrollBar().sizeHint().height())
        parent.insertWidget(idx, strip)
        strips += 1
    return strips


def _scrolled(w):
    """Tools panels live in a short dock: let tall content scroll instead of clipping."""
    from PyQt5.QtWidgets import QScrollArea
    from PyQt5.QtCore import Qt as _Qt
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QScrollArea.NoFrame)
    # row 389 (main, 07:46): at 150% the interface font makes some pages ask for more than the
    # dock has again. A page that cannot fit must scroll sideways, never be cut off silently.
    sa.setHorizontalScrollBarPolicy(_Qt.ScrollBarAsNeeded)
    if w is not None:
        sa.setWidget(w)
    sa._zc_inner = w  # direct ref for tests/panels that reach in
    return sa


from .i18n import plural_pair
from .i18n import apply_language, pick, set_textT, T

# 3.92.6 (row 29): image types the file list previews in the app
IMG_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico",
            ".tif", ".tiff", ".pbm", ".pgm", ".ppm")

CURRENT_VERSION = "3.92.62"
AUTHOR_EMAIL = "zeyadzero250@gmail.com"


def _qt_builtin_slot(page, name):
    """True when `name` on this widget is Qt's own do-nothing slot (QTextBrowser.reload
    reloads the browser's source, not our page), so the reload button never reports
    success for a page that has nothing to reload."""
    from PyQt5.QtWidgets import QTextEdit, QTextBrowser
    for base in (QTextBrowser, QTextEdit):
        if isinstance(page, base):
            own = type(page).__dict__.get(name)
            if own is None or own is getattr(base, name, None):
                return True
    return False


class _UpdateBridge(QObject):
    result = pyqtSignal(dict)
    installed = pyqtSignal(str)
    error = pyqtSignal(str)
    install_done = pyqtSignal(int)
from . import icons, zrunbook
from .hub import HubHost

RUN_CMD = {
    ".py": "python3 '{f}'", ".sh": "bash '{f}'", ".bash": "bash '{f}'", ".zeroshell": "bash '{f}'",
    ".js": "node '{f}'", ".mjs": "node '{f}'", ".go": "go run '{f}'",
    ".c": "gcc '{f}' -o /tmp/zcode-run && /tmp/zcode-run",
    ".cpp": "g++ '{f}' -o /tmp/zcode-run && /tmp/zcode-run",
    ".cc": "g++ '{f}' -o /tmp/zcode-run && /tmp/zcode-run",
    ".cxx": "g++ '{f}' -o /tmp/zcode-run && /tmp/zcode-run",
    ".cjs": "node '{f}'",
    ".java": "java '{f}'",
    ".php": "php '{f}'",
    ".ts": "d=$(mktemp -d) && tsc --outDir \"$d\" '{f}'; node \"$d\"/$(basename '{f}' .ts).js",
    ".cs": "dotnet run",
    ".lua": "lua '{f}'", ".pl": "perl '{f}'", ".rb": "ruby '{f}'", ".r": "Rscript '{f}'",
    ".ps1": "pwsh -File '{f}'", ".jl": "julia '{f}'", ".exs": "elixir '{f}'",
    ".kts": "kotlin '{f}'", ".swift": "swift '{f}'", ".groovy": "groovy '{f}'",
    ".dart": "dart run '{f}'", ".scala": "scala '{f}'", ".tcl": "tclsh '{f}'",
    ".coffee": "coffee '{f}'", ".hs": "runghc '{f}'", ".m": "octave '{f}'",
}
DEBUG_CMD = {
    ".sh": "bash -x '{f}'", ".bash": "bash -x '{f}'", ".zeroshell": "bash -x '{f}'",
    ".py": "python3 -m pdb '{f}'",
    ".js": "node inspect '{f}'", ".mjs": "node inspect '{f}'",
    ".go": "dlv debug '{f}'",
    ".c": "gcc -g '{f}' -o /tmp/zcode-dbg && gdb -q -iex 'set pagination off' /tmp/zcode-dbg",
    ".cpp": "g++ -g '{f}' -o /tmp/zcode-dbg && gdb -q -iex 'set pagination off' /tmp/zcode-dbg",
    ".cc": "g++ -g '{f}' -o /tmp/zcode-dbg && gdb -q -iex 'set pagination off' /tmp/zcode-dbg",
    ".cs": "dotnet run",
    # row 318: a .m/.mm opened in the editor had no debugger at all, and neither did .php
    ".m": "lldb -- '{f}'",
    ".mm": "lldb -- '{f}'",
    ".php": "php -dxdebug.mode=debug -dxdebug.start_with_request=yes '{f}'",
}


class EditorTabs(QTabWidget):
    _i18n_skip = True  # tab titles are filenames/data
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabsClosable(True)
        self.setMovable(True)
        self.setDocumentMode(True)
        # keep tabs readable when the bar is squeezed: natural width + scroll
        # buttons, ellipsis at the end instead of clipping mid-filename
        from .fitbar import FitTabBar
        self.setObjectName("editorTabs")
        self.setTabBar(FitTabBar(self, min_width=96, paging=True))
        self.tabBar().setExpanding(False)
        self.tabBar().setElideMode(Qt.ElideMiddle)
        self.tabBar().setUsesScrollButtons(False)


def _log_window(line):
    """Row 289: what the window chrome did, in a file, wrapped. A windowed build
    has no stderr and a diagnostic that can raise is worse than none."""
    try:
        import time as _t
        d = os.path.join(os.path.expanduser("~"), ".cache", "z-code")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "window-chrome.log"), "a", encoding="utf-8") as f:
            f.write("%.1f %s\n" % (_t.time(), line))
    except Exception:
        pass


def _asset(*names):
    """The first of these paths that exists, frozen build or source tree."""
    import sys as _sys
    root = getattr(_sys, "_MEIPASS", None)
    here = os.path.dirname(os.path.abspath(__file__))
    for n in names:
        for base in (root, os.path.join(here, "..", ".."), os.path.join(here, "..")):
            if not base:
                continue
            p = os.path.join(base, n)
            if os.path.exists(p):
                return p
    return None


def _stage(label):
    """Row 307: a wall-clock mark between the sections of the window build.

    The profiler said three sections cost six seconds and the clock said the fix
    bought 1.2, so the profiler is not the guide any more. These marks write to
    the same startup log as main.py's, with the same start time, so the build
    becomes a list of sections with their own seconds - cold and warm, because
    cold is what a fresh install feels.
    """
    try:
        from . import startup
        startup.mark(label)
    except Exception:
        pass


_PT = {}
_PT_LAST = [None]


def _pt(name):
    """Row 313: which of the 106 statements in __init__ pays, one line each."""
    import time as _t
    now = _t.time()
    last = _PT_LAST[0]
    _PT_LAST[0] = now
    if last is not None:
        _PT[name] = _PT.get(name, 0.0) + (now - last)


_UI_BASE_FONT = None


def _ui_base_font():
    """The application font before any zoom, captured once per process (row 341)."""
    global _UI_BASE_FONT
    if _UI_BASE_FONT is None:
        _UI_BASE_FONT = QFont(QApplication.font())
    return _UI_BASE_FONT


class MainWindow(HubHost, QMainWindow):
    # --- row 313: a tool page is built when it is opened, not in __init__ ----
    def _defer_tool(self, name, factory):
        """Register a tool page to be built on its first open.

        Measured 14 Dec (machinery/census_313.py): 4389 of the program's 6902
        widgets belonged to the 56 tool tabs before the first paint, 64% of them
        to tabs the user had not opened, and the same build costs 7.26s on
        Windows against 1.72-1.95s here - so the price is per widget.
        """
        self._lazy_tools[name] = factory

    def __getattr__(self, name):
        lazy = self.__dict__.get("_lazy_tools")
        if lazy and name in lazy:
            factory = lazy.pop(name)
            widget = factory()
            self.__dict__[name] = widget
            return widget
        raise AttributeError(name)

    def _term_command(self, c):
        """Run a command in a fresh terminal tab and bring the dock up."""
        self.terminal_dock.setVisible(True)
        self.bottom_tabs.setCurrentWidget(self.terminal)
        self.terminal.new_tab()
        self.terminal.run_command(c)

    def _enable_lazy_tools(self):
        """From the first event-loop turn on, a tab that is shown builds its page."""
        self._lazy_ready = True
        self._lang_ready = True
        self._materialize_tool_tab(self.tools_tabs.currentIndex())
        # Row 313: the paint mark alone would flatter the change, because the
        # first page is built right after it. This mark is the honest one: the
        # window has painted AND its first tool page exists.
        try:
            from . import startup as _st
            _st.mark("lazy: first tool page built")
            _top = sorted(_PT.items(), key=lambda kv: -kv[1])[:8]
            _st.mark("PANELS after first open "
                     + " | ".join("%s %.2fs" % (k, v) for k, v in _top))
        except Exception:
            pass

    def _tool_page(self, name):
        """The page for a tool tab, with its attribute name stamped on it.

        ToolGroups reorders tabs, so the name cannot live in an index: it rides
        on the page, which is what key_of reads back.
        """
        if name in getattr(self, "_lazy_tools", {}):
            page = _LazyToolPage(name)
            page.zc_tool_name = name
            return page
        inner = getattr(self, name)
        inner.zc_tool_name = name
        return _scrolled(inner)

    def _materialize_tool_tab(self, idx):
        """Swap a placeholder for the real page the first time the tab is shown."""
        tabs = getattr(self, "tools_tabs", None)
        if tabs is None or idx is None or idx < 0:
            return
        if not self.__dict__.get("_lazy_ready"):
            # ToolGroups hides tabs while it is being built, and every hide makes
            # another tab current: materialising there built four panels during
            # __init__ for no reason. The switch is opened once the event loop runs.
            return
        page = tabs.widget(idx)
        name = getattr(page, "zc_lazy_name", None)
        if not name:
            return
        # not tabs.tabText(idx): the fit bar blanks the label in its icon mode, and the tab then
        # came back from the swap with no name at all (row 328: K8s, Security, DotNet and Link
        # disappeared from the Hub and could not be opened again).
        title = self._tab_title(tabs, idx) if hasattr(self, "_tab_title") else tabs.tabText(idx)
        icon, tip = tabs.tabIcon(idx), tabs.tabToolTip(idx)
        inner = getattr(self, name)
        inner.zc_tool_name = name
        # row 389: a tab widget inside a tool page takes its floor from its widest page, so
        # Network asked for 1091 px and K8s for 879 inside a 606 px dock, with no scrollbar
        # and no way to reach the right-hand controls. The container is told to ignore that
        # demand, which is what the outer strip already does (fitbar.py, row 399).
        _mut389 = os.environ.get("ZC_MUTATE_389") == "1"
        _mut422 = os.environ.get("ZC_MUTATE_422") == "1"   # outside the try (owner, 20 Dec 02:07)
        try:
            from PyQt5.QtWidgets import QTabWidget as _QTW, QSizePolicy as _QSP
            if not _mut389:
                for _tw in inner.findChildren(_QTW):
                    _tw.setSizePolicy(_QSP.Ignored, _tw.sizePolicy().verticalPolicy())
                    _tw.setMinimumWidth(0)
            # row 422: the buttons keep the width their own label needs; a row of them that no
            # longer fits scrolls in a strip of its own (Runbook 1007, Compose 769, Repo 828).
            if _mut422:
                # the state row 422 was written about: the buttons are left to shrink to the
                # 28 px row 389 gave them, so their own labels no longer fit
                from PyQt5.QtWidgets import QPushButton as _QPB
                for _b in inner.findChildren(_QPB):
                    _b.setMaximumWidth(28)
            else:
                _strip_button_rows(inner)
        except Exception:
            pass
        real = _scrolled(inner)
        tabs.blockSignals(True)
        try:
            tabs.removeTab(idx)
            tabs.insertTab(idx, real, icon, title)
            tabs.setTabToolTip(idx, tip)
        finally:
            tabs.blockSignals(False)
        # The swap was done with signals blocked, so ToolGroups still maps this key to the
        # placeholder that has just been removed: its group filter then treats the real page as
        # a stranger and hides its tab (row 328: JWT was in "More", the bar said More, and the
        # tab stayed hidden). Re-scan the pages, then let the filter look at them again.
        tg = getattr(self, "tool_groups", None)
        if tg is not None:
            # Map the key onto the page that is really in the tab now, so the group's own
            # bookkeeping (_select, group_of) can find it again. Nothing more: a full _scan()
            # here runs inside currentChanged and re-entering the group model from there is
            # how a segfault gets made.
            k = getattr(inner, "zc_tool_name", None)
            if k and k in tg.pages:
                tg.pages[k] = tabs.widget(idx)
        tabs.setCurrentIndex(idx)

    def _apply_platform_window(self):
        """Row 289: the icon and the dark title bar on Windows."""
        icon = _asset(os.path.join("assets", "z-code.ico"), os.path.join("assets", "z-code.png"))
        if icon:
            self.setWindowIcon(QIcon(icon))
            _log_window("icon %s" % icon)
        else:
            _log_window("no icon asset found")
        if os.name != "nt":
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            value = ctypes.c_int(1)
            for attr in (20, 19):
                r = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    ctypes.c_void_p(hwnd), ctypes.c_int(attr),
                    ctypes.byref(value), ctypes.sizeof(value))
                _log_window("DwmSetWindowAttribute(%d) -> %d" % (attr, r))
                if r == 0:
                    return
        except Exception as ex:
            _log_window("dark title bar failed: %r" % (ex,))

    def __init__(self, start_dir=None):
        self._lazy_tools = {}       # row 313: name -> factory, built on first open
        super().__init__()
        _PT_LAST[0] = __import__("time").time()
        _stage("build: super().__init__")
        from .envpath import apply_to_environ
        apply_to_environ()   # one PATH for the app, the terminal tabs and every Run
        from .busy import install_subprocess_feedback, install_qprocess_feedback
        install_subprocess_feedback(self)
        install_qprocess_feedback(self)   # 3.90.3: no silent UI-thread command
        # row 379: every save dialog starts in the folder last used for that kind of save, never in
        # the process's working directory (a bare "document.pdf" made Qt use it)
        from .savepaths import install as _install_save_folder
        _install_save_folder()
        self.mode = DEFAULT_THEME
        _pt("mode")
        self.lang = "en"
        _pt("lang")
        try:   # language first, so panels built below (terminal banner) start in it
            from . import i18n as _i18n
            _l = str(QSettings("Zeyad", "Z Code").value("lang", "en") or "en")
            _i18n._CURRENT = _l if _l in ("ar", "en") else "en"
            # the window state and the i18n module never disagree while the panels are
            # built: a panel that reads either one at construction time gets the saved
            # language, not the default. _restore_settings() re-reads it later, harmlessly.
            self.lang = _i18n._CURRENT
        except Exception:
            pass
        self._active_editor = None
        _pt("_active_editor")
        self._icon_actions = []   # (action, icon_name) re-tinted per theme
        _pt("_icon_actions")
        self.setWindowTitle("Z Code")
        # Row 289: on Windows the window carried the default Qt icon and the light
        # title bar, so it did not look like the program that was installed. The
        # icon is the same asset the exe is built with; the dark title bar is one
        # DWM attribute (20 on Windows 11, 19 on 10) that fails quietly on an old
        # build and leaves a line in the log when it does.
        try:
            self._apply_platform_window()
        except Exception as _ex:
            _log_window("window chrome skipped: %r" % (_ex,))
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        self.resize(min(1440, scr.width() - 40) if scr else 1440, min(900, scr.height() - 60) if scr else 900)
        home = start_dir or os.path.expanduser("~")

        # center: two editor groups for split view
        self.tabs = EditorTabs()
        _pt("tabs")
        self.tabs.setElideMode(Qt.ElideMiddle)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.tabs2 = EditorTabs()
        _pt("tabs2")
        self.tabs2.setElideMode(Qt.ElideMiddle)
        self.tabs2.tabCloseRequested.connect(self.close_tab)
        self.tabs2.currentChanged.connect(self._tab_changed)
        self.tabs2.hide()

        # left: explorer
        # Row 313: "explorer 2.82s" while its own model/setRootPath/setRootIndex read
        # 0.02s in total, so the bracket is not measuring the explorer. These two
        # marks say what actually sits inside it.
        _stage("before explorer")
        self.explorer = FileExplorer(home)
        _stage("after explorer")
        _pt("explorer")
        self.explorer_dock = QDockWidget("Files | الملفات", self)
        _pt("explorer_dock")
        self.explorer_dock.setObjectName("explorerDock")
        self.explorer_dock.setWidget(self.explorer)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.explorer_dock)
        self.explorer.file_open.connect(self.open_path)
        self.explorer.cwd_changed.connect(self._cwd_changed)
        self.explorer.terminal_here.connect(lambda d: self._run_in_terminal("true", cwd=d))
        self.explorer.path_renamed.connect(self._explorer_renamed)
        self.explorer.path_deleted.connect(self._explorer_deleted)

        # right: tools tabs
        self.tools_tabs = ScrollTabs()
        _pt("tools_tabs")
        # row 276: the tab's own right-click menu, where the user picks its icon
        self.tools_tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tools_tabs.customContextMenuRequested.connect(self._tool_tab_menu)
        # reload control for the tool page that is showing (asked for at 04:16)
        self.reload_tool_b = QToolButton(self.tools_tabs)
        _pt("reload_tool_b")
        self.reload_tool_b.setText("\u27f3")
        self.reload_tool_b.setToolTip("أعد تحميل الأداة الحالية | reload the current tool page")
        self.reload_tool_b.setAutoRaise(True)
        self.reload_tool_b.clicked.connect(self.reload_current_tool)
        # 3.92.x (row 65): pinning was only reachable from the tab's right-click menu.
        # A star in the corner does the same thing with one click, and Ctrl+Alt+P
        # does it from the keyboard (Ctrl+Shift+P is already the command palette);
        # the tooltip says which way it will go.
        self.pin_tool_b = QToolButton(self.tools_tabs)
        _pt("pin_tool_b")
        self.pin_tool_b.setObjectName("pinTool")
        self.pin_tool_b.setAutoRaise(True)
        self.pin_tool_b.clicked.connect(self.toggle_pin_current_tool)
        self.tools_tabs.currentChanged.connect(lambda *_: self._sync_pin_button())
        _corner = QWidget(self.tools_tabs)
        _cl = QHBoxLayout(_corner)
        _cl.setContentsMargins(0, 0, 0, 0); _cl.setSpacing(0)
        _cl.addWidget(self.pin_tool_b); _cl.addWidget(self.reload_tool_b)
        self.tools_tabs.setCornerWidget(_corner, Qt.TopRightCorner)
        def _make_git_panel():
            _p = GitTabsPanel(lambda: self.explorer.root_path, self._pick_project_root)
            _pt("git_panel")
            _p.open_diff = self.open_diff
            _p.open_path = self.open_path
            return _p
        self._defer_tool("git_panel", _make_git_panel)
        self._defer_tool("docker_panel",
                         lambda: (_pt("docker_panel"), DockerPanel(run_in_terminal=lambda c: self.terminal.run_command(c)))[1])
        self._defer_tool("compose_panel",
                         lambda: (_pt("compose_panel"), ComposePanel(lambda: self.explorer.root_path, self._pick_project_root))[1])
        self._k8s_lbl = QLabel()
        _pt("_k8s_lbl")
        self._k8s_lbl.setToolTip(T("Kubernetes: current context / cluster / namespace | الكونتكست الحالي"))

        def _k8s_status(pair, lbl=self._k8s_lbl):
            # the pair, not one side of it: the status bar has to follow a language switch too
            set_textT(lbl, pair)
            lbl.setVisible(not pair.startswith("⎈ no") and "kubeconfig" not in pair)

        def _make_k8s_panel():
            _stage("before k8s_panel")
            _p = K8sLivePanel(lambda: self.explorer.root_path, self._pick_project_root,
                              run_in_terminal=lambda c: self.terminal.run_command(c))
            _stage("after k8s_panel")
            _pt("k8s_panel")
            _p.ctxbar.state_changed.connect(_k8s_status)
            _k8s_status(getattr(_p.ctxbar.label, "_i18n_orig", _p.ctxbar.label.text()))
            _p.live.term_command.connect(self._term_command)
            return _p
        self._defer_tool("k8s_panel", _make_k8s_panel)
        self.statusBar().addPermanentWidget(self._k8s_lbl)
        def _make_ssh_panel():
            _p = SSHPanel()
            _pt("ssh_panel")
            _p.open_remote.connect(self.open_remote_file)
            _p.open_remote_target.connect(self.open_remote_target)
            _p.term_requested = self._open_ssh_terminal
            _p.run_in_terminal = lambda c: self.terminal.run_command(c)
            return _p
        self._defer_tool("ssh_panel", _make_ssh_panel)
        from .remotepanel import WorkspacePanel
        self._defer_tool("remote_ws",
                         lambda: (_pt("remote_ws"), WorkspacePanel())[1])
        from .dotnetpanel import DotNetTabs
        self._defer_tool("dotnet_panel",
                         lambda: (_pt("dotnet_panel"), DotNetTabs(run_in_terminal=lambda c, cwd=None: self.terminal.run_command(c)))[1])
        from .cloudpanel import CloudTabsPanel, ServerFeaturesPage
        self.cloud_panel = CloudTabsPanel(run_in_terminal=lambda c: self.terminal.run_command(c))
        _pt("cloud_panel")
        # row 76: the same page also stands on its own, because a user looking for
        # sync, collab or publish does not open a tab called Cloud to find it
        self._defer_tool("server_features_panel",
                         lambda: (_pt("server_features_panel"), ServerFeaturesPage())[1])
        self.aws_panel = self.cloud_panel.aws
        _pt("aws_panel")
        self._defer_tool("utils_panel",
                         lambda: (_pt("utils_panel"), ToolsPanel())[1])
        from .aipanel import AIPanel
        self.ai_panel = AIPanel()
        _pt("ai_panel")
        self.ai_panel.insert_cb = self._ai_insert_text
        self.ai_panel.attach_cb = self._ai_current_file
        from .mlpanel import MLPanel
        self._defer_tool("ml_panel",
                         lambda: (_pt("ml_panel"), MLPanel())[1])
        self._defer_tool("link_panel",
                         lambda: (_pt("link_panel"), LinkPanel())[1])
        self._defer_tool("cron_panel",
                         lambda: (_pt("cron_panel"), CronPanel())[1])
        self.runbook_panel = RunbookPanel(lambda: self.terminal, self.open_path,
                                          focus_terminal=self._focus_terminal,
                                          show_preview=self._show_preview_file)
        self._rb_seen = {}   # editor -> [label, baseline_text, last_tick_text]; live runbook capture (3.55)
        _pt("_rb_seen")
        self._rb_timer = QTimer(self)
        _pt("_rb_timer")
        self._rb_timer.setInterval(1500)
        self._rb_timer.timeout.connect(self._runbook_tick)
        self.runbook_panel.on_start = self._runbook_begin
        self.runbook_panel.on_stop = lambda: self._runbook_tick(force=True)
        self.sysadmin_panel = LinuxTabsPanel(run_in_terminal=lambda c: self.terminal.run_command(c))
        _pt("sysadmin_panel")
        self.perms_panel = self.sysadmin_panel.perms
        _pt("perms_panel")
        self._defer_tool("json_tool",
                         lambda: (_pt("json_tool"), JsonYamlTool())[1])
        self._defer_tool("quick_tools",
                         lambda: (_pt("quick_tools"), QuickTools(get_cwd=lambda: self.explorer.root_path))[1])
        def _make_crypto_panel():
            _p = CryptoPanel(run_in_terminal=lambda c: self.terminal.run_command(c))
            _pt("crypto_panel")
            _p.ssh.term_command.connect(self._term_command)
            return _p
        self._defer_tool("crypto_panel", _make_crypto_panel)
        self._defer_tool("log_panel",
                         lambda: (_pt("log_panel"), LogsTabsPanel())[1])
        self._defer_tool("ports_panel", lambda: (_pt("ports_panel"), NetworkTabsPanel())[1])
        self._defer_tool("monitor_panel",
                         lambda: (_pt("monitor_panel"), MonitorTabsPanel())[1])
        self._defer_tool("env_manager",
                         lambda: (_pt("env_manager"), EnvManager())[1])
        self._defer_tool("iac_panel",
                         lambda: (_pt("iac_panel"),
                                  IaCPanel(run_in_terminal=lambda c: self.terminal.run_command(c)))[1])
        self._defer_tool("docker_builders",
                         lambda: (_pt("docker_builders"), DockerBuilders())[1])
        self.security_scan = SecurityScanPanel()
        _pt("security_scan")
        self.multi_server = MultiServerPanel()
        _pt("multi_server")
        self._defer_tool("shell_trace",
                         lambda: (_pt("shell_trace"), ShellTracePanel())[1])
        self.multi_server.ssh_requested = self._open_ssh_terminal
        from .datapanel import DataTabsPanel

        def _make_data_panel():
            _p = DataTabsPanel()
            _pt("data_panel")
            # the studio's connections also live in the Files sidebar, as their own
            # section beside the projects; opening one brings up the studio on it
            try:
                _p.client.conns_changed = self._refresh_sidebar_conns
            except Exception:
                pass
            return _p
        self._defer_tool("data_panel", _make_data_panel)
        self._defer_tool("db_panel", lambda: self.data_panel.client)
        try:
            self.explorer.connection_activated.connect(self._open_connection_in_studio)
        except Exception:
            pass
        from .apipanel import ApiTabsPanel
        self._defer_tool("api_panel", lambda: (_pt("api_panel"), ApiTabsPanel())[1])
        self._defer_tool("http_client", lambda: self.api_panel.client)
        self.npm_panel = NpmPanel(lambda: self.explorer.root_path,
                                  self._run_in_terminal, self.show_web_preview_url)
        from .packagespanel import PackagesPanel
        self._defer_tool("packages_panel",
                         lambda: (_pt("packages_panel"), PackagesPanel(lambda: self.explorer.root_path))[1])
        from .vagrantpanel import VagrantPanel
        self.vagrant_panel = VagrantPanel(lambda: self.explorer.root_path,
                                          self._run_in_terminal, self.open_path)
        from .secpanel import SecurityTabsPanel

        def _make_security_panel():
            _stage("before security_panel")
            _p = SecurityTabsPanel(
                lambda: self.explorer.root_path,
                lambda p, line=0: self.open_at_line(p, line) if line else self.open_path(p),
                self.show_web_preview_url,
                run_in_terminal=lambda c: self.terminal.run_command(c))
            _stage("after security_panel")
            _pt("security_panel")
            return _p
        self._defer_tool("security_panel", _make_security_panel)
        self._defer_tool("sectools_panel", lambda: self.security_panel.sectools)
        self._defer_tool("security_scan", lambda: self.security_panel.secscan)
        from .webservers import WebServers
        def _make_web_servers():
            _stage("before web_servers")
            _p = WebServers(self.open_path, self._run_in_terminal)
            _stage("after web_servers")
            _pt("web_servers")
            return _p
        self._defer_tool("web_servers", _make_web_servers)
        from .helmpanel import ChartsPanel
        self._defer_tool("charts_panel",
                         lambda: (_pt("charts_panel"), ChartsPanel(lambda: self.explorer.root_path or os.getcwd(), self.open_path))[1])
        from .remotedesktop import RemotePanel
        self._defer_tool("remote_panel",
                         lambda: (_pt("remote_panel"), RemotePanel())[1])
        from .browserpanel import BrowserPanel
        self._defer_tool("browser_panel",
                         lambda: (_pt("browser_panel"), BrowserPanel(getattr(self, "lang", "en")))[1])
        self._defer_tool("mermaid_panel",
                         lambda: (_pt("mermaid_panel"), MermaidPanel())[1])
        self._defer_tool("draw_panel",
                         lambda: (_pt("draw_panel"), DrawPanel(lambda: self.explorer.root_path))[1])
        self._defer_tool("netlab_panel",
                         lambda: (_pt("netlab_panel"), NetLabPanel(run_in_terminal=lambda c: self.terminal.run_command(c)))[1])
        self._defer_tool("todo_panel",
                         lambda: (_pt("todo_panel"), TodoPanel(lambda: self.explorer.root_path, self.open_at_line))[1])
        self.outline_panel = OutlinePanel()
        _pt("outline_panel")
        self.snippet_panel = SnippetTabsPanel()
        _pt("snippet_panel")
        self._defer_tool("toolbox_panel",
                         lambda: (_pt("toolbox_panel"), ToolboxPanel())[1])
        self._defer_tool("metrics_panel",
                         lambda: (_pt("metrics_panel"), MetricsPanel(run_in_terminal=lambda c: self.terminal.run_command(c)))[1])
        self._defer_tool("diff_panel",
                         lambda: (_pt("diff_panel"), DiffPanel())[1])
        self.snippet_panel.insert_snippet = self._insert_snippet
        self.outline_panel.tree.itemDoubleClicked.connect(self._outline_jump)
        self.outline_panel.tree.itemClicked.connect(self._outline_jump)
        # 3.77.0: Command is the first tool tab by default (user request).
        from .devcmd import CommandPanel
        self._defer_tool("devcmd_panel",
                         lambda: (_pt("devcmd_panel"),
                                  CommandPanel(self._devcmd_run, term=self._devcmd_term))[1])
        self.tools_tabs.addTab(self._tool_page("devcmd_panel"), T("Commands | الأوامر"))
        from .cmdexplain import CmdExplainPanel
        self.cmdexplain_panel = CmdExplainPanel()
        _pt("cmdexplain_panel")
        self.tools_tabs.addTab(self.cmdexplain_panel, T("Explain | اشرح"))
        from .jwtpanel import JWTPanel
        self.jwt_panel = JWTPanel()
        _pt("jwt_panel")
        self.tools_tabs.addTab(self.jwt_panel, T("JWT | توكن"))
        from .pdfcode import PdfCodePage
        self._defer_tool("pdfcode_panel",
                         lambda: (_pt("pdfcode_panel"), PdfCodePage())[1])
        from .vaultui import VaultPage as NotesVaultPage
        self._defer_tool("notes_vault",
                         lambda: (_pt("notes_vault"), NotesVaultPage())[1])
        from .repodigest import RepoDigest
        self._defer_tool("repo_digest",
                         lambda: (_pt("repo_digest"), RepoDigest())[1])
        from .jsongraph import JsonGraph
        self._defer_tool("json_graph",
                         lambda: (_pt("json_graph"), JsonGraph())[1])
        from .erddiagram import ErdDslPage
        self._defer_tool("erd_dsl",
                         lambda: (_pt("erd_dsl"), ErdDslPage())[1])
        from .repoarchui import RepoArchPage
        self._defer_tool("repo_arch",
                         lambda: (_pt("repo_arch"), RepoArchPage())[1])
        from .vaultcanvas import NotesCanvasPage
        self.notes_canvas = NotesCanvasPage()
        _pt("notes_canvas")
        self._tool_tab_pairs = {}
        for _name, t in (("git_panel", "Git"),
                     ("docker_panel", "Docker"),
                     ("compose_panel", "Compose"),
                     ("k8s_panel", "K8s"),
                     ("ssh_panel", "SSH"),
                     ("runbook_panel", "Runbook"),
                     ("sysadmin_panel", "Linux | لينكس"),
                     ("log_panel", "Logs | السجلات"),
                     ("ports_panel", "Network | الشبكة"),
                     ("monitor_panel", "Monitor | المراقبة"),
                     ("multi_server", "Servers | الخوادم"),
                     ("remote_ws", "Workspace | مساحة العمل"),
                     ("cloud_panel", "Cloud | السحابة"),
                     ("server_features_panel", "Server features | ميزات السيرفر"),
                     ("iac_panel", "IaC"),
                     ("cron_panel", "Cron"),
                     ("json_tool", "JSON⇄YAML"),
                     ("env_manager", ".env"),
                     ("packages_panel", "Packages | الحزم"),
                     ("security_panel", "Security | الأمان"),
                     ("docker_builders", "Docker build"),
                     ("api_panel", "API"),
                     ("data_panel", "Data | البيانات"),
                     ("metrics_panel", "Metrics | المقاييس"),
                     ("quick_tools", "Quick | أدوات سريعة"),
                     ("crypto_panel", "Crypto | التشفير"),
                     ("npm_panel", "Web | الويب"),
                     ("dotnet_panel", "DotNet | دوت نت"),
                     ("vagrant_panel", "Vagrant"),
                     ("remote_panel", "Remote | عن بعد"),
                     ("web_servers", "Web Servers | خوادم الويب"),
                     ("link_panel", "Link"),
                     ("mermaid_panel", "Mermaid"),
                     ("draw_panel", "Z Draw"),
                     ("netlab_panel", "Net Lab | معمل الشبكات"),
                     ("charts_panel", "Charts | الرسوم البيانية"),
                     ("todo_panel", "TODO"),
                     ("snippet_panel", "Snippets | المقتطفات"),
                     ("toolbox_panel", "Toolbox | صندوق الأدوات"),
                     ("diff_panel", "Diff | فروقات"),
                     ("shell_trace", "ShTrace"),
                     ("browser_panel", "Browser | المتصفح"),
                     ("outline_panel", "Outline | مخطط الرموز"),
                     ("utils_panel", "Tools | الأدوات"),
                     ("ai_panel", "AI | الذكاء الاصطناعي"),
                     ("ml_panel", "ML | التعلم الآلي"),
                     ("pdfcode_panel", "PDF | PDF"),
                     ("notes_vault", "Notes | الملاحظات"),
                     ("repo_digest", "Digest | دايجست"),
                     ("json_graph", "JSON graph | رسم JSON"),
                     ("erd_dsl", "ERD from text | رسم ERD من نص"),
                     ("notes_canvas", "Canvas | كانفاس"),
                     ("repo_arch", "Repo architecture | رسم معمارية الريبو")):
            _i = self.tools_tabs.addTab(self._tool_page(_name), T(t))
            # row 353: the lazy tool tabs were labelled once and never re-labelled, so a language
            # switch left them in the language they were built in. The pair is kept per tab and
            # re-applied by _apply_lang_extras.
            # row 398: keyed by the page, not by the index it happened to land on. A tab
            # inserted before this one (a plugin, a deferred tool) moved every index below it,
            # and the language walk then re-titled a tab with another tab's pair - the label
            # said one tool and the page behind it was another.
            self._tool_tab_pairs[self.tools_tabs.widget(_i)] = t
        self.tools_tabs.currentChanged.connect(self._materialize_tool_tab)
        from PyQt5.QtCore import QTimer as _QTimer
        _QTimer.singleShot(0, self._enable_lazy_tools)
        self.tools_tabs.currentChanged.connect(self._flush_tab)
        self.tools_tabs.currentChanged.connect(self._lang_new_tab)
        self.remote_ws.open_remote.connect(self.open_remote_target)
        self.remote_ws.run_in_terminal = lambda c: (self.terminal_dock.setVisible(True),
                                                       self.bottom_tabs.setCurrentWidget(self.terminal),
                                                       self.terminal.new_tab(), self.terminal.run_command(c))
        self._apply_tool_tab_icons()
        try:
            from . import startup as _st
            _top = sorted(_PT.items(), key=lambda kv: -kv[1])[:14]
            _st.mark("PANELS " + " | ".join("%s %.2fs" % (k, v) for k, v in _top))
        except Exception:
            pass
        _stage("build: every panel built")
        self.tools_dock = QDockWidget("DevOps | أدوات", self)
        _pt("tools_dock")
        self.tools_dock.setObjectName("toolsDock")
        from .toolgroups import ToolGroups
        self.tool_groups = ToolGroups(self, self.tools_tabs)
        _pt("tool_groups")
        _stage("build: tool groups")
        self.tools_dock.setWidget(self.tool_groups)
        self.addDockWidget(Qt.RightDockWidgetArea, self.tools_dock)
        from .pinning import PinManager
        self.pin_mgr = PinManager(self, self.tools_tabs)
        _pt("pin_mgr")
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence
        QShortcut(QKeySequence("Ctrl+Alt+P"), self, activated=self.toggle_pin_current_tool)
        self._sync_pin_button()

        # embedded web preview (HTML/CSS/JS), tabbed next to the tools dock
        self.preview = WebPreview("Web preview | معاينة الويب")
        _pt("preview")
        self.preview_dock = QDockWidget("Web preview | معاينة الويب", self)
        _pt("preview_dock")
        self.preview_dock.setObjectName("previewDock")
        self.preview_dock.setWidget(self.preview)
        self.addDockWidget(Qt.RightDockWidgetArea, self.preview_dock)
        self.tabifyDockWidget(self.tools_dock, self.preview_dock)
        self.tools_dock.raise_()
        self._preview_file = None
        _pt("_preview_file")

        # center layout: find bar + breadcrumbs + editor groups
        editor_box = QWidget()
        vb = QVBoxLayout(editor_box)
        vb.setContentsMargins(0, 0, 0, 0)
        vb.setSpacing(0)
        self.update_banner = self._build_update_banner()
        _pt("update_banner")
        vb.addWidget(self.update_banner)
        vb.addWidget(self._build_find_bar())
        self.crumbs = QLabel("—")
        _pt("crumbs")
        self.crumbs.setObjectName("crumbs")
        self.crumbs.hide()
        vb.addWidget(self.crumbs)
        self.split = QSplitter(Qt.Horizontal)
        _pt("split")
        self.split.addWidget(self.tabs)
        self.split.addWidget(self.tabs2)
        vb.addWidget(self.split, 1)
        self.setCentralWidget(editor_box)

        # auto-update (3.82.0): background check on start + every 6 hours
        self._update_info = None
        _pt("_update_info")
        self._update_manual = False
        _pt("_update_manual")
        self._update_busy = False
        _pt("_update_busy")
        self._update_bridge = _UpdateBridge(self)
        _pt("_update_bridge")
        self._update_bridge.result.connect(self._update_on_result)
        self._update_bridge.installed.connect(self._update_on_installed)
        self._update_bridge.install_done.connect(self._update_on_install_finished)
        self._update_bridge.error.connect(self._update_on_error)
        self._update_timer = QTimer(self)
        _pt("_update_timer")
        self._update_timer.setInterval(6 * 3600 * 1000)
        self._update_timer.timeout.connect(self._update_check)
        self._update_timer.start()
        QTimer.singleShot(4000, self._update_check)

        # bottom dock: terminal tabs + search + problems, like the VS Code panel
        self.terminal = TerminalTabs(home)
        _pt("terminal")
        self.search_panel = SearchPanel(lambda: self.explorer.root_path, self.open_at_line)
        _pt("search_panel")
        class _ProblemsTree(QTreeWidget):
            def paintEvent(self, ev):
                super().paintEvent(ev)
                if self.topLevelItemCount() == 0:
                    from PyQt5.QtGui import QPainter, QColor
                    from PyQt5.QtCore import Qt as _Qt
                    p = QPainter(self.viewport())
                    c = self.palette().color(self.foregroundRole())
                    c.setAlpha(150)
                    p.setPen(c)
                    p.drawText(self.viewport().rect(), _Qt.AlignCenter, T(
                        "No problems found. Lint runs on save and on the Lint button; "
                        "errors and warnings land here, double-click jumps to the line. | "
                        "لا توجد مشاكل. يعمل الفحص عند الحفظ ومن زر Lint؛ تظهر الأخطاء والتحذيرات هنا، "
                        "والنقر المزدوج ينقلك إلى السطر."))
                    p.end()
        self.problems = _ProblemsTree()
        _pt("problems")
        self.problems.setHeaderLabels(["File | الملف", "Ln | سطر", "Issue | المشكلة"])
        self.problems.setColumnWidth(0, 320)
        self.problems.itemDoubleClicked.connect(self._problem_jump)
        self._lsp_clients = {}     # server key -> LSPClient | False (failed)
        _pt("_lsp_clients")
        self._lsp_starting = set()
        _pt("_lsp_starting")
        self._lsp_diags = {}       # uri -> [(line, message)]
        _pt("_lsp_diags")
        self._lsp_debounce = {}    # id(editor) -> QTimer
        _pt("_lsp_debounce")
        from PyQt5.QtCore import QObject, pyqtSignal
        class _LSPBridge(QObject):
            diags = pyqtSignal(str, list)
            started = pyqtSignal(str)
            state = pyqtSignal(str)
            completed = pyqtSignal(object, int, int, int, list)
            formatted = pyqtSignal(object, str, list, str)
            logline = pyqtSignal(str)
        self._lsp_bridge = _LSPBridge(self)
        _pt("_lsp_bridge")
        self._lsp_bridge.completed.connect(self._lsp_completed)
        self._lsp_bridge.formatted.connect(self._lsp_formatted)
        self._lsp_state = {}       # server key -> (state, detail)
        _pt("_lsp_state")
        self._lsp_told = set()
        _pt("_lsp_told")
        self._lsp_bridge.diags.connect(self._lsp_on_diags)
        self._lsp_bridge.started.connect(self._lsp_reopen_docs)
        self.bottom_tabs = LooseTabs()
        _pt("bottom_tabs")
        self.bottom_tabs.addTab(self.terminal, T("Terminal | الطرفية"))
        self.bottom_tabs.addTab(self.search_panel, T("Search | البحث"))
        self.bottom_tabs.addTab(self.problems, T("Problems | المشكلات"))
        self.errors_panel = ErrorPanel()
        _pt("errors_panel")
        self.errors_panel.jump_requested.connect(self._error_jump)
        self.errors_panel.fix_requested.connect(self._apply_error_fix)
        self.bottom_tabs.addTab(self.errors_panel, T("Errors | الأخطاء"))
        from .debugpanel import DebugPanel
        self.debug_panel = DebugPanel(self)
        _pt("debug_panel")
        self.bottom_tabs.addTab(self.debug_panel, T("Debug | التنقيح (Debug)"))
        from .taskpanel import TaskPanel
        self.task_panel = TaskPanel(self)
        _pt("task_panel")
        self.bottom_tabs.addTab(self.task_panel, T("Tasks | المهام"))
        # every page of the bottom strip, so "Restore all tools" can put back one that is gone
        self._bottom_pages = [(self.terminal, "Terminal | الطرفية"),
                              (self.search_panel, "Search | البحث"),
                              (self.problems, "Problems | المشكلات"),
                              (self.errors_panel, "Errors | الأخطاء"),
                              (self.debug_panel, "Debug | التنقيح (Debug)"),
                              (self.task_panel, "Tasks | المهام")]
        self._apply_tool_tab_icons()
        self.terminal_dock = QDockWidget("Terminal | الطرفية", self)
        _pt("terminal_dock")
        self.terminal_dock.setObjectName("terminalDock")
        self.terminal_dock.setWidget(self.bottom_tabs)
        # Row 295 needs the terminal to be usable at a small window size; a hard
        # minimum height on the dock is suspected of freezing the window on Windows
        # (row 304), so this asks for a size instead of imposing a floor: the dock
        # gets 200px when the window is laid out, and a user can drag it anywhere.
        self.addDockWidget(Qt.BottomDockWidgetArea, self.terminal_dock)

        # docks behave like VS Code panels: move, stack, float, close
        for d in (self.explorer_dock, self.tools_dock, self.preview_dock, self.terminal_dock):
            # opening or closing a panel is a change worth writing down now,
            # not only when the window closes cleanly
            d.visibilityChanged.connect(self._layout_changed)
            d.setAllowedAreas(Qt.AllDockWidgetAreas)
            d.setFeatures(QDockWidget.DockWidgetMovable |
                          QDockWidget.DockWidgetClosable |
                          QDockWidget.DockWidgetFloatable)
        _stage("build: before the chrome")
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self._build_banner()
        self._build_shortcuts()
        _stage("build: menus toolbar statusbar shortcuts")
        self.editor_zoom = 0
        _pt("editor_zoom")
        # row 341: one zoom level for the whole interface, not just the editor. The base is
        # kept once so repeated zooms multiply from it instead of compounding.
        self._ui_base_font = _ui_base_font()
        try:
            self.ui_zoom = max(0.75, min(1.5, float(QSettings("Zeyad", "Z Code").value("ui_zoom", 1.0) or 1.0)))
        except (TypeError, ValueError):
            self.ui_zoom = 1.0
        self._restore_settings()
        _stage("build: settings restored")
        if getattr(self, "ui_zoom", 1.0) != 1.0:
            QTimer.singleShot(0, lambda: self.set_ui_zoom(self.ui_zoom))
        self.installEventFilter(self)
        # R49: the app-level filter catches popped-out panels and parentless dialogs
        QApplication.instance().installEventFilter(self)
        QTimer.singleShot(150, self._lazy_extras)  # after first paint: startup stays fast
        self._build_activity_bar()
        self.apply_theme(self.mode)
        _stage("build: theme applied")
        def _z314_restore():
            _stage("deferred restore_detached start")
            self.restore_detached()
            _stage("deferred restore_detached done")
        QTimer.singleShot(0, _z314_restore)
        from PyQt5.QtWidgets import QApplication as _QA
        _stage("lang: before apply_language")
        apply_language(self, self.lang, _QA.instance(), walk_tops=False)
        _stage("lang: after apply_language")
        self.link_panel.set_lang(self.lang)
        _stage("lang: link panel")
        _dash = getattr(self, "dash", None)      # its two status lines come from a probe
        if _dash is not None and hasattr(_dash, "_i18n_retranslate"):
            _dash._i18n_retranslate(self.lang)
        self._apply_lang_extras(defer=True)
        _stage("build: language applied")
        self._latin_digits()
        self.new_tab()

        # crash recovery: debounced backups of modified buffers (3.49)
        from .recovery import RecoveryStore
        self.recovery = RecoveryStore()
        _pt("recovery")
        from .localhistory import HistoryStore
        self.history = HistoryStore()
        _pt("history")
        self._backup_timers = {}   # editor -> QTimer (debounce 2s after last edit)
        _pt("_backup_timers")
        QApplication.instance().aboutToQuit.connect(self._clean_exit)
        QTimer.singleShot(1500, self._offer_recovery)

        # autosave timer (off unless enabled in View menu)
        self._autosave_timer = QTimer(self, interval=10000)
        _pt("_autosave_timer")
        self._autosave_timer.timeout.connect(self._autosave)
        if getattr(self, "_autosave_on", False):
            self._autosave_timer.start()

    # ---------- editors across groups ----------
    def _groups(self):
        return [g for g in (self.tabs, self.tabs2) if g.isVisible() or g.count()]

    def _all_editors(self):
        out = []
        for g in (self.tabs, self.tabs2):
            for i in range(g.count()):
                w = g.widget(i)
                if isinstance(w, CodeEditor):
                    out.append(w)
        return out

    def _group_of(self, ed):
        for g in (self.tabs, self.tabs2):
            if g.indexOf(ed) >= 0:
                return g
        return None

    def current_editor(self):
        # The tab the user can see wins. _active_editor follows focus, and focus can sit on a
        # hidden editor (opening a file from the Remote panel does exactly that), which made
        # Ctrl+S save - or ask "save as" for - a different buffer than the one on screen.
        w = self.tabs.currentWidget()
        ae = self._active_editor
        if isinstance(w, CodeEditor) and (ae is None or ae is w or not ae.isVisible()):
            return w
        if ae is not None and self._group_of(ae) is not None:
            return ae
        return w if isinstance(w, CodeEditor) else None

    def _register_editor(self, ed):
        ed.SCN_MODIFIED.connect(lambda *_a, e=ed: self._outline_maybe(e))
        ed.textChanged.connect(lambda e=ed: self._schedule_backup(e))
        # Ctrl+S must save the buffer the user just typed in. The current tab can move on its
        # own while a remote file is being edited (opening one from the Remote panel does it),
        # and saving then asked "save as" for a different, empty buffer.
        ed.textChanged.connect(lambda e=ed: setattr(self, "_last_typed", e))
        orig_focus = ed.focusInEvent
        def _focus(ev, e=ed, f=orig_focus):
            self._active_editor = e
            try:
                self._tab_changed(-1)      # breadcrumb and status follow the editor you are in
            except Exception:
                pass
            f(ev)
        ed.focusInEvent = _focus
        return ed

    # ---------- crash recovery (3.49) ----------
    def _schedule_backup(self, ed):
        t = self._backup_timers.get(ed)
        if t is None:
            t = QTimer(self, singleShot=True, interval=2000)
            t.timeout.connect(lambda e=ed: self._backup_editor(e))
            self._backup_timers[ed] = t
        t.start()  # restarting the singleshot debounces rapid typing

    def _backup_editor(self, ed):
        try:
            if ed.file_path and ed.isModified():
                self.recovery.save(ed.file_path, ed.text(), ed.getCursorPosition()[0])
        except RuntimeError:
            self._backup_timers.pop(ed, None)  # editor already deleted

    def _clean_exit(self):
        try:
            self.debug_panel.stop()
        except Exception:
            pass
        try:
            self.ml_panel.shutdown()
        except Exception:
            pass
        self.recovery.clear_all()  # a clean quit leaves nothing to restore

    def _offer_recovery(self):
        # Non-interactive runs (tests, smoke_boot, any scripted window build) must never
        # meet this modal: it blocks until someone answers. ZCODE_RECOVERY=off leaves the
        # backups untouched and simply does not ask.
        if (os.environ.get("ZCODE_RECOVERY") or "").strip().lower() in ("off", "0", "no"):
            return
        backups = self.recovery.backups()
        if not backups:
            return
        from .i18n import ask_yes_no
        if not ask_yes_no(
                self, "Z Code",
                "Z Code closed unexpectedly with %d unsaved file(s). Restore them? | "
                "أُغلق Z Code بشكل مفاجئ. الملفات غير المحفوظة: %d. هل تريد استرجاعها؟" % (len(backups), len(backups))):
            self.recovery.clear_all()
            return
        restored = 0
        for meta in backups:
            try:
                with open(meta["backup"], encoding="utf-8", errors="replace") as f:
                    text = f.read()
                path = meta["path"]
                ed = self.new_tab(path) if os.path.exists(path) else self.new_tab(
                    title=os.path.basename(path) + " " + T("(recovered) | (مسترجع)"))
                if ed is None:
                    continue
                ed.setText(text)
                ed.setModified(True)
                ed.setCursorPosition(int(meta.get("cursor", 0)), 0)
                restored += 1
            except Exception:
                continue
        self.recovery.clear_all()  # restored buffers re-backup themselves on edit
        if restored:
            self.statusBar().showMessage(
                T("restored %d unsaved file(s) | تم استرجاع الملفات غير المحفوظة: %d" % (restored, restored)), 5000)

    # ---------- zoom ----------
    def _sync_zoom(self, ed):
        self.editor_zoom = int(ed.SendScintilla(ed.SCI_GETZOOM))
        for w in self._all_editors():
            if w is not ed:
                w.SendScintilla(w.SCI_SETZOOM, self.editor_zoom)

    def zoom(self, delta):
        """Row 341: the owner's decision (15 Dec 07:41) was one zoom level for the whole
        interface - a zoom that only moves the editor does not answer his complaint. The
        first attempt failed because QApplication.setFont alone leaves every widget that
        carries its own font at its old size; this scales those too, from a base pinned per
        widget, and then re-runs the layouts so the geometry follows the text."""
        if delta == 0:
            self.set_ui_zoom(1.0)
            return
        self.set_ui_zoom(self.ui_zoom + 0.1 * delta)

    def set_ui_zoom(self, factor):
        factor = max(0.75, min(1.5, round(float(factor), 2)))
        if os.environ.get("ZC_MUTATE_341") == "1":
            # the state row 341 was written about: the number is remembered, the interface
            # never changes
            self.ui_zoom = factor
            return
        base = getattr(self, "_ui_base_font", None) or QFont(QApplication.font())
        self._ui_base_font = base
        self.ui_zoom = factor
        f = QFont(base)
        if base.pointSizeF() > 0:
            f.setPointSizeF(base.pointSizeF() * factor)
        QApplication.instance().setFont(f)
        # a widget with a font of its own does not follow the application font: pin its base
        # the first time it is seen and scale that base, so 150% then 100% lands back exactly
        for w in [self] + self.findChildren(QWidget):
            try:
                pinned = w.property("zc_base_font")
                if pinned is None:
                    cur = w.font()
                    if cur.pointSizeF() <= 0 or abs(cur.pointSizeF() - base.pointSizeF()) < 0.01:
                        continue          # follows the application font already
                    pinned = QFont(cur)
                    w.setProperty("zc_base_font", pinned)
                nf = QFont(pinned)
                nf.setPointSizeF(pinned.pointSizeF() * factor)
                w.setFont(nf)
            except Exception:
                continue
        # the text changed, so the geometry has to be asked for again: invalidate every
        # layout and re-polish, then let the event loop lay out (measured 17 Dec 06:54:
        # the label went 21px -> 30px and the panel 1022x674 -> 1371x755)
        for w in [self] + self.findChildren(QWidget):
            lay = w.layout()
            if lay is not None:
                lay.invalidate()
            try:
                w.style().unpolish(w)
                w.style().polish(w)
            except Exception:
                pass
        try:
            QApplication.processEvents()
        except Exception:
            pass
        _st = QSettings("Zeyad", "Z Code")
        _st.setValue("ui_zoom", factor)
        _st.sync()

    # ---------- chrome ----------
    def _build_banner(self):
        # 3.90.6: the brand no longer sits in the status bar (About dialog only); the bar carries state.
        self.sb_mode = QLabel("")
        self.statusBar().addPermanentWidget(self.sb_mode)

    def _build_statusbar(self):
        self.sb_file = QLabel("—")
        self.sb_pos = QLabel("سطر 1، عمود 1 | Ln 1, Col 1")
        self.sb_lang = QLabel("")
        hint = QLabel("Tab: accept suggestion · Alt+←/→: panes · Ctrl+`: terminal · Ctrl+P: quick open · F5: debug · Ctrl+F5: run | "
                      "Tab: يقبل الاقتراح · Alt+←/→: تنقل · Ctrl+`: الطرفية · Ctrl+P: فتح سريع · F5: تتبع · Ctrl+F5: تشغيل")
        hint.setObjectName("hint")
        self.statusBar().addWidget(self.sb_file, 1)
        self.statusBar().addWidget(hint, 2)
        self.statusBar().addWidget(self.sb_lang)
        self.statusBar().addWidget(self.sb_pos)
        # A frame of the main window has to prove which build it came from: the version lived
        # only in the About dialog, so no screenshot could tell 3.92.53 from an older tree
        # (owner, 17 Dec 11:19). Small and last, so it does not compete with the hints.
        self.sb_ver = QLabel(T("Version | النسخة") + " " + CURRENT_VERSION)
        self.sb_ver.setObjectName("sbver")
        # Row 535: palette(mid) on the status bar measured 1.47:1 - the version was there and
        # unreadable, and at 827 px (the guide page width) it disappeared. The guide rests on
        # the build being readable in the pixels, so the label takes the theme's text colour at
        # 11 px. test/audit_535_version_contrast.py fails below 4.5:1.
        self.sb_ver.setStyleSheet("color: palette(text); font-size: 11px; font-weight: 600; padding: 0 8px;")
        self.statusBar().addPermanentWidget(self.sb_ver)

    def _mk_action(self, text, fn, sc=None, icon_name=None):
        a = QAction(text, self)
        a.triggered.connect(fn)
        if sc:
            a.setShortcut(QKeySequence(sc))
        if icon_name:
            self._icon_actions.append((a, icon_name))
        return a

    def _build_actions(self):
        A = self._mk_action
        self.act_new = A("New | جديد", lambda: self.new_tab(), "Ctrl+N")
        self.act_open = A("Open | فتح", self.open_dialog, "Ctrl+O", "open")
        self.act_new_project = A("New Project | مشروع جديد", self.new_project_dialog, "Ctrl+Shift+N", "plus")
        self.act_open_folder = A("Open Folder | افتح مجلد", self._pick_project_root, "Ctrl+Shift+O", "open")
        self.act_save = A("Save | حفظ", self.save_current, "Ctrl+S", "save")
        self.act_saveas = A("Save As | حفظ باسم", self.save_as, "Ctrl+Shift+S")
        self.act_close = A("Close Tab | قفل التاب", lambda: self.close_tab(), "Ctrl+W")
        self.act_run = A("Run without debugging | تشغيل", self.run_current, "Ctrl+F5", "run")
        self.act_debug = A("Debug / Continue | تنقيح / متابعة", lambda: self.debug_panel.start_or_continue(), "F5", "debug")
        self.act_dbg_over = A("Step over | تخطٍّ", lambda: self.debug_panel.step("next"), "F10")
        # 3.92.0: this button toggled full screen whenever no session was stopped (it was
        # wired to the F11 shortcut handler). 3.92.4+: F11 is its own rebindable shortcut that
        # calls _f11 (step in while stopped, otherwise full screen in place), so the button no
        # longer owns the key; Ctrl+F11 is still plain full screen.
        self.act_dbg_into = A("Step into · F11 | دخول · F11", lambda: self.debug_panel.step("stepIn"))
        self.act_dbg_out = A("Step out | خروج", lambda: self.debug_panel.step("stepOut"), "Shift+F11")
        self.act_dbg_stop = A("Stop debugging | إيقاف التنقيح", lambda: self.debug_panel.stop_action(), "Shift+F5")
        self.act_dbg_restart = A("Restart debugging | إعادة التنقيح", lambda: self.debug_panel.restart(), "Ctrl+Shift+F5")
        self.act_dbg_cont = A("Continue | متابعة", lambda: self.debug_panel.step("continue"))
        self.act_dbg_cond = A("Edit breakpoint (condition / log) | تعديل نقطة توقف (شرط / رسالة)",
                              self._edit_breakpoint, "Shift+F9")
        self.act_dbg_tocursor = A("Run to cursor | أكمل حتى السطر",
                                  lambda: self.debug_panel.run_to_cursor(), "Ctrl+F10")
        self.act_dbg_attach = A("Attach to Node (--inspect) | الإرفاق بعملية Node قيد التشغيل",
                                lambda: self.debug_panel.attach_node())
        self.act_lint = A("Lint | فحص", self.lint_current, "F7", "lint")
        self.act_theme = A("Next theme | الثيم التالي", self.cycle_theme, "Ctrl+Shift+T", "theme")
        self.act_explorer = self.explorer_dock.toggleViewAction()
        self.act_explorer.setText(T("Explorer | الملفات"))
        self.act_explorer.setShortcut("Ctrl+B")
        self.act_tools = self.tools_dock.toggleViewAction()
        self.act_tools.setText(T("Tools panel | لوحة الأدوات"))
        self.act_tools.setShortcut("Ctrl+J")
        self.act_term = A("Terminal | الطرفية", self.toggle_terminal, "Ctrl+`", "terminal")
        self.act_restore_tools = A("Restore all tools | استرجاع كل الأدوات", self.restore_all_tools)
        self.act_reset_layout = A("Reset layout | إعادة ضبط التخطيط", self.reset_layout, "Ctrl+Alt+0")
        self.act_fullscreen = A("Full screen | ملء الشاشة", self.toggle_fullscreen)
        self.act_max_tools = A("Maximize tools panel | تكبير لوحة الأدوات", self.toggle_tools_maximized)
        self.act_md = A("Markdown Preview | معاينة MD", self.md_preview)
        self.act_preview = self.preview_dock.toggleViewAction()
        self.act_preview.setText(T("Web Preview | معاينة الويب"))
        self.act_preview.setShortcut("Ctrl+Shift+V")
        self.act_find = A("Find | بحث", self.show_find_bar, "Ctrl+F", "search")
        self.act_replace = A("Replace | استبدال", self.show_replace_bar, "Ctrl+H", "replace")
        self.act_find_files = A("Find in Files | بحث في الملفات", self.show_search_panel, "Ctrl+Shift+F", "search")
        self.act_quick = A("Quick Open | فتح سريع", self.quick_open, "Ctrl+P", "files")
        self.act_palette = A("Command Palette | قايمة الأوامر", self.command_palette, "Ctrl+Shift+P", "palette")
        self.act_goto = A("Go to Line | انتقال إلى سطر", self.goto_line, "Ctrl+G")
        self.act_lang_menu = A("Language | اللغة", self.toggle_language, "Ctrl+Alt+Shift+L")
        self.act_settings = A("Settings | الإعدادات", self.open_settings, "Ctrl+,")
        self.act_history = A("Local History | السجل المحلي", self.open_history)
        self.act_diffdisk = A("Diff with saved file | قارن بالمحفوظ", self.diff_with_disk)
        self.act_pdf = A("Open PDF externally | فتح PDF", self.open_pdf_external)
        self.act_guide_ar = A("Guide AR | الدليل العربي", lambda: self.open_guide("ar"))
        self.act_guide_en = A("Guide EN | الدليل الإنجليزي", lambda: self.open_guide("en"))
        self.act_zin = A("Zoom In | تكبير الخط", lambda: self.zoom(1), "Ctrl+=")
        self.act_zout = A("Zoom Out | تصغير الخط", lambda: self.zoom(-1), "Ctrl+-")
        # Row 339: on Windows the key next to Backspace is "=" and reaching "+" needs Shift,
        # so Ctrl+= only fired when the user pressed Ctrl with the unshifted key. The three
        # bindings every Windows app answers to (Ctrl+plus, Ctrl+minus and the numeric pad's
        # own + and -) were not registered at all. Measured on 3.92.39 by the owner: "the
        # zoom in and out do not work".
        self.act_zin.setShortcuts([QKeySequence("Ctrl+="), QKeySequence("Ctrl++"),
                                   QKeySequence("Ctrl+Num++")])
        self.act_zout.setShortcuts([QKeySequence("Ctrl+-"),
                                    QKeySequence("Ctrl+Num+-")])
        self.act_zreset = A("Zoom Reset | حجم الخط الأصلي", lambda: self.zoom(0), "Ctrl+0")
        self.act_split = A("Split Editor | تقسيم المحرر", self.split_editor, "Ctrl+\\", "split")
        self.act_unsplit = A("Close Split | قفل التقسيم", self.unsplit_editor)
        self.act_wrap = A("Word Wrap | التفاف السطور", self.toggle_wrap, "Alt+Z")
        self.act_ws = A("Render Whitespace | إظهار المسافات", self.toggle_whitespace)
        self.act_autosave = A("Autosave | حفظ تلقائي", self.toggle_autosave)
        self.act_autosave.setCheckable(True)
        self.act_cheatsheet = A("Shortcuts Cheat Sheet | شيت الاختصارات", self._shortcuts_help, "F1", "cheatsheet")
        self.act_newterm = A("New Terminal Tab | تبويب طرفية جديد", lambda: self.terminal.new_tab(), "Ctrl+Shift+`", "plus")

    def _build_activity_bar(self):
        """VS Code-style icon rail on the far left: toggles the panels."""
        self.act_bar = QToolBar("panels", self)
        self.act_bar.setObjectName("activityBar")
        self.act_bar.setMovable(False)
        self.act_bar.setFloatable(False)
        self.act_bar.setOrientation(Qt.Vertical)
        self.act_bar.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.act_bar.setIconSize(self.act_bar.iconSize() * 1.2)
        for dock, name, tip in (
                (self.explorer_dock, "files", "Files | الملفات"),
                (self.terminal_dock, "terminal", "Terminal | الطرفية"),
                (self.preview_dock, "preview", "Web preview | معاينة الويب"),
                (self.tools_dock, "tools", "Tools | الأدوات")):
            a = dock.toggleViewAction()
            a._i18n_orig = dock.windowTitle()  # bilingual source before any pick
            self._icon_actions.append((a, name))
            a.setToolTip(pick(tip, self.lang))
            self.act_bar.addAction(a)
        self.act_hub = QAction(self)
        self._icon_actions.append((self.act_hub, "palette"))
        self.act_hub.setToolTip(T("Hub | المركز"))
        self.act_hub.triggered.connect(self.show_hub)
        self.act_bar.addAction(self.act_hub)
        self.act_bar.addSeparator()
        self.act_lang = QAction(self)
        self._icon_actions.append((self.act_lang, "globe"))
        self.act_lang.setToolTip(T("Language | اللغة"))
        self.act_lang.triggered.connect(self.toggle_language)
        self.act_bar.addAction(self.act_lang)
        self.act_side = QAction(self)
        self._icon_actions.append((self.act_side, "split"))
        # Ctrl+B belongs to the explorer toggle (mainwindow.py:1226 and the cheat sheet);
        # two actions on one key is an ambiguous shortcut, and Qt silently picks one
        self.act_side.setToolTip(T("Collapse the sidebar | اقفل القائمة الجانبية"))
        self.act_side.triggered.connect(self.toggle_sidebar)
        self.act_bar.addAction(self.act_side)
        self._side_hidden = []
        self.addToolBar(Qt.LeftToolBarArea, self.act_bar)

    def _apply_lang_extras(self, defer=False):
        # row 311: the menu, dock and plugin-tab titles are not needed before the first paint.
        # Deferring them keeps the window build shorter; the cheap tab text stays immediate so
        # nothing reads an empty title. A caller that needs everything now passes defer=False.
        if defer:
            self._lang_extras_pending = True
            try:
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(0, lambda: self._apply_lang_extras(False))
            except Exception:
                pass
            dash0 = getattr(self, "dash", None)
            if dash0 is not None:
                i0 = self.tabs.indexOf(dash0)
                if i0 >= 0:
                    self.tabs.setTabText(i0, T("البداية | Start"))
            return
        self._lang_extras_pending = False
        _stage("lang: start")
        dash = getattr(self, "dash", None)
        if dash is not None:
            i = self.tabs.indexOf(dash)
            if i >= 0:
                self.tabs.setTabText(i, T("البداية | Start"))
        for m, title in self._menu_titles:
            m.menuAction().setText(pick(title, self.lang))
        for d in (self.explorer_dock, self.tools_dock, self.preview_dock, self.terminal_dock):
            orig = getattr(d, "_i18n_orig", d.windowTitle())
            d.toggleViewAction().setText(pick(orig, self.lang))
        # the walk can be called with a language the window has not stored yet (i18n is the one
        # that knows what is being applied), so read the language from i18n, not from self.lang
        from .i18n import current_lang as _cur_lang
        for _w, _pair in getattr(self, "_tool_tab_pairs", {}).items():
            _i = self.tools_tabs.indexOf(_w)
            if _i >= 0:
                self.tools_tabs.setTabText(_i, pick(_pair, _cur_lang()))
        _stage("lang: titles and docks")
        pa = getattr(self, "_plugin_api", None)
        if pa is not None:
            for title, widget in pa.tabs:
                i = self.tools_tabs.indexOf(widget)
                if i >= 0:
                    self.tools_tabs.setTabText(i, T(title))
        dc = getattr(self, "devcmd_panel", None)
        if dc is not None:
            i = self.tools_tabs.indexOf(dc)
            if i >= 0:
                self.tools_tabs.setTabText(i, T("Commands | الأوامر"))
            if hasattr(dc, "set_lang"):
                dc.set_lang(self.lang)
        pi = getattr(self, "plugins_info", None)
        if pi is not None:
            i = self.tools_tabs.indexOf(pi)
            if i >= 0:
                self.tools_tabs.setTabText(i, T("Plugins | الإضافات"))
        ti = getattr(self, "tool_installer", None)
        if ti is not None:
            i = self.tools_tabs.indexOf(ti)
            if i >= 0:
                self.tools_tabs.setTabText(i, T("Tool Installer | مثبّت الأدوات"))
            ti.retranslate()
        _stage("lang: tool installer")
        ep = getattr(self, "errors_panel", None)
        if ep is not None:
            ep.retranslate()
        _stage("lang: errors panel")
        nv = getattr(self, "notes_vault", None)
        if nv is not None:
            i = self.tools_tabs.indexOf(nv)
            if i >= 0:
                self.tools_tabs.setTabText(i, T("Notes | الملاحظات"))
            nv.retranslate()
        _stage("lang: notes vault")
        tg = getattr(self, "tool_groups", None)
        if tg is not None:
            tg._restructure()          # group tab labels follow the language too
        _stage("lang: tool groups restructure")
        self._apply_tool_tab_icons()
        _stage("lang: tab icons")

    def toggle_sidebar(self):
        """One click hides the whole left area, a second click brings it back.

        Qt only gives the width back when the dock area is empty, and the pinned
        panel shares the area with the explorer, so hiding the explorer alone
        leaves its 200 px standing. This hides every dock in the area and
        remembers which ones were open, so the editor gets the whole width.
        """
        area = Qt.LeftDockWidgetArea
        docks = [d for d in self.findChildren(QDockWidget) if self.dockWidgetArea(d) == area]
        if not docks:
            return
        if any(d.isVisible() for d in docks):
            self._side_hidden = [d for d in docks if d.isVisible()]
            for d in self._side_hidden:
                d.hide()
        else:
            for d in (self._side_hidden or docks):
                d.show()
            self._side_hidden = []

    def toggle_language(self):
        self.lang = "en" if self.lang == "ar" else "ar"
        st = QSettings("Zeyad", "Z Code")
        st.setValue("lang", self.lang)
        st.sync()
        from PyQt5.QtWidgets import QApplication as _QA
        apply_language(self, self.lang, _QA.instance())
        # 356: apply_language walks widgets, but a tree item's text is set once when the item
        # is built, so the explorer's "Databases" node stayed in the old language for ever.
        try:
            from .i18n import T as _T
            _ex = getattr(self, "explorer", None)
            _conns = getattr(_ex, "conns", None) if _ex is not None else None
            if _conns is not None and _conns.topLevelItemCount():
                _conns.topLevelItem(0).setText(0, _T("Databases | قواعد البيانات"))
            _dbp = getattr(self, "db_panel", None)
            if _dbp is not None and hasattr(_dbp, "_reload"):
                _dbp._reload()
        except Exception:
            pass
        self._apply_lang_extras()
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if getattr(ed, "file_path", "x") is None and self.tabs.tabText(i).lstrip("*● ") in ("untitled", "بدون اسم"):
                self.tabs.setTabText(i, T("untitled | بدون اسم"))
        self.link_panel.set_lang(self.lang)
        self.act_lang.setText("English" if self.lang == "ar" else "العربية")
        try:   # repaint with a font that really has this language's glyphs
            from .theme import set_language_font, set_root_qss
            set_language_font(self.lang)
            set_root_qss(self)
        except Exception:
            pass

    # ---------- find / replace ----------
    def _build_find_bar(self):
        self.find_bar = QWidget(self)
        hb = QHBoxLayout(self.find_bar)
        hb.setContentsMargins(8, 3, 8, 3)
        hb.addWidget(QLabel("Find | بحث:"))
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("اكتب وادخل Enter | type and press Enter")
        self.find_edit.returnPressed.connect(self.find_next)
        hb.addWidget(self.find_edit, 1)
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("استبدال | replace")
        self.replace_edit.returnPressed.connect(self.replace_one)
        self.replace_edit.hide()
        hb.addWidget(self.replace_edit, 1)
        nxt = QToolButton(text="Next | التالي")
        nxt.clicked.connect(self.find_next)
        rep = QToolButton(text="Replace | استبدال")
        rep.clicked.connect(self.replace_one)
        rep.hide()
        self._rep_btn = rep
        rep_all = QToolButton(text="All | الكل")
        rep_all.clicked.connect(self.replace_all)
        rep_all.hide()
        self._rep_all_btn = rep_all
        close = QToolButton(text="✕")
        close.clicked.connect(self.find_bar.hide)
        for w in (nxt, rep, rep_all, close):
            hb.addWidget(w)
        self.find_bar.hide()
        return self.find_bar

    def show_find_bar(self):
        self.replace_edit.hide()
        self._rep_btn.hide()
        self._rep_all_btn.hide()
        self.find_bar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def show_replace_bar(self):
        self.replace_edit.show()
        self._rep_btn.show()
        self._rep_all_btn.show()
        self.find_bar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def find_next(self):
        ed = self.current_editor()
        q = self.find_edit.text()
        if not ed or not q:
            return
        ok = ed.findFirst(q, False, False, False, True)
        if not ok:
            self.statusBar().showMessage("غير موجود | not found", 2500)

    def replace_one(self):
        ed = self.current_editor()
        q = self.find_edit.text()
        if not ed or not q:
            return
        if ed.selectedText() == q:
            ed.replaceSelectedText(self.replace_edit.text())
        self.find_next()

    def replace_all(self):
        ed = self.current_editor()
        q = self.find_edit.text()
        if not ed or not q:
            return
        r = self.replace_edit.text()
        body = ed.text()
        n = body.count(q)
        if n:
            ed.setText(body.replace(q, r))
            self.statusBar().showMessage(f"تم استبدال {n} | replaced {n}", 3000)

    # ---------- menus ----------
    def _build_menus(self):
        self._menu_titles = []
        def _menu(title):
            m = self.menuBar().addMenu(title)
            self._menu_titles.append((m, title))
            return m
        m_file = _menu("File | ملف")
        for a in (self.act_new, self.act_new_project, self.act_open, self.act_open_folder,
                  self.act_save, self.act_saveas, self.act_autosave,
                  self.act_close, self.act_run, self.act_debug, self.act_dbg_cond,
                  self.act_dbg_tocursor, self.act_dbg_attach, self.act_lint,
                  self.act_quick):
            m_file.addAction(a)
        self.m_recent = m_file.addMenu("Recent Files | ملفات قريبة")
        self._rebuild_recent_menu()
        m_view = _menu("View | عرض")
        from . import themeimport as _ti, vsix as _vsix
        _ti.load_user_themes()
        try:
            _vsix.apply_snippets()
        except Exception:
            pass
        m_theme = m_view.addMenu("Theme | السمة")
        self._m_theme = m_theme
        self._menu_titles.append((m_theme, "Theme | السمة"))
        self._rebuild_theme_menu()
        # row 226: 29 actions in one flat menu needed 880 px on a 768 px laptop.
        # Grouped by what they do, every group fits, and Theme stays at the top
        # where it already was.
        self._view_groups = {}
        for gname, gtitle in VIEW_GROUPS:
            self._view_groups[gname] = m_view.addMenu(gtitle)
        for group, acts in (("panels", (self.act_explorer, self.act_tools, self.act_term,
                                        self.act_split, self.act_unsplit,
                                        self.act_max_tools, self.act_reset_layout,
                                        self.act_restore_tools)),
                            ("display", (self.act_wrap, self.act_autosave, self.act_zin,
                                         self.act_zout, self.act_zreset, self.act_fullscreen)),
                            ("navigate", (self.act_preview, self.act_find, self.act_replace,
                                          self.act_find_files, self.act_goto, self.act_palette)),
                            ("document", (self.act_md, self.act_pdf, self.act_lang_menu,
                                          self.act_history, self.act_diffdisk)),
                            ("window", (self.act_newterm, self.act_settings))):
            for a in acts:
                self._view_groups[group].addAction(a)
        m_lang = _menu("Language | اللغة")
        for label, fn in (("Format Document | تنسيق المستند", self._lsp_format),
                          ("Rename Symbol | إعادة تسمية الرمز", self._lsp_rename),
                          ("Symbol Help | مساعدة الرمز",
                           lambda: self.current_editor() and self._lsp_hover(self.current_editor())),
                          ("Language Servers | خوادم اللغة", self.show_lsp_servers),
                          ("Tool Installer | مثبّت الأدوات", self.show_tool_installer),
                          ("Extensions (.vsix) | الامتدادات (.vsix)", self.show_extensions)):
            a = QAction(label, self)       # shortcuts live in Settings > Shortcuts (single owner)
            a.triggered.connect(lambda _=False, f=fn: f())
            m_lang.addAction(a)
        m_gen = _menu("Generate | توليد")
        # row 226: 34 generators in one flat menu needed 880 px on a 768 px laptop,
        # so the last ones came up clipped. Grouped by what they make, each group
        # fits, and every generator is still one click away.
        self._gen_groups = {}
        for gname, gtitle in GEN_GROUPS:
            sub = m_gen.addMenu(gtitle)
            self._gen_groups[gname] = sub
        for g in GENERATORS:
            # the label is a pair so the menu reads Arabic; the grouping key stays the
            # English name, which is what generator_group() matches on
            # one name per tool: when the Arabic name is the same technical token, printing both
            # gave "HTML5 page | HTML5" - two names for one action (row 315, 21 Dec 02:26)
            # one name per tool, in the language on screen: the pair form printed
            # "HTML5 page | HTML5" - two names for one action (row 315, 21 Dec 02:26)
            try:
                from .i18n import current_lang as _cur_lang
                _ar = _cur_lang() == "ar"
            except Exception:
                _ar = False
            _lbl = (g.get("name_ar") or g["name"]) if _ar else g["name"]
            a = QAction(_lbl, self)
            a.triggered.connect(lambda _=False, gg=g: self.run_generator(gg))
            self._gen_groups[generator_group(g["name"])].addAction(a)
        m_guide = _menu("Guide | دليل")
        m_guide.addAction(self.act_guide_ar)
        m_guide.addAction(self.act_guide_en)
        m_help = _menu("Help | مساعدة")
        m_help.addAction(self.act_cheatsheet)
        shot_a = QAction("صورة للكود | Code screenshot", self)
        shot_a.triggered.connect(self.code_shot)
        home_a = QAction("البداية | Home", self)
        home_a.triggered.connect(self.show_home)
        about = QAction("About Z Code | حول البرنامج", self)
        about.triggered.connect(self._about)
        m_help.addAction(shot_a)
        m_help.addAction(home_a)
        upd_a = QAction("Check for updates | البحث عن تحديث", self)
        upd_a.triggered.connect(lambda: self._update_check(manual=True))
        repo_a = QAction("Set update repo | ضبط مستودع التحديث", self)
        repo_a.triggered.connect(self._update_set_repo)
        m_help.addAction(upd_a)
        m_help.addAction(repo_a)
        ai_open = QAction("AI assistant | مساعد الذكاء", self)
        ai_open.triggered.connect(self._ai_focus)
        ai_ex = QAction("AI: Explain selection | الذكاء: شرح المحدد", self)
        ai_ex.triggered.connect(lambda: self._ai_on_selection("explain"))
        ai_fix = QAction("AI: Fix selection | الذكاء: إصلاح المحدد", self)
        ai_fix.triggered.connect(lambda: self._ai_on_selection("fix"))
        ai_tests = QAction("AI: Write tests for selection | الذكاء: اختبارات للنص المحدد", self)
        ai_tests.triggered.connect(lambda: self._ai_on_selection("tests"))
        m_help.addAction(ai_open)
        m_help.addAction(ai_ex)
        m_help.addAction(ai_fix)
        m_help.addAction(ai_tests)
        m_help.addAction(about)

    def _rebuild_recent_menu(self):
        self.m_recent.clear()
        st = QSettings("Zeyad", "Z Code")
        recents = st.value("recent_files", []) or []
        if isinstance(recents, str):
            recents = [recents]
        for f in recents[:12]:
            a = QAction(f, self)
            a.triggered.connect(lambda _=False, p=f: self.open_path(p))
            self.m_recent.addAction(a)
        if not recents:
            self.m_recent.addAction(T("(empty) | (فارغ)")).setEnabled(False)

    def _push_recent(self, path):
        if not path:
            return
        st = QSettings("Zeyad", "Z Code")
        recents = st.value("recent_files", []) or []
        if isinstance(recents, str):
            recents = [recents]
        recents = [path] + [r for r in recents if r != path]
        st.setValue("recent_files", recents[:15])
        self._rebuild_recent_menu()

    def _build_toolbar(self):
        tb = QToolBar("main", self)
        tb.setObjectName("mainToolBar")
        tb.setMovable(True)
        tb.setFloatable(False)
        tb.setAllowedAreas(Qt.TopToolBarArea | Qt.LeftToolBarArea | Qt.RightToolBarArea | Qt.BottomToolBarArea)
        from .zmark import BrandMark
        self.brand_mark = BrandMark(self.mode, 24)
        tb.addWidget(self.brand_mark)
        tb.addSeparator()
        for a in (self.act_open, self.act_save, self.act_run, self.act_debug, self.act_lint):
            tb.addAction(a)
        tb.addSeparator()
        for a in (self.act_quick, self.act_find_files, self.act_term, self.act_theme, self.act_cheatsheet):
            tb.addAction(a)
        tb.addAction(self.act_tools)
        self.addToolBar(tb)
        # 3.57: step toolbar, visible only while a debug session is alive
        self.debug_toolbar = dbt = QToolBar("debug", self)
        dbt.setObjectName("debugToolBar")
        dbt.setMovable(True)
        dbt.setFloatable(False)
        for a in (self.act_dbg_cont, self.act_dbg_over, self.act_dbg_into, self.act_dbg_out,
                  self.act_dbg_restart, self.act_dbg_stop):
            dbt.addAction(a)
            self.addAction(a)   # the toolbar is hidden until a session starts; the keys must work anyway
        self.addToolBar(Qt.TopToolBarArea, dbt)
        dbt.hide()

    def _retint_icons(self):
        c = THEMES.get(self.mode, THEMES[DEFAULT_THEME])
        for a, name in self._icon_actions:
            a.setIcon(icons.icon(name, c["accent"]))

    # ---------- shortcuts (registry-driven, rebindable in Settings, 3.50) ----------
    def _build_shortcuts(self):
        from .settingspanel import SHORTCUT_TABLE
        self._shortcut_objs = {}
        for key, _label, _default, make in SHORTCUT_TABLE:
            sc = QShortcut(QKeySequence(self.shortcut_sequence(key)), self,
                           activated=make(self))
            self._shortcut_objs[key] = sc

    def shortcut_sequence(self, key):
        from .settingspanel import shortcut_sequence
        return shortcut_sequence(key)

    def rebind_shortcut(self, key, seq):
        sc = self._shortcut_objs.get(key)
        if sc is None or not seq:
            return
        sc.setKey(QKeySequence(seq))
        QSettings("Zeyad", "Z Code").setValue("shortcut/" + key, seq)

    def reset_shortcuts(self):
        from .settingspanel import SHORTCUT_TABLE
        st = QSettings("Zeyad", "Z Code")
        for key, _label, default, _make in SHORTCUT_TABLE:
            st.remove("shortcut/" + key)
            sc = self._shortcut_objs.get(key)
            if sc is not None:
                sc.setKey(QKeySequence(default))

    def open_settings(self):
        from .settingspanel import SettingsDialog
        SettingsDialog(self).exec_()

    def open_history(self):
        """3.52: local history of the current file (view, diff, restore)."""
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage(
                T("no file open | لا يوجد ملف مفتوح"), 3000)
            return
        from .historypanel import HistoryDialog
        HistoryDialog(self, ed.file_path, self.history).exec_()

    def format_document(self):
        """Shift+Alt+F: real formatter for the file type (see formatter.py)."""
        ed = self.current_editor()
        if ed is None:
            return None
        from .formatter import format_text
        old = ed.text()
        new, note = format_text(old, ed.file_path or "")
        if new != old:
            line, col = ed.getCursorPosition()
            ed.beginUndoAction()
            ed.selectAll()
            ed.replaceSelectedText(new)
            ed.endUndoAction()
            ed.setCursorPosition(min(line, ed.lines() - 1), 0)
        self.statusBar().showMessage(
            T("%s: %s | %s: %s" % ("formatted" if new != old else "already formatted", note,
                                    "تم التنسيق" if new != old else "منسّق أصلا", note)), 5000)
        return new != old

    def goto_symbol(self):
        """3.53: go to symbol in the current file (filterable popup)."""
        ed = self.current_editor()
        if not ed:
            return
        from .outlinepanel import outline
        rows = outline(getattr(ed, "lang", "") or "", ed.text())
        if not rows:
            self.statusBar().showMessage(T("no symbols in this file | لا توجد رموز في هذا الملف"), 3000)
            return
        d = QDialog(self)
        d.setWindowTitle(T("go to symbol | انتقال إلى رمز"))
        v = QVBoxLayout(d)
        filt = QLineEdit()
        filt.setPlaceholderText(T("type to filter | اكتب للتصفية"))
        lst = QListWidget()
        v.addWidget(filt)
        v.addWidget(lst, 1)

        def fill(q=""):
            lst.clear()
            q = q.strip().lower()
            for indent, kind, name, line0 in rows:
                if q and q not in name.lower():
                    continue
                QListWidgetItem("  " * indent + name + "   :%d" % (line0 + 1), lst).setData(
                    Qt.UserRole, line0)
            if lst.count():
                lst.setCurrentRow(0)
        fill()
        filt.textChanged.connect(fill)

        def jump():
            it = lst.currentItem()
            if it is not None:
                line0 = it.data(Qt.UserRole)
                ed.SendScintilla(ed.SCI_GOTOPOS,
                                 ed.SendScintilla(ed.SCI_POSITIONFROMLINE, line0))
                ed.setFocus()
            d.accept()
        lst.itemActivated.connect(lambda _it: jump())
        filt.returnPressed.connect(jump)
        d.resize(420, 360)
        d.exec_()

    def diff_with_disk(self):
        """3.52: unified diff, saved file vs the current (possibly unsaved) buffer."""
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage(
                T("no file open | لا يوجد ملف مفتوح"), 3000)
            return
        try:
            with open(ed.file_path, encoding="utf-8", errors="replace") as fh:
                disk = fh.read()
        except OSError:
            disk = ""
        from .historypanel import DiffDialog
        import os as _os
        DiffDialog(self, disk, ed.text(),
                   _os.path.basename(ed.file_path) + T(" (saved) | (محفوظ)"),
                   T("current buffer | المحتوى الحالي")).exec_()

    # ---------- settings setters used by the dialog (3.50) ----------
    def set_language(self, code):
        if code != self.lang:
            self.toggle_language()

    def load_editor_prefs(self):
        from . import editor as _ed
        st = QSettings("Zeyad", "Z Code")
        d = _ed.PREFS_DEFAULT
        _ed.PREFS["family"] = str(st.value("editor/family", d["family"]) or "")
        try:
            _ed.PREFS["size"] = max(7, min(32, int(st.value("editor/size", d["size"]))))
            _ed.PREFS["line_height"] = max(1.0, min(2.5, float(st.value("editor/line_height", d["line_height"]))))
        except (TypeError, ValueError):
            pass
        for k in ("rainbow_brackets", "rainbow_indent"):
            _ed.PREFS[k] = str(st.value("editor/" + k, d[k])).lower() in ("true", "1")

    def set_editor_pref(self, key, value):
        """Settings > Editor: change one typography/extras option, persist it, apply to every open editor now."""
        from . import editor as _ed
        _ed.PREFS[key] = value
        st = QSettings("Zeyad", "Z Code")
        st.setValue("editor/" + key, value)
        st.sync()
        for ed in self._all_editors():
            ed.apply_prefs()

    def reset_editor_prefs(self):
        from . import editor as _ed
        for k, v in _ed.PREFS_DEFAULT.items():
            _ed.PREFS[k] = v
            QSettings("Zeyad", "Z Code").setValue("editor/" + k, v)
        for ed in self._all_editors():
            ed.apply_prefs()
        self.set_render_ws(True)   # 3.58.10: whitespace dots default on

    def set_editor_zoom(self, z):
        self.editor_zoom = z
        for ed in self._all_editors():
            ed.SendScintilla(ed.SCI_SETZOOM, z)
        _zs = QSettings("Zeyad", "Z Code")
        _zs.setValue("editor_zoom", z)
        _zs.sync()

    def set_autosave(self, on):
        if bool(getattr(self, "_autosave_on", False)) != on:
            self.toggle_autosave()
        self.act_autosave.setChecked(on)

    def set_render_ws(self, on):
        if bool(getattr(self, "_render_ws", True)) != on:
            self.toggle_whitespace()

    def _focus_chain(self):
        chain = []
        if self.explorer_dock.isVisible():
            chain.append(("explorer", self.explorer.focus_tree))
        chain.append(("editor", self._focus_editor))
        if self.tools_dock.isVisible():
            chain.append(("tools", lambda: self.tools_tabs.currentWidget().setFocus()))
        return chain

    def _focus_step(self, delta):
        chain = self._focus_chain()
        fw = QApplication.focusWidget()
        names = [n for n, _ in chain]
        cur = "editor"
        if self.explorer.tree.hasFocus() or fw is self.explorer.path_edit:
            cur = "explorer"
        elif self.tools_tabs.isAncestorOf(fw) if fw else False:
            cur = "tools"
        try:
            i = names.index(cur)
        except ValueError:
            i = names.index("editor")
        chain[(i + delta) % len(chain)][1]()

    def _focus_editor(self):
        ed = self.current_editor()
        if ed:
            ed.setFocus()

    def toggle_terminal(self):
        self.terminal_dock.setVisible(not self.terminal_dock.isVisible())
        if self.terminal_dock.isVisible():
            self.bottom_tabs.setCurrentWidget(self.terminal)
            self.terminal.focus_view()

    def _focus_terminal(self):
        if not self.terminal_dock.isVisible():
            self.terminal_dock.setVisible(True)
        self.terminal_dock.raise_()
        self.bottom_tabs.setCurrentWidget(self.terminal)
        self.terminal.focus_view()

    def show_search_panel(self):
        self.terminal_dock.setVisible(True)
        self.terminal_dock.raise_()
        self.bottom_tabs.setCurrentWidget(self.search_panel)
        self.search_panel.query.setFocus()

    def _show_problems(self, rows, reveal=True):
        self.problems.clear()
        for path, ln, msg in rows:
            it = QTreeWidgetItem([os.path.basename(path), str(ln), msg])
            it.setData(0, Qt.UserRole, (path, ln))
            it.setToolTip(0, path)
            self.problems.addTopLevelItem(it)
        if rows and reveal:
            self.terminal_dock.setVisible(True)
            self.bottom_tabs.setCurrentWidget(self.problems)

    def _problem_jump(self, item, _col):
        data = item.data(0, Qt.UserRole)
        if data:
            self.open_at_line(data[0], data[1])

    # ---------- quick open / palette / goto ----------
    def quick_open(self):
        st = QSettings("Zeyad", "Z Code")
        recents = st.value("recent_files", []) or []
        if isinstance(recents, str):
            recents = [recents]
        QuickOpenDialog(self, self.explorer.root_path, recents, self.open_path)

    def command_palette(self):
        cmds = [
            ("Run without debugging | تشغيل", "Ctrl+F5", self.run_current),
            ("Debug / Continue | تنقيح / متابعة", "F5", lambda: self.debug_panel.start_or_continue()),
            ("Stop debugging | إيقاف التنقيح", "Shift+F5", lambda: self.debug_panel.stop_action()),
            ("Step over / into / out | خطوات", "F10 / F11 / Shift+F11", lambda: self.debug_panel.step("next")),
            ("Lint | فحص", "F7", self.lint_current),
            ("Format Document | تنسيق المستند", "Ctrl+Alt+L", self._lsp_format),
            ("Language Servers | خوادم اللغة", "Ctrl+Alt+Shift+S", self.show_lsp_servers),
            ("Tool Installer | مثبّت الأدوات", "", self.show_tool_installer),
            ("Run + capture errors | تشغيل مع التقاط الأخطاء", "Ctrl+F5", self.run_capture_current),
            ("Toggle Bookmark | علامة", "Ctrl+F2", lambda: self.current_editor() and self.current_editor().toggle_bookmark()),
            ("Next Bookmark | العلامة التالية", "F2", lambda: self.current_editor() and self.current_editor().next_bookmark()),
            ("Duplicate Line | كرّر السطر", "Ctrl+D", lambda: self.current_editor() and self.current_editor().duplicate_line()),
            ("Move Line Up/Down | حرك السطر", "Alt+Up/Down", lambda: None),
            ("Sort Lines | رتب الأسطر", "", lambda: self.current_editor() and self.current_editor().sort_selected_lines()),
            ("Sort + Dedupe Lines | رتب بدون تكرار", "", lambda: self.current_editor() and self.current_editor().sort_selected_lines(dedupe=True)),
            ("Diff Two Tabs | قارن تابين", "", self.diff_two_tabs),
            ("Pick Color | اختر لون", "", self.pick_color),
            ("Insert Snippet | أدخل قالب", "", lambda: (self.tools_dock.setVisible(True), self.tools_dock.raise_(), self.tools_tabs.setCurrentWidget(self.snippet_panel))),
            ("Indent: tabs to spaces | مسافات", "", lambda: self.current_editor() and self.current_editor().convert_indentation(True)),
            ("Indent: spaces to tabs | تابات", "", lambda: self.current_editor() and self.current_editor().convert_indentation(False)),
            ("Refresh Outline | حدث الرموز", "", self.refresh_outline),
            ("Scan TODOs | امسح الملاحظات", "", self.todo_panel.scan),
            ("Quick Open | فتح سريع", "Ctrl+P", self.quick_open),
            ("Find in Files | بحث في الملفات", "Ctrl+Shift+F", self.show_search_panel),
            ("Toggle Terminal | الطرفية", "Ctrl+`", self.toggle_terminal),
            ("New Terminal Tab | تبويب طرفية جديد", "Ctrl+Shift+`", lambda: self.terminal.new_tab()),
            ("Toggle Explorer | الملفات", "Ctrl+B", lambda: self.explorer_dock.setVisible(not self.explorer_dock.isVisible())),
            ("Toggle Tools | الأدوات", "Ctrl+J", lambda: self.tools_dock.setVisible(not self.tools_dock.isVisible())),
            ("Split Editor | تقسيم المحرر", "Ctrl+\\", self.split_editor),
            ("Close Split | قفل التقسيم", "", self.unsplit_editor),
            ("Word Wrap | التفاف السطور", "Alt+Z", self.toggle_wrap),
            ("Render Whitespace | إظهار المسافات", "", self.toggle_whitespace),
            ("Go to Line | انتقال إلى سطر", "Ctrl+G", self.goto_line),
            ("Next Theme | الثيم التالي", "Ctrl+Shift+T", self.cycle_theme),
            ("Language AR/EN | اللغة", "Ctrl+Alt+Shift+L", self.toggle_language),
            ("Settings | الإعدادات", "Ctrl+,", self.open_settings),  # opens the dialog (not a shortcut)
            ("Shortcuts Cheat Sheet | شيت الاختصارات", "F1", self._shortcuts_help),
            ("Autosave on/off | حفظ تلقائي", "", self.toggle_autosave),
            ("Web Preview | معاينة الويب", "Ctrl+Shift+V", lambda: self.show_web_preview()),
            ("Markdown Preview | معاينة MD", "", self.md_preview),
        ] + self._notes_commands()
        cmds = cmds + self._menu_commands(cmds)
        CommandPalette(self, cmds)

    def _menu_commands(self, already=()):
        """Every command in the menu bar, so the palette is not a hand-typed subset.

        10 Dec: the palette carried 40 hand-written entries while the menu bar held
        142 actions; 122 commands could not be reached from the palette at all. The
        entries are read from the menus themselves, so a new menu action shows up in
        the palette without anyone remembering to add it.
        """
        from PyQt5.QtWidgets import QAction

        def key(t):
            return (t or "").split(" | ")[0].strip().lower()

        have = {key(c[0]) for c in already}
        out = []
        seen = set()

        def walk(menu):
            for act in menu.actions():
                if act.isSeparator():
                    continue
                sub = act.menu()
                if sub is not None:
                    walk(sub)
                    continue
                title = (act.text() or "").strip()
                if not title or title in ("-", "(empty)"):
                    continue
                k = key(title)
                if k in have or k in seen:
                    continue
                seen.add(k)
                out.append((title, act.shortcut().toString() if not act.shortcut().isEmpty() else "",
                            self._trigger_action(act)))
        mb = self.menuBar()
        if mb is not None:
            walk(mb)
        return out

    def _trigger_action(self, act):
        def run():
            try:
                if act.isEnabled():
                    act.trigger()
            except Exception:
                pass
        return run

    def _notes_commands(self):
        """Notes commands for the palette, only while a library is open (row 39).

        An entry that cannot do anything is worse than no entry, so these appear
        only when the notes library has a folder behind it.
        """
        vp = getattr(self, "notes_vault", None)
        if vp is None or not vp.vault.exists():
            return []
        return [
            ("Notes: open a note | الملاحظات: افتح ملاحظة", "", self._notes_pick),
            ("Notes: today's note | الملاحظات: ملاحظة اليوم", "", vp.open_daily),
            ("Notes: new from template | الملاحظات: من قالب", "", vp.new_from_template),
        ]

    def _notes_pick(self):
        vp = getattr(self, "notes_vault", None)
        if vp is None or not vp.vault.exists():
            return
        root = vp.vault.root
        files = [vp.vault.path_of(r) for r in vp.vault.notes()]
        QuickOpenDialog(self, root, files,
                        lambda p: vp.open_note(os.path.relpath(p, root)))

    def goto_line(self):
        ed = self.current_editor()
        if not ed:
            return
        n, ok = QInputDialog.getInt(self, "Go to line | انتقال إلى سطر", "Line | السطر:",
                                    ed.getCursorPosition()[0] + 1, 1, ed.lines())
        if ok:
            ed.SendScintilla(ed.SCI_GOTOLINE, n - 1)
            ed.setFocus()

    # ---------- split editor ----------
    def split_editor(self):
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage("افتح ملفًا أولًا | open a file first", 2500)
            return
        self.tabs2.show()
        new = self.new_tab(ed.file_path, group=self.tabs2)
        if new:
            line, idx = ed.getCursorPosition()
            new.SendScintilla(new.SCI_GOTOPOS, ed.SendScintilla(ed.SCI_GETCURRENTPOS))

    def unsplit_editor(self):
        if not self.tabs2.count():
            self.statusBar().showMessage(T("The editor is not split | المحرر غير مقسوم"), 4000)
        while self.tabs2.count():
            w = self.tabs2.widget(0)
            self.tabs2.removeTab(0)
            w.deleteLater()
        self.tabs2.hide()
        self._active_editor = None
        self._focus_editor()

    # ---------- tabs / files ----------
    def new_tab(self, path=None, content=None, title=None, group=None):
        ed = CodeEditor(path)
        self._register_editor(ed)
        ed.apply_mode(self.mode)
        ed.apply_prefs()
        ed.SendScintilla(ed.SCI_SETZOOM, self.editor_zoom)
        ed.SCN_ZOOM.connect(lambda: self._sync_zoom(ed))
        if content is not None:
            ed.setText(content)
            ed.setModified(False)
        if path and content is None:
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    ed.setText(f.read(4_000_000))
                ed.setModified(False)
            except Exception as ex:
                confirm.notice(self, "Z Code", T("تعذر فتح الملف | cannot open:") + "\n" + str(ex))
                ed.deleteLater()
                return None
        ed._rainbow_timer.start()
        ed.modificationChanged.connect(lambda _m, e=ed: self._update_tab_title(e))
        ed.cursorPositionChanged.connect(self._update_pos)
        ed.lint_request = self._lint_editor
        ed.lsp_hover = self._lsp_hover
        ed.lsp_complete = self._lsp_complete
        ed.textChanged.connect(lambda e=ed: self._lsp_changed(e))
        name = title or (os.path.basename(path) if path else T("untitled | بدون اسم"))
        g = group
        if g is None:
            g = self._group_of(self._active_editor)  # hidden widgets are falsy in PyQt!
        if g is None:
            g = self.tabs
        idx = g.addTab(ed, name)
        from .fileicons import file_icon
        g.setTabIcon(idx, file_icon(path or "", theme=self.mode))
        g.setCurrentIndex(idx)
        self._active_editor = ed  # a new tab is the active editor even before focus events arrive
        ed.setFocus()
        if path:
            self._push_recent(path)
            self._refresh_gutter(ed)
            self._lsp_open(ed)
        return ed

    # ---------------- LSP ----------------
    # clients are keyed by SERVER (lspregistry key), not by language: yaml and ansible are two
    # servers for one language, and a language only counts as supported while its server runs.
    def _lsp_state_set(self, key, state, detail=""):
        self._lsp_state[key] = (state, detail)
        self._lsp_bridge.state.emit(key)

    def _lsp_key(self, ed):
        from . import lspregistry as R
        if not ed.file_path or getattr(ed, "_remote", None):
            return None
        return R.pick_server(ed.lang, ed.file_path, ed.text() if ed.lang == "yaml" else "")

    def _lsp_client_for(self, ed, quiet=False):
        from . import lspregistry as R
        if not ed.file_path or getattr(ed, "_remote", None):
            return None
        key = self._lsp_key(ed)
        if key is None:
            if not quiet and R.keys_for_language(ed.lang):
                k0 = R.keys_for_language(ed.lang)[0]
                if k0 not in self._lsp_told:
                    self._lsp_told.add(k0)
                    self._lsp_state_set(k0, "missing", R.SERVERS[k0]["hint"])
                    nm = R.SERVERS[k0]["name"]
                    self.statusBar().showMessage(
                        T("%s: server not installed, see Language servers | %s: الخادم غير مثبّت، راجع خوادم اللغة"
                          % (nm, nm)), 7000)
            return None
        state = self._lsp_clients.get(key)
        if state is False:
            return None
        if state is not None:
            return state if state.ready else None
        if key in self._lsp_starting:
            return None
        argv = R.argv_for(key)
        if not argv:
            self._lsp_clients[key] = False
            return None
        self._lsp_starting.add(key)
        self._lsp_state_set(key, "starting")
        root = self.explorer.root_path or os.path.dirname(ed.file_path)
        client = LSPClient(argv, root,
                           on_diagnostics=lambda u, dgs: self._lsp_bridge.diags.emit(u, dgs))
        client.init_options = R.init_options(key)
        client.init_timeout = 60
        client.zkey = key

        def _start():
            try:
                client.start()
            except Exception as ex:
                self._lsp_clients[key] = False
                self._lsp_starting.discard(key)
                tail = " ".join(client.log_lines[-2:])[:200]
                self._lsp_state_set(key, "failed", (str(ex)[:200] + " " + tail).strip())
                return
            self._lsp_clients[key] = client
            self._lsp_starting.discard(key)
            self._lsp_state_set(key, "running")
            # open docs that were waiting for the server: must run on the UI
            # thread (reads editor text), never on this worker thread
            self._lsp_bridge.started.emit(key)
        threading.Thread(target=_start, daemon=True).start()
        return None

    def _lsp_reopen_docs(self, key):
        for e in self._all_editors():
            if e.file_path and self._lsp_key(e) == key:
                self._lsp_open(e)

    def _lsp_open(self, ed):
        from . import lspregistry as R
        client = self._lsp_client_for(ed)
        if not client:
            return
        uri = "file://" + ed.file_path
        try:
            client.did_open(uri, R.language_id(client.zkey, ed.lang, ed.file_path), ed.text())
        except Exception:
            pass

    def _lsp_live_client(self, ed):
        """The running client for this editor, or None (never starts one)."""
        key = self._lsp_key(ed) if ed.file_path else None
        c = self._lsp_clients.get(key) if key else None
        return c if c not in (None, False) and c.ready else None

    def _lsp_changed(self, ed):
        if not self._lsp_live_client(ed):
            return
        t = self._lsp_debounce.get(id(ed))
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(600)
            t.timeout.connect(lambda e=ed: self._lsp_send_change(e))
            self._lsp_debounce[id(ed)] = t
        t.start()

    def _lsp_send_change(self, ed):
        client = self._lsp_live_client(ed)
        if client and ed.file_path:
            try:
                client.did_change("file://" + ed.file_path, ed.text())
            except Exception:
                pass

    def _lsp_complete(self, ed, gen, line, col):
        """Editor hook: ask the server in a worker thread. Never blocks typing; a slow server only
        means the local list stays as it is."""
        client = self._lsp_live_client(ed)
        if not client or not client.supports("completionProvider"):
            return
        if int(ed.SendScintilla(ed.SCI_GETLENGTH)) > 2000000:
            return
        self._lsp_send_change(ed)       # server must see the text the caret is in
        uri = "file://" + ed.file_path

        def _run():
            try:
                items = client.completion(uri, line, col, timeout=3)
            except Exception:
                return
            self._lsp_bridge.completed.emit(ed, gen, line, col, items)
        threading.Thread(target=_run, daemon=True).start()

    def _lsp_completed(self, ed, gen, line, col, items):
        try:
            ed.merge_lsp(gen, line, col, items)
        except RuntimeError:
            pass

    def _lsp_format(self):
        ed = self.current_editor()
        if not ed:
            return
        if not ed.file_path:
            self.statusBar().showMessage(
                T("save the file first so a language server can open it | احفظ الملف أولًا ليتمكن خادم اللغة من فتحه"), 4000)
            return
        client = self._lsp_client_for(ed)
        if not client:
            self.statusBar().showMessage(
                T("no running language server for this file | لا يوجد خادم لغة يعمل لهذا الملف"), 5000)
            return
        if not client.supports("documentFormattingProvider"):
            self.statusBar().showMessage(
                T("this server does not offer formatting | هذا الخادم لا يوفّر التنسيق"), 5000)
            return
        before = ed.text()
        uri = "file://" + ed.file_path
        self._lsp_send_change(ed)
        tab = int(ed.SendScintilla(ed.SCI_GETTABWIDTH)) or 4
        spaces = not ed.indentationsUseTabs()
        self.statusBar().showMessage(T("formatting... | جارٍ التنسيق..."), 3000)

        def _run():
            try:
                edits = client.format_document(uri, tab, spaces)
                err = ""
            except Exception as ex:
                edits, err = [], str(ex)
            self._lsp_bridge.formatted.emit(ed, before, edits, err)
        threading.Thread(target=_run, daemon=True).start()

    def _lsp_formatted(self, ed, before, edits, err):
        from .lspclient import apply_text_edits
        if err:
            self.statusBar().showMessage(T("formatting failed | فشل التنسيق") + ": " + err[:120], 6000)
            return
        if ed.text() != before:
            self.statusBar().showMessage(
                T("text changed while formatting, nothing applied | تغيّر النص أثناء التنسيق، لم يُطبَّق شيء"), 6000)
            return
        new = apply_text_edits(before, edits)
        if new == before:
            self.statusBar().showMessage(T("already formatted | منسّق بالفعل"), 3000)
            return
        line, idx = ed.getCursorPosition()
        ed.beginUndoAction()
        try:
            data = new.encode("utf-8")
            ed.SendScintilla(ed.SCI_SETTARGETRANGE, 0, int(ed.SendScintilla(ed.SCI_GETLENGTH)))
            ed.SendScintilla(ed.SCI_REPLACETARGET, len(data), data)
        finally:
            ed.endUndoAction()
        ed.setCursorPosition(min(line, ed.lines() - 1), idx)
        self.statusBar().showMessage(T("formatted | تم التنسيق"), 3000)

    def show_tool_installer(self):
        self._lazy_extras()
        self.tools_dock.setVisible(True)
        self.tools_dock.raise_()
        self.tools_tabs.setCurrentWidget(self.tool_installer)

    def show_lsp_servers(self):
        from .lspmanager import LspManagerDialog
        dlg = LspManagerDialog(self)
        dlg.exec_()

    def _lsp_on_diags(self, uri, diags):
        rows = []
        for d in diags:
            rng = d.get("range", {}).get("start", {})
            rows.append((rng.get("line", 0) + 1, d.get("message", "")))
        self._lsp_diags[uri] = rows
        ed = None
        for e in self._all_editors():
            if e.file_path and "file://" + e.file_path == uri:
                ed = e
                break
        if ed:
            # re-render directly: keep lint rows, replace this file's lsp rows
            # (the lint flow's own re-render also merges _lsp_problem_rows)
            keep = []
            for i in range(self.problems.topLevelItemCount()):
                it = self.problems.topLevelItem(i)
                if not it.text(2).startswith("[lsp] "):
                    try:
                        ln = int(it.text(1))
                    except ValueError:
                        ln = 0
                    keep.append((it.text(0), ln, it.text(2)))
            keep += [(ed.file_path, ln, m)
                     for ln, m in self._lsp_problem_rows(ed.file_path)]
            self._show_problems(keep, reveal=False)

    def _lsp_problem_rows(self, path):
        return [(ln, "[lsp] " + msg) for ln, msg in
                self._lsp_diags.get("file://" + path, [])]

    def _lsp_hover(self, ed):
        if not ed.file_path:
            self.statusBar().showMessage(
                T("save the file first so a language server can open it | احفظ الملف أولًا ليتمكن خادم اللغة من فتحه"), 4000)
            return
        client = self._lsp_client_for(ed)
        if not client:
            self.statusBar().showMessage(
                T("no running language server for this file | لا يوجد خادم لغة يعمل لهذا الملف"), 4000)
            return
        line, col = ed.getCursorPosition()
        uri = "file://" + ed.file_path

        def _run():
            try:
                res = client.hover(uri, line, col)
            except Exception:
                res = None
            text = ""
            if res:
                cont = res.get("contents", {})
                if isinstance(cont, dict):
                    text = cont.get("value", "")
                elif isinstance(cont, list):
                    text = " ".join(str(x.get("value", x) if isinstance(x, dict) else x)
                                    for x in cont)
                else:
                    text = str(cont)
            if text:
                QTimer.singleShot(0, lambda t=text: self.statusBar().showMessage(t, 9000))
        threading.Thread(target=_run, daemon=True).start()

    # ---------- LSP rename (3.51) ----------
    def _lsp_rename(self):
        ed = self.current_editor()
        if not ed:
            return
        if not ed.file_path:
            self.statusBar().showMessage(
                T("save the file first so a language server can open it | احفظ الملف أولًا ليتمكن خادم اللغة من فتحه"), 4000)
            return
        client = self._lsp_client_for(ed)
        if not client:
            self.statusBar().showMessage(
                T("no language server for this file | لا يوجد خادم لغة لهذا الملف"), 4000)
            return
        old = ed.selectedText()
        if not old:
            pos = ed._caret_byte()
            s = ed.SendScintilla(ed.SCI_WORDSTARTPOSITION, pos, True)
            e = ed.SendScintilla(ed.SCI_WORDENDPOSITION, pos, True)
            old = ed.text()[s:e] if e > s else ""
        new, ok = QInputDialog.getText(
            self, T("Rename symbol | إعادة تسمية الرمز"),
            T("new name for '%s' | الاسم الجديد لـ '%s'" % (old, old)), text=old)
        new = str(new).strip()
        if not ok or not new or new == old:
            return
        line, col = ed.getCursorPosition()
        uri = "file://" + ed.file_path
        self.statusBar().showMessage(T("renaming... | جارٍ تغيير الاسم..."), 2000)

        def _run():
            try:
                res = client.rename(uri, line, col, new)
            except Exception as ex:
                res = {"__error": str(ex)}
            QTimer.singleShot(0, lambda r=res: self._apply_rename(r))
        threading.Thread(target=_run, daemon=True).start()

    @staticmethod
    def _edit_offsets(text, edits):
        """Absolute offsets for LSP ranges; applied last-to-first so earlier
        offsets stay valid. Columns are code points (right for BMP text)."""
        lines = text.split("\n")
        starts = [0]
        for l in lines:
            starts.append(starts[-1] + len(l) + 1)

        def off(line, col):
            line = min(line, len(lines) - 1)
            return starts[line] + min(col, len(lines[line]))
        out = []
        for e in edits:
            r = e["range"]
            out.append((off(r["start"]["line"], r["start"]["character"]),
                        off(r["end"]["line"], r["end"]["character"]),
                        e.get("newText", "")))
        out.sort(key=lambda t: t[0], reverse=True)
        return out

    def _apply_rename(self, res):
        if not res or "__error" in res:
            self.statusBar().showMessage(
                T("rename failed | التغيير فشل") + (": " + res["__error"] if res else ""), 5000)
            return
        # normalize WorkspaceEdit: changes {uri: [edits]} or documentChanges
        per_file = {}
        if isinstance(res.get("changes"), dict):
            per_file = res["changes"]
        elif isinstance(res.get("documentChanges"), list):
            for dc in res["documentChanges"]:
                td = dc.get("textDocument") or {}
                if td.get("uri") and isinstance(dc.get("edits"), list):
                    per_file.setdefault(td["uri"], []).extend(dc["edits"])
        total = 0
        files = 0
        for uri, edits in per_file.items():
            path = uri[7:] if uri.startswith("file://") else uri
            target = None
            for w in self._all_editors():
                if w.file_path == path:
                    target = w
                    break
            if target is not None:
                ops = self._edit_offsets(target.text(), edits)
                target.SendScintilla(target.SCI_BEGINUNDOACTION)
                try:
                    for s, t, new_text in ops:
                        b = new_text.encode("utf-8")
                        target.SendScintilla(target.SCI_SETTARGETSTART, s)
                        target.SendScintilla(target.SCI_SETTARGETEND, t)
                        target.SendScintilla(target.SCI_REPLACETARGET, len(b), b)
                finally:
                    target.SendScintilla(target.SCI_ENDUNDOACTION)
            else:
                try:
                    with open(path, encoding="utf-8") as fh:
                        body = fh.read()
                    for s, t, new_text in self._edit_offsets(body, edits):
                        body = body[:s] + new_text + body[t:]
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(body)
                except OSError:
                    continue
            total += len(edits)
            files += 1
        self.statusBar().showMessage(
            T("renamed: %s in %s | تم التغيير: %s في %s"
              % (plural_pair(total, "edit")[0], plural_pair(files, "file")[0],
                 plural_pair(total, "edit")[1], plural_pair(files, "file", oblique=True)[1])), 6000)

    def _update_tab_title(self, ed):
        g = self._group_of(ed)
        if not g:
            return
        i = g.indexOf(ed)
        base = os.path.basename(ed.file_path) if ed.file_path else getattr(ed, "_title", T("untitled | بدون اسم"))
        g.setTabText(i, ("● " if ed.isModified() else "") + base)

    def _update_pos(self, line, index):
        self.sb_pos.setText(T("سطر %d، عمود %d | Ln %d, Col %d" % (line + 1, index + 1, line + 1, index + 1)))

    def _open_pdf_tool(self, path):
        """3.92.6 (row 29): show the PDF tool with this file in its read tab,
        instead of throwing the file at xdg-open."""
        panel = getattr(self, "pdfcode_panel", None)
        if panel is None:
            return False
        try:
            for i in range(self.tools_tabs.count()):
                if self.tools_tabs.tabText(i).startswith("PDF"):
                    self.tools_tabs.setCurrentIndex(i)
                    break
            self.tools_dock.setVisible(True)
            panel.tabs.setCurrentWidget(panel.read)
            panel.read.open_file(path)
            return True
        except Exception:
            return False

    def preview_image(self, path):
        """3.92.6 (row 29): double-clicking an image in the file list shows it
        here. Before this, every non-PDF file went to the code editor, so an
        image opened as unreadable bytes."""
        pm = QPixmap(path)
        if pm.isNull():
            return False
        try:
            g = QApplication.primaryScreen().availableGeometry()
            maxw, maxh = int(g.width() * 0.8), int(g.height() * 0.8)
        except Exception:
            maxw, maxh = 1200, 800
        if pm.width() > maxw or pm.height() > maxh:
            pm = pm.scaled(maxw, maxh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        d = QDialog(self)
        d.setObjectName("imagePreview")
        d.setWindowTitle("%s - %s" % (os.path.basename(path),
                                      T("image preview | معاينة صورة")))
        lay = QVBoxLayout(d)
        lab = QLabel()
        lab.setPixmap(pm)
        lab.setAlignment(Qt.AlignCenter)
        lay.addWidget(lab)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        # the separators here are " | ", which is also the language-pair separator, so
        # this caption used to be read as a pair: in Arabic it printed «بايت: %d» alone
        # and dropped the path and the dimensions (row 253)
        # each side is formatted on its own and the two are handed over as one finished
        # pair, so set_textT can re-split it when the language changes
        cap = QLabel()
        cap_en = "%s  ·  %d x %d px  ·  %d bytes" % (path, pm.width(), pm.height(), size)
        cap_ar = "%s  ·  %d x %d px  ·  بايت: %d" % (path, pm.width(), pm.height(), size)
        if os.environ.get("BIPAIR_MUTATION") == "old":
            # the shape row 253 removed: " | " as a separator, one string, one language
            cap.setText("%s  |  %d x %d px  |  %d bytes | %s  |  %d x %d px  |  بايت: %d"
                        % (path, pm.width(), pm.height(), size, path, pm.width(), pm.height(), size))
        else:
            set_textT(cap, cap_en + " | " + cap_ar)
        cap.setObjectName("imagePreviewCaption")
        cap.setWordWrap(True)
        lay.addWidget(cap)
        d.show()
        d.raise_()
        d.activateWindow()
        self._img_preview = d      # keep it alive
        return True

    def open_path(self, path):
        # Row 298: when an environment is chosen, a file inside it is opened where it lives
        # (//wsl$/<distro>/...), not copied and not opened from a path that does not exist here.
        try:
            from .wslenv import open_target
            from PyQt5.QtCore import QSettings as _QS
            path = open_target(_QS("Zeyad", "Z Code"), path)
        except Exception:
            pass
        ext = os.path.splitext(path)[1].lower()
        if ext == ".pdf":
            if self._open_pdf_tool(path):
                return
            subprocess.Popen(["xdg-open", path])
            return
        if ext in IMG_EXTS and self.preview_image(path):
            return
        if ext == ".zrunbook":
            # runbook bundle: rebuild, open the markdown in the editor, preview the html
            try:
                paths = zrunbook.build_bundle(path, out_dir=self.runbook_panel._out_dir())
                self.open_path(paths[0])
                self._show_preview_file(paths[1])
            except Exception as ex:
                confirm.notice(self, "Z Code", T("تعذر فتح Runbook | cannot open runbook:") + "\n" + str(ex))
            return
        for w in self._all_editors():
            if w.file_path == path:
                self._group_of(w).setCurrentWidget(w)
                return
        for g in (self.tabs, self.tabs2):
            for i in range(g.count()):
                w = g.widget(i)
                if isinstance(w, ArabicTextEdit) and w.path == path:
                    g.setCurrentWidget(w)
                    return
        if self._is_arabic_file(path):
            if self.open_arabic_tab(path):
                return
        self.new_tab(path)

    def _is_arabic_file(self, path):
        """Row 73: the code editor does not draw a line that is entirely Arabic, so a file
        whose letters are mostly Arabic opens in the text view that does. Read, not guessed
        from the extension: the same .txt can be either."""
        try:
            if os.path.getsize(path) > 4_000_000:
                return False
            with open(path, "r", encoding="utf-8", errors="strict") as f:
                return looks_arabic(f.read())
        except Exception:
            return False

    def open_arabic_tab(self, path, group=None):
        view = ArabicTextEdit(theme=self.mode)
        try:
            view.load(path)
        except Exception as ex:
            confirm.notice(self, "Z Code", T("تعذر فتح الملف | cannot open:") + "\n" + str(ex))
            view.deleteLater()
            return None
        g = group or self.tabs
        idx = g.addTab(view, os.path.basename(path))
        from .fileicons import file_icon
        g.setTabIcon(idx, file_icon(path, theme=self.mode))
        g.setCurrentIndex(idx)
        view.setFocus()
        view.modificationChanged.connect(lambda _m, v=view: self._update_arabic_tab_title(v))
        sc = QShortcut(QKeySequence.Save, view)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(lambda v=view: self._save_arabic_view(v))
        view.switch_requested.connect(lambda v=view: self._switch_to_editor(v))
        self._push_recent(path)
        return view

    def _switch_to_editor(self, view):
        """Row 73: the explicit way back. The text and the cursor come across, and an
        unsaved edit stays unsaved - switching views must not save anything."""
        path = view.path
        text = view.toPlainText()
        line, col = view.textCursor().blockNumber(), view.textCursor().positionInBlock()
        g = self._group_of(view)
        idx = g.indexOf(view) if g is not None else -1
        # the editor is opened from disk and then given the view's text: setText on a live
        # editor leaves it modified, which is what an unsaved edit in the view should become.
        # (setModified(True) on a fresh tab does not stick - measured 22 Dec 21:19.)
        ed = self.new_tab(path)
        if ed is None:
            return
        if ed.text() != text:
            ed.setText(text)
        ed.setModified(view.document().isModified())
        try:
            ed.setCursorPosition(line, col)
        except Exception:
            pass
        if g is not None and idx >= 0:
            g.removeTab(idx)
            view.deleteLater()
        ed.setFocus()

    def _update_arabic_tab_title(self, view):
        g = self._group_of(view)
        if g is None:
            return
        name = os.path.basename(view.path or T("untitled | بدون اسم"))
        g.setTabText(g.indexOf(view), ("* " if view.document().isModified() else "") + name)

    def _save_arabic_view(self, view):
        try:
            view.save()
        except Exception as ex:
            confirm.notice(self, "Z Code", T("تعذر الحفظ | cannot save:") + "\n" + str(ex))
            return
        self._update_arabic_tab_title(view)

    def _current_arabic_view(self):
        for g in (self.tabs, self.tabs2):
            w = g.currentWidget()
            if isinstance(w, ArabicTextEdit):
                return w
        return None

    def open_at_line(self, path, line):
        self.open_path(path)
        ed = None
        for w in self._all_editors():
            if w.file_path == path:
                ed = w
                break
        if ed:
            ed.SendScintilla(ed.SCI_GOTOLINE, max(0, line - 1))
            ed.setFocus()

    def open_remote_target(self, target, path, content):
        """A file from a Remote-tab target (ssh / docker / podman / k8s)."""
        label = "%s:%s" % (target.label(), os.path.basename(path))
        ed = self.new_tab(title=label)
        if ed:
            ed.setText(content)
            ed.setModified(False)
            ed.set_lang(__import__("zcode.completion", fromlist=["lang_for_path"]).lang_for_path(path))
            ed.set_lexer_for_lang()
            ed._remote = (target, path)
            ed._title = label
            self._update_tab_title(ed)

    def open_remote_file(self, conn, path, content):
        ed = self.new_tab(title=f"{conn}:{os.path.basename(path)}")
        if ed:
            ed.setText(content)
            ed.setModified(False)
            ed.set_lang(__import__("zcode.completion", fromlist=["lang_for_path"]).lang_for_path(path))
            ed.set_lexer_for_lang()
            ed._remote = (conn, path)
            ed._title = f"{conn}:{os.path.basename(path)}"
            self._update_tab_title(ed)

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open | فتح", self.explorer.root_path)
        if path:
            self.open_path(path)

    def _db_save_target(self):
        """3.90.4: Ctrl+S while the cursor is inside a database tab (data grid / query editor) saves
        THAT tab, never some other file that happens to be open in the code editor."""
        from PyQt5.QtWidgets import QApplication
        w = QApplication.focusWidget()
        try:
            from .dbclient import DataTab, QueryTab
        except Exception:
            return None
        while w is not None:
            if isinstance(w, (DataTab, QueryTab)):
                return w
            w = w.parentWidget()
        return None

    def save_current(self):
        av = self._current_arabic_view()
        if av is not None:
            self._save_arabic_view(av)
            return
        t = self._db_save_target()
        if t is not None:
            if hasattr(t, "ctrl_s"):
                t.ctrl_s()
            else:
                t.save_edits()
            return
        ed = self.current_editor()
        if not ed:
            return
        remote = getattr(ed, "_remote", None)
        if not remote and not ed.file_path:
            alt = getattr(self, "_last_typed", None)
            if alt is not None and getattr(alt, "_remote", None) and self._group_of(alt) is not None:
                ed, remote = alt, alt._remote
        if remote:
            self._save_remote(ed, *remote)
            return
        if not ed.file_path:
            return self.save_as()
        try:
            self._runbook_tick(force=True)  # log pending typing before the disk copy changes
            old_text = ""
            try:
                with open(ed.file_path, "r", encoding="utf-8", errors="replace") as f:
                    old_text = f.read(1_000_000)
            except OSError:
                pass  # new file: the whole save is an addition
            # the bytes on disk are kept as <name>.bak before they are replaced:
            # there is no undo for overwriting a file, so the old copy must survive
            from .filebackup import backup_before_overwrite
            self._last_backup = backup_before_overwrite(ed.file_path)
            with open(ed.file_path, "w", encoding="utf-8") as f:
                f.write(ed.text())
            ed.setModified(False)
            self.recovery.clear(ed.file_path)
            self.history.snapshot(ed.file_path, ed.text())  # 3.52 local history
            self._update_tab_title(ed)
            self._push_recent(ed.file_path)
            self._refresh_gutter(ed)
            if ed.file_path == getattr(self, "_preview_file", None):
                self.preview.reload()
            self._runbook_tick(force=True)
        except Exception as ex:
            confirm.notice(self, "Z Code", T("تعذر الحفظ | cannot save:") + "\n" + str(ex))

    def _rb_editors(self):
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if hasattr(ed, "text") and hasattr(ed, "file_path"):
                yield ed

    def _runbook_begin(self):
        """Recording started: remember every open editor's current text as its baseline."""
        self._rb_seen = {}
        for ed in self._rb_editors():
            self._rb_seen[ed] = [self._rb_label(ed), ed.text(), ed.text()]
        self._rb_timer.start()

    def _rb_label(self, ed):
        if ed.file_path:
            return ed.file_path
        n = 1 + sum(1 for e in self._rb_seen if e is not ed and not e.file_path)
        return getattr(ed, "_rb_name", None) or setattr(ed, "_rb_name", "untitled-%d" % n) or ed._rb_name

    def _runbook_tick(self, force=False):
        """Every 1.5 s while recording: log editor changes in ANY open file once typing pauses
        (or at once on save / stop / force). Edits are diffs against the last logged state."""
        panel = getattr(self, "runbook_panel", None)
        log = panel.recording() if panel else None
        if not log:
            if self._rb_timer.isActive():
                self._rb_timer.stop()
            return
        live = set()
        for ed in self._rb_editors():
            live.add(ed)
            try:
                text = ed.text()
            except RuntimeError:
                continue
            rec = self._rb_seen.get(ed)
            if rec is None:
                # opened/created after Record: baseline is what is on disk (or empty for a new file)
                base = ""
                if ed.file_path:
                    try:
                        with open(ed.file_path, "r", encoding="utf-8", errors="replace") as f:
                            base = f.read(1_000_000)
                    except OSError:
                        base = ""
                rec = self._rb_seen[ed] = [self._rb_label(ed), base, base]
                if ed.file_path and not base and not text:
                    continue
            if ed.file_path and rec[0] != ed.file_path:  # untitled got saved under a name
                rec[0] = ed.file_path
            if text == rec[1]:
                rec[2] = text
                continue
            if not force and text != rec[2]:
                rec[2] = text   # still typing; wait for a quiet tick
                continue
            self._rb_log_change(log, rec[0], rec[1], text)
            rec[1] = rec[2] = text
        for ed in list(self._rb_seen):
            if ed not in live:
                del self._rb_seen[ed]

    def _rb_log_change(self, log, path, old_text, new_text):
        import difflib
        base = os.path.basename(path)
        diff = "\n".join(difflib.unified_diff(
            old_text.splitlines(), new_text.splitlines(),
            fromfile="a/" + base, tofile="b/" + base, lineterm=""))
        added = sum(1 for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        removed = sum(1 for l in diff.splitlines() if l.startswith("-") and not l.startswith("---"))
        try:
            zrunbook.append_edit(log, path, diff, added, removed,
                                 explain=zrunbook.explain_edit(path, old_text, new_text))
        except OSError:
            pass

    def _save_remote(self, ed, conn, path):
        """conn is a Remote-tab Target, or the 'user@host' text of the SSH tab."""
        from . import remotefs
        target = conn if hasattr(conn, "argv") else remotefs.Target("ssh", host=conn)
        try:
            remotefs.write_file(target, path, ed.text())
        except remotefs.RemoteError as ex:
            confirm.notice(self, "Z Code", T("remote save failed | فشل الحفظ عن بعد:") + "\n" + str(ex))
            return
        ed.setModified(False)
        self._update_tab_title(ed)
        self.statusBar().showMessage("saved on %s ✓ | تم الحفظ على %s" % (target.label(), target.label()), 3000)

    def save_as(self):
        ed = self.current_editor()
        if not ed:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save As | حفظ باسم", self.explorer.root_path)
        if path:
            ed.file_path = path
            ed.set_lang(__import__("zcode.completion", fromlist=["lang_for_path"]).lang_for_path(path))
            ed.set_lexer_for_lang()
            self.save_current()
            from .savefeedback import saved
            saved(self, path, status=getattr(self, "status_label", None))

    def close_tab(self, i=None):
        g = self._group_of(self._active_editor) if i is None else None
        if g is None:
            # find which group the index belongs to: sender or active
            snd = self.sender()
            if isinstance(snd, EditorTabs):
                g = snd
            else:
                g = self._group_of(self._active_editor)
                if g is None:
                    g = self.tabs
            i = g.currentIndex() if i is None else i
        if i is None and g is not None:
            ae = self._active_editor
            i = g.indexOf(ae) if ae is not None and g.indexOf(ae) >= 0 else g.currentIndex()        # 3.90.7: Ctrl+W / Close Tab did nothing whenever the active editor's group was found
        if i is None or i < 0:
            return
        w = g.widget(i)
        if isinstance(w, CodeEditor) and w.isModified():
            r = confirm.ask(self, "Z Code",
                                     "الملف معدّل وغير محفوظ. هل تريد إغلاقه دون حفظ؟ | Close without saving?")
            if not r:
                return
            if w.file_path:
                self.recovery.clear(w.file_path)  # discarded on purpose: nothing to recover
        g.removeTab(i)
        if self._active_editor is w:
            self._active_editor = None
        w.deleteLater()
        if self.tabs.count() == 0 and self.tabs2.count() == 0:
            self.new_tab()

    def tm_notice(self, ed=None):
        """Status-bar note whenever the open file is coloured by an extension grammar: states the ceiling."""
        from . import vsix
        ed = ed or self.current_editor()
        g = getattr(ed, "tm_grammar", None) if ed else None
        if g is None:
            return ""
        msg = vsix.GRAMMAR_CEILING
        lx = ed.lexer()
        if getattr(lx, "too_big", False):
            msg = ("File too large for extension-grammar highlighting, shown plain. | "
                   "الملف كبير جدًا للتلوين بقواعد الامتداد، يُعرض بلا تلوين.")
        elif g.skipped:
            en, ar = msg.split(" | ", 1)
            n = len(g.skipped)
            msg = "%s %s | %s %s" % (en, ("1 rule skipped." if n == 1 else "%d rules skipped." % n), ar,
                                   ("تم تخطي قاعدة واحدة." if n == 1 else "تم تخطي %d قاعدة." % n))
        msg = T(msg)
        self.statusBar().showMessage(msg, 8000)
        return msg

    def _tab_changed(self, _i):
        # the tab that is now in front is the active editor: current_editor() prefers
        # the last editor that had focus, which is still the old one at this point
        tw = self.sender()
        if isinstance(tw, QTabWidget):
            cw = tw.currentWidget()
            if isinstance(cw, CodeEditor):
                self._active_editor = cw
        ed = self.current_editor()
        if ed and getattr(ed, "tm_grammar", None) is not None:
            QTimer.singleShot(400, self.tm_notice)
        self.crumbs.setVisible(bool(ed))      # no stray "-" strip on the Start page
        if ed:
            self.sb_file.setText(short_home(ed.file_path) or "untitled")
            self.sb_lang.setText(ed.lang)
            self._update_crumbs(ed)
            self.refresh_outline()

    def _update_crumbs(self, ed):
        if ed.file_path:
            rel = os.path.relpath(ed.file_path, self.explorer.root_path or "/")
            parts = rel.split(os.sep)
            self.crumbs.setText("  <b>" + "</b>  ›  <b>".join(parts[-4:]) + "</b>")
        else:
            self.crumbs.setText("untitled")

    def _save_layout_now(self):
        """Window size/place and which panels are open, written when they change.

        They used to be written only in closeEvent, so a hard kill (or a crash)
        lost them: the next start came back at the default size with the panels
        as they were before. A short timer keeps a drag from writing on every pixel.
        """
        st = QSettings("Zeyad", "Z Code")
        st.setValue("layout_ver", "2")
        st.setValue("geometry", self.saveGeometry())
        st.setValue("state", self.saveState())
        st.sync()

    def _layout_changed(self, *_a):
        t = getattr(self, "_layout_timer", None)
        if t is None:
            from PyQt5.QtCore import QTimer as _QT
            t = _QT(self); t.setSingleShot(True); t.setInterval(700)
            t.timeout.connect(self._save_layout_now)
            self._layout_timer = t
        t.start()

    def moveEvent(self, ev):
        super().moveEvent(ev)
        self._layout_changed()

    def showEvent(self, ev):
        # Row 314: on Windows the first turn of the loop costs 2.4s and the second
        # 0.3s, so the work is one thing that happens before the loop turns. The
        # first show and the first paint are the two candidates inside it.
        if not getattr(self, "_z314_shown", False):
            self._z314_shown = True
            _stage("first showEvent")
        return super().showEvent(ev)

    def paintEvent(self, ev):
        if not getattr(self, "_z314_painted", False):
            self._z314_painted = True
            _stage("first paintEvent")
        return super().paintEvent(ev)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._layout_changed()
        # 3.92.x: a panel only ever moves because the user moved it. This used to hide the
        # Files dock on a narrow window and show it again when the window grew, so a panel
        # vanished (or came back) with no click behind it. Nothing here touches the docks now.

    # ----- dock sizing: drag the handles, double-click one to reset, or use the shortcuts -----
    def resize_tools(self, delta):
        w = self.tools_dock.width() + delta
        self.resizeDocks([self.tools_dock], [max(220, w)], Qt.Horizontal)

    def restore_all_tools(self):
        n = self.restore_panels()
        try:
            n += self.restore_tools()   # HubHost: re-dock detached tools, return pinned windows
        except Exception:
            pass
        self.statusBar().showMessage(T("Tools restored | تمت استعادة الأدوات") + " (%d)" % n, 4000)

    def restore_panels(self):
        """Bring back everything that can be hidden: the four panels, in their home areas,
        and every bottom-strip page (Terminal, Search, Problems, Errors, Debug, Tasks).
        Returns how many of them were off screen before the call."""
        n = 0
        for d, area in ((self.explorer_dock, Qt.LeftDockWidgetArea),
                        (self.tools_dock, Qt.RightDockWidgetArea),
                        (self.preview_dock, Qt.RightDockWidgetArea),
                        (self.terminal_dock, Qt.BottomDockWidgetArea)):
            if not d.isVisible():
                n += 1
            d.setFloating(False)
            self.addDockWidget(area, d)
            d.setVisible(True)
        for widget, title in getattr(self, "_bottom_pages", ()):
            if widget is None:
                continue
            if self.bottom_tabs.indexOf(widget) < 0:
                self.bottom_tabs.addTab(widget, T(title))
                n += 1
            self.bottom_tabs.setTabVisible(self.bottom_tabs.indexOf(widget), True)
        bar = self.bottom_tabs.tabBar()
        if hasattr(bar, "_mine"):          # a paging strip that hid a page re-shows it
            for i in sorted(bar._mine):
                self.bottom_tabs.setTabVisible(i, True)
            bar._mine.clear()
            bar.refit()
        self.bottom_tabs.setCurrentWidget(self.terminal)
        self.tools_dock.raise_()
        return n

    def reset_layout(self):
        """Back to the default arrangement, always fully on screen: every main
        panel visible and docked, window clamped to the available screen."""
        try:
            self.restore_tools()
        except Exception:
            pass
        if self.isFullScreen():
            self.showNormal()
        if self.isMaximized():
            self.showNormal()
        for d, area in ((self.explorer_dock, Qt.LeftDockWidgetArea), (self.tools_dock, Qt.RightDockWidgetArea),
                        (self.terminal_dock, Qt.BottomDockWidgetArea)):
            d.setFloating(False)
            self.addDockWidget(area, d)
            d.setVisible(True)
        scr = QApplication.primaryScreen()
        if scr is not None:
            a = scr.availableGeometry()
            self.resize(min(1440, a.width() - 40), min(900, a.height() - 60))
        self.fit_to_screen()
        self.reset_dock_sizes()

    def fit_to_screen(self):
        scr = QApplication.primaryScreen()
        if scr is None:
            return
        if self.isMaximized() or self.isFullScreen():
            # resizing a maximized window is ignored by the window manager but still
            # re-lays the docks out for the size that was asked for, which left the
            # panels squashed and never restored. The window already fills the screen.
            return
        a = scr.availableGeometry()
        w, h = min(self.width(), a.width() - 20), min(self.height(), a.height() - 40)
        self.resize(max(w, 400), max(h, 300))
        g = self.frameGeometry()
        x = min(max(g.x(), a.x()), a.x() + a.width() - self.width())
        y = min(max(g.y(), a.y()), a.y() + a.height() - self.height())
        self.move(x, y)

    def reset_dock_sizes(self):
        avail = max(600, self.width())
        self.resizeDocks([self.explorer_dock, self.tools_dock], [max(160, avail // 7), max(360, avail * 9 // 20)], Qt.Horizontal)
        # Row 295: 168px (22% of 768) left the terminal at 3-5 rows; 260px is the
        # measured floor for 8 rows at 1024x768, capped so the editor keeps its share.
        _term = min(max(260, self.height() * 22 // 100),
                    max(240, self.height() * 40 // 100))
        self.resizeDocks([self.terminal_dock], [_term], Qt.Vertical)

    def toggle_tools_maximized(self):
        if getattr(self, "_tools_saved", None):
            ex, tl = self._tools_saved
            self._tools_saved = None
            self.resizeDocks([self.explorer_dock, self.tools_dock], [ex, tl], Qt.Horizontal)
        else:
            self._tools_saved = (self.explorer_dock.width(), self.tools_dock.width())
            self.resizeDocks([self.explorer_dock, self.tools_dock], [120, self.width() - 240], Qt.Horizontal)

    def eventFilter(self, obj, ev):
        # double-click on a dock separator (it belongs to the window itself) resets the layout
        from PyQt5.QtCore import QEvent
        from PyQt5 import sip as _sip
        # a filter is installed on the whole application, so it is asked about objects whose
        # C++ side is already gone (a detached window closed a moment ago). Touching one is a
        # segfault, not an exception.
        if _sip.isdeleted(obj):
            return False
        # A detached window that is no longer in the host's map is a window on its way out:
        # the filter must not touch it at all. It is installed on the whole application, so it
        # is asked about it between close() and deleteLater(), and reading windowFlags() on it
        # is a segfault (smoke_3671_tools_reopen, mainwindow.py:2989).
        try:
            from .hub import DetachedWindow as _DW
            if isinstance(obj, _DW) and obj not in getattr(self, "_detached", {}).values():
                return False
        except Exception:
            pass
        if ev.type() == QEvent.Wheel and (ev.modifiers() & Qt.ControlModifier):
            # row 341: Ctrl+wheel used to work inside the editor and the terminal only, so the
            # gesture did nothing on the panels, the tree or the labels. It now zooms the whole
            # interface from anywhere, which is the level the owner asked for.
            try:
                dy = ev.angleDelta().y()
            except Exception:
                dy = 0
            if dy:
                self.set_ui_zoom(getattr(self, "ui_zoom", 1.0) + (0.1 if dy > 0 else -0.1))
            return True
        if ev.type() == QEvent.MouseButtonDblClick and obj is self and ev.button() == Qt.LeftButton:
            if self.childAt(ev.pos()) is None:
                self.reset_dock_sizes()
        elif ev.type() == QEvent.Show:
            # R49: a top-level window that is nobody's child (a popped-out panel, a
            # dialog opened without a parent) does not inherit the window-level sheet.
            # 3.92.x: menus, tooltips and popup views are top-level windows too, and
            # re-polishing one while it is open is what closed context menus as they
            # appeared. They carry their own look, so they are left alone.
            from PyQt5.QtWidgets import QWidget as _W2, QMenu as _M2
            from PyQt5.QtCore import Qt as _Qt2
            if isinstance(obj, _W2) and obj is not self and obj.isWindow() and obj.parentWidget() is None:
                kind = obj.windowFlags() & _Qt2.WindowType_Mask
                if not isinstance(obj, _M2) and kind not in (_Qt2.Popup, _Qt2.ToolTip, _Qt2.SplashScreen):
                    from .theme import restyle_window as _rw
                    _rw(obj)
        return super().eventFilter(obj, ev)

    def _f11(self):
        """F11: step into while a debug session is stopped, otherwise toggle full screen."""
        dp = getattr(self, "debug_panel", None)
        if dp is not None and getattr(dp, "client", None) is not None and getattr(dp, "_stopped", False):
            dp.step("stepIn")
        else:
            self.toggle_fullscreen()

    def toggle_fullscreen(self):
        """Flip the full-screen state in place: only the window state changes, the window is never
        hidden or closed, so tabs, scroll positions and the terminal session stay as they are.
        Honest limit: on X11 Qt can give the native window a new id for a full-screen state
        change (measured on xcb: winId differs after F11), so "same window" means the same
        QWidget and no hide/show/close event - not the same native id."""
        self.setWindowState(self.windowState() ^ Qt.WindowFullScreen)

    def _leave_fullscreen(self):
        self.setWindowState(self.windowState() & ~Qt.WindowFullScreen)

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QEvent.WindowStateChange:
            # Esc only means "leave full screen" while full screen; otherwise it keeps its other jobs
            esc = getattr(self, "_esc_fs", None)
            if esc is None:
                esc = self._esc_fs = QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self._leave_fullscreen)
            esc.setEnabled(self.isFullScreen())
            # the code editor (QsciScintilla) claims Escape as a ShortcutOverride, so a window
            # shortcut never fires while the editor has focus - which is most of the time, and
            # Esc then did nothing in full screen. An application filter sees the key first.
            if not hasattr(self, "_esc_app_filter"):
                win = self

                class _EscFullScreen(QObject):
                    def eventFilter(_self, obj, ev):
                        if (ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape
                                and win.isFullScreen()):
                            win._leave_fullscreen()
                            return True
                        return False

                self._esc_app_filter = _EscFullScreen(self)
                QApplication.instance().installEventFilter(self._esc_app_filter)

    def _explorer_renamed(self, old, new):
        for w in self._all_editors():
            if w.file_path == old:
                w.file_path = new
                self._update_tab_title(w)
                self.statusBar().showMessage("renamed | تمت إعادة التسمية", 3000)

    def _explorer_deleted(self, path):
        for w in self._all_editors():
            fp = w.file_path
            if fp and (fp == path or fp.startswith(path.rstrip(os.sep) + os.sep)):
                self.statusBar().showMessage(T("open file was deleted from disk - save to keep it | حُذف الملف المفتوح من القرص. احفظه إن أردت الاحتفاظ به"), 5000)
                break

    def _cwd_changed(self, path):
        self.terminal.set_cwd(path)
        if "git_panel" in self.__dict__ and hasattr(self.git_panel, "refresh"):
            self.git_panel.refresh()

    # ---------- run / debug / lint ----------
    def show_web_preview(self, path=None):
        ed = self.current_editor()
        f = path or (ed.file_path if ed else None)
        if not f:
            self.statusBar().showMessage("افتح ملف HTML أولًا | open an HTML file first", 3000)
            return
        if self.preview.load_file(f):
            self._preview_file = f
            self.preview_dock.show()
            self.preview_dock.raise_()
        else:
            self.statusBar().showMessage("web preview needs python3-pyqt5.qtwebengine | معاينة الويب تتطلب python3-pyqt5.qtwebengine", 5000)

    def _show_preview_file(self, path):
        if self.preview.load_file(path):
            self.preview_dock.show()
            self.preview_dock.raise_()

    def show_web_preview_url(self, url):
        if self.preview.load_url(url):
            self.preview_dock.show()
            self.preview_dock.raise_()
        else:
            self.statusBar().showMessage("معاينة الويب تتطلب python3-pyqt5.qtwebengine", 5000)

    def _focus_terminal(self):
        self.terminal_dock.show()
        self.terminal_dock.raise_()
        self.bottom_tabs.setCurrentWidget(self.terminal)

    def _run_in_terminal(self, cmd, cwd=None):
        if cwd:
            self.terminal.set_cwd(cwd)
        self.terminal_dock.setVisible(True)
        self.bottom_tabs.setCurrentWidget(self.terminal)
        self.terminal.run_command(cmd)

    def _run_cwd(self, f):
        """Run/debug always start in the OPEN PROJECT's root when the file is
        inside it; a loose file outside any project runs in its own folder."""
        root = getattr(self.explorer, "root_path", None)
        d = os.path.dirname(os.path.abspath(f))
        if root and os.path.isdir(root):
            r = os.path.abspath(root)
            if d == r or d.startswith(r.rstrip(os.sep) + os.sep):
                return r
        return d

    def run_current(self):
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage("احفظ الملف أولًا | save the file first", 3000)
            return
        self.save_current()
        f = ed.file_path
        ext = os.path.splitext(f)[1].lower()
        if ext in (".html", ".htm"):
            self.show_web_preview(f)
            return
        if ext in (".md", ".markdown"):
            # 3.92.0: Run on a Markdown file did nothing. Render the page in the app's
            # native Markdown window (no QtWebEngine involved, so it always paints).
            self.md_preview()
            return
        cmd = RUN_CMD.get(ext)
        if cmd is None:
            if ed.text().startswith("#!"):
                cmd = "bash '{f}'"
            else:
                self.statusBar().showMessage("لا يوجد أمر تشغيل لهذا النوع | no runner for this type", 3000)
                return
        self.terminal.set_cwd(self._run_cwd(f))
        self._focus_terminal()
        self.terminal.run_command(cmd.format(f=f))

    def debug_current(self):
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage("احفظ الملف أولًا | save the file first", 3000)
            return
        self.save_current()
        f = ed.file_path
        ext = os.path.splitext(f)[1].lower()
        cmd = DEBUG_CMD.get(ext)
        if cmd is None:
            self.statusBar().showMessage("لا يوجد مُنقِّح لهذا النوع | no debugger", 3000)
            return
        if ext == ".go" and not shutil.which("dlv"):
            cmd = "go run '{f}'"
            self.statusBar().showMessage("delve غير مثبّت. تم التشغيل بشكل عادي | dlv missing, plain run", 4000)
        if ext == ".cs" and not shutil.which("dotnet"):
            self.statusBar().showMessage("dotnet SDK غير مثبّت | dotnet SDK missing", 4000)
            return
        if ext in (".m", ".mm") and not shutil.which("lldb"):
            self.statusBar().showMessage("lldb غير مثبّت | lldb missing", 4000)
            return
        if ext == ".php" and not shutil.which("php"):
            self.statusBar().showMessage("php غير مثبّت | php missing", 4000)
            return
        if ext in (".c", ".cpp", ".cc") and not shutil.which("gdb"):
            self.statusBar().showMessage("gdb غير مثبّت | gdb missing", 4000)
            return
        self.terminal.set_cwd(self._run_cwd(f))
        self._focus_terminal()
        self.terminal.run_command(cmd.format(f=f))

    def run_capture_current(self):
        """Run the current file non-interactively, capture output, parse errors
        into the Errors panel with explain + fix."""
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage("احفظ الملف أولًا | save the file first", 3000)
            return
        self.save_current()
        f = ed.file_path
        ext = os.path.splitext(f)[1].lower()
        cmd = RUN_CMD.get(ext)
        if cmd is None:
            self.statusBar().showMessage("لا يوجد أمر تشغيل لهذا النوع | no runner for this type", 3000)
            return
        cwd = self._run_cwd(f)
        self.terminal_dock.setVisible(True)
        self.bottom_tabs.setCurrentWidget(self.errors_panel)
        self.errors_panel.set_errors([])
        self.errors_panel.set_result("جارٍ التشغيل… | running…")
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.setWorkingDirectory(cwd)
        out = []
        proc.readyReadStandardOutput.connect(
            lambda p=proc: out.append(bytes(p.readAllStandardOutput()).decode("utf-8", "replace")))
        proc.finished.connect(lambda code, _st, c=cwd, f=f:
                              self._run_capture_done("".join(out), code, c, f))
        self._run_capture_proc = proc
        proc.start("bash", ["-c", cmd.format(f=f)])

    def _run_capture_done(self, text, code, cwd, src_file):
        errs = errmod.parse_errors(text, cwd)
        # errors in the run file itself that parsers missed (e.g. bare bash line N)
        if not errs and code != 0:
            import re as _re
            m = _re.search(r"line (\d+)", text)
            if m:
                errs = [{"file": src_file, "line": int(m.group(1)), "col": 0,
                         "msg": text.strip().splitlines()[-1][:160], "lang": ""}]
        self.errors_panel.set_errors(errs, cwd)
        if errs:
            line = T("%s. Double-click to jump, Explain+Fix to repair | %s. انقر مرتين للانتقال، Explain+Fix للإصلاح"
                     % (plural_pair(len(errs), "error")[0], plural_pair(len(errs), "error")[1]))
            # row 71: say an install offer is waiting, but only when one really is - and put it
            # first, because the buttons at the end of this row elide the tail of a long line
            pkg = errmod.install_offer(errs)
            if pkg:
                line = T("Install offer ready in this panel: pip install %s. | عرض التثبيت جاهز في هذه اللوحة: pip install %s."
                         % (pkg, pkg)) + "\u00a0" + line
            self.errors_panel.set_result(line)
            self._error_jump(errs[0]["file"], errs[0]["line"])
        else:
            self.errors_panel.set_result("خلص بدون أخطاء ✓ | finished clean (exit %d)" % code)

    def _error_jump(self, path, line):
        self.open_at_line(path, line)
        for w in self._all_editors():
            if w.file_path == path:
                ln = max(0, line - 1)
                w.setSelection(ln, 0, ln, len(w.text(ln).rstrip("\n")) if w.text(ln) else 0)
                break

    def _apply_error_fix(self, path, line0, payload):
        self.open_path(path)
        ed = None
        for w in self._all_editors():
            if w.file_path == path:
                ed = w
                break
        if not ed:
            return
        new_text, desc = errmod.apply_fix(ed.text(), line0, payload["fix"], payload.get("match"))
        if new_text is None:
            # A missing Python package is the one fix this app can carry out itself
            # (row 71): open the install dialog with the suggestion instead of only
            # printing "run: pip install X" and leaving the user to copy it out.
            if (payload.get("fix") or {}).get("kind") == "pip_install":
                from .installdialog import InstallDialog
                InstallDialog(desc, self).exec_()
            self.errors_panel.set_result(desc)
            self.errors_panel.explain.appendPlainText(T("اقتراح | suggestion: ") + desc)
            return
        ed.setText(new_text)
        ed.setModified(True)
        self.errors_panel.set_result("تم الإصلاح ✓ (راجع الملف ثم احفظه) | fixed - review and save: " + desc)
        self._lint_editor(ed)

    def _outline_maybe(self, ed):
        if ed is not self.current_editor():
            return
        if not hasattr(self, "_outline_timer"):
            from PyQt5.QtCore import QTimer as _QT
            self._outline_timer = _QT(self, singleShot=True, interval=400)
            self._outline_timer.timeout.connect(self.refresh_outline)
        self._outline_timer.start()

    def _outline_jump(self, item, _col=0):
        data = item.data(0, Qt.UserRole)
        if data:
            self.open_at_line(data[0], data[1])

    def refresh_outline(self):
        ed = self.current_editor()
        if not ed:
            self.outline_panel.set_symbols("", [])
            return
        self.outline_panel.set_symbols(ed.file_path or "untitled",
                                       outline(getattr(ed, "lang", "python"), ed.text() or ""))

    def _open_ssh_terminal(self, user, host, port="22", key=""):
        import shlex as _shlex
        from .pinning import ssh_terminal_mode, launch_external, interactive_ssh_argv
        argv = interactive_ssh_argv(user, host, port, key)  # zssh when enabled+installed
        if ssh_terminal_mode() == "external":
            if launch_external(argv):
                self.statusBar().showMessage(T("Opened %s in a separate terminal window | فتحت %s في نافذة طرفية منفصلة" % (argv[0], argv[0])), 4000)
                return
            self.statusBar().showMessage(T("No system terminal found, using the built-in one | لا توجد طرفية للنظام، سيتم استخدام الطرفية الداخلية"), 5000)
        self.terminal_dock.setVisible(True)
        self.bottom_tabs.setCurrentWidget(self.terminal)
        t = self.terminal.new_tab()
        self.terminal.run_command(_shlex.join(argv))
        prof = (user + "@" if user else "") + host
        self.terminal.tabs.setTabText(self.terminal.tabs.indexOf(t), "ssh:" + prof)

    def lint_current(self):
        ed = self.current_editor()
        if not ed or not ed.file_path:
            self.statusBar().showMessage(T("Open a saved file to lint | افتح ملفًا محفوظًا لفحصه"), 5000)
            return
        self.save_current()
        f = ed.file_path
        ext = os.path.splitext(f)[1].lower()
        if ext in (".sh", ".bash", ".zeroshell"):
            cmd = ["bash", "-n", f]
        elif ext == ".py":
            cmd = ["python3", "-m", "py_compile", f]
        elif ext == ".json":
            cmd = ["python3", "-m", "json.tool", f]
        elif ext in (".yml", ".yaml"):
            cmd = ["python3", "-c",
                   "import sys\n"
                   "try:\n import yaml; yaml.safe_load(open(sys.argv[1])); print('yaml ok')\n"
                   "except ImportError:\n print('pyyaml غير مثبّت — لم يُفحص')\n"
                   "except Exception as e:\n print('yaml error:', e); sys.exit(1)", f]
        else:
            self.statusBar().showMessage("لا يوجد فاحص لهذا النوع | no linter", 3000)
            return
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            self.statusBar().showMessage(
                "الفاحص ما ردش في 20 ثانية | the linter did not answer in 20s", 4000)
            return
        out = (p.stdout + p.stderr).strip()
        rows = []
        if out:
            for line in out.splitlines():
                ln = 1
                msg = line
                # "file: line N: msg" or "line N"
                import re as _re
                m = _re.search(r"line (\d+)", line)
                if m:
                    ln = int(m.group(1))
                    msg = line
                if "ok" not in line.lower() and "تمام" not in line:
                    rows.append((f, ln, msg))
        msg = out.splitlines()[-1][:200] if out else "لا توجد أخطاء ✓ | no issues ✓"
        if p.returncode == 0 and not rows:
            self._show_problems([])
            self.statusBar().showMessage("لا توجد أخطاء ✓ | no issues ✓", 6000)
        else:
            self._show_problems(rows)
            self.statusBar().showMessage(msg, 6000)
        self.terminal.feed("\n[lint] " + (out or "no issues ✓") + "\n")

    # ---------- live lint ----------
    _lint_worker = None

    def _lint_editor(self, ed):
        if getattr(ed, "_remote", None):
            return
        w = self._lint_worker
        if w is not None:
            try:
                running = w.isRunning()
            except RuntimeError:
                running, self._lint_worker = False, None  # wrapper outlived its QThread
        else:
            running = False
        if running:
            self._lint_pending = ed  # run the newest request when the worker frees up
            return
        self._lint_pending = None
        text = ed.text()
        if len(text) > 400_000:
            return
        self._lint_worker = LintWorker(id(ed), ed.lang, text, ed.file_path, self)
        self._lint_worker.done.connect(lambda tok, rows, e=ed, t=text: self._lint_done(e, t, rows))
        self._lint_worker.finished.connect(self._lint_worker.deleteLater)
        self._lint_worker.start()

    def _lint_done(self, ed, text_snapshot, rows):
        try:
            stale = ed.text() != text_snapshot
        except Exception:
            stale = True
        if not stale:
            ed.set_lint_marks([(r[0], r[1], r[2]) for r in rows])
            if ed is self.current_editor():
                path = ed.file_path or "untitled"
                self._show_problems([(path, r[0] + 1, r[3]) for r in rows]
                                    + [(path, ln, m) for ln, m in self._lsp_problem_rows(path)],
                                    reveal=False)
        pending = getattr(self, "_lint_pending", None)
        self._lint_pending = None
        if pending is not None:
            QTimer.singleShot(0, lambda e=pending: self._lint_editor(e))

    # ---------- view ----------
    def _tool_tab_menu(self, pos):
        """Row 276: right-click a tool tab to give it the icon you want."""
        idx = self.tools_tabs.tabBar().tabAt(pos)
        if idx < 0:
            idx = self.tools_tabs.currentIndex()
        if idx < 0:
            return
        label = self.tools_tabs.tabText(idx)
        from PyQt5.QtWidgets import QMenu
        from . import tabicons as _ti
        menu = QMenu(self)
        menu.addAction(T("pick this tab's icon… | اختيار أيقونة هذا التاب…"),
                       lambda: self._pick_tab_icon(label))
        if _ti.get_choice(label):
            menu.addAction(T("back to the automatic icon | رجّع الأيقونة الأوتوماتيك"),
                           lambda: self._clear_tab_icon(label))
        menu.exec_(self.tools_tabs.mapToGlobal(pos))

    def _pick_tab_icon(self, label):
        from .tabiconpick import pick_for
        if pick_for(self, label):
            self._apply_tool_tab_icons()

    def _clear_tab_icon(self, label):
        from . import tabicons as _ti
        _ti.set_choice(label, "")
        self._apply_tool_tab_icons()

    def _apply_tool_tab_icons(self):
        from .hub import _tool_icon
        from .theme import THEMES as _T, DEFAULT_THEME as _DT
        color = _T.get(getattr(self, "mode", _DT), _T[_DT])["accent"]
        _want = {}
        _api = getattr(self, "_plugin_api", None)
        for _t, _ic in getattr(_api, "tab_icons", {}).items():
            _want[T(_t)] = _ic                      # the strip shows the translated title
        from . import tabicons as _ti              # row 276: the user's own choice wins
        for _tabs in (getattr(self, "tools_tabs", None), getattr(self, "bottom_tabs", None)):
            if _tabs is None:
                continue
            for _i in range(_tabs.count()):
                _pick = _ti.get_choice(_tabs.tabText(_i))
                if _pick:
                    _want[_tabs.tabText(_i)] = _pick
        for tabs in (getattr(self, "tools_tabs", None),
                     getattr(self, "bottom_tabs", None)):
            if tabs is None:
                continue
            for i in range(tabs.count()):
                tabs.setTabIcon(i, _tool_icon(tabs.tabText(i), color,
                                              _want.get(tabs.tabText(i))))

    def _refresh_file_icons(self, theme=None):
        from .fileicons import file_icon
        theme = theme or self.mode
        explorer = getattr(self, "explorer", None)
        model = getattr(explorer, "model", None) if explorer else None
        if model is not None:
            model._z_theme = theme
            top = model.index(self.explorer.root_path)
            idx0 = model.index(0, 0, top)
            model.dataChanged.emit(idx0, idx0)
            model.layoutChanged.emit()
        for g in (self.tabs, self.tabs2):
            for i in range(g.count()):
                w = g.widget(i)
                if isinstance(w, CodeEditor) and w.file_path:
                    g.setTabIcon(i, file_icon(w.file_path, theme=theme))

    def _rebuild_theme_menu(self):
        m = self._m_theme
        m.clear()
        for name in THEMES:
            a = QAction(name, self)
            a.setCheckable(True)
            a.triggered.connect(lambda _=False, n=name: self.apply_theme(n))
            m.addAction(a)
        self._theme_actions = list(m.actions())
        m.addSeparator()
        mg = QAction("Theme Manager | مدير السمات", self)
        mg.triggered.connect(self.show_theme_manager)
        m.addAction(mg)
        self._theme_mgr_action = mg
        for a in self._theme_actions:
            a.setChecked(a.text() == getattr(self, "mode", None))

    def show_extensions(self):
        from .extmanager import ExtManagerDialog
        ExtManagerDialog(self).exec_()

    def show_theme_manager(self):
        from .thememanager import ThemeManagerDialog
        ThemeManagerDialog(self).exec_()

    def _theme_subtree(self, root):
        """Re-tint one panel subtree (used when a held-back tool tab is shown)."""
        from PyQt5.QtWidgets import QWidget as _W4
        for x in [root] + root.findChildren(_W4):
            x.update()
            rt = getattr(x, "refresh_theme", None)
            if callable(rt):
                rt()

    def _pin_target(self):
        """The tool page showing in the tools dock, or None when there is none."""
        try:
            w = self.tools_tabs.currentWidget()
        except Exception:
            return None
        return w if w is not None else None

    def _sync_pin_button(self):
        if getattr(self, "pin_mgr", None) is None:
            return
        w = self._pin_target()
        key = self.pin_mgr.key_of(w) if w is not None else None
        on = bool(key) and self.pin_mgr.is_pinned(key)
        self.pin_tool_b.setText("\u2605" if on else "\u2606")
        self.pin_tool_b.setToolTip(
            T("Unpin from the sidebar | شيل التثبيت من القايمة") if on
            else T("Pin to the sidebar | ثبّت في القايمة"))

    def toggle_pin_current_tool(self):
        if getattr(self, "pin_mgr", None) is None:
            return
        w = self._pin_target()
        if w is None:
            return
        key = self.pin_mgr.key_of(w)
        if self.pin_mgr.is_pinned(key):
            self.pin_mgr.unpin(key)
        else:
            self.pin_mgr.pin(key, self.tools_tabs.tabText(self.tools_tabs.currentIndex()))
        self._sync_pin_button()

    def reload_current_tool(self):
        """Reload the tool page that is showing: the refresh control on the tool strip."""
        page = self.tools_tabs.currentWidget()
        if self._reload_page(page):
            self.statusBar().showMessage(T("تم إعادة تحميل الأداة ✓ | tool reloaded"), 5000)
        else:
            self.statusBar().showMessage(
                T("هذه الأداة لا تحتاج إعادة تحميل | this tool has nothing to reload"), 5000)

    def _reload_page(self, page, depth=0):
        """Call the page's own reload/refresh. Scroll wrappers, tab containers and
        tool pages that hold their own tab widget are followed down to the real page."""
        if page is None or depth > 4:
            return False
        for name in ("reload", "refresh"):
            fn = getattr(page, name, None)
            if callable(fn) and not _qt_builtin_slot(page, name):
                try:
                    if fn() is False:      # the page said it has nothing to reload
                        continue
                    return True
                except Exception:
                    pass
        if isinstance(page, QScrollArea):
            return self._reload_page(page.widget(), depth + 1)
        if isinstance(page, QTabWidget):
            return self._reload_page(page.currentWidget(), depth + 1)
        inner = getattr(page, "tabs", None)
        if isinstance(inner, QTabWidget):
            return self._reload_page(inner.currentWidget(), depth + 1)
        return False

    def _flush_tab(self, idx=None):
        """R49: bring the tool page that was just shown up to date.

        ScrollTabs parents only the visible page, which is what keeps a theme switch
        short, so a page that was hidden during a theme or language change is
        re-tinted and retranslated here, before it is painted.
        """
        tw = getattr(self, "tools_tabs", None)
        if tw is None:
            return
        if idx is None or idx < 0:
            idx = tw.currentIndex()
        if idx < 0:
            return
        page = tw.widget(idx)
        if page is None:
            return
        if getattr(page, "_zc_theme", None) != getattr(self, "mode", None):
            self._theme_subtree(page)
            page._zc_theme = getattr(self, "mode", None)
        lang = getattr(self, "lang", "en")
        if getattr(page, "_zc_lang", None) != lang:
            from .i18n import apply_language_soon as _al
            try:
                # row 313: one walk per turn, not one per tab switch
                _al(page, lang)
            except Exception:
                import traceback
                traceback.print_exc()
            page._zc_lang = lang

    def apply_theme(self, theme):
        theme = LEGACY.get(theme, theme)
        if theme not in THEMES:
            theme = DEFAULT_THEME
        from . import theme as _thm
        if not getattr(_thm, "_OV_LOADED", False):
            _thm._OV_LOADED = True
            _thm.apply_overrides()
        self.mode = theme
        set_current(theme)
        from .theme import app_palette, set_root_qss, restyle_window, set_language_font
        set_language_font(getattr(self, "lang", "en"))
        QApplication.instance().setPalette(app_palette(theme))
        # R49: apply the sheet at window level, not application level. Same sheet, same
        # pixels, but QApplication.setStyleSheet repolishes every widget in the process
        # (~2.5 s here) while the window-level call repolishes the same tree without the
        # application-wide pass (~0.4 s). Popped-out panels and parentless dialogs are
        # covered by the loop below and by the Show filter in eventFilter().
        if QApplication.instance().styleSheet():
            QApplication.instance().setStyleSheet("")
        set_root_qss(self, qss(theme))
        from PyQt5.QtWidgets import QWidget as _W0
        for _tl in QApplication.topLevelWidgets():
            if _tl is not self and _tl.isWindow() and _tl.isVisible():
                restyle_window(_tl)
                # A popped-out tool keeps its own children, so the repaint loop below (which
                # walks this window's tree) never reached them: the frame changed colour and
                # the panel inside kept the old paint. Repaint them here too.
                if os.environ.get("ZC_MUTATE_128") == "1":
                    continue  # the state before e59bc40: a popped-out panel keeps its old paint
                for _w2 in _tl.findChildren(_W0):
                    _w2.update()
                    _rt2 = getattr(_w2, "refresh_theme", None)
                    if callable(_rt2):
                        _rt2()
        # custom-painted panels follow the theme live, no restart
        from PyQt5.QtWidgets import QWidget as _W
        for w in self.findChildren(_W):
            w.update()
            rt = getattr(w, "refresh_theme", None)
            if callable(rt):
                rt()
        for w in self._all_editors():
            w.apply_mode(theme)
        self.terminal.set_colors(theme)
        self._retint_icons()
        self._refresh_file_icons(theme)
        for a in getattr(self, "_theme_actions", []):
            a.setChecked(a.text() == theme)
        st = QSettings("Zeyad", "Z Code")
        st.setValue("theme_name", theme)
        st.sync()

    def cycle_theme(self):
        names = list(THEMES.keys())
        i = names.index(self.mode) if self.mode in names else 0
        self.apply_theme(names[(i + 1) % len(names)])

    def toggle_theme(self):
        self.cycle_theme()

    def toggle_wrap(self):
        ed = self.current_editor()
        if ed:
            on = ed.toggle_wrap()
            self.statusBar().showMessage("التفاف السطور: " + ("مفعّل | on" if on else "معطّل | off"), 2000)

    def toggle_whitespace(self):
        on = not getattr(self, "_render_ws", True)
        self._render_ws = on
        CodeEditor._ws_default = on
        st = QSettings("Zeyad", "Z Code")
        st.setValue("render_ws", "true" if on else "false")
        for ed in self._all_editors():
            ed.set_whitespace_visible(on)
        self.statusBar().showMessage(
            T("whitespace dots | نقط المسافات: ") + (T("on | مفعّل") if on else T("off | معطّل")), 2000)

    def toggle_autosave(self):
        self._autosave_on = not getattr(self, "_autosave_on", False)
        if self._autosave_on:
            self._autosave_timer.start()
        else:
            self._autosave_timer.stop()
        st = QSettings("Zeyad", "Z Code")
        st.setValue("autosave", self._autosave_on)
        self.statusBar().showMessage("حفظ تلقائي: " + ("مفعّل | on" if self._autosave_on else "معطّل | off"), 2500)

    def _autosave(self):
        for ed in self._all_editors():
            if ed.isModified() and ed.file_path and not getattr(ed, "_remote", None):
                try:
                    with open(ed.file_path, "w", encoding="utf-8") as f:
                        f.write(ed.text())
                    ed.setModified(False)
                    self._update_tab_title(ed)
                except Exception:
                    pass

    def _md_run_preview(self, ed):
        """Run on a Markdown file: render it and show the page in the preview dock."""
        import tempfile
        from PyQt5.QtGui import QTextDocument
        doc = QTextDocument()
        doc.setMarkdown(ed.text())
        path = os.path.join(tempfile.gettempdir(), "zcode-md-preview.html")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(doc.toHtml())
        except OSError:
            return False
        if not self.preview.load_file(path):
            return False
        self.preview_dock.show()
        self.preview_dock.raise_()
        self.statusBar().showMessage(T("Markdown rendered in the preview | تم عرض Markdown"), 3000)
        return True

    def md_preview(self):
        ed = self.current_editor()
        if not ed:
            return
        d = QDialog(self)
        d.setWindowTitle(T("Markdown Preview | معاينة MD"))
        d.resize(720, 640)
        v = QVBoxLayout(d)
        from PyQt5.QtWidgets import QTextBrowser
        b = QTextBrowser()
        b.setMarkdown(ed.text())
        b.setOpenExternalLinks(True)
        v.addWidget(b)
        d.exec_()

    def open_pdf_external(self):
        path, _ = QFileDialog.getOpenFileName(self, "PDF", self.explorer.root_path, "PDF (*.pdf)")
        if path:
            subprocess.Popen(["xdg-open", path])

    # ---------- bundled user guide ----------
    def guide_pdf_path(self, lang):
        """Path of the bundled guide PDF for this UI language (ar / en)."""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "guide",
                            "ZCode-User-Guide-%s.pdf" % lang.upper())

    def open_guide(self, lang=None):
        """Open the bundled guide inside Z Code, in its own dock."""
        if not lang:
            from .i18n import current_lang
            lang = current_lang()
        path = self.guide_pdf_path(lang)
        # the guide ships as page images of this product's own section, in zcode-<lang>
        # (owner, 21 Dec 13:23). The old <lang> folder is still read when it is the only one
        # there, so a package built before the section existed keeps opening its guide.
        _base = os.path.dirname(path)
        gdir = os.path.join(_base, "zcode-%s" % lang)
        if not (os.path.isdir(gdir) and any(f.endswith(".jpg") for f in os.listdir(gdir))):
            _legacy = os.path.join(_base, lang)
            if os.path.isdir(_legacy) and any(f.endswith(".jpg") for f in os.listdir(_legacy)):
                gdir = _legacy
        if not os.path.isdir(gdir) or not any(f.endswith(".jpg") for f in os.listdir(gdir)):
            self.statusBar().showMessage(
                T("the guide is missing from this install | الدليل غير موجود في هذا التثبيت"), 6000)
            return
        from .guideview import GuideViewer
        old = getattr(self, "_guide_tab", None)
        if old is not None:
            i = self.bottom_tabs.indexOf(old)
            if i >= 0:
                self.bottom_tabs.removeTab(i)
            old.deleteLater()
        title = ("دليل Z Code" if lang == "ar" else "Z Code guide")
        viewer = GuideViewer(gdir, title, rtl=(lang == "ar"), parent=self)
        self._guide_tab = viewer
        i = self.bottom_tabs.addTab(viewer, T("Guide | دليل"))
        self.bottom_tabs.setCurrentIndex(i)
        self.terminal_dock.show()
        # a page cannot be read in a strip: the guide takes a little over half the window when it
        # opens, and the reader can still drag the splitter (owner, 21 Dec 12:27)
        _want = max(460, int(self.height() * 0.55))
        self.terminal_dock.setMinimumHeight(_want)
        self.resizeDocks([self.terminal_dock], [_want], Qt.Vertical)
        self.statusBar().showMessage(
            T("opened the guide | تم فتح الدليل") + ": " + ("AR" if lang == "ar" else "EN"), 5000)

    # ---------- generators ----------
    def run_generator(self, g):
        d = QInputDialog(self)
        d.setWindowTitle(T("Generate | توليد"))
        d.setLabelText(T("directory: | المجلد:"))
        d.setOkButtonText(T("OK | موافق"))
        d.setCancelButtonText(T("Cancel | إلغاء"))
        d.setTextValue(self.explorer.root_path)
        if not d.exec_():
            return
        directory = d.textValue().strip() or self.explorer.root_path
        fname, ok = QInputDialog.getText(self, T("Generate | توليد"), T("filename: | اسم الملف:"),
                                         text=g["filename"])
        if not ok or not fname.strip():
            return
        path = os.path.join(directory, fname.strip())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            # row 445: a credential in a generated file is generated here, not copied from the
            # template - every copy of a template used to share the same password
            from .gencreds import render as _render_creds
            body = _render_creds(g["body"])
            if path.lower().endswith((".html", ".htm", ".css")):
                from .formatter import format_text
                body = format_text(body, path)[0]
            f.write(body)
        self.open_path(path)
        from .savefeedback import saved
        saved(self, path)
        self.statusBar().showMessage(T("تم التوليد:  | generated: ") + path, 4000)

    # ---------- help ----------
    def _about(self):
        d = QDialog(self)
        d.setWindowTitle("Z Code")
        lay = QVBoxLayout(d)
        lay.setContentsMargins(36, 28, 36, 22)
        lay.setSpacing(6)
        light = self.palette().window().color().lightness() > 140
        logo = QPixmap(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo",
                                    "z-code-128-%s.png" % ("light" if light else "dark")))
        if not logo.isNull():
            il = QLabel(); il.setAlignment(Qt.AlignCenter)
            il.setPixmap(logo.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            lay.addWidget(il)
        name = QLabel("Z Code " + CURRENT_VERSION); name.setAlignment(Qt.AlignCenter)
        nf = name.font(); nf.setPointSizeF(nf.pointSizeF() + 6); nf.setBold(True); name.setFont(nf)
        lay.addWidget(name)
        desc = QLabel(T("A DevOps IDE with smart completion, terminal and tools. | "
                        "بيئة DevOps متكاملة: محرر بإكمال ذكي وطرفية وأدوات."))
        desc.setAlignment(Qt.AlignCenter); desc.setWordWrap(True)
        lay.addWidget(desc)
        lay.addSpacing(10)
        brand = QLabel("Developed by Eng. Zeyad Hossam"); brand.setAlignment(Qt.AlignCenter)
        bf = brand.font(); bf.setPointSizeF(max(7.0, bf.pointSizeF() - 1.5)); bf.setLetterSpacing(QFont.AbsoluteSpacing, 1.8)
        brand.setFont(bf); brand.setStyleSheet("color: palette(mid);")
        lay.addWidget(brand)
        mail = QLabel(AUTHOR_EMAIL); mail.setAlignment(Qt.AlignCenter)
        mf = mail.font(); mf.setPointSizeF(max(6.5, mf.pointSizeF() - 2.5)); mail.setFont(mf)
        mail.setStyleSheet("color: palette(mid);")
        mail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(mail)
        lay.addSpacing(8)
        ok = QPushButton("OK"); ok.clicked.connect(d.accept); ok.setDefault(True)
        row = QHBoxLayout(); row.addStretch(1); row.addWidget(ok); row.addStretch(1)
        lay.addLayout(row)
        self._about_dialog = d
        d.exec_()

    # ---------- auto-update (3.82.0) ----------
    def _build_update_banner(self):
        fr = QFrame()
        fr.setObjectName("updateBanner")
        fr.setStyleSheet("QFrame#updateBanner { background: #14394d; border-bottom: 1px solid #1f5c7a; } QFrame#updateBanner QLabel { color: #eaf6fb; font-weight: bold; }")
        lay = QHBoxLayout(fr)
        lay.setContentsMargins(8, 4, 8, 4)
        self.update_label = QLabel("")
        lay.addWidget(self.update_label, 1)
        self.update_btn = QPushButton("Update | تحديث")
        self.update_btn.clicked.connect(self._update_install)
        lay.addWidget(self.update_btn)
        later = QPushButton("Later | لاحقًا")
        later.clicked.connect(self._update_later)
        lay.addWidget(later)
        fr.hide()
        return fr

    def _update_check(self, manual=False):
        from . import updater
        st = QSettings("Zeyad", "Z Code")
        repo = updater.get_repo(st)
        if not repo:
            if manual:
                confirm.notice(self, T("Updates | التحديثات"), T(
                    "No update repo is set yet. Open Help > Set update repo and enter owner/name. | "
                    "لم يُضبط مستودع التحديثات بعد. افتح مساعدة > ضبط مستودع التحديث وأدخل المالك/الاسم."))
            return
        if not updater.updates_enabled(st):
            if manual:
                confirm.notice(self, T("Updates | التحديثات"), T(
                    "Update checks are turned off. | فحص التحديثات معطّل."))
            return
        self._update_manual = manual
        bridge = self._update_bridge

        def work():
            # the window can close while the check is in flight, and Qt deletes
            # the bridge with it; emitting on the dead object raises in this
            # thread and spams the log for a check nobody is waiting for any more.
            def emit(name, value):
                # reaching the signal itself is what raises on a deleted object,
                # so the lookup has to be inside the guard too
                try:
                    getattr(bridge, name).emit(value)
                except RuntimeError:
                    pass
            try:
                info = updater.check_for_update(repo, CURRENT_VERSION)
                emit("result", info)
            except Exception as e:
                emit("error", str(e))
        threading.Thread(target=work, daemon=True).start()

    def _update_later(self):
        """Hide the notice and remember this release, so it is not offered again
        until a newer one exists. A manual check still reports it."""
        from . import updater
        info = getattr(self, "_update_info", None) or {}
        tag = info.get("tag", "")
        if tag:
            updater.set_skipped(QSettings("Zeyad", "Z Code"), tag)
        self.update_banner.hide()
        if tag:
            self.statusBar().showMessage(T(
                "%s will not be offered again; Help > Check for updates still shows it. | "
                "لن يُعرض %s مرة أخرى؛ أمر مساعدة > فحص التحديثات يعرضه." % (tag, tag)), 6000)

    def _update_on_result(self, info):
        from . import updater
        manual = getattr(self, "_update_manual", False)
        st = QSettings("Zeyad", "Z Code")
        updater.set_last_check(st)
        if not manual and info.get("tag") and info.get("tag") == updater.skipped_tag(st):
            return                      # the user pressed Later on this release
        if info.get("latest"):
            if manual:
                confirm.notice(self, T("Updates | التحديثات"), T(
                    "Z Code is up to date. | Z Code محدّث لآخر إصدار."))
            return
        if not info.get("deb_asset") or not info.get("sha_asset"):
            if manual:
                confirm.notice(self, T("Updates | التحديثات"), T(
                    "A newer release exists but it has no verified .deb package yet. | "
                    "يوجد إصدار أحدث لكن لا تتوفر له حزمة deb موثّقة بعد."))
            return
        self._update_info = info
        tag = info.get("tag", "")
        set_textT(self.update_label, "Z Code %s is available | Z Code %s متاح" % (tag, tag))
        self.update_btn.setEnabled(True)
        self.update_banner.show()

    def _ai_focus(self):
        for i in range(self.tools_tabs.count()):
            w = self.tools_tabs.widget(i)
            inner = getattr(w, "_zc_inner", None)
            if w is self.ai_panel or inner is self.ai_panel:
                self.tools_tabs.setCurrentIndex(i)
                break
        self.tools_dock.setVisible(True)
        self.ai_panel.input.setFocus()

    def _ai_on_selection(self, mode):
        ed = self.current_editor()
        sel = ed.selectedText() if ed is not None else ""
        if not sel.strip():
            self.statusBar().showMessage(T(
                "Select some code first. | حدّد الكود أولًا."), 5000)
            return
        path = getattr(ed, "path", "") or T("untitled | بدون اسم")
        if mode == "explain":
            prompt = T("Explain this code from %s: | اشرح هذا الكود من %s:" % (path, path))
        elif mode == "tests":
            prompt = T("Write tests for this code from %s: | اكتب اختبارات لهذا الكود من %s:" % (path, path))
        else:
            prompt = T("Fix this code from %s and show the fixed version: | أصلح هذا الكود من %s وأرني النسخة المصححة:" % (path, path))
        self._ai_focus()
        self.ai_panel.ask(prompt, context=sel)

    def _ai_current_file(self):
        """Path and text of the file being edited, for the AI attach toggle."""
        ed = self.current_editor()
        if ed is None:
            return "", ""
        path = getattr(ed, "file_path", "") or getattr(ed, "path", "")
        try:
            text = ed.text()
        except Exception:
            text = ""
        return (path or T("untitled | بدون اسم"), text or "")

    def _ai_insert_text(self, text):
        """Put the assistant's reply into the file the user is editing."""
        ed = self.current_editor()
        if ed is None or not (text or "").strip():
            return False
        ed.insert(text)
        return True

    def _update_restore_banner(self):
        """Put the banner back to its idle 'available' state after a failure."""
        self._update_busy = False
        self.update_btn.setEnabled(True)
        info = getattr(self, "_update_info", None) or {}
        tag = info.get("tag", "")
        set_textT(self.update_label,
                  "Z Code %s is available | Z Code %s متاح" % (tag, tag))
        if info:
            self.update_banner.show()

    def _update_on_installed(self, path):
        from . import updater
        try:
            proc = updater.install_deb(path)
        except Exception as e:
            self._update_restore_banner()
            confirm.notice(self, T("Updates | التحديثات"),
                                T("Install failed: %s | فشل التثبيت: %s" % (pick(str(e), "en"), pick(str(e), "ar"))))
            return
        # the admin prompt belongs to pkexec/terminal; keep the window out of
        # its way and wait for the real exit code before telling the user anything
        self._update_busy = False
        self.update_banner.hide()
        self.statusBar().showMessage(T(
            "Installing the verified package. Approve the admin prompt to finish. | "
            "جارٍ تثبيت الحزمة المتحقَّق من بصمتها. وافق على طلب صلاحية المدير لإتمام التثبيت."), 0)
        bridge = self._update_bridge

        def wait():
            try:
                code = proc.wait()
            except Exception:
                code = -1
            bridge.install_done.emit(int(code))
        threading.Thread(target=wait, daemon=True).start()

    def _update_on_install_finished(self, code):
        self.statusBar().clearMessage()
        if code == 0:
            self.update_banner.hide()
            confirm.notice(self, T("Updates | التحديثات"), T(
                "The new version is installed. Close Z Code and open it again to use it. | "
                "تم تثبيت الإصدار الجديد. أغلق Z Code وافتحه من جديد لاستخدامه."))
        else:
            self._update_restore_banner()
            confirm.notice(self, T("Updates | التحديثات"), T(
                "Nothing was installed: the admin prompt was cancelled or refused, so this machine is unchanged. "
                "Press Update to try again. | "
                "لم يُثبَّت شيء: أُلغي طلب صلاحية المدير أو رُفض، والجهاز كما هو. "
                "اضغط تحديث للمحاولة مرة أخرى."))

    def _update_on_error(self, msg):
        from . import updater
        updater.set_last_check(QSettings("Zeyad", "Z Code"))
        en, ar = pick(str(msg), "en"), pick(str(msg), "ar")
        if getattr(self, "_update_busy", False):
            # a download or checksum failure the user asked for: never silent
            self._update_restore_banner()
            confirm.notice(self, T("Updates | التحديثات"), T(
                "The update was not installed: %s | لم يتم تثبيت التحديث: %s" % (en, ar)))
            return
        if getattr(self, "_update_manual", False):
            confirm.notice(self, T("Updates | التحديثات"),
                                T("Update check failed: %s | فشل فحص التحديث: %s" % (en, ar)))
        else:
            self.statusBar().showMessage(T("Update check failed | فشل فحص التحديث"), 5000)

    def _update_install(self):
        info = getattr(self, "_update_info", None)
        if not info:
            return
        from . import updater
        self._update_busy = True
        self.update_btn.setEnabled(False)
        self.update_label.setText(T("Downloading and verifying... | جارٍ التنزيل والتحقق…"))
        bridge = self._update_bridge
        dest = os.path.join(os.path.expanduser("~"), ".cache", "z-code-update")

        def work():
            try:
                path = updater.download_update(info, dest)
                bridge.installed.emit(path)
            except Exception as e:
                bridge.error.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def _update_set_repo(self):
        from . import updater
        st = QSettings("Zeyad", "Z Code")
        cur = updater.get_repo(st)
        txt, ok = QInputDialog.getText(self, T("Update repo | مستودع التحديث"), T(
            "GitHub repo for releases (owner/name) | مستودع جيت هاب للإصدارات (المالك/الاسم):"),
            text=cur)
        if ok:
            updater.set_repo(st, txt)
            if txt.strip():
                self._update_check(manual=True)

    def _shortcuts_help(self):
        rows = [
            ("Tab", "قبول الاقتراح / إكمال النص الشبحي · accept suggestion"),
            ("Esc", "قفل قايمة الاقتراحات · close completion"),
            ("Ctrl+P", "فتح سريع لأي ملف · quick open"),
            ("Ctrl+Shift+P", "قايمة الأوامر · command palette"),
            ("Ctrl+F / Ctrl+H", "بحث / استبدال في الملف · find / replace"),
            ("Ctrl+Shift+F", "بحث في كل الملفات · find in files"),
            ("Ctrl+G", "انتقال إلى سطر · go to line"),
            ("Ctrl+B / Ctrl+J", "الملفات / الأدوات · explorer / tools"),
            ("Ctrl+` / Ctrl+Shift+`", "الطرفية / تبويب طرفية جديد · terminal / new terminal tab"),
            ("Ctrl+N/O/S/W", "جديد/فتح/حفظ/قفل · new/open/save/close"),
            ("Ctrl+Shift+S", "حفظ باسم · save as"),
            ("Ctrl+D", "تحديد الكلمة وتكرار التحديد · select word / next occurrence"),
            ("Ctrl+/", "تعليق/فك تعليق · toggle comment"),
            ("Ctrl+Shift+K", "مسح السطر · delete line"),
            ("Ctrl+Shift+D أو Shift+Alt+↓", "نسخ السطر · duplicate line"),
            ("Alt+↑ / Alt+↓", "تحريك السطر فوق/تحت · move line up/down"),
            ("Alt+← / Alt+→", "التنقل بين الأقسام · switch panes"),
            ("Alt+Z", "التفاف السطور · word wrap"),
            ("Ctrl+\\", "تقسيم المحرر · split editor"),
            ("Ctrl+Shift+T", "الثيم التالي · next theme"),
            ("Ctrl+Alt+Shift+L", "عربي/إنجليزي · language (كان Ctrl+L — وأصبح Ctrl+L يمسح شاشة الطرفية)"),
            ("Ctrl+Shift+V", "معاينة الويب · web preview"),
            ("Ctrl+= / Ctrl+- / Ctrl+0", "تكبير/تصغير/أصلي · zoom"),
            ("Ctrl+Scroll", "تكبير في المحرر والطرفية · zoom"),
            ("F5 / Ctrl+F5 / Shift+F5", "ديبج · debug / تشغيل · run / إيقاف · stop"),
            ("F9 / F10 / F11 / Shift+F11", "نقطة توقف / خطوات · breakpoint / step"),
            ("F7", "فحص الأخطاء · lint"),
            ("F1", "ورقة الاختصارات · this sheet"),
        ]
        d = QDialog(self)
        d.setWindowTitle(T("Shortcuts | الاختصارات"))
        d.resize(640, 560)
        v = QVBoxLayout(d)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        grid = QGridLayout(inner)
        for r, (key, desc) in enumerate(rows):
            k = QLabel("<b>" + key + "</b>")
            grid.addWidget(k, r, 0)
            if " · " in desc:  # stored as "AR · EN"; show the active language only
                ar_d, en_d = desc.split(" · ", 1)
                desc = ar_d if self.lang == "ar" else en_d
            grid.addWidget(QLabel(desc), r, 1)
        scroll.setWidget(inner)
        v.addWidget(scroll)
        d.exec_()

    # ---------- git gutter / diff / branches ----------
    _gutter_worker = None

    def _refresh_gutter(self, ed):
        if not ed.file_path or getattr(ed, "_remote", None):
            return
        d = os.path.dirname(ed.file_path)
        if not gitplus.is_repo(d):
            ed.set_git_marks(set(), set(), set())
            return
        self._gutter_worker = gitplus.GutterWorker(ed, ed.file_path, self)
        self._gutter_worker.done.connect(self._gutter_done)
        self._gutter_worker.finished.connect(self._gutter_worker.deleteLater)
        self._gutter_worker.start()

    def _gutter_done(self, ed, added, modified, deleted):
        try:
            ed.set_git_marks(added, modified, deleted)
        except RuntimeError:
            pass  # editor deleted while worker ran

    def open_diff(self, path):
        text = gitplus.file_diff(path)
        if not text.strip():
            self.statusBar().showMessage("لا توجد فروقات | no diff", 3000)
            return
        ed = self.new_tab(title=T("diff: | فرق: ") + os.path.basename(path))
        if ed:
            ed._title = T("diff: | فرق: ") + os.path.basename(path)
            ed.lang = "diff"
            ed.set_lexer_for_lang()
            ed.setText(text)
            ed.setModified(False)
            ed.setReadOnly(True)
            self._update_tab_title(ed)

    def _insert_snippet(self, lang, trig, body):
        ed = self.current_editor()
        if not ed:
            return
        pos = ed.SendScintilla(ed.SCI_GETCURRENTPOS)
        payload = body.encode("utf-8")
        ed.SendScintilla(ed.SCI_INSERTTEXT, pos, payload)
        ed.SendScintilla(ed.SCI_GOTOPOS, pos + len(payload))
        ed.setFocus()

    def diff_two_tabs(self):
        tabs = self.tabs
        if tabs.count() < 2:
            self.statusBar().showMessage("يلزم فتح تبويبين | need two open tabs", 3000)
            return
        i = tabs.currentIndex()
        j = i + 1 if i + 1 < tabs.count() else i - 1
        a, b = tabs.widget(i), tabs.widget(j)
        import difflib
        text = "\n".join(difflib.unified_diff(
            a.text().splitlines(), b.text().splitlines(),
            fromfile=getattr(a, "_title", "left") or "left",
            tofile=getattr(b, "_title", "right") or "right", lineterm=""))
        if not text.strip():
            self.statusBar().showMessage("التابين متطابقين | tabs are identical", 3000)
            return
        ed = self.new_tab(title="diff: tabs | تابين")
        if ed:
            ed._title = "diff: tabs"
            ed.lang = "diff"
            ed.set_lexer_for_lang()
            ed.setText(text)
            ed.setModified(False)
            ed.setReadOnly(True)
            self._update_tab_title(ed)

    def pick_color(self):
        import re as _re
        ed = self.current_editor()
        if not ed:
            return
        line, col = ed.getCursorPosition()
        text = ed.text(line) or ""
        m = None
        for m in _re.finditer(r"#[0-9a-fA-F]{6}\b", text):
            if m.start() <= col <= m.end():
                break
        else:
            m = None
        from PyQt5.QtGui import QColor
        initial = QColor(m.group(0)) if m else QColor("#7aa2f7")
        c = QColorDialog.getColor(initial, self, "Pick color | اختر لون")
        if not c.isValid():
            return
        hexv = c.name()
        if m:
            ed.setSelection(line, m.start(), line, m.end())
            ed.replaceSelectedText(hexv)
        else:
            pos = ed.SendScintilla(ed.SCI_GETCURRENTPOS)
            ed.SendScintilla(ed.SCI_INSERTTEXT, pos, hexv.encode("utf-8"))
            ed.SendScintilla(ed.SCI_GOTOPOS, pos + len(hexv))

    # ---------- workspace sessions ----------
    def _recent_roots(self):
        st = QSettings("Zeyad", "Z Code")
        return st.value("recent_files", []) or []

    def new_project_dialog(self):
        from . import projectwizard
        # 3.92.0: "Create inside" defaulted to whatever node the tree was standing on, so
        # creating a project while inside another one silently nested them. Default to Home;
        # the field stays editable for anyone who means to nest on purpose.
        dlg = projectwizard.ProjectWizardDialog(self, base_dir=os.path.expanduser("~"))
        if not dlg.exec_() or not dlg.result:
            return
        tpl_id, name, root, git_init = dlg.result
        try:
            main_file, written = projectwizard.scaffold(tpl_id, name, root, git_init)
        except Exception as e:
            confirm.notice(self, T("New Project | مشروع جديد"),
                                T("failed to create the project: %s | فشل إنشاء المشروع: %s" % (e, e)))
            return
        self.open_folder(root)
        if os.path.isfile(main_file):
            self.open_path(main_file)
        self.statusBar().showMessage(
            T("project created (%s) ✓ | تم إنشاء المشروع (%s) ✓"
              % (plural_pair(len(written), "file")[0], plural_pair(len(written), "file")[1])), 4000)
        # the status line is gone in four seconds and never said where: the same box every
        # other save ends in names the project folder and offers to open it
        from .savefeedback import saved
        saved(self, root, what=T("project created | تم إنشاء المشروع"),
              note=T("%d file(s) written | الملفات المكتوبة: %d" % (len(written), len(written))))

    def _pick_project_root(self):
        d = QFileDialog.getExistingDirectory(
            self, "Project folder | مجلد المشروع",
            self.explorer.root_path or os.path.expanduser("~"))
        if d:
            self.open_folder(d)

    def open_folder(self, path):
        self.explorer.set_root(path)
        sess = sessionmod.load_session(path)
        if sess:
            for fp in sess.get("open_files", []):
                if os.path.isfile(fp):
                    self.open_path(fp)
            active = sess.get("active_file")
            if active:
                for w in self._all_editors():
                    if w.file_path == active:
                        self._group_of(w).setCurrentWidget(w)
                        break
            for _ in sess.get("terminal_dirs", [])[1:]:
                self.terminal.new_tab()
        self.statusBar().showMessage(
            "تمت استعادة الجلسة كما كانت ✓ | session restored" if sess else "تم فتح المشروع | project opened", 4000)

    def _save_session(self):
        root = self.explorer.root_path
        if not root or not os.path.isdir(root):
            return
        files = [w.file_path for w in self._all_editors() if w.file_path]
        active = self.current_editor()
        sessionmod.save_session(
            root, files,
            active.file_path if active else None,
            ["term"] * max(self.terminal.count() if hasattr(self.terminal, "count") else 1, 1))

    # ---------- command builder ----------
    def _edit_breakpoint(self):
        ed = self.current_editor()
        if ed is not None and hasattr(ed, "edit_breakpoint"):
            ed.edit_breakpoint(self)

    def _devcmd_run(self, text, enter):
        self.terminal_dock.show()
        t = self.terminal.current()
        if t is not None:
            t.write(text.encode("utf-8") + (b"\r" if enter else b""))

    def _devcmd_term(self, action, text=None, enter=False):
        """Terminal strip of the Command tab: run / stop / kill / clear / external / hide."""
        td = self.terminal_dock
        t = self.terminal.current()
        if action == "run" and t is not None:
            td.show()
            t.write(text.encode("utf-8") + (b"\r" if enter else b""))
            return
        if action == "toggle":
            td.setVisible(not td.isVisible())
            return
        if action == "hide":
            td.hide()
        elif action == "clear" and t is not None:
            t.clear()
        elif action == "stop" and t is not None:
            t.write(b"\x03")
            td.show()
        elif action == "kill":
            if t is not None:
                t.restart_shell()
            td.show()
        elif action == "ext":
            td.setFloating(True)
            td.show()
            td.raise_()

    # ---------- plugins ----------
    def _build_plugins_info(self):
        return pluginsmod.PluginManagerWidget(self._plugin_api, self._plugin_errors,
                                              tools_tabs=self.tools_tabs, translate=T)

    # ---------- code screenshot ----------
    def _latin_digits(self):
        """Numeric fields must show Latin digits (0123), not Arabic-Indic (٠١٢٣),
        so typed/copied values never depend on the UI locale."""
        from PyQt5.QtCore import QLocale
        from PyQt5.QtWidgets import QAbstractSpinBox
        latin = QLocale(QLocale.English, QLocale.UnitedStates)
        for sb in self.findChildren(QAbstractSpinBox):
            sb.setLocale(latin)

    def _refresh_sidebar_conns(self):
        """Keep the sidebar's Databases section and the ERD connection list fresh."""
        try:
            from .dbclient import load_conns
            self.explorer.set_connections(load_conns())
        except Exception:
            pass
        try:
            self.data_panel.er._fill_conns()
        except Exception:
            pass

    def _open_connection_in_studio(self, name):
        """A connection clicked in the Files sidebar opens in the studio tree."""
        try:
            for i in range(self.tools_tabs.count()):
                if self.tools_tabs.tabText(i).startswith("Data"):
                    self.tools_tabs.setCurrentIndex(i)
                    break
            self.tools_dock.show()
            self.tools_dock.raise_()
            tree = self.db_panel.tree
            it = tree.connection_item(name)
            if it is not None:
                tree.setCurrentItem(it)
                tree.scrollToItem(it)
                self.db_panel._connect_item(it)
        except Exception:
            pass

    def _lang_new_tab(self, i):
        """Row 60 (measured 11 Dec): a tool panel is built once at start-up and its texts are
        English from then on, because nothing translates it when it is opened. Opening the six
        tool tabs left the English-only count flat at 1484 - the pass never ran for them. This
        translates the panel the moment it is shown, which is the only point where the cost is
        paid only for what the user actually looks at."""
        try:
            wdg = self.tools_tabs.widget(i)
        except Exception:
            return
        if wdg is None:
            return
        if not self.__dict__.get("_lang_ready"):
            # Row 313: ToolGroups hides and shows tabs while it is being built, and
            # every switch landed here - 476 walks of the whole window during one
            # startup, 5.1s of it on Windows. Nothing is on screen yet to translate.
            return
        try:
            # row 313: coalesced - a tab switch only needs its own page, once a turn
            from .i18n import apply_language_soon as _soon
            _soon(wdg, self.lang)
        except Exception:
            pass

    def _lazy_extras(self):
        """Deferred startup extras: keeps construction fast (dashboard + plugins
        restyle the whole widget tree, so they land right after first show)."""
        if getattr(self, "_extras_done", False):
            return
        self._extras_done = True
        self.dash = Dashboard(self.open_folder, self._recent_roots)
        self.tabs.insertTab(0, self.dash, T("البداية | Start"))
        self.tabs.setCurrentIndex(0)
        self._plugin_api, self._plugin_errors = pluginsmod.load_plugins(
            editor_getter=self.current_editor,
            opener=self.open_path,
            terminal=lambda c: self.terminal.run_command(c))
        for title, widget in self._plugin_api.tabs:
            self.tools_tabs.addTab(widget, T(title))
        self.plugins_info = self._build_plugins_info()
        self.tools_tabs.addTab(self.plugins_info, T("Plugins | الإضافات"))
        from .toolinstaller import ToolInstallerPanel
        self.tool_installer = ToolInstallerPanel(self)
        self.tools_tabs.addTab(self.tool_installer, T("Tool Installer | مثبّت الأدوات"))
        self.tool_installer.refresh()
        self._apply_tool_tab_icons()
        # Widgets built after startup's apply_language: translate those, and only
        # those. A full walk here re-read all 767 widgets of the window to reach the
        # handful that are new - 0.49s here and ~2.3s on Windows at the per-widget
        # price measured there. Everything else was translated when it was built, and
        # a tool page that opens later is translated by _lang_new_tab when it shows.
        import time as _t_lang
        _t_lang0 = _t_lang.time()
        _fresh = [self.dash] + [w for _t, w in self._plugin_api.tabs] + [self.plugins_info]
        _fresh.append(getattr(self, "tool_installer", None))
        for _w in _fresh:
            if _w is None:
                continue
            try:
                apply_language(_w, self.lang, None, walk_tops=False)
            except Exception:
                pass
        try:
            from . import startup as _st_lang
            _st_lang.mark("LANG new pages only: %d pages in %.2fs"
                          % (len(_fresh), _t_lang.time() - _t_lang0))
        except Exception:
            pass
        self._apply_lang_extras()

    def show_home(self):
        dash = getattr(self, "dash", None)
        if dash is None:
            return
        i = self.tabs.indexOf(dash)
        if i < 0:
            self.tabs.insertTab(0, dash, T("البداية | Start"))
            dash.rebuild()
            i = 0
        self.tabs.setCurrentIndex(i)

    def code_shot(self):
        ed = self.current_editor()
        if not ed:
            self.statusBar().showMessage(T("Open a file first | افتح ملفًا أولًا"), 5000)
            return
        res = codeshot.export_code_shot(self, ed)
        if res:
            self.statusBar().showMessage(
                f"saved: {res} (and in clipboard) | تم حفظ الصورة: {res} (وفي الحافظة)", 5000)

    # ---------- settings ----------
    def _save_settings(self):
        st = QSettings("Zeyad", "Z Code")
        st.setValue("theme_name", self.mode)
        st.setValue("layout_ver", "2")
        st.setValue("geometry", self.saveGeometry())
        st.setValue("state", self.saveState())
        st.setValue("editor_zoom", getattr(self, "editor_zoom", 0))

    def _restore_settings(self):
        st = QSettings("Zeyad", "Z Code")
        # layouts saved by versions before 3.27.0 could be larger than the screen
        # or hide the terminal, so they are dropped once
        fresh = str(st.value("layout_ver", "")) != "2"
        geo = None if fresh else st.value("geometry")
        if geo is not None:
            try:
                self.restoreGeometry(geo)
            except Exception:
                pass
        state = None if fresh else st.value("state")
        if state is None:
            from PyQt5.QtCore import QTimer as _QT
            _QT.singleShot(0, self.reset_dock_sizes)   # 3.90.3: tools get usable height on first run
        if state is not None:
            try:
                self.restoreState(state)
            except Exception:
                pass
        try:
            self.fit_to_screen()
        except Exception:
            pass
        # 3.92.x: load_editor_prefs() existed but nothing ever called it, so the font
        # size and line height a user picked were written to disk and never read back:
        # every start came up at the default. Load them here, before the editors apply.
        try:
            self.load_editor_prefs()
            for _ed_w in self._all_editors():
                _ed_w.apply_prefs()
        except Exception:
            pass
        self.editor_zoom = int(st.value("editor_zoom", 0) or 0)
        self._autosave_on = str(st.value("autosave", "false")).lower() in ("true", "1")
        self.act_autosave.setChecked(self._autosave_on)
        self._render_ws = str(st.value("render_ws", "true")).lower() in ("true", "1")
        CodeEditor._ws_default = self._render_ws
        self.lang = st.value("lang", "en")
        if self.lang not in ("ar", "en"):
            self.lang = "en"
        from . import themeimport as _ti
        _ti.load_user_themes()
        theme = st.value("theme_name", st.value("theme", DEFAULT_THEME))
        theme = LEGACY.get(theme, theme)
        if theme in THEMES:
            self.mode = theme

    def _lsp_shutdown(self):
        for client in self._lsp_clients.values():
            if client not in (None, False):
                try:
                    client.stop()
                except Exception:
                    pass
        self._lsp_clients = {}

    def closeEvent(self, ev):
        self._closing_app = True
        try:
            self.pin_mgr.close_all()
        except Exception:
            pass
        self._lsp_shutdown()
        self._save_session()
        self._save_settings()
        dc = getattr(self, "devcmd_panel", None)
        if dc is not None and hasattr(dc, "shutdown"):
            dc.shutdown()
        self.terminal.shutdown()
        sp = getattr(self, "search_panel", None)
        if sp is not None and hasattr(sp, "shutdown"):
            sp.shutdown()
        super().closeEvent(ev)
