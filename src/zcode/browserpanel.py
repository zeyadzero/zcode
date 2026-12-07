"""Built-in web browser with a cloud/platform console launcher.

- Tabs of QWebEngineView with back/forward/reload/home/zoom, URL bar.
- Per-console persistent profiles: cookies/logins survive restarts and
  stay isolated per site (profile dir under ~/.local/share/z-code/browser).
- Launcher grid for the big consoles + any custom URL; bookmarks persist
  in bookmarks.json next to the profiles.
- Honest security footer: cookies are stored on disk by QtWebEngine (OS
  level only), Z Code never stores passwords, Google/Microsoft sign-in may
  block embedded browsers, MFA/WebAuthn may not work.
- QtWebEngine is an optional dependency (deb Recommends): without it the
  panel shows an install hint and the rest of the IDE is unaffected.
"""
import json
import os

from PyQt5.QtCore import QUrl, Qt, QSettings
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QToolButton, QLineEdit, QTabWidget, QScrollArea,
                             QGridLayout, QPushButton, QSizePolicy,
                             QComboBox)

from .i18n import pick
from .i18n import T, set_textT

try:
    from PyQt5.QtWebEngineWidgets import (QWebEngineView, QWebEngineProfile,
                                          QWebEngineSettings)
    HAS_WEBENGINE = True
except Exception:
    HAS_WEBENGINE = False

DATA_DIR = os.path.expanduser("~/.local/share/z-code/browser")
BOOKMARKS = os.path.join(DATA_DIR, "bookmarks.json")

# (key, display name, url, official bundled svg or None)
CONSOLES = [
    ("aws", "AWS Console", "https://console.aws.amazon.com/", None),
    ("azure", "Azure Portal", "https://portal.azure.com/", "microsoftazure"),
    ("gcp", "Google Cloud", "https://console.cloud.google.com/", "googlecloud"),
    ("do", "DigitalOcean", "https://cloud.digitalocean.com/", None),
    ("cf", "Cloudflare", "https://dash.cloudflare.com/", None),
    ("github", "GitHub", "https://github.com/", None),
    ("gitlab", "GitLab", "https://gitlab.com/", "gitlab"),
    ("dockerhub", "Docker Hub", "https://hub.docker.com/", "docker"),
    ("grafana", "Grafana", "https://grafana.com/", "grafana"),
    ("npm", "npm", "https://www.npmjs.com/", "nodejs"),
    ("pypi", "PyPI", "https://pypi.org/", "python"),
    ("tfcloud", "Terraform Cloud", "https://app.terraform.io/", "terraform"),
    ("k8sdocs", "Kubernetes Docs", "https://kubernetes.io/docs/", "kubernetes"),
    ("ghactions", "GitHub Actions", "https://github.com/features/actions",
     "githubactions"),
]


_SINGLE = os.environ.get("ZCODE_BROWSER_SINGLE") == "1"
_shared_profile = None


_profiles = {}


def _profile(key):
    """Persistent on-disk profile per console: cookies/logins survive
    restarts and stay isolated per site. ZCODE_BROWSER_SINGLE=1 forces one
    shared profile (for --single-process environments like containers)."""
    global _shared_profile
    if not HAS_WEBENGINE:
        return None
    # The profile MUST outlive every page that uses it and be created once per
    # key: a profile garbage-collected while its page is alive makes
    # QtWebEngine abort the whole process ("Release of profile requested but
    # WebEnginePage still not deleted") - that was the Azure/AWS/K8s tile crash.
    if _SINGLE:
        key = "shared"
    prof = _profiles.get(key)
    if prof is None:
        prof = _make_profile(key)
        _profiles[key] = prof
    return prof


def _make_profile(key):
    prof = QWebEngineProfile("zcode-" + key)
    path = os.path.join(DATA_DIR, "profiles", key)
    os.makedirs(path, exist_ok=True)
    prof.setPersistentStoragePath(path)
    prof.setPersistentCookiesPolicy(
        QWebEngineProfile.ForcePersistentCookies)
    prof.setHttpCacheType(QWebEngineProfile.DiskHttpCache)
    return prof


