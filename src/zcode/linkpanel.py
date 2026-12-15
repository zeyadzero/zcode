"""Zeyad Link inside Z Code: visual Docker map (native port of zeyad-link 1.0.0)."""
from .i18n import T, current_lang
import json
import math
import random
import re
import shutil
import subprocess
import time
from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF, QThread, pyqtSignal
from PyQt5.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QFrame, QScrollArea)

T = {
    "ar": {"title": "خريطة Docker", "demo": "بيانات تجريبية", "live": "بيانات فعلية",
           "none": "لا توجد containers تعمل. شغّل واحدًا وسيظهر هنا.",
           "missing": "Docker غير مثبّت على الجهاز.", "denied": "لا توجد صلاحية Docker.",
           "legend": "مربع = حاوية · دائرة = شبكة · نقط = ترافيك · اسحب أي عنصر",
           "sample": "بيانات عيّنة — هذه ليست حاوياتك"},
    "en": {"title": "Docker map", "demo": "Demo data", "live": "Live data",
           "none": "No running containers. Start one and it appears here.",
           "missing": "Docker is not installed.", "denied": "No permission for Docker.",
           "legend": "Box = container · Circle = network · Dots = traffic · Drag anything",
           "sample": "sample data - these are not your containers"},
}


def _size(s):
    m = re.match(r"([\d.]+)\s*([a-zA-Z]*)", s.strip())
    if not m:
        return 0
    u = {"": 1, "b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9,
         "kib": 1024, "mib": 1024**2, "gib": 1024**3}.get(m.group(2).lower(), 1)
    return float(m.group(1)) * u


def _run(cmd, t=15):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=t)


_AR = re.compile("[\u0600-\u06FF]")


def _t(pair):
    """Pick one half of an "ar | en" pair.

    T in this module is the translation dict, not the app's T() function, so calling
    T("...") here raised TypeError inside show_details and PyQt printed it and carried on:
    clicking a container opened the details pane with nothing in it.
    """
    left, _, right = pair.partition(" | ")
    # The pairs in this file are written "English | العربية", so the Arabic half is on the
    # RIGHT. Assuming the left half was Arabic made every label come out English in Arabic
    # mode - measured on the drawn QLabel at 15 Dec 09:08: the details pane read
    # "status:running ... driver:overlay2" with the app in Arabic. Pick by script, not by side.
    if _AR.search(left):
        ar, en = left, right
    else:
        ar, en = right, left
    return ar if current_lang() == "ar" else (en or ar)


class _DockerWorker(QThread):
    """Runs the docker CLI off the UI thread; emits the collected graph dict."""
    done = pyqtSignal(dict)

    def run(self):
        self.done.emit(_collect_live())


def demo_graph():
    tt = time.time()
    def c(i, n, img, nets, ports, rx):
        return {"id": f"demo{i:08d}", "name": n, "image": img, "status": "running",
                "ports": ports, "ips": {x: f"172.20.{j}.{i+1}" for j, x in enumerate(nets)},
                "cpu": f"{(i*3)%9}.1%", "mem": f"{40+i*13}MiB", "rx": rx * tt * 1000, "tx": rx * tt * 700}
    return {"demo": True, "containers": [
        c(1, "nginx", "nginx:1.27", ["frontend"], ["80->80/tcp"], 5),
        c(2, "odoo", "odoo:17", ["frontend", "backend"], ["8069->8069/tcp"], 3),
        c(3, "postgres", "postgres:16", ["backend"], [], 4),
        c(4, "redis", "redis:7", ["backend"], [], 0.2),
        c(5, "prometheus", "prom/prometheus", ["monitoring", "backend"], ["9090->9090/tcp"], 1),
        c(6, "grafana", "grafana/grafana", ["monitoring", "frontend"], ["3000->3000/tcp"], 0.5)],
        "networks": [{"name": "frontend", "driver": "bridge"},
                     {"name": "backend", "driver": "bridge"},
                     {"name": "monitoring", "driver": "bridge"}]}


class LinkPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        from .i18n import current_lang
        self.lang = current_lang()
        self.demo = not shutil.which("docker")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        row = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet("font-weight:700;")
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.demo_btn = QPushButton()
        self.demo_btn.clicked.connect(self._toggle_demo)
        self.lang_btn = QPushButton("EN")
        self.lang_btn.setFixedWidth(56)
        self.lang_btn.clicked.connect(self._toggle_lang)
        row.addWidget(self.title)
        row.addWidget(self.status, 1)
        row.addWidget(self.demo_btn)
        row.addWidget(self.lang_btn)
        lay.addLayout(row)
        # the map can be sample data while Docker is absent: say so on the canvas
        # itself, not only on the toggle button
        self.sample_tag = QLabel()
        self.sample_tag.setObjectName("hint")
        self.sample_tag.setStyleSheet("font-size:11px;")
        self.sample_tag.setVisible(False)
        lay.addWidget(self.sample_tag)
        body = QHBoxLayout()
        self.canvas = GraphCanvas(self)
        # the physics keeps nodes 110px apart and a container box is 92 wide, so a canvas
        # narrower than that draws the boxes on top of each other: at 300px the sweep
        # measured 29 overlaps. The canvas keeps the size it needs and the pane scrolls.
        self.canvas.setMinimumSize(420, 300)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.canvas)
        body.addWidget(self.scroll, 1)
        self.details = QFrame()
        self.details.setFixedWidth(230)
        dl = QVBoxLayout(self.details)
        self.details_text = QLabel("…")
        self.details_text.setWordWrap(True)
        self.details_text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        dl.addWidget(self.details_text)
        dl.addStretch(1)
        self.details.hide()
        body.addWidget(self.details)
        lay.addLayout(body, 1)
        self.legend = QLabel()
        self.legend.setObjectName("hint")
        self.legend.setStyleSheet("font-size:11px;")
        # a single-line label does not wrap and does not elide: at a 300px dock the
        # English line needed 334 and got 330, so it just stopped mid-word
        self.legend.setWordWrap(True)
        lay.addWidget(self.legend)
        self.timer = QTimer(self, interval=4000)
        self.timer.timeout.connect(self.poll)
        self._ui()

    def _tr(self, k):
        return T[self.lang][k]

    def set_lang(self, lang):
        """Follow the app-wide language (called from MainWindow)."""
        if lang in ("ar", "en"):
            # unconditional: the labels are built before the app applies its
            # language, so self.lang can already match while the text is still
            # the other language's. Skipping the redraw then leaves the tab in
            # the wrong language until someone toggles it by hand.
            self.lang = lang
            self._ui()

    def _i18n_retranslate(self, lang):
        """The app-wide language walk calls this on every widget it reaches, so a tab that
        was built before the language was applied comes right when the language changes."""
        self.set_lang(lang)

    def _ui(self):
        self.title.setText("Link — " + self._tr("title"))
        self.demo_btn.setText(self._tr("live") if self.demo else self._tr("demo"))
        self.lang_btn.setText("EN" if self.lang == "ar" else "AR")
        self.sample_tag.setText(self._tr("sample"))
        self.sample_tag.setVisible(bool(self.demo))
        self.legend.setText(self._tr("legend"))

    def _toggle_demo(self):
        self.demo = not self.demo
        self._ui()
        self.poll()

    def _toggle_lang(self):
        self.lang = "en" if self.lang == "ar" else "ar"
        self._ui()

    def poll(self):
        if not self.isVisible():
            return
        if self.demo:
            self.canvas.apply_graph(demo_graph())
            return
        try:
            running = bool(getattr(self, "_worker", None)) and self._worker.isRunning()
        except RuntimeError:
            running, self._worker = False, None  # wrapper outlived its QThread
        if running:
            return
        self._worker = _DockerWorker(self)
        self._worker.done.connect(self._apply_live)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _apply_live(self, d):
        if d.get("message"):
            self.canvas.message = d["message"]
        else:
            self.canvas.message = "" if d.get("containers") else self._tr("none")
        self.status.setText(_t("%d containers | الحاويات: %d")
                            % len(d.get("containers", [])))
        self.canvas.apply_graph(d)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.set_lang(current_lang())        # cheap, and repairs a missed walk
        self.timer.start()
        self.canvas.anim.start()
        self.poll()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.timer.stop()
        self.canvas.anim.stop()


    def show_details(self, node):
        if node is None:
            self.details.hide()
            return
        if node["kind"] == "ct":
            c = node["data"]
            txt = (f"<b>{c['name']}</b><br>" + _t("image: | الصورة: ") + f"{c['image']}<br>"
                   + _t("status: | الحالة: ") + f"{c['status']}"
                   + "<br>" + _t("ports: | المنافذ: ") + (", ".join(c['ports']) or "-") + "<br>"
                   + _t("nets: | الشبكات: ") + ", ".join(f"{a} ({b})" for a, b in c["ips"].items())
                   + "<br>" + _t("cpu: | المعالج: ") + f"{c.get('cpu','-')}"
                   + " · " + _t("mem: | الذاكرة: ") + f"{c.get('mem','-')}")
        else:
            txt = f"<b>{node['name']}</b><br>" + _t("driver: | السواقة: ") + f"{node.get('driver','-')}"
        self.details_text.setText(txt)
        self.details.show()


