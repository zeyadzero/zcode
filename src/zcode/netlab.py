"""Net Lab pro: Packet Tracer-style teaching simulator.
Blue topology canvas with original Cisco-look device icons (original artwork,
not Cisco assets), bottom device palette, drag-drop, cables with port names and
link state lights, per-device Cisco-like CLI, static routes/VLANs/DHCP/RIP-lite,
ARP/MAC views, PDU event list and packet animation.
Simulation core lives in netsim.py - honest scope documented there."""
import json
import os
from PyQt5.QtWidgets import (QMessageBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QGraphicsView, QGraphicsScene, QGraphicsItem,
                             QInputDialog, QFileDialog, QToolBar, QAction,
                             QPlainTextEdit, QLineEdit, QMenu, QSplitter,
                             QListWidget, QListWidgetItem, QDialog, QComboBox,
                             QDialogButtonBox, QFormLayout, QListView)
from PyQt5.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt5.QtGui import (QPainter, QPen, QColor, QBrush, QFont, QPainterPath, QPolygonF,
                         QIcon, QLinearGradient, QPixmap)
from .netsim import Topology, Device, CLI, PORT_NAMES
from .theme import ui
from .i18n import T, items_ar, set_textT

DEVICES = [
    ("router", "Router | راوتر", "#D8A03C"),
    ("switch", "Switch | محوّل شبكة", "#4C9BD8"),
    ("pc", "PC", "#7AB648"),
    ("server", "Server | خادم", "#9B59B6"),
    ("cloud", "Cloud | سحابة", "#8A94B8"),
    ("ap", T("Access Point | نقطة الوصول"), "#3EB489"),
    ("firewall", "Firewall | جدار الحماية", "#D84C4C"),
]
KIND_COLOR = dict((k, c) for k, _l, c in DEVICES)

MAP_FILE = __import__("zcode.userfile", fromlist=["userfile"]).userfile("netlab_icon_map.json")
# device kind -> bundled affinity icon (ecceman/affinity, Unlicense); "" = built-in vector glyph
DEFAULT_ICON_MAP = {"router": "net/router.svg", "switch": "net/switch.svg",
                    "pc": "net/client.svg", "server": "net/server.svg",
                    "cloud": "net/cloud.svg", "ap": "net/wireless.svg",
                    "firewall": "net/firewall.svg"}
_ICONLIB = None


def _iconlib():
    global _ICONLIB
    if _ICONLIB is None:
        from .iconpack import IconLib
        _ICONLIB = IconLib()
    return _ICONLIB


def load_icon_map():
    m = dict(DEFAULT_ICON_MAP)
    try:
        with open(MAP_FILE, encoding="utf-8") as f:
            m.update(json.load(f))
    except Exception:
        pass
    return m


def save_icon_map(m):
    os.makedirs(os.path.dirname(MAP_FILE), exist_ok=True)
    with open(MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2)


def resolve_icon(kind, custom=None, icon_map=None):
    """icon_id for a device kind: custom wins, then user's map; "" means built-in glyph."""
    if custom:
        return custom
    m = icon_map if icon_map is not None else load_icon_map()
    iid = m.get(kind, "")
    if iid and not _iconlib().pixmap(iid, 8).isNull():
        return iid
    return ""
NET_PORTS = {"router": ["Gi0/0", "Gi0/1", "Gi0/2", "Gi0/3"],
             "switch": ["Fa0/1", "Fa0/2", "Fa0/3", "Fa0/4", "Fa0/5", "Fa0/6", "Fa0/7", "Fa0/8"],
             "pc": ["eth0"], "server": ["eth0"], "cloud": ["eth0"],
             "ap": ["eth0"], "firewall": ["Gi0/0", "Gi0/1"]}


class DeviceItem(QGraphicsItem):
    """Original Cisco-style device glyph (our artwork)."""
    def __init__(self, name, kind, x=0, y=0):
        super().__init__()
        self.dev_name = name
        self.kind = kind
        self.icon_id = None  # custom per-device icon (icon pack id); None = kind default
        self.setPos(x, y)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setZValue(2)

    def boundingRect(self):
        return QRectF(-34, -30, 68, 66)

    def _current_icon(self):
        sc = self.scene()
        panel = getattr(sc, "panel", None) if sc else None
        cmap = panel.icon_map if panel and hasattr(panel, "icon_map") else None
        return resolve_icon(self.kind, self.icon_id, cmap)

    def paint(self, p, _opt, _w):
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(KIND_COLOR.get(self.kind, "#8A94B8"))
        dark = col.darker(160)
        sel = self.isSelected()
        if sel:
            p.setPen(QPen(QColor(ui()["accent"]), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(-32, -28, 64, 52))
        iid = self._current_icon()
        if iid:
            pm = _iconlib().pixmap(iid, 52)
            if not pm.isNull():
                p.drawPixmap(-26, -28, 52, 52, pm)
                p.setPen(QPen(QColor(ui()["text"])))
                f = QFont(); f.setPointSize(8); f.setBold(True)
                p.setFont(f)
                p.drawText(QRectF(-34, 30, 68, 16), Qt.AlignCenter, self.dev_name)
                return
        p.setPen(QPen(dark, 1.6))
        grad = QLinearGradient(0, -22, 0, 22)
        grad.setColorAt(0, col.lighter(135))
        grad.setColorAt(0.55, col)
        grad.setColorAt(1, col.darker(130))
        p.setBrush(QBrush(grad))
        k = self.kind
        if k == "router":
            p.drawEllipse(QRectF(-22, -16, 44, 32))
            p.setPen(QPen(Qt.white, 2.4))
            for s in (-1, 1):
                p.drawLine(-10 * s, -4 * s, 10 * s, -4 * s)
                p.drawLine(10 * s, -4 * s, 6 * s, -8 * s)
                p.drawLine(10 * s, -4 * s, 6 * s, 0)
                p.drawLine(-10 * s, 6 * s, 10 * s, 6 * s)
                p.drawLine(-10 * s, 6 * s, -6 * s, 2 * s)
                p.drawLine(-10 * s, 6 * s, -6 * s, 10 * s)
        elif k == "switch":
            p.drawRoundedRect(QRectF(-24, -12, 48, 24), 4, 4)
            p.setPen(QPen(Qt.white, 2))
            for i, y in enumerate((-5, 5)):
                p.drawLine(-14, y, 14, y)
                p.drawLine(-14, y, -9, y - 4)
                p.drawLine(-14, y, -9, y + 4)
                p.drawLine(14, y, 9, y - 4)
                p.drawLine(14, y, 9, y + 4)
        elif k == "pc":
            p.drawRoundedRect(QRectF(-18, -18, 36, 22), 3, 3)
            p.setBrush(QBrush(dark))
            p.drawRect(QRectF(-14, -14, 28, 14))
            p.setBrush(QBrush(col))
            p.drawRect(QRectF(-4, 4, 8, 6))
            p.drawRoundedRect(QRectF(-10, 10, 20, 5), 2, 2)
        elif k == "server":
            p.drawRoundedRect(QRectF(-13, -20, 26, 40), 3, 3)
            p.setPen(QPen(Qt.white, 1.6))
            for i in range(4):
                p.drawLine(-8, -13 + i * 9, 8, -13 + i * 9)
                p.drawEllipse(4, -11 + i * 9, 3, 3)
        elif k == "cloud":
            path = QPainterPath()
            path.addEllipse(-22, -6, 24, 16)
            path.addEllipse(-10, -16, 26, 20)
            path.addEllipse(2, -8, 22, 16)
            p.drawPath(path)
        elif k == "ap":
            p.drawEllipse(QRectF(-14, 2, 28, 14))
            p.setPen(QPen(Qt.white, 2))
            for r in (8, 14, 20):
                p.drawArc(QRectF(-r, -r + 4, 2 * r, 2 * r), 40 * 16, 100 * 16)
        elif k == "firewall":
            p.drawRoundedRect(QRectF(-22, -14, 44, 28), 3, 3)
            p.setPen(QPen(dark, 1.2))
            for r in range(3):
                y = -14 + r * 28 / 3
                p.drawLine(-22, y, 22, y)
                off = 0 if r % 2 == 0 else 11
                for x in range(-22 + off, 22, 22):
                    p.drawLine(x, y, x, y + 28 / 3)
        p.setPen(QPen(QColor(ui()["text"])))
        f = QFont(); f.setPointSize(8); f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(-34, 30, 68, 16), Qt.AlignCenter, self.dev_name)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            sc = self.scene()
            if sc and getattr(sc, "panel", None):
                sc.panel.device_moved(self.dev_name, value.x(), value.y())
        return super().itemChange(change, value)


