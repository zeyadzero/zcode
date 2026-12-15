"""Pin any tool tab to a sidebar list; clicking a pinned tool opens it in its own window.
Also: the external system-terminal launcher used by the SSH 'external terminal' choice."""
import json
import os
import shlex
import shutil
import subprocess
from PyQt5.QtCore import Qt, QSettings, QProcess
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QMenu, QLabel,
                             QDockWidget, QMainWindow)
from .i18n import T

_SUITE_BIN = os.environ.get("ZCODE_SUITE_BIN", "/usr/lib/zcode/vendor/bin")


def suite_tool(name, which=shutil.which):
    """3.90.1: path of a suite tool (zeroshell, zterminal, zssh). An installed standalone
    package wins (PATH, then /usr/bin); Z Code's private vendored copy is the fallback.
    Returns "" when neither exists."""
    # zero and zssh belong to the standalone zeroshell package as real files: never alternatives
    # slaves. Z Code runs its own vendored copy of those by absolute path.
    if name in ("zero", "zssh"):
        order = (os.path.join(_SUITE_BIN, name), which(name) or "", os.path.join("/usr/bin", name))
    else:
        order = (which(name) or "", os.path.join("/usr/bin", name), os.path.join(_SUITE_BIN, name))
    for p in order:
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return ""

TERMINALS = (
    ("gnome-terminal", lambda c: ["--"] + c),
    ("kgx", lambda c: ["--"] + c),
    ("konsole", lambda c: ["-e"] + c),
    ("xfce4-terminal", lambda c: ["-x"] + c),
    ("mate-terminal", lambda c: ["-x"] + c),
    ("tilix", lambda c: ["-e"] + [" ".join(shlex.quote(x) for x in c)]),
    ("kitty", lambda c: c),
    ("alacritty", lambda c: ["-e"] + c),
    ("foot", lambda c: c),
    ("wezterm", lambda c: ["-e"] + c),
    ("lxterminal", lambda c: ["-e"] + c),
    ("qterminal", lambda c: ["-e"] + c),
    ("zterminal", lambda c: ["-e"] + c),
    ("xterm", lambda c: ["-e"] + c),
)

# desktop-file id -> binary, for /usr/share/xdg-terminals.list style defaults
_DESKTOP_TO_BIN = {
    "gnome-terminal": "gnome-terminal", "org.gnome.Terminal": "gnome-terminal",
    "org.gnome.Console": "kgx", "kgx": "kgx",
    "org.kde.konsole": "konsole", "konsole": "konsole",
    "xfce4-terminal": "xfce4-terminal", "mate-terminal": "mate-terminal",
    "kitty": "kitty", "alacritty": "alacritty", "foot": "foot",
    "wezterm": "wezterm", "lxterminal": "lxterminal", "qterminal": "qterminal",
    "zterminal": "zterminal", "xterm": "xterm", "tilix": "tilix",
}


def _detect_default_terminal(run=subprocess.run, xdg_paths=None):
    """The user's configured default terminal binary name, or None. GNOME gsettings
    first, then KDE kdeglobals, then the freedesktop xdg-terminals.list files."""
    try:
        r = run(["gsettings", "get", "org.gnome.desktop.default-applications.terminal", "exec"],
                capture_output=True, timeout=2)
        if r.returncode == 0:
            name = r.stdout.decode(errors="replace").strip().strip("'\"").split()[0] if r.stdout.strip() else ""
            name = os.path.basename(name)
            if name:
                return name
    except Exception:
        pass
    try:
        cfg = os.path.expanduser("~/.config/kdeglobals")
        if os.path.isfile(cfg):
            import configparser
            cp = configparser.ConfigParser()
            cp.read(cfg)
            name = os.path.basename(cp.get("General", "TerminalApplication", fallback="").strip())
            if name:
                return name
    except Exception:
        pass
    if xdg_paths is None:
        xdg_paths = (os.path.expanduser("~/.config/xdg-terminals.list"),
                     "/etc/xdg/xdg-terminals.list", "/usr/share/xdg-terminals.list")
    for path in xdg_paths:
        try:
            for line in open(path):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                desk = line[:-8] if line.endswith(".desktop") else line
                if desk in _DESKTOP_TO_BIN:
                    return _DESKTOP_TO_BIN[desk]
        except OSError:
            continue
    return None


