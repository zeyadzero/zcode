"""Docker extras (3.36.0): image layers explorer + Docker Hub registry search.

Pure parsers are unit-tested offline; pages run real docker / HTTPS calls.
Registry search uses only urllib on a worker thread - no new dependencies."""
import json
import re
import urllib.parse
import urllib.request

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox)

from .i18n import T
from .panels import CmdRunner, OutputBox
from .netpanel import _Worker


def parse_docker_history(text):
    """Parse `docker history --format '{{.ID}}\\t{{.Size}}\\t{{.CreatedBy}}'`."""
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        lid, size, cmd = parts[0].strip(), parts[1].strip(), "\t".join(parts[2:]).strip()
        rows.append((lid, size, cmd))
    return rows


def hub_search_url(query, page_size=25):
    q = urllib.parse.urlencode({"query": query, "page_size": str(page_size)})
    return "https://hub.docker.com/v2/search/repositories/?" + q


def parse_hub_search(text):
    """Parse Docker Hub v2 search JSON into (name, desc, stars, pulls, official)."""
    try:
        data = json.loads(text)
    except ValueError:
        return []
    rows = []
    for r in data.get("results", []):
        name = r.get("repo_name", "")
        if not name:
            continue
        rows.append({
            "name": name,
            "desc": (r.get("short_description") or "").strip(),
            "stars": int(r.get("star_count") or 0),
            "pulls": int(r.get("pull_count") or 0),
            "official": bool(r.get("is_official")),
        })
    return rows


def valid_image_ref(ref):
    """Loose image reference check before shelling out to docker."""
    return bool(re.match(r"^[A-Za-z0-9_][A-Za-z0-9._/:@+-]{0,254}$", ref or ""))


class LayersPage(CmdRunner):
    """Pick an image, see its layers (docker history)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.images = QComboBox()
        self.images.setEditable(True)
        row.addWidget(self.images, 1)
        refresh = QPushButton("Refresh images | تحديث الصور")
        refresh.clicked.connect(self.refresh_images)
        row.addWidget(refresh)
        show = QPushButton("Show layers | عرض الطبقات")
        show.setObjectName("accent")
        show.clicked.connect(self.show_layers)
        row.addWidget(show)
        lay.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Layer | الطبقة", "Size | الحجم", "Command | الأمر"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self.refresh_images()

    def refresh_images(self):
        self.run(["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"],
                 on_done=self._images_done)

    def _images_done(self, out, code):
        names = [l.strip() for l in out.splitlines()
                 if l.strip() and "<none>" not in l]
        cur = self.images.currentText()
        self.images.clear()
        self.images.addItems(names)
        if cur:
            self.images.setCurrentText(cur)

    def show_layers(self):
        img = self.images.currentText().strip()
        if not valid_image_ref(img):
            self.status.setText(T("bad image name | اسم صورة غير صحيح"))
            return
        self.run(["docker", "history", "--format", "{{.ID}}\t{{.Size}}\t{{.CreatedBy}}", img],
                 on_done=self._layers_done)

    def _layers_done(self, out, code):
        rows = parse_docker_history(out)
        self.table.setRowCount(len(rows))
        for i, (lid, size, cmd) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(lid))
            self.table.setItem(i, 1, QTableWidgetItem(size))
            self.table.setItem(i, 2, QTableWidgetItem(cmd))
        self.status.setText(T("%d layers | الطبقات: %d" % (len(rows), len(rows))) if rows else
                            T("no layers - is the image pulled? | لا توجد طبقات - هل الصورة مسحوبة؟"))


class RegistryPage(QWidget):
    """Search Docker Hub; pull runs through the panel's CmdRunner."""

    def __init__(self, run_pull, parent=None):
        super().__init__(parent)
        self._run_pull = run_pull
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("search Docker Hub - e.g. nginx | ابحث في Docker Hub — مثال: nginx")
        self.q.returnPressed.connect(self.search)
        row.addWidget(self.q, 1)
        go = QPushButton("Search | بحث")
        go.setObjectName("accent")
        go.clicked.connect(self.search)
        row.addWidget(go)
        pull = QPushButton("Pull | سحب")
        pull.clicked.connect(self.pull)
        row.addWidget(pull)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Image | الصورة", "Stars | نجوم", "Pulls | سحبات", "Description | الوصف"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemSelectionChanged.connect(self._sel)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _sel(self):
        r = self.table.currentRow()
        if r >= 0:
            self.q.setText(self.table.item(r, 0).text())

    def search(self):
        q = self.q.text().strip()
        if not q:
            return
        self.status.setText(T("searching... | جارٍ البحث..."))
        _Worker.start_fn(self, "_worker", lambda: self._fetch(q), self._done)

    @staticmethod
    def _fetch(q):
        req = urllib.request.Request(hub_search_url(q),
                                     headers={"User-Agent": "zcode/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return parse_hub_search(r.read().decode("utf-8", "replace"))

    def _done(self, res):
        if isinstance(res, Exception):
            self.status.setText(T("search failed: %s | فشل البحث: %s" % (res, res)))
            return
        self.table.setRowCount(len(res))
        for i, r in enumerate(res):
            name = ("official/" if r["official"] else "") + r["name"]
            self.table.setItem(i, 0, QTableWidgetItem(name))
            self.table.setItem(i, 1, QTableWidgetItem(str(r["stars"])))
            self.table.setItem(i, 2, QTableWidgetItem(str(r["pulls"])))
            self.table.setItem(i, 3, QTableWidgetItem(r["desc"][:200]))
        self.status.setText(T("%d results | النتائج: %d" % (len(res), len(res))) if res else
                            T("no results | لا توجد نتائج"))

    def pull(self):
        r = self.table.currentRow()
        img = self.table.item(r, 0).text() if r >= 0 else self.q.text().strip()
        img = img.replace("official/", "", 1).strip()
        if valid_image_ref(img):
            self._run_pull(img)