class LinkItem(QGraphicsItem):
    """Cable with port labels and link-state lights at both ends."""
    def __init__(self, panel, a, pa, b, pb):
        super().__init__()
        self.panel, self.a, self.pa, self.b, self.pb = panel, a, pa, b, pb
        self.up = True
        self.setZValue(1)
        self.update_geo()

    def update_geo(self):
        self.prepareGeometryChange()
        ia = self.panel.node(self.a)
        ib = self.panel.node(self.b)
        self._p1 = ia.pos() if ia else QPointF()
        self._p2 = ib.pos() if ib else QPointF()

    def boundingRect(self):
        return QRectF(self._p1, self._p2).normalized().adjusted(-24, -24, 24, 24)

    def paint(self, p, _opt, _w):
        col = QColor("#27AE60") if self.up else QColor("#C0392B")
        p.setPen(QPen(QColor("#AEB6BF"), 2))
        p.drawLine(self._p1, self._p2)
        # link lights at both ends
        for end, own in ((self._p1, True), (self._p2, False)):
            d = self._p2 - self._p1
            L = (d.x()**2 + d.y()**2) ** 0.5 or 1
            ux, uy = d.x() / L, d.y() / L
            lx = end.x() + (ux * 26 if own else -ux * 26)
            ly = end.y() + (uy * 26 if own else -uy * 26)
            p.setPen(QPen(col.darker(140), 1))
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(lx, ly), 4.5, 4.5)
        p.setPen(QPen(QColor(ui()["text"])))
        f = QFont(); f.setPointSize(7)
        p.setFont(f)
        d = self._p2 - self._p1
        p.drawText(QPointF(self._p1.x() + d.x() * 0.18, self._p1.y() + d.y() * 0.18 - 5), self.pa)
        p.drawText(QPointF(self._p1.x() + d.x() * 0.75, self._p1.y() + d.y() * 0.75 - 5), self.pb)


class NetCanvas(QGraphicsView):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self._scene = QGraphicsScene(self)
        self._scene.panel = panel
        self._scene.setSceneRect(-1600, -1200, 3200, 2400)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setObjectName("netCanvas")

    def drawBackground(self, p, rect):
        super().drawBackground(p, rect)
        gc = QColor(ui()["border"]); gc.setAlpha(150)
        p.setPen(QPen(gc, 1))
        step = 40
        x = int(rect.left()) - (int(rect.left()) % step)
        while x < rect.right():
            p.drawLine(x, int(rect.top()), x, int(rect.bottom())); x += step
        y = int(rect.top()) - (int(rect.top()) % step)
        while y < rect.bottom():
            p.drawLine(int(rect.left()), y, int(rect.right()), y); y += step

    def mousePressEvent(self, ev):
        pos = self.mapToScene(ev.pos())
        if self.panel.place_kind:
            self.panel.add_device_at(self.panel.place_kind, pos.x(), pos.y())
            self.panel.clear_place()  # one click places ONE device; pick again for the next
            return
        item = self.itemAt(ev.pos())
        if self.panel.cable_mode and isinstance(item, DeviceItem):
            self.panel.cable_click(item)
            return
        super().mousePressEvent(ev)

    def mouseDoubleClickEvent(self, ev):
        item = self.itemAt(ev.pos())
        if isinstance(item, DeviceItem):
            self.panel.open_cli(item.dev_name)
            return
        super().mouseDoubleClickEvent(ev)

    def contextMenuEvent(self, ev):
        self._build_context_menu(self.itemAt(ev.pos())).exec_(ev.globalPos())

    def _build_context_menu(self, item):
        """Row 162: built here, shown by contextMenuEvent, so a rig can press the real actions."""
        menu = QMenu(self)
        if isinstance(item, DeviceItem):
            n = item.dev_name
            menu.addAction(T("CLI | الطرفية"), lambda: self.panel.open_cli(n))
            menu.addAction(T("rename | إعادة تسمية"), lambda: self.panel.rename_device(n))
            menu.addAction(T("ping from here... | Ping من هنا"), lambda: self.panel.ping_from(n))
            menu.addSeparator()
            menu.addAction(T("change icon | تغيير الأيقونة…"), lambda: self.panel.pick_icon_for(n))
            menu.addAction(T("reset icon | استعادة الأيقونة"), lambda: self.panel.reset_device_icon(n))
            menu.addSeparator()
            menu.addAction(T("delete | حذف"), lambda: self.panel.delete_device(n))
        elif isinstance(item, LinkItem):
            menu.addAction(T("link up/down | تشغيل/إيقاف Link"),
                           lambda: self.panel.toggle_link(item))
            menu.addAction(T("delete cable | حذف الكابل"), lambda: self.panel.delete_link(item))
        else:
            menu.addAction(T("delete selected | حذف المحدد"), self.panel.delete_selected)
        return menu

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Delete:
            self.panel.delete_selected()
        else:
            super().keyPressEvent(ev)