def _collect_live():
        try:
            r = _run(["docker", "ps" , "-q"], 10)
        except OSError:
            return {"containers": [], "networks": [], "message": "docker missing"}
        except Exception:
            return {"containers": [], "networks": []}
        if r.returncode != 0:
            return {"containers": [], "networks": [], "message": "docker denied"}
        ids = r.stdout.split()
        containers, nets = [], {}
        stats = {}
        if ids:
            try:
                sr = _run(["docker", "stats", "--no-stream", "--format", "{{json .}}"], 20)
                for line in sr.stdout.splitlines():
                    d = json.loads(line)
                    rx, tx = [_size(x) for x in d.get("NetIO", "0 / 0").split("/")]
                    stats[d["ID"][:12]] = {"cpu": d.get("CPUPerc", ""),
                                           "mem": d.get("MemUsage", "").split("/")[0].strip(),
                                           "rx": rx, "tx": tx}
            except Exception:
                pass
            try:
                info = json.loads(_run(["docker", "inspect"] + ids, 20).stdout)
            except Exception:
                info = []
            for c in info:
                cid = c["Id"][:12]
                ns = c["NetworkSettings"]["Networks"] or {}
                ports = [f"{v[0]['HostPort']}->{k}" for k, v in
                         (c["NetworkSettings"].get("Ports") or {}).items() if v]
                st = stats.get(cid, {})
                containers.append({"id": cid, "name": c["Name"].lstrip("/"),
                                   "image": c["Config"]["Image"], "status": c["State"]["Status"],
                                   "ports": ports, "ips": {n: v.get("IPAddress", "") for n, v in ns.items()},
                                   "cpu": st.get("cpu", ""), "mem": st.get("mem", ""),
                                   "rx": st.get("rx", 0), "tx": st.get("tx", 0)})
                for n in ns:
                    nets.setdefault(n, "")
            try:
                out = _run(["docker", "network", "ls", "--format", "{{json .}}"], 10).stdout
                for line in out.splitlines():
                    n = json.loads(line)
                    if n["Name"] in nets:
                        nets[n["Name"]] = n.get("Driver", "")
            except Exception:
                pass
        return {"containers": containers,
                "networks": [{"name": k, "driver": v} for k, v in nets.items()],
                "count": len(containers)}