def external_terminal_cmd(argv, which=shutil.which, detect=_detect_default_terminal):
    """Full command line that opens a system terminal window running argv, and keeps the
    window open afterwards. Returns None if no terminal emulator is installed.
    Order: Debian's x-terminal-emulator alternative, then the desktop's configured
    default (gsettings / kdeglobals / xdg-terminals.list), then known terminals."""
    keep = ["sh", "-c", "%s; echo; echo '[press Enter to close]'; read _" % " ".join(shlex.quote(a) for a in argv)]
    # 3.78.0: zterminal is the default external terminal (user request):
    # bundled with Z Code first, then an installed one.
    zt = suite_tool("zterminal", which)
    if zt:
        return [zt, "-e"] + keep
    path = which("x-terminal-emulator")
    if path:
        return [path, "-e"] + keep
    default = detect() if detect else None
    table = dict(TERMINALS)
    if default:
        path = which(default)
        if path:
            wrap = table.get(default)
            return [path] + (wrap(keep) if wrap else ["-e"] + keep)
    for name, wrap in TERMINALS:
        path = which(name)
        if path:
            return [path] + wrap(keep)
    return None


def launch_external(argv, which=shutil.which, starter=QProcess.startDetached):
    cmd = external_terminal_cmd(argv, which)
    if cmd is None:
        return False
    return bool(starter(cmd[0], cmd[1:]))


def use_zssh(which=shutil.which):
    """zeroshell on the remote (zssh) for INTERACTIVE ssh terminal sessions only.
    Default on when zssh is installed; the user's setting wins. BatchMode
    subprocesses (sftp/scp/test) always stay on plain ssh."""
    v = str(QSettings("Zeyad", "Z Code").value("ssh/zssh", ""))
    if not suite_tool("zssh", which):
        return False
    return v != "0"  # installed: on unless the user turned it off


def set_use_zssh(on):
    QSettings("Zeyad", "Z Code").setValue("ssh/zssh", "1" if on else "0")


def interactive_ssh_argv(user, host, port="22", key="", which=shutil.which):
    """argv for an interactive (tty) ssh session: zssh when enabled and present,
    plain ssh otherwise. Same flags either way."""
    argv = [(suite_tool("zssh", which) or "ssh") if use_zssh(which) else "ssh", "-p", str(port)]
    if key:
        argv += ["-i", key]
    argv.append((user + "@" if user else "") + host)
    return argv


def ssh_terminal_mode():
    return str(QSettings("Zeyad", "Z Code").value("ssh/terminal", "internal"))


def set_ssh_terminal_mode(mode):
    QSettings("Zeyad", "Z Code").setValue("ssh/terminal", "external" if mode == "external" else "internal")


class ToolWindow(QMainWindow):
    """Separate window holding one tool page; on close the page goes back to its tab."""
    def __init__(self, mgr, key, title, page, index, icon):
        super().__init__()
        self.mgr, self.key, self.title, self.page, self.index, self.icon = mgr, key, title, page, index, icon
        self.setWindowTitle("%s - Z Code" % title)
        # resizable scroll area: a tall tool must not push the window's
        # minimum size past the screen (which disables Maximize)
        from PyQt5.QtWidgets import QScrollArea, QFrame
        sa = QScrollArea(self)
        sa.setObjectName("pinScroll")
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(page)
        sa._page = page
        self.setCentralWidget(sa)
        if icon is not None and not icon.isNull():
            self.setWindowIcon(icon)
        self.resize(900, 650)

    def closeEvent(self, e):
        self.mgr._return_page(self)
        e.accept()