class CLIDock(QWidget):
    """Per-device Cisco-like CLI console."""
    def __init__(self, panel, dev_name):
        super().__init__()
        self.panel = panel
        self.dev_name = dev_name
        self.cli = CLI(panel.topo, dev_name)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setObjectName("netConsole")
        from .i18n import current_lang as _clang
        if _clang() == "ar":
            self.out.setPlainText(
                "Net Lab CLI — %s\nأوامر: enable, conf t, interface <port>, ip address <ip> <mask>,\n"
                "no shutdown, ip route <net> <mask> <gw>, router rip, ip dhcp pool <n>,\n"
                "switchport access vlan <n>, show ip route / ip int brief / arp / mac / vlan / dhcp,\n"
                "ping <ip>, traceroute <ip>, hostname <n>. انقر مرتين على جهاز آخر لفتح سطر الأوامر الخاص به.\n" % dev_name)
        else:
            self.out.setPlainText(
                "Net Lab CLI — %s\ncommands: enable, conf t, interface <port>, ip address <ip> <mask>,\n"
                "no shutdown, ip route <net> <mask> <gw>, router rip, ip dhcp pool <n>,\n"
                "switchport access vlan <n>, show ip route / ip int brief / arp / mac / vlan / dhcp,\n"
                "ping <ip>, traceroute <ip>, hostname <n>. Double-click another device to open its CLI.\n" % dev_name)
        lay.addWidget(self.out, 1)
        self.inp = QLineEdit()
        self.inp.setObjectName("netConsole")
        self.inp.returnPressed.connect(self._run)
        lay.addWidget(self.inp)
        self._echo()

    def _echo(self):
        self.inp.setPlaceholderText(self.cli.prompt())

    def _run(self):
        line = self.inp.text()
        self.inp.clear()
        result = self.cli.run(line)
        self.out.appendPlainText(self.cli.prompt() + " " + line)
        if result:
            self.out.appendPlainText(result)
        self._echo()
        self.panel.refresh_links()
        if "ping" in line.split()[:1] or line.startswith("ping"):
            self.panel.maybe_animate(self.dev_name, line)
        if line.startswith("traceroute"):
            self.panel.maybe_animate(self.dev_name, line)