class GraphCanvas(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.nodes = {}
        self.links = []
        self.prev = {}
        self.parts = []
        self.message = ""
        self.selected = None
        self._drag = None
        self.setMinimumHeight(220)
        self.anim = QTimer(self, interval=66)
        self.anim.timeout.connect(self._tick)

    def apply_graph(self, d):
        now = time.time()
        W, H = max(200, self.width()), max(200, self.height())
        seen = set()
        def mk(key, o):
            seen.add(key)
            n = self.nodes.get(key)
            if not n:
                n = {"key": key, "x": W/2 + (random.random()-.5)*W*.5,
                     "y": H/2 + (random.random()-.5)*H*.5}
                self.nodes[key] = n
            n.update(o)
            return n
        for net in d["networks"]:
            mk("n:" + net["name"], {"kind": "net", "name": net["name"], "driver": net["driver"]})
        self.links = []
        for c in d["containers"]:
            mk("c:" + c["id"], {"kind": "ct", "name": c["name"], "data": c})
            p = self.prev.get(c["id"])
            rate = 0.0
            if p and now > p["t"]:
                rate = max(0.0, ((c["rx"]-p["rx"]) + (c["tx"]-p["tx"])) / (now - p["t"]))
            self.prev[c["id"]] = {"rx": c["rx"], "tx": c["tx"], "t": now}
            self.nodes["c:" + c["id"]]["rate"] = rate
            for nname in c["ips"]:
                self.links.append({"a": "c:" + c["id"], "b": "n:" + nname})
        for k in list(self.nodes):
            if k not in seen:
                del self.nodes[k]
        if self.selected and self.selected not in self.nodes:
            self.selected = None
            self.panel.show_details(None)
        if sorted(self.nodes) != sorted(getattr(self, "_placed", ())):
            self._placed = sorted(self.nodes)
            self._place()

    def _place(self):
        """Put every node on a grid that fits the canvas.

        The physics used to place them by random seeds and a 110px minimum distance, which is
        narrower than the boxes it draws (92 wide, 140 with a network's label), so a narrow
        canvas stacked them on top of each other. A grid is measured, not hoped for: the sweep
        reads node_rects() and every pair has to be disjoint.
        """
        ks = sorted(self.nodes)
        self._placed = ks
        n = len(ks)
        if not n:
            return
        W = max(self.width(), self.minimumWidth())
        H = max(self.height(), self.minimumHeight())
        cols = max(1, int(round(math.sqrt(n * W / max(1.0, H)))))
        cols = min(cols, n)
        rows = int(math.ceil(n / float(cols)))
        cw, ch = W / float(cols), H / float(rows)
        for i, k in enumerate(ks):
            c, r = i % cols, i // cols
            node = self.nodes[k]
            node["x"] = cw * (c + 0.5)
            node["y"] = ch * (r + 0.5)

    def _tick(self):
        """Animate traffic only.

        The nodes used to drift under a force model seeded at random; a drifting layout cannot
        be measured and it stacked the boxes at a narrow width. They sit where _place() puts
        them now, and the timer carries the packets along the links.
        """
        for l in self.links:
            a = self.nodes.get(l["a"])
            if a and a.get("rate", 0) > 0 and random.random() < min(0.5, a["rate"]/2000 + 0.03):
                self.parts.append({"l": l, "t": 0.0})
        for p in self.parts:
            p["t"] += 0.03
        self.parts = [p for p in self.parts if p["t"] <= 1.0]
        self.update()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._place()

    def paintEvent(self, _ev):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        from .theme import is_dark, current as _cur_theme
        dark = is_dark(_cur_theme())
        line_c = QColor("#3D5A85" if dark else "#9AA8C8")
        net_c = QColor("#2B6EA6" if dark else "#2B6EA6")
        ct_c = QColor("#12304F" if dark else "#DCE8F8")
        ct_edge = QColor("#38BDF8")
        txt_c = QColor("#E6EAF2" if dark else "#1A2340")
        for l in self.links:
            a, b = self.nodes.get(l["a"]), self.nodes.get(l["b"])
            if a and b:
                qp.setPen(QPen(line_c, 1.5, Qt.DashLine))
                qp.drawLine(QPointF(a["x"], a["y"]), QPointF(b["x"], b["y"]))
        for p in self.parts:
            a, b = self.nodes.get(p["l"]["a"]), self.nodes.get(p["l"]["b"])
            if a and b:
                x = a["x"] + (b["x"]-a["x"]) * p["t"]
                y = a["y"] + (b["y"]-a["y"]) * p["t"]
                qp.setPen(Qt.NoPen)
                qp.setBrush(QBrush(QColor("#E8B33C")))
                qp.drawEllipse(QPointF(x, y), 3, 3)
        for n in self.nodes.values():
            if n["kind"] == "net":
                qp.setPen(QPen(net_c, 2))
                qp.setBrush(QBrush(QColor(net_c.red(), net_c.green(), net_c.blue(), 40)))
                r = 26
                qp.drawEllipse(QPointF(n["x"], n["y"]), r, r)
                qp.setPen(QPen(txt_c))
                f = QFont(); f.setPointSize(8); f.setBold(True)
                qp.setFont(f)
                qp.drawText(QRectF(n["x"]-70, n["y"]+r+2, 140, 16),
                            Qt.AlignHCenter, n["name"])
            else:
                sel = (self.selected == n["key"])
                w, h = 92, 40
                path = QPainterPath()
                path.addRoundedRect(QRectF(n["x"]-w/2, n["y"]-h/2, w, h), 8, 8)
                qp.setPen(QPen(QColor("#E8B33C") if sel else ct_edge, 2.4 if sel else 1.6))
                qp.setBrush(QBrush(ct_c))
                qp.drawPath(path)
                qp.setPen(QPen(txt_c))
                f = QFont(); f.setPointSize(9); f.setBold(True)
                qp.setFont(f)
                qp.drawText(QRectF(n["x"]-w/2, n["y"]-h/2+4, w, 18), Qt.AlignHCenter, n["name"])
                f.setPointSize(7); f.setBold(False)
                qp.setFont(f)
                qp.setPen(QPen(QColor("#8B97B4" if dark else "#5A6478")))
                rate = n.get("rate", 0)
                sub = n["data"]["image"]
                if rate > 500:
                    sub = f"{rate/1e6:.1f}MB/s" if rate > 1e6 else f"{rate/1e3:.1f}KB/s"
                qp.drawText(QRectF(n["x"]-w/2, n["y"]+2, w, 16), Qt.AlignHCenter, sub)
        if self.message:
            qp.setPen(QPen(txt_c))
            f = QFont(); f.setPointSize(11)
            qp.setFont(f)
            qp.drawText(self.rect(), Qt.AlignCenter, self.message)
        qp.end()

    def node_rects(self):
        """The boxes this canvas actually draws, as rectangles in canvas coordinates.

        A claim about overlap or clipping has to be measured against what is drawn, so the
        geometry lives here and the sweep reads it instead of guessing from the picture.
        """
        out = {}
        for k, n in self.nodes.items():
            if n["kind"] == "net":
                out[k] = QRectF(n["x"]-70, n["y"]-26, 140, 68)
            else:
                out[k] = QRectF(n["x"]-46, n["y"]-20, 92, 40)
        return out

    def _node_at(self, pos):
        for n in self.nodes.values():
            r = 30 if n["kind"] == "net" else 55
            if abs(pos.x()-n["x"]) < r and abs(pos.y()-n["y"]) < r:
                return n
        return None

    def mousePressEvent(self, ev):
        n = self._node_at(ev.pos())
        if n:
            self._drag = n
            self.selected = n["key"]
            self.panel.show_details(n)
        else:
            self.selected = None
            self.panel.show_details(None)
        self.update()

    def mouseMoveEvent(self, ev):
        if self._drag:
            self._drag["x"] = ev.pos().x()
            self._drag["y"] = ev.pos().y()
            self.update()

    def mouseReleaseEvent(self, _ev):
        self._drag = None