def load_bookmarks():
    try:
        return json.load(open(BOOKMARKS, encoding="utf-8"))
    except Exception:
        return []


def save_bookmarks(rows):
    os.makedirs(DATA_DIR, exist_ok=True)
    json.dump(rows, open(BOOKMARKS, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)


class Launcher(QWidget):
    """Tile grid + URL field, shown as the permanent first tab."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 12)
        lay.setSpacing(12)
        top = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText(
            "Type any URL or search... | اكتب أي رابط أو ابحث")
        self.url.returnPressed.connect(self._go)
        go = QPushButton("Go | فتح")
        go.clicked.connect(self._go)
        top.addWidget(self.url, 1)
        top.addWidget(go)
        lay.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setSpacing(10)
        scroll.setWidget(body)
        lay.addWidget(scroll, 1)
        self._tiles()

        note = QLabel(
            "Logins persist per console (cookies on disk, like any browser). "
            "Z Code never stores passwords. Google/Microsoft sign-in and some "
            "MFA may block embedded browsers - that is their policy, not a bug."
            " | تسجيل الدخول يبقى محفوظًا لكل منصة (cookies على الجهاز). "
            "Z Code لا يخزّن كلمات المرور إطلاقًا. قد ترفض Google و Microsoft "
            "المتصفح المدمج، وهذا من جانبهما وليس عيبًا في Z Code.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        note.setStyleSheet("font-size:11px;")
        lay.addWidget(note)

    def _tiles(self):
        from .fileicons import _render_svg, _badge
        from PyQt5.QtGui import QIcon
        from .theme import editor_colors
        fg = editor_colors()["text"]
        items = [(n, u, ic, k) for k, n, u, ic in CONSOLES]
        for title, url in self.panel.bookmark_rows():
            items.append((title, url, None, None))
        cols = 5
        for i, (name, url, icon_name, key) in enumerate(items):
            b = QPushButton(name)
            b.setMinimumHeight(64)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if icon_name:
                pm = _render_svg(icon_name, fg, 28)
                if pm is not None:
                    b.setIcon(QIcon(pm))
            else:
                letters = "".join(c for c in name if c.isalnum())[:2].upper()
                b.setIcon(QIcon(_badge(letters, "#2F4B7C", 28)))
            b.clicked.connect(
                lambda _c, u=url, k=key: self.panel.open_url(u, k or "web"))
            self.grid.addWidget(b, i // cols, i % cols)

    def _go(self):
        text = self.url.text().strip()
        if not text:
            return
        self.panel.open_text(text)
        self.url.clear()


class BrowserTab(QWidget):
    """One web tab: nav bar + engine view."""

    def __init__(self, panel, profile_key):
        super().__init__()
        self.panel = panel
        self.profile_key = profile_key
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(6, 3, 6, 3)
        self.back = QToolButton(text="←")
        self.fwd = QToolButton(text="→")
        self.reload = QToolButton(text="⟳")
        self.home = QToolButton(text="⌂")
        self.url = QLineEdit()
        self.star = QToolButton(text="☆")
        self.star.setToolTip(T("bookmark | حفظ في المفضلة"))
        self.zout = QToolButton(text="A-")
        self.zin = QToolButton(text="A+")
        for b in (self.back, self.fwd, self.reload, self.home):
            bar.addWidget(b)
        bar.addWidget(self.url, 1)
        for b in (self.star, self.zout, self.zin):
            bar.addWidget(b)
        lay.addLayout(bar)
        self.view = QWebEngineView()
        self.view.setPage(__import__("PyQt5.QtWebEngineWidgets",
                                     fromlist=["QWebEnginePage"])
                          .QWebEnginePage(_profile(profile_key), self.view))
        lay.addWidget(self.view, 1)
        self.back.clicked.connect(self.view.back)
        self.fwd.clicked.connect(self.view.forward)
        self.reload.clicked.connect(self.view.reload)
        self.home.clicked.connect(lambda: panel.show_launcher())
        self.url.returnPressed.connect(
            lambda: panel.open_text(self.url.text(), tab=self))
        self.star.clicked.connect(self._bookmark)
        self.zout.clicked.connect(
            lambda: self.view.setZoomFactor(max(0.3, self.view.zoomFactor() - 0.1)))
        self.zin.clicked.connect(
            lambda: self.view.setZoomFactor(min(3.0, self.view.zoomFactor() + 0.1)))
        self.view.urlChanged.connect(lambda u: self.url.setText(u.toString()))
        self.view.titleChanged.connect(self._title)
        self.view.loadFinished.connect(self._loaded)

    def _title(self, t):
        self.panel.rename_tab(self, t)

    def _loaded(self, ok):
        url = self.view.url().toString()
        self.star.setText("★" if self.panel.is_bookmarked(url) else "☆")

    def _bookmark(self):
        url = self.view.url().toString()
        title = self.view.title() or url
        self.panel.toggle_bookmark(url, title)
        self.star.setText("★" if self.panel.is_bookmarked(url) else "☆")


class BrowserPanel(QWidget):
    def __init__(self, lang="en"):
        super().__init__()
        self.lang = lang
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        if not HAS_WEBENGINE:
            self._no_webengine_ui(lay)
            self.tabs = None
            return
        os.makedirs(DATA_DIR, exist_ok=True)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close)
        lay.addWidget(self.tabs)
        self.launcher = Launcher(self)
        self.tabs.addTab(self.launcher, "⌂ Launcher | البداية")
        # the launcher tab stays pinned: hide its close button
        bar = self.tabs.tabBar()
        bar.setTabButton(0, bar.ButtonPosition.RightSide, None)
        plus = QToolButton(text="+")
        plus.setToolTip(T("new tab | تبويب جديد"))
        plus.clicked.connect(lambda: self.open_text("", new_tab=True))
        self.tabs.setCornerWidget(plus)
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    def shutdown(self):
        """Delete every page before the profiles die (quit-time crash guard)."""
        if self.tabs is None:
            return
        try:
            from PyQt5 import sip
        except ImportError:
            import sip
        for i in range(self.tabs.count() - 1, 0, -1):
            w = self.tabs.widget(i)
            if isinstance(w, BrowserTab) and not sip.isdeleted(w):
                page = w.view.page()
                w.view.setPage(None)
                if page is not None and not sip.isdeleted(page):
                    sip.delete(page)
                sip.delete(w)

    # ---------------- navigation ----------------
    def show_launcher(self):
        if self.tabs is not None:
            self.tabs.setCurrentIndex(0)

    def open_text(self, text, profile_key="web", tab=None, new_tab=False):
        text = (text or "").strip()
        if not text:
            if new_tab or tab is None:
                tab = self._new_tab(profile_key)
            return tab
        if "." not in text and " " not in text and ":" not in text:
            text += ".com"
        if " " in text:
            text = "https://duckduckgo.com/?q=" + text.replace(" ", "+")
        if not text.startswith(("http://", "https://", "file://")):
            text = "https://" + text
        return self.open_url(text, profile_key, tab=tab, new_tab=new_tab)

    def open_url(self, url, profile_key="web", tab=None, new_tab=False):
        if self.tabs is None:
            return None
        if tab is None:
            tab = self._current_web_tab()
        if tab is None or new_tab:
            tab = self._new_tab(profile_key)
        tab.view.setUrl(QUrl(url))
        self.tabs.setCurrentWidget(tab)
        return tab

    def _new_tab(self, profile_key):
        tab = BrowserTab(self, profile_key)
        i = self.tabs.addTab(tab, "new | جديد")
        self.tabs.setCurrentIndex(i)
        return tab

    def _current_web_tab(self):
        w = self.tabs.currentWidget()
        return w if isinstance(w, BrowserTab) else None

    def _no_webengine_ui(self, lay):
        """No Qt WebEngine in this build. Teach instead of one centred sentence:
        what the tab does, what is missing, what still works, and the package to
        install with the command ready to copy."""
        head = QLabel(
            "Qt WebEngine is not in this build, so the built-in browser cannot open a page. "
            "Everything else in Z Code is unaffected. | "
            "Qt WebEngine مش موجود في النسخة دي، فالمتصفح المدمج مش هيقدر يفتح صفحة. "
            "باقي Z Code كله شغال عادي.")
        head.setWordWrap(True)
        head.setObjectName("hint")
        head.setContentsMargins(10, 8, 10, 4)
        lay.addWidget(head)

        row = QHBoxLayout()
        self.pkg_cmd = QLineEdit("sudo apt install python3-pyqt5.qtwebengine")
        self.pkg_cmd.setReadOnly(True)
        self.pkg_cmd.setObjectName("mono")
        row.addWidget(self.pkg_cmd, 1)
        cp = QPushButton("Copy | نسخ")
        cp.clicked.connect(self._copy_pkg)
        row.addWidget(cp)
        lay.addLayout(row)
        self.pkg_note = QLabel("")
        self.pkg_note.setWordWrap(True)
        lay.addWidget(self.pkg_note)

        works = QLabel(
            "Without it Z Code cannot draw a web page anywhere - the preview window needs it too. "
            "What still works: the terminal (curl, ssh, git), the Web tool's dev server reached "
            "from your own browser, and the console links below, copied and pasted into it. | "
            "من غيرها Z Code مش بيقدر يرسم صفحة ويب في أي مكان - ونافذة المعاينة محتاجاها هي كمان. "
            "اللي بيفضل شغال: الطرفية (curl وssh وgit)، وdev server بتاع أداة Web توصل له من "
            "متصفحك، وروابط الكونسولات تحت، تنسخها وتلزقها فيه.")
        works.setWordWrap(True)
        works.setObjectName("hint")
        lay.addWidget(works)

        crow = QHBoxLayout()
        self.console_pick = QComboBox()
        for key, name, url, _icon in CONSOLES:
            self.console_pick.addItem(name, url)
        crow.addWidget(self.console_pick, 1)
        cpurl = QPushButton("Copy link | انسخ الرابط")
        cpurl.clicked.connect(self._copy_console)
        crow.addWidget(cpurl)
        lay.addLayout(crow)
        self.console_note = QLabel("")
        self.console_note.setWordWrap(True)
        self.console_note.setObjectName("hint")
        lay.addWidget(self.console_note)

        once = QLabel(
            "With WebEngine installed this tab is a real browser: tabs, back/forward/reload, "
            "zoom, one isolated profile per console so a login survives a restart, a launcher "
            "grid for 14 consoles, and bookmarks. | "
            "لما WebEngine يتسطّب، التاب ده متصفح حقيقي: تابات، رجوع/تقدّم/تحميل، تكبير، "
            "بروفايل منفصل لكل كونسول فالدخول بيفضل بعد إعادة التشغيل، شبكة تشغيل لـ١٤ كونسول، "
            "وإشارات محفوظة.")
        once.setWordWrap(True)
        once.setObjectName("hint")
        lay.addWidget(once)
        lay.addStretch(1)

    def _copy_console(self):
        from PyQt5.QtWidgets import QApplication
        url = self.console_pick.currentData()
        QApplication.clipboard().setText(url)
        set_textT(self.console_note,
                  "copied %s - paste it in your browser | اتنسخ %s - الزقه في متصفحك" % (url, url))

    def _copy_pkg(self):
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(self.pkg_cmd.text())
        set_textT(self.pkg_note, "copied | تم النسخ")

    def _close(self, i):
        if i <= 0:  # launcher stays
            return
        w = self.tabs.widget(i)
        self.tabs.removeTab(i)
        w.deleteLater()

    def rename_tab(self, tab, title):
        i = self.tabs.indexOf(tab)
        if i >= 0:
            self.tabs.setTabText(i, (title or "?")[:24])

    # ---------------- bookmarks ----------------
    def bookmark_rows(self):
        return [(b.get("title", b["url"]), b["url"]) for b in load_bookmarks()]

    def is_bookmarked(self, url):
        return any(b["url"] == url for b in load_bookmarks())

    def toggle_bookmark(self, url, title):
        rows = load_bookmarks()
        if any(b["url"] == url for b in rows):
            rows = [b for b in rows if b["url"] != url]
        else:
            rows.append({"url": url, "title": title})
        save_bookmarks(rows)