class PinManager:
    def __init__(self, main, tabs):
        self.main, self.tabs = main, tabs
        self.pins = []            # [{"key":..., "title":...}]
        self.windows = {}         # key -> ToolWindow
        self.dock = QDockWidget("Pinned | المثبّتة", main)
        self.dock.setObjectName("pinnedDock")
        box = QWidget(); lay = QVBoxLayout(box); lay.setContentsMargins(4, 4, 4, 4)
        self.hint = QLabel()
        from .i18n import set_textT
        set_textT(self.hint, "Right-click a tool tab and choose Pin. Click a pinned tool to open it in its own window. | "
                             "انقر بزر الفأرة الأيمن على تبويب أداة واختر تثبيت. انقر على الأداة المثبّتة لتفتح في نافذة مستقلة.")
        self.hint.setObjectName("hint"); self.hint.setWordWrap(True)
        from PyQt5.QtWidgets import QSizePolicy
        self.hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        self.hint.setMinimumHeight(self.hint.fontMetrics().lineSpacing() * 3)
        lay.addWidget(self.hint)
        self.list = QListWidget(); lay.addWidget(self.list, 1)
        self.dock.setWidget(box)
        main.addDockWidget(Qt.LeftDockWidgetArea, self.dock)
        try:
            main.splitDockWidget(main.explorer_dock, self.dock, Qt.Vertical)
        except Exception:
            pass
        self.list.itemClicked.connect(lambda it: self.open_window(it.data(Qt.UserRole)))
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._list_menu)
        bar = tabs.tabBar()
        bar.setContextMenuPolicy(Qt.CustomContextMenu)
        bar.customContextMenuRequested.connect(self._tab_menu)
        self.load()

    # ---- keys / persistence ----
    @staticmethod
    def key_of(page):
        """The key a page is pinned under: the name of the widget inside the scroll wrapper.

        The unwrap used to follow `_page` and `_zc_inner` whatever they were, and on the
        Command panel `_page` is a bound METHOD (the panel's own page builder), so the key came
        out as "method" - a pin under that key pointed at nothing (measured 12 Dec 10:05:
        `_find_index("CommandPanel") == -1`, and the strip's first key read "method").
        """
        inner = page
        for _ in range(3):
            nxt = getattr(inner, "_page", None) or getattr(inner, "_zc_inner", None)
            if nxt is None or not isinstance(nxt, QWidget):
                break
            inner = nxt
        # An identity computed from the class name lies about every lazily built page: they
        # all share the class _LazyToolPage, so 43 of the 58 tabs came back with the same key
        # and _find_index returned the first of them (measured 15 Dec 09:21). The tool's name
        # is known before the page is built (zc_lazy_name) and kept on it afterwards
        # (zc_tool_name, set in mainwindow when the placeholder is swapped), so it is the same
        # key before and after the first open.
        for attr in ("zc_tool_name", "zc_lazy_name"):
            name = getattr(inner, attr, None)
            if isinstance(name, str) and name:
                return name
        return type(inner).__name__

    def load(self):
        try:
            self.pins = json.loads(str(QSettings("Zeyad", "Z Code").value("pins/list", "[]")))
        except Exception:
            self.pins = []
        self._migrate_keys()
        self.refresh()

    def _migrate_keys(self):
        """Move pins saved under a class name onto the tool name they belong to.

        Keys used to be the page's class name. A pin saved then still has to open the tool it
        was made for. The old list is kept under pins_backup_v1 first, a pin whose class name
        matches more than one tool is left exactly as it is (never guessed, never dropped), and
        the count that could not be moved is printed rather than swallowed.
        """
        names = []
        try:
            for i in range(self.tabs.count()):
                k = self.key_of(self.tabs.widget(i))
                if k not in names:
                    names.append(k)
        except Exception:
            return
        if not self.pins:
            return
        moved = 0
        kept = 0
        changed = False
        for p in self.pins:
            key = p.get("key") or ""
            if key in names:
                continue
            matches = [n for n in names if n.startswith(key) or key.startswith(n)]
            if len(matches) == 1:
                p["key_was"] = key
                p["key"] = matches[0]
                moved += 1
                changed = True
            else:
                kept += 1
        if changed:
            st = QSettings("Zeyad", "Z Code")
            st.setValue("pins_backup_v1", json.dumps(self.pins))
            self.save()
        if kept:
            print("pins: %d left as they were, no single tool matches their key" % kept, flush=True)
        if moved:
            print("pins: %d moved from a class name to the tool name" % moved, flush=True)

    def save(self):
        QSettings("Zeyad", "Z Code").setValue("pins/list", json.dumps(self.pins))

    def _find_index(self, key):
        for i in range(self.tabs.count()):
            if self.key_of(self.tabs.widget(i)) == key:
                return i
        return -1

    def is_pinned(self, key):
        return any(p["key"] == key for p in self.pins)

    def pin(self, key, title):
        if not self.is_pinned(key):
            self.pins.append({"key": key, "title": title}); self.save(); self.refresh()

    def unpin(self, key):
        self.pins = [p for p in self.pins if p["key"] != key]
        self.save(); self.refresh()

    def refresh(self):
        self.list.clear()
        for p in self.pins:
            it = QListWidgetItem(p["title"] + ("  \u2197" if p["key"] in self.windows else ""))
            it.setData(Qt.UserRole, p["key"]); self.list.addItem(it)

    # ---- menus ----
    def _tab_menu(self, pos):
        i = self.tabs.tabBar().tabAt(pos)
        if i < 0:
            return
        key, title = self.key_of(self.tabs.widget(i)), self.tabs.tabText(i)
        self._build_tab_menu(key, title).exec_(self.tabs.tabBar().mapToGlobal(pos))

    def _build_tab_menu(self, key, title):
        """Row 162: built here, shown by _tab_menu, so a rig can press the real actions."""
        from .i18n import T
        m = QMenu(self.tabs)
        if self.is_pinned(key):
            m.addAction(T("Unpin from sidebar | شيل التثبيت"), lambda: self.unpin(key))
        else:
            m.addAction(T("Pin to sidebar | ثبّت في القايمة"), lambda: self.pin(key, title))
        m.addAction(T("Open in a separate window | افتح في نافذة منفصلة"), lambda: self.open_window(key, title))
        return m

    def _list_menu(self, pos):
        it = self.list.itemAt(pos)
        if it is None:
            return
        key = it.data(Qt.UserRole)
        self._build_list_menu(key).exec_(self.list.mapToGlobal(pos))

    def _build_list_menu(self, key):
        """Row 162: the pinned-list menu, built apart from the click that shows it."""
        from .i18n import T
        m = QMenu(self.list)
        m.addAction(T("Open in a separate window | افتح في نافذة منفصلة"), lambda: self.open_window(key))
        m.addAction(T("Unpin from sidebar | شيل التثبيت"), lambda: self.unpin(key))
        return m

    # ---- external windows ----
    def open_window(self, key, title=None):
        if key in self.windows:
            w = self.windows[key]; w.showNormal(); w.raise_(); w.activateWindow(); return w
        i = self._find_index(key)
        if i < 0:
            # 3.67.1: the page may be sitting in a hub-detached window
            for t, w in list(getattr(self.main, "_detached", {}).items()):
                if self.key_of(w.centralWidget()) == key:
                    w.show(); w.raise_(); w.activateWindow()
                    return w
            return None
        # A tool's page is built the first time its tab is shown (mainwindow.
        # _materialize_tool_tab). Popping out a tool that had never been opened put the lazy
        # placeholder in the new window, so the user got an empty panel (measured 15 Dec
        # 09:24: 0 editors in the notes window). Materialise it the way clicking the tab does,
        # then re-resolve: the swap replaces the tab's widget, so the index can move.
        try:
            self.main._materialize_tool_tab(i)
        except Exception:
            pass
        _j = self._find_index(key)
        if _j >= 0:
            i = _j
        title = title or next((p["title"] for p in self.pins if p["key"] == key), self.tabs.tabText(i))
        page, icon = self.tabs.widget(i), self.tabs.tabIcon(i)
        self.tabs.removeTab(i)
        w = ToolWindow(self, key, title, page, i, icon)
        self.windows[key] = w
        # Row 221: this window owns its strips from the first paint, so they fill their own
        # background here too - an RTL flip must never leave old labels beside the new ones.
        try:
            from .i18n import fill_tab_backgrounds as _fillbg
            _fillbg(w)
        except Exception:
            pass
        w.show(); self.refresh()
        return w

    def _return_page(self, win):
        page = win.page
        if win.centralWidget() is None and page.parent() is not win:
            # already taken back (double close): never insert twice
            self.windows.pop(win.key, None); self.refresh(); return
        sa = win.centralWidget()
        if hasattr(sa, "takeWidget") and sa.widget() is page:
            sa.takeWidget()
        win.takeCentralWidget()
        if sa is not None:
            sa.deleteLater()
        idx = min(win.index, self.tabs.count())
        self._insert_raw(idx, page, win)
        self.windows.pop(win.key, None)
        self.refresh()

    def _insert_raw(self, idx, page, win):
        from PyQt5.QtWidgets import QTabWidget
        QTabWidget.insertTab(self.tabs, idx, page, win.icon, win.title)

    def close_all(self):
        for w in list(self.windows.values()):
            w.close()