class NetLabPanel(QWidget):
    def showEvent(self, ev):
        super().showEvent(ev)
        # the empty-state hint is laid out over the canvas; showing the tab is
        # the first moment its real width is known
        if getattr(self, "_place_guide", None):
            self._place_guide()

    def _i18n_retranslate(self, lang):
        # the app-wide language walk reaches here. The hint used to carry both
        # languages at once, which is twice the text: on a short canvas its last
        # line was cut. It now shows the language the app is in, and is laid out
        # again because the font changed too.
        h = getattr(self, "_hint", None)
        if h and lang in h and hasattr(self, "guide"):
            self.guide.setText(h[lang])
        if getattr(self, "_place_guide", None):
            self._place_guide()

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        self.run_in_terminal = run_in_terminal
        self.topo = Topology()
        self.custom_icons = {}  # device name -> icon pack id
        self.icon_map = load_icon_map()
        self.place_kind = None
        self.cable_mode = False
        self._cable_src = None
        self._seq = {}
        self._cli_docks = {}
        self._anim_items = []
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._anim_step)
        self._anim_path = []
        self._anim_i = 0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # toolbar
        tb = QToolBar()
        def act(text, fn, checkable=False, tip=""):
            a = QAction(text, self)
            a.setCheckable(checkable)
            if checkable:
                a.toggled.connect(fn)
            else:
                a.triggered.connect(fn)
            if tip:
                a.setToolTip(tip)
            tb.addAction(a)
            return a
        self.cable_act = act("cable | كابل", self.set_cable, checkable=True,
                             tip="click two devices to cable them | انقر جهازين لتوصيلهما بكابل")
        act("del | مسح", self.delete_selected)
        act("demo | ديمو", self.load_demo, tip="demo topology | طوبولوجي جاهزة")
        tb.addSeparator()
        act("save | حفظ", self.save_topo)
        act("load | تحميل", self.load_topo)
        tb.addSeparator()
        act(T("YAML ↓ | نزّل YAML"), self.export_yaml, tip="export topology YAML | تصدير YAML")
        act(T("YAML ↑ | ارفع YAML"), self.import_yaml, tip="import topology YAML | استورد YAML")
        act(".pkt", self.import_pkt, tip="experimental Packet Tracer import (needs pktlib) | تجريبي")
        # traffic generators: in-sim + real host tools
        from PyQt5.QtWidgets import QToolButton, QMenu
        tb.addSeparator()
        self.traffic_btn = QToolButton()
        self.traffic_btn.setText(T("Traffic | ترافيك"))
        self.traffic_btn.setPopupMode(QToolButton.InstantPopup)
        self.traffic_btn.setToolTip(
            "generate traffic: simulated ping/traceroute between lab devices, "
            "or real tools from this machine | توليد ترافيك: ping/traceroute "
            "محاكاة بين أجهزة المختبر، أو أدوات حقيقية من هذا الجهاز")
        tm = QMenu(self.traffic_btn)
        for text, fn, tip in (
            ("Ping device → IP… | Ping من جهاز", self.traffic_ping,
             "simulated ICMP inside the lab: pick the source device and the target IP | Ping محاكى داخل المختبر"),
            ("Traceroute device → IP… | تتبع المسار", self.traffic_trace,
             "simulated traceroute inside the lab, hop by hop | Traceroute محاكى داخل المختبر"),
            ("Ping all devices | Ping لكل الأجهزة", self.traffic_ping_all,
             "every PC/server pings its first neighbor: quick reachability check | كل جهاز يعمل ping لجاره"),
        ):
            a = QAction(text, self)
            a.setToolTip(tip)
            a.triggered.connect(fn)
            tm.addAction(a)
        tm.addSeparator()
        for text, fn, tip in (
            ("ping a real host… | Ping حقيقي", lambda: self._host_tool("ping", "ping -c 4 {t}", "host or IP to ping from THIS machine | مضيف أو IP لتنفيذ Ping عليه من هذا الجهاز"),
             "real ping from this machine, runs in the built-in terminal | Ping حقيقي من هذا الجهاز داخل الطرفية"),
            ("curl a URL… | طلب HTTP عبر curl", lambda: self._host_tool("curl", "curl -sv {t}", "URL to fetch (http://…) from THIS machine | رابط يُفتح من هذا الجهاز"),
             "real HTTP request from this machine, verbose | طلب HTTP حقيقي من هذا الجهاز مع عرض التفاصيل"),
            ("iperf3 to a server… | قياس السرعة بـ iperf3", lambda: self._host_tool("iperf3", "iperf3 -c {t}", "iperf3 server IP (run 'iperf3 -s' there first) | عنوان IP لخادم iperf3 (شغّل عليه iperf3 -s أولًا)"),
             "real bandwidth test against an iperf3 server | قياس سرعة حقيقي مع خادم iperf3"),
            ("hping3 SYN flood test… | اختبار SYN بـ hping3", lambda: self._host_tool("hping3", "sudo hping3 -S -p 80 --faster -c 100 {t}", "target host for 100 TCP SYN packets on port 80 | الهدف: 100 باكت TCP SYN على منفذ 80"),
             "real crafted packets (needs root; the terminal asks for sudo password) | حِزم مصنوعة فعليًا (تتطلب root)"),
        ):
            a = QAction(text, self)
            a.setToolTip(tip)
            a.triggered.connect(fn)
            tm.addAction(a)
        self.traffic_btn.setMenu(tm)
        tb.addWidget(self.traffic_btn)
        act("icons | أيقونات", self.icon_map_dialog,
            tip="ربط نوع الجهاز بأيقونة من أي حزمة | map device types to pack icons")
        act("import pack | استورد حزمة", self.import_pack,
            tip="Cisco official / any SVG pack folder or zip | استورد حزمة SVG رسمية")
        lay.addWidget(tb)

        # center: canvas + PDU list
        split = QSplitter(Qt.Vertical)
        self.canvas = NetCanvas(self)
        split.addWidget(self.canvas)
        _hint_en = ("Net Lab is empty. To generate traffic:  1) pick a device below (PC, router…) and click the canvas to place it  "
                    "2) press 'cable' and click two devices to connect them  3) double-click a device and give its port an IP: "
                    "en → conf t → interface eth0 → ip address 10.0.0.1 255.255.255.0 → no shutdown  4) use the Traffic menu above: "
                    "Ping / Traceroute / Ping all run inside the lab; the host tools send real traffic from this machine.")
        _hint_ar = ("المختبر فارغ: اختر جهازًا من الأسفل وانقر اللوحة لوضعه، ثم «كابل» وانقر جهازين لتوصيلهما. "
                    "مزدوج على الجهاز لضبط IP.")
        # the whole recipe does not fit over the canvas (it is ~130 px of text in
        # a ~104 px strip), so the strip carries the three steps that get a lab
        # going and the tooltip carries the rest
        _hint_ar_full = ("المختبر فارغ. لتوليد حركة مرور: 1) اختر جهازًا من الأسفل (PC أو راوتر…) وانقر لوحة الرسم لوضعه. "
                         "2) انقر زر كابل ثم انقر جهازين لتوصيلهما. 3) انقر مرتين على الجهاز واضبط عنوان IP للمنفذ: "
                         "en ← conf t ← interface eth0 ← ip address 10.0.0.1 255.255.255.0 ← no shutdown. "
                         "4) من قائمة Traffic بالأعلى: يعمل Ping و Traceroute و Ping all داخل المختبر، وأدوات الجهاز ترسل حركة مرور حقيقية من جهازك.")
        try:
            from .i18n import current_lang as _cl
        except Exception:
            def _cl():
                return "ar"
        self.guide = QLabel(_hint_ar if _cl() == "ar" else _hint_en)
        self._hint = {"ar": _hint_ar, "en": _hint_en}
        self.guide.setWordWrap(True)
        self.guide.setObjectName("hint")
        self.guide.setToolTip(_hint_ar_full)
        self.guide.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.guide.setMaximumWidth(520)
        self.guide.setMargin(10)
        _cv = self.canvas
        def _place_guide(_cv=_cv):
            try:
                self.guide.adjustSize()
                gw = min(self.guide.width(), max(120, _cv.viewport().width() - 24))
                # the height the wrapped text actually needs at this width,
                # not whatever height adjustSize() happened to leave behind
                # row 531: heightForWidth is the text alone. The label also carries its own
                # margin on both sides, so a geometry built from the text height alone clipped
                # the last line by exactly that margin (measured: 158 px for 201 px of text).
                _room = max(60, _cv.viewport().height() - 24)
                _need = self.guide.heightForWidth(gw) + 2 * self.guide.margin()
                # row 531: when the canvas is shorter than the hint, the hint used to be cut
                # off mid-line and the reader could not tell text was missing. Shrink the font
                # until the whole text fits, down to a floor, instead of clipping it.
                if _need > _room:
                    _f = self.guide.font()
                    _size = _f.pointSizeF() if _f.pointSizeF() > 0 else 9.0
                    while _need > _room and _size > 7.0:
                        _size -= 0.5
                        _f.setPointSizeF(_size)
                        self.guide.setFont(_f)
                        _need = self.guide.heightForWidth(gw) + 2 * self.guide.margin()
                gh = min(_need, max(_room, _need)) if _need <= _room else _need
                self.guide.setGeometry(12, 12, gw, gh)
            except Exception:
                pass
        _old_resize = _cv.resizeEvent
        def _resize(ev):
            _old_resize(ev)
            _place_guide()
        _cv.resizeEvent = _resize
        # keep it so the hint can be re-laid-out when the tab is shown or the
        # language changes: its height depends on the text and the font, and a
        # height measured once at build time clips the last line afterwards
        self._place_guide = _place_guide
        from PyQt5.QtCore import QTimer as _QT
        _QT.singleShot(0, _place_guide)
        self.guide.setParent(self.canvas)
        self.guide.move(14, 14)
        self.guide.adjustSize()
        pduw = QWidget()
        pl = QVBoxLayout(pduw)
        pl.setContentsMargins(2, 2, 2, 2)
        pl.addWidget(QLabel("PDU events | أحداث الحزم"))
        self.pdu = QListWidget()
        pl.addWidget(self.pdu)
        pduw.setMaximumHeight(150)
        split.addWidget(pduw)
        split.setStretchFactor(0, 1)
        lay.addWidget(split, 1)

        # CLI area (tab per open device)
        self.cli_tabs = QWidget()
        cl = QVBoxLayout(self.cli_tabs)
        cl.setContentsMargins(0, 0, 0, 0)
        self.cli_tabs_holder = QSplitter(Qt.Horizontal)
        cl.addWidget(self.cli_tabs_holder)
        self.cli_tabs.setMaximumHeight(260)
        self.cli_tabs.setVisible(False)
        lay.addWidget(self.cli_tabs)

        # bottom device palette (Packet Tracer style)
        bar = QWidget()
        bar.setObjectName("netBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(6, 4, 6, 4)
        devlbl = QLabel("devices | الأجهزة:")
        devlbl.setObjectName("netBarLbl")
        bl.addWidget(devlbl)
        self._place_btns = []
        for kind, label, color in DEVICES:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setStyleSheet("QPushButton{color:%s;padding:4px 10px;}" % color)
            b.setToolTip(T("اختر ثم انقر لوحة الرسم | pick then click the canvas"))
            b.clicked.connect(lambda _c=False, k=kind, btn=b: self.set_place(k, btn))
            bl.addWidget(b)
            self._place_btns.append(b)
        bl.addStretch(1)
        self.status = QLabel("")
        self.status.setObjectName("netBarLbl")
        bl.addWidget(self.status)
        # row 71: a .pkt import needs pktlib, and until now the status line only printed
        # the command. This button stays hidden until an import actually fails (an offer
        # on every error would be noise) and opens the same install dialog the panels use,
        # so one click installs and then says whether the import works.
        self.pktlib_btn = QPushButton()
        self.pktlib_btn.setObjectName("netPktInstall")
        set_textT(self.pktlib_btn, "Install pktlib | ثبّت pktlib")
        self.pktlib_btn.setToolTip(
            "pktlib is a community MIT package; the .pkt format is reverse-engineered | "
            "pktlib حزمة مجتمعية برخصة MIT، وصيغة .pkt معكوسة هندسيًا")
        self.pktlib_btn.setVisible(False)
        self.pktlib_btn.clicked.connect(self._install_pktlib)
        bl.addWidget(self.pktlib_btn)
        lay.addWidget(bar)

    # ---------- traffic ----------
    def _dev_ips(self, name):
        dev = self.topo.devices.get(name)
        if not dev:
            return []
        return [i.ip for i in dev.ports.values() if getattr(i, "ip", "")]

    def _traffic_pick(self, title):
        names = [n for n, d in self.topo.devices.items() if d.kind != "cloud"]
        if not names:
            self.status.setText(T("add devices first | أضف أجهزة أولًا"))
            return None, None
        from PyQt5.QtWidgets import QInputDialog as QID
        src, ok = QID.getItem(self, title, "source device | الجهاز المصدر:", names, 0, False)
        if not ok:
            return None, None
        others = [i for n in names if n != src for i in self._dev_ips(n)]
        ip, ok = QID.getText(self, title,
                             "target IP (a device IP from the lab) | الـIP الهدف (IP جهاز من اللاب):",
                             text=others[0] if others else "")
        if not ok or not ip.strip():
            return None, None
        return src, ip.strip()

    def traffic_ping(self):
        src, ip = self._traffic_pick("Ping | Ping")
        if not src:
            return
        self.open_cli(src)
        dock = self._cli_docks[src]
        dock.inp.setText("ping " + ip)
        dock._run()

    def traffic_trace(self):
        src, ip = self._traffic_pick("Traceroute | تتبع المسار")
        if not src:
            return
        self.open_cli(src)
        dock = self._cli_docks[src]
        dock.inp.setText("traceroute " + ip)
        dock._run()

    def traffic_ping_all(self):
        hosts = [n for n, d in self.topo.devices.items() if d.kind in ("pc", "server", "router")]
        if len(hosts) < 2:
            self.status.setText(T("need 2+ devices with cables and IPs | يلزم جهازان على الأقل متصلان ولهما IP"))
            return
        ok_n = fail_n = 0
        for name in hosts:
            targets = [i for n in hosts if n != name for i in self._dev_ips(n)]
            if not targets or not self._dev_ips(name):
                continue
            okk, events, _reason = self.topo.ping(name, targets[0])
            self.show_pdu(events)
            ok_n += 1 if okk else 0
            fail_n += 0 if okk else 1
        self.status.setText(T("ping all: %d ok, %d failed | Ping للكل: نجح %d، فشل %d" % (ok_n, fail_n, ok_n, fail_n)))

    def _host_tool(self, tool, cmd_t, tip):
        import shutil as _sh
        from PyQt5.QtWidgets import QInputDialog as QID
        if not _sh.which(tool):
            self.status.setText(
                T("%s is part of the Z Code package: reinstall Z Code to get it. | %s يأتي مع حزمة Z Code. أعد تثبيت Z Code ليُثبَّت."
                % (tool, tool)))
            return
        target, ok = QID.getText(self, tool, tip)
        if not ok or not target.strip():
            return
        if self.run_in_terminal:
            self.run_in_terminal(cmd_t.format(t=target.strip()))
            self.status.setText(T("running in the terminal | قيد التشغيل في الطرفية: ") + cmd_t.format(t=target.strip()))
        else:
            self.status.setText(T("no terminal available | لا توجد طرفية متاحة"))

    def _refresh_guide(self):
        has = bool(self.topo.devices)
        self.guide.setVisible(not has)

    # ---------- devices ----------
    def node(self, name):
        for it in self.canvas._scene.items():
            if isinstance(it, DeviceItem) and it.dev_name == name:
                return it
        return None

    def set_place(self, kind, btn):
        if self.place_kind == kind:
            self.place_kind = None
            btn.setChecked(False)
        else:
            self.place_kind = kind
            for b in self._place_btns:
                b.setChecked(b is btn)
        self.set_cable(False)

    def clear_place(self):
        self.place_kind = None
        for b in self._place_btns:
            b.setChecked(False)

    def add_device_at(self, kind, x, y):
        base = {"router": "R", "switch": "SW", "pc": "PC", "server": "SRV",
                "cloud": "NET", "ap": "AP", "firewall": "FW"}.get(kind, "D")
        n = self._seq.get(kind, 0) + 1
        self._seq[kind] = n
        name = "%s%d" % (base, n)
        self.topo.add(name, kind, x, y)
        self.canvas._scene.addItem(DeviceItem(name, kind, x, y))
        self.status.setText(T("added %s | تمت إضافة %s" % (name, name)))
        self._refresh_guide()

    def device_moved(self, name, x, y):
        dev = self.topo.devices.get(name)
        if dev:
            dev.x, dev.y = x, y
        self.refresh_links()

    def rename_device(self, name):
        new, ok = QInputDialog.getText(self, "rename", "name:", text=name)
        if not ok or not new.strip() or new.strip() in self.topo.devices:
            return
        new = new.strip()
        dev = self.topo.devices.pop(name)
        dev.name = new
        self.topo.devices[new] = dev
        self.topo.links = [(new if l[0] == name else l[0], l[1],
                            new if l[2] == name else l[2], l[3], l[4])
                           for l in self.topo.links]
        item = self.node(name)
        if item:
            item.dev_name = new
            item.update()
        self.rebuild_links()

    def delete_device(self, name, confirm=True):
        if confirm:
            from .danger import ask
            if not ask(self, "delete device | حذف جهاز",
                       "Device %s and its cables will be removed from the topology and there is no undo. | "
                       "سيُحذف الجهاز %s وكل كابلاته من المخطط ولا رجوع بعدها." % (name, name)):
                return
        self.topo.remove(name)
        it = self.node(name)
        if it:
            self.canvas._scene.removeItem(it)
        self.rebuild_links()

    def delete_selected(self):
        sel = list(self.canvas._scene.selectedItems())
        if not sel:
            self.status.setText(T("حدّد جهازًا أو كابلًا أولًا | select a device or cable to delete first"))
            return
        from .danger import ask
        if not ask(self, "delete from the topology | حذف من المخطط",
                   "%d selected item(s) will be removed from the topology and there is no undo. | "
                   "سيُحذف %s محددًا من المخطط ولا رجوع بعدها." % (len(sel), items_ar(len(sel)))):
            return
        self.status.setText(T("تم الحذف %d | deleted %d" % (len(sel), len(sel))))
        for it in list(self.canvas._scene.selectedItems()):
            if isinstance(it, DeviceItem):
                self.delete_device(it.dev_name, confirm=False)
            elif isinstance(it, LinkItem):
                self.delete_link(it)
        self._refresh_guide()

    # ---------- cables ----------
    def set_cable(self, on):
        self.cable_mode = on
        if hasattr(self, "cable_act"):
            self.cable_act.setChecked(on)
        self._cable_src = None
        if on:
            self.place_kind = None
            for b in self._place_btns:
                b.setChecked(False)
        self.status.setText(T("انقر جهازين للتوصيل | click two devices") if on else "")

    def cable_click(self, item):
        if self._cable_src is None:
            self._cable_src = item
            item.setSelected(True)
            return
        a, b = self._cable_src.dev_name, item.dev_name
        link = self.topo.connect(a, b)
        self._cable_src.setSelected(False)
        self._cable_src = None
        if link is None:
            self.status.setText(T("لا يوجد منفذ فارغ | no free port"))
        else:
            self.status.setText(T("connected %s (%s) ↔ %s (%s) | تم توصيل %s (%s) ↔ %s (%s)" % (a, link[1], b, link[3], a, link[1], b, link[3])))
        self.rebuild_links()

    def refresh_links(self):
        for it in self.canvas._scene.items():
            if isinstance(it, LinkItem):
                it.update_geo()
                it.update()

    def rebuild_links(self):
        for it in list(self.canvas._scene.items()):
            if isinstance(it, LinkItem):
                self.canvas._scene.removeItem(it)
        for a, pa, b, pb, up in self.topo.links:
            li = LinkItem(self, a, pa, b, pb)
            li.up = up
            self.canvas._scene.addItem(li)

    def toggle_link(self, item):
        for l in self.topo.links:
            if (l[0], l[2]) == (item.a, item.b) or (l[0], l[2]) == (item.b, item.a):
                self.topo.set_link_up(l[0], l[2], not l[4])
        self.rebuild_links()

    def delete_link(self, item):
        self.topo.links = [l for l in self.topo.links
                           if not ((l[0], l[2]) == (item.a, item.b) or (l[0], l[2]) == (item.b, item.a))]
        self.rebuild_links()

    # ---------- CLI / ping / animation ----------
    def open_cli(self, name):
        if name not in self._cli_docks:
            self._cli_docks[name] = CLIDock(self, name)
            self.cli_tabs_holder.addWidget(self._cli_docks[name])
        self.cli_tabs.setVisible(True)
        self._cli_docks[name].inp.setFocus()

    def ping_from(self, name):
        ip, ok = QInputDialog.getText(self, "ping from %s" % name, "destination IP:")
        if not ok or not ip.strip():
            return
        okk, events, reason = self.topo.ping(name, ip.strip())
        self.show_pdu(events)
        self.status.setText((T("نجح ✓ | ") if okk else T("فشل ✗ | ")) + reason)
        if events:
            self.animate_events(events)

    def maybe_animate(self, name, line):
        parts = line.split()
        if len(parts) >= 2:
            ip = parts[1]
            ok, events, reason = self.topo.ping(name, ip)
            self.show_pdu(events)
            self.animate_events(events)

    def show_pdu(self, events):
        self.pdu.clear()
        for e in events:
            # Every line goes through T(): the pair must resolve to the panel's language.
            # Written as a bare "A | B" the packet list showed both halves at once, in both
            # languages, so the Arabic panel read English (row 217, 13 Dec).
            if e["action"] == "forward":
                _line = T("→ %s → %s (ttl %s) | → %s → %s (مدة %s)"
                          % (e["at"], e["to"], e.get("ttl", ""), e["at"], e["to"], e.get("ttl", "")))
                # QListWidgetItem(self.pdu) already inserts the row; adding it again drew
                # every hop twice in the packet list.
                self.pdu.addItem(_line)
            elif e["action"] == "deliver":
                self.pdu.addItem(T("✓ deliver at %s | ✓ يوصل عند %s" % (e["at"], e["at"])))
            elif e["action"] == "drop":
                self.pdu.addItem(T("✗ drop at %s (%s) | ✗ يسقط عند %s (%s)"
                                   % (e["at"], e.get("why", ""), e["at"], e.get("why", ""))))
            elif e["action"] == "loop":
                self.pdu.addItem(T("✗ loop at %s | ✗ لفة عند %s" % (e["at"], e["at"])))

    def animate_events(self, events):
        path = []
        for e in events:
            if e["action"] == "forward":
                if not path:
                    path.append(e["at"])
                path.append(e["to"])
            elif e["action"] in ("deliver", "drop") and e["at"] not in path:
                path.append(e["at"])
        self._anim_path = [n for n in path if self.node(n)]
        self._anim_i = 0
        self._clear_anim()
        if len(self._anim_path) >= 2:
            self._anim_timer.start(450)

    def _clear_anim(self):
        for it in self._anim_items:
            self.canvas._scene.removeItem(it)
        self._anim_items = []

    def _anim_step(self):
        self._clear_anim()
        if self._anim_i >= len(self._anim_path) - 1:
            self._anim_timer.stop()
            return
        a = self.node(self._anim_path[self._anim_i])
        b = self.node(self._anim_path[self._anim_i + 1])
        if a and b:
            mid = (a.pos() + b.pos()) / 2
            dot = self.canvas._scene.addEllipse(mid.x() - 6, mid.y() - 6, 12, 12,
                                                QPen(QColor("#FFD75F")), QBrush(QColor("#FFD75F")))
            dot.setZValue(5)
            self._anim_items.append(dot)
        self._anim_i += 1

    # ---------- icons ----------
    def pick_icon_for(self, name):
        item = self.node(name)
        if not item:
            return
        d = IconPickerDialog(self)
        if not d.exec_() or not d.chosen:
            return
        item.icon_id = d.chosen
        self.custom_icons[name] = d.chosen
        item.update()
        self.status.setText(T("تم تغيير الأيقونة ✓ | icon set: ") + d.chosen)

    def reset_device_icon(self, name):
        item = self.node(name)
        if not item:
            return
        item.icon_id = None
        self.custom_icons.pop(name, None)
        item.update()

    def import_pack(self):
        path = QFileDialog.getExistingDirectory(self, "مجلد الحزمة | pack folder")
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "zip الحزمة | pack zip", "", "zip (*.zip)")
        if not path:
            return
        n, msg = _iconlib().import_pack(path)
        self.status.setText(msg)
        if n:
            global _ICONLIB
            from .iconpack import IconLib
            from .iconpack import dest_dir
            from .savefeedback import saved
            _ICONLIB = IconLib()  # reload with the new pack
            saved(self, dest_dir(path), status=self.status)

    def icon_map_dialog(self):
        d = QDialog(self)
        d.setWindowTitle(T("أيقونات الأجهزة | device icons"))
        f = QFormLayout(d)
        f.addRow(QLabel("اختر أيقونةً لكل نوع (فاضي = الرسمة المدمجة) | pick an icon per type (empty = built-in glyph)"))
        combos = {}
        net_icons = [r for r in _iconlib().search("") ]
        for kind, label, _c in DEVICES:
            cb = QComboBox()
            cb.addItem("— built-in | مدمجة —", "")
            cur = self.icon_map.get(kind, "")
            matches = [r for r in net_icons if kind in r["name"].lower() or kind in r["id"].lower()]
            for r in (matches + [x for x in net_icons if x not in matches]):
                cb.addItem(QIcon(_iconlib().pixmap(r["id"], 24)),
                           "%s: %s" % (r["pack"], r["name"]), r["id"])
            idx = cb.findData(cur)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            combos[kind] = cb
            f.addRow(label, cb)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec_():
            self.icon_map = {k: cb.currentData() for k, cb in combos.items()}
            save_icon_map(self.icon_map)
            self.canvas._scene.update()
            self.status.setText(T("تم حفظ ربط الأيقونات ✓ | icon map saved"))

    # ---------- interchange formats ----------
    def export_yaml(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export YAML | تصدير YAML", "topology.yml", "YAML (*.yml *.yaml)")
        if not path:
            return
        self.write_yaml(path)
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def write_yaml(self, path):
        import yaml
        nodes = {}
        for name, dev in self.topo.devices.items():
            nd = {"kind": "zcode-" + dev.kind, "x": round(dev.x, 1), "y": round(dev.y, 1)}
            ports = {}
            for pname, p in dev.ports.items():
                pd = {}
                if getattr(p, "ip", ""):
                    pd["ip"] = p.ip
                    pd["mask"] = getattr(p, "mask", "")
                if getattr(p, "vlan", None) not in (None, 1):
                    pd["vlan"] = p.vlan
                if pd:
                    ports[pname] = pd
            if ports:
                nd["ports"] = ports
            if getattr(dev, "routes", None):
                nd["routes"] = [{"prefix": r[0], "mask": r[1], "next": r[2]} for r in dev.routes]
            nodes[name] = nd
        links = [{"endpoints": ["%s:%s" % (a, pa), "%s:%s" % (b, pb)]}
                 for a, pa, b, pb, _up in self.topo.links]
        doc = {"name": "zcode-netlab",
               "#": "containerlab-style interchange written by Z Code Net Lab (not a runnable clab file)",
               "topology": {"nodes": nodes, "links": links}}
        if self.custom_icons:
            doc["zcode-icons"] = dict(self.custom_icons)
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(doc, f, allow_unicode=True, sort_keys=False)

    def import_yaml(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import YAML | استورد YAML", "", "YAML (*.yml *.yaml)")
        if not path:
            return
        try:
            self.read_yaml(path)
            self.status.setText(T("تم الاستيراد ✓ | imported: ") + os.path.basename(path))
        except Exception as e:
            self.status.setText(T("فشل | failed: %s" % e))

    def read_yaml(self, path):
        import yaml
        with open(path, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
        topo_doc = doc.get("topology", doc)
        self.topo = Topology()
        self.custom_icons = dict(doc.get("zcode-icons", {}))
        for name, nd in topo_doc.get("nodes", {}).items():
            kind = str(nd.get("kind", "server"))
            kind = kind.replace("zcode-", "")
            if kind not in KIND_COLOR:
                kind = "server"
            self.topo.add(name, kind, float(nd.get("x", 0)), float(nd.get("y", 0)))
            dev = self.topo.devices[name]
            for pname, pd in (nd.get("ports") or {}).items():
                if pname in dev.ports:
                    dev.ports[pname].ip = pd.get("ip", "")
                    dev.ports[pname].mask = pd.get("mask", "")
                    if pd.get("vlan"):
                        dev.ports[pname].vlan = int(pd["vlan"])
            for r in nd.get("routes", []) or []:
                dev.routes.append((r.get("prefix", ""), r.get("mask", ""), r.get("next", ""), "S", 1))
        for lk in topo_doc.get("links", []) or []:
            eps = lk.get("endpoints", [])
            if len(eps) == 2:
                a, pa = str(eps[0]).split(":", 1)
                b, pb = str(eps[1]).split(":", 1)
                if a in self.topo.devices and b in self.topo.devices:
                    made = self.topo.connect(a, b)
                    if made and pa in self.topo.devices[a].ports and pb in self.topo.devices[b].ports:
                        # honor the file's exact ports
                        self.topo.links.remove(made)
                        self.topo.links.append((a, pa, b, pb, True))
        self._redraw_all()
        self._refresh_guide()

    def _offer_pktlib(self):
        """Say the import needs pktlib and offer to install it (row 71).

        Only after a real .pkt import failed: the offer is useless before there is a
        file to import, and a button that appears on every error is noise.
        """
        set_textT(self.status,
                  "استيراد .pkt تجريبي — ثبّت pktlib أولًا | experimental .pkt import: needs pktlib")
        self.pktlib_btn.setVisible(True)

    def _install_pktlib(self):
        """Open the real install dialog for pktlib, then say whether the import works."""
        from .installdialog import InstallDialog
        InstallDialog("pip install --user pktlib", self).exec_()
        try:
            import pktlib  # noqa: F401
        except ImportError:
            set_textT(self.status, "pktlib is still not importable | pktlib لا يزال غير قابل للاستيراد")
            return
        self.pktlib_btn.setVisible(False)
        set_textT(self.status, "pktlib works now - open the .pkt file again | pktlib شغال — افتح ملف .pkt تاني")

    def import_pkt(self):
        """Experimental .pkt import via the community pktlib (MIT). Honest scope:
        the .pkt format is proprietary/reverse-engineered; this is best-effort."""
        path, _ = QFileDialog.getOpenFileName(self, ".pkt | استيراد", "", "Packet Tracer (*.pkt *.pka)")
        if not path:
            return
        try:
            import pktlib  # optional, user-installed: pip install --user pktlib
        except ImportError:
            self._offer_pktlib()
            return
        try:
            topo = pktlib.load(path)
            self.topo = Topology()
            self.custom_icons = {}
            for dev in topo.devices:
                # pktlib gives the device's own kind ("Router", "PC", "Switch"); the model
                # number alone ("2911", "2960") says nothing about what the box is, which is
                # how a 2911 router used to land on the canvas as a server (row 111)
                kind = str(getattr(dev, "kind", "") or getattr(dev, "model", "server")).lower()
                kind = "router" if "router" in kind else ("switch" if "switch" in kind else
                       ("pc" if "pc" in kind or "laptop" in kind else "server"))
                self.topo.add(dev.name, kind, float(getattr(dev, "x", 0) or 0) / 2,
                              float(getattr(dev, "y", 0) or 0) / 2)
            for lk in getattr(topo, "links", []):
                a, b = lk[0], lk[1]
                if a in self.topo.devices and b in self.topo.devices:
                    self.topo.connect(a, b)
            self._redraw_all()
            self._refresh_guide()
            self.status.setText(T("تم الاستيراد (تجريبي) ✓ | imported (experimental): ") + os.path.basename(path))
        except Exception as e:
            self.status.setText(T(".pkt فشل | failed: %s" % e))

    # ---------- persistence ----------
    def save_topo(self):
        path, _ = QFileDialog.getSaveFileName(self, "save | حفظ", "topology.json", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"topology": self.topo.to_dict(), "icons": self.custom_icons}, f, indent=2)
        except OSError as e:
            self.status.setText(T("could not save to %s: %s | تعذّر الحفظ في %s: %s"
                                  % (path, e, path, e)))
            return
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def load_topo(self):
        path, _ = QFileDialog.getOpenFileName(self, "load | تحميل", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            self.status.setText(T("could not open %s: %s | تعذّر فتح %s: %s" % (path, e, path, e)))
            return
        if "topology" in data:  # 3.10.1+ format with icon assignments
            self.topo = Topology.from_dict(data["topology"])
            self.custom_icons = dict(data.get("icons", {}))
        else:  # older plain topology JSON
            self.topo = Topology.from_dict(data)
            self.custom_icons = {}
        self._redraw_all()
        self._refresh_guide()

    def _redraw_all(self):
        self.canvas._scene.clear()
        self._cli_docks = {}
        for i in reversed(range(self.cli_tabs_holder.count())):
            self.cli_tabs_holder.widget(i).setParent(None)
        for name, dev in self.topo.devices.items():
            it = DeviceItem(name, dev.kind, dev.x, dev.y)
            if name in self.custom_icons:
                it.icon_id = self.custom_icons[name]
            self.canvas._scene.addItem(it)
        self.rebuild_links()

    def load_demo(self):
        self.topo = demo_topology()
        self._redraw_all()
        self._refresh_guide()
        self.status.setText(T("ديمو جاهزة — دبل-كليك على أي جهاز يفتح الCLI | demo ready, double-click a device"))


def demo_topology():
    t = Topology()
    t.add("PC1", "pc", -300, 100)
    t.add("R1", "router", -80, 0)
    t.add("R2", "router", 160, 0)
    t.add("SW1", "switch", 300, 120)
    t.add("PC2", "pc", 420, 100)
    t.connect("PC1", "R1"); t.connect("R1", "R2"); t.connect("R2", "SW1"); t.connect("SW1", "PC2")
    t.devices["PC1"].ports["eth0"].ip, t.devices["PC1"].ports["eth0"].mask = "192.168.1.10", "255.255.255.0"
    t.devices["PC1"].routes = [("0.0.0.0", "0.0.0.0", "192.168.1.1", "S", 1)]
    t.devices["R1"].ports["Gi0/0"].ip, t.devices["R1"].ports["Gi0/0"].mask = "192.168.1.1", "255.255.255.0"
    t.devices["R1"].ports["Gi0/1"].ip, t.devices["R1"].ports["Gi0/1"].mask = "10.0.0.1", "255.255.255.252"
    t.devices["R2"].ports["Gi0/0"].ip, t.devices["R2"].ports["Gi0/0"].mask = "10.0.0.2", "255.255.255.252"
    t.devices["R2"].ports["Gi0/1"].ip, t.devices["R2"].ports["Gi0/1"].mask = "172.16.0.1", "255.255.255.0"
    t.devices["SW1"].ports["Fa0/1"].vlan = 1
    t.devices["PC2"].ports["eth0"].ip, t.devices["PC2"].ports["eth0"].mask = "172.16.0.10", "255.255.255.0"
    t.devices["PC2"].routes = [("0.0.0.0", "0.0.0.0", "172.16.0.1", "S", 1)]
    t.devices["R1"].routes = [("172.16.0.0", "255.255.255.0", "10.0.0.2", "S", 1)]
    t.devices["R2"].routes = [("192.168.1.0", "255.255.255.0", "10.0.0.1", "S", 1)]
    return t



class IconPickerDialog(QDialog):
    """Grid picker over every bundled/imported icon pack."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("اختر أيقونةً | pick an icon"))
        self.chosen = None
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("بحث | search...")
        self.search.textChanged.connect(self._refresh)
        top.addWidget(self.search, 1)
        self.cat = QComboBox()
        self.cat.addItem("all")
        self.cat.addItems(_iconlib().categories())
        self.cat.currentTextChanged.connect(self._refresh)
        top.addWidget(self.cat)
        lay.addLayout(top)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setIconSize(self.grid.iconSize().__class__(44, 44))
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.itemDoubleClicked.connect(self._take)
        lay.addWidget(self.grid, 1)
        lic = QLabel(T(_iconlib().licenses_text()))
        lic.setObjectName("licenses")  # legal attribution: licence ids stay verbatim
        lic.setWordWrap(True)
        lic.setStyleSheet("color:%s;font-size:9px;" % ui()["dim"])
        lay.addWidget(lic)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._refresh()
        self.resize(520, 420)

    def _refresh(self, *_a):
        self.grid.clear()
        for rec in _iconlib().search(self.search.text(), self.cat.currentText())[:150]:
            it = QListWidgetItem(QIcon(_iconlib().pixmap(rec["id"], 44)), rec["name"])
            it.setData(Qt.UserRole, rec["id"])
            it.setToolTip(rec["id"] + " — " + rec["license"])
            self.grid.addItem(it)

    def _take(self, item):
        self.chosen = item.data(Qt.UserRole)
        self.accept()

    def _ok(self):
        it = self.grid.currentItem()
        if it:
            self.chosen = it.data(Qt.UserRole)
        self.accept()
