"""Visual Dockerfile builder (13) and docker-compose builder (30)."""
import os
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QPlainTextEdit, QComboBox,
                             QTableWidget, QTableWidgetItem, QFileDialog, QHeaderView,
                             QSpinBox, QCheckBox)
from PyQt5.QtCore import Qt
from . import theme
from .i18n import T

PORT_ERR = "port 1-65535 | المنفذ من 1 إلى 65535"


class PortEdit(QLineEdit):
    """Port field: selects its contents on focus, so typing replaces the default."""

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.selectAll()

BASE_IMAGES = [
    # (name, approx compressed MB)
    ("alpine:3.20", 8), ("python:3.12-slim", 45), ("python:3.12-alpine", 19),
    ("node:20-alpine", 42), ("node:20-slim", 75), ("golang:1.22-alpine", 90),
    ("nginx:alpine", 16), ("postgres:16-alpine", 89), ("redis:7-alpine", 12),
    ("ubuntu:24.04", 29), ("debian:bookworm-slim", 29),
]


class DockerBuilders(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        tabs.addTab(self._dockerfile(), "Dockerfile")
        tabs.addTab(self._compose(), "Compose")

    # ---------- Dockerfile ----------
    def _dockerfile(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        row.addWidget(QLabel("base | الصورة الأساسية"))
        self.base = QComboBox()
        for name, mb in BASE_IMAGES:
            self.base.addItem(f"{name}  (~{mb}MB)", (name, mb))
        row.addWidget(self.base, 1)
        row.addWidget(QLabel("port | المنفذ:"))
        self.port = PortEdit("8000")
        self.port.setMaximumWidth(80)
        row.addWidget(self.port)
        lay.addLayout(row)
        self.port_err = QLabel("")
        self.port_err.setVisible(False)
        self.port_err.setWordWrap(True)
        self.port_err.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.port_err.setStyleSheet(
            "color:%s;" % ("#e06c75" if theme.is_dark(theme.current()) else "#b3261e"))
        lay.addWidget(self.port_err)
        self.port.textChanged.connect(self._check_port)
        self.pkgs = QLineEdit()
        self.pkgs.setPlaceholderText(T("apt/apk packages, space separated | حزم النظام، مفصولة بمسافات"))
        lay.addWidget(self.pkgs)
        self.pip = QLineEdit()
        self.pip.setPlaceholderText(T("حزم pip (اختياري) | pip packages"))
        lay.addWidget(self.pip)
        self.cmd = QLineEdit('["python", "app.py"]')
        self.cmd.setPlaceholderText(T('e.g. ["python", "app.py"] | مثال: ["python", "app.py"]'))
        lay.addWidget(self.cmd)
        gen = QPushButton("توليد | generate")
        gen.setObjectName("accent")
        gen.clicked.connect(self._gen_dockerfile)
        lay.addWidget(gen)
        self.df_out = QPlainTextEdit()
        self.df_out.setReadOnly(True)
        lay.addWidget(self.df_out, 1)
        self.df_size = QLabel("")
        lay.addWidget(self.df_size)
        row2 = QHBoxLayout()
        saveb = QPushButton("حفظ في المشروع | save to project")
        saveb.clicked.connect(lambda: self._save(self.df_out.toPlainText(), "Dockerfile"))
        row2.addWidget(saveb)
        lay.addLayout(row2)
        self._df_path = None
        return w

    def _port_ok(self):
        """Empty is fine (no EXPOSE line); anything else must be a real port."""
        txt = self.port.text().strip()
        if not txt:
            return True
        try:
            num = int(txt)
        except ValueError:
            return False
        return 1 <= num <= 65535

    def _check_port(self):
        ok = self._port_ok()
        if ok:
            self.port_err.setText("")
            self.port_err.setVisible(False)
        else:
            self.port_err.setText(T(PORT_ERR))
            self.port_err.setVisible(True)
        return ok

    def _gen_dockerfile(self):
        if not self._check_port():
            return
        name, mb = self.base.currentData()
        apk = "alpine" in name
        lines = [f"FROM {name}", "WORKDIR /app"]
        pkgs = self.pkgs.text().strip()
        if pkgs:
            if apk:
                lines.append(f"RUN apk add --no-cache {pkgs}")
            else:
                lines.append(f"RUN apt-get update && apt-get install -y --no-install-recommends {pkgs} && rm -rf /var/lib/apt/lists/*")
        pip = self.pip.text().strip()
        if pip:
            lines.append(f"RUN pip install --no-cache-dir {pip}")
        lines.append("COPY . .")
        if self.port.text().strip():
            lines.append(f"EXPOSE {self.port.text().strip()}")
        cmd = self.cmd.text().strip() or '["python", "app.py"]'
        lines.append("CMD " + cmd)
        self.df_out.setPlainText("\n".join(lines) + "\n")
        est = mb + (len(pkgs.split()) * 8 if pkgs else 0) + (len(pip.split()) * 6 if pip else 0) + 5
        self.df_size.setText(T("approx size: ~%s MB (estimate) | الحجم التقريبي: ~%s MB (تقدير)" % (est, est)))

    def _save(self, text, fname):
        if not text.strip():
            return
        path, _ = QFileDialog.getSaveFileName(self, T("save | حفظ"), fname)
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            from .savefeedback import saved
            saved(self, path, status=self.df_size)

    # ---------- Compose ----------
    def _compose(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.svc_name = QLineEdit(); self.svc_name.setPlaceholderText(T("الاسم | name"))
        self.svc_image = QComboBox(); self.svc_image.setEditable(True)
        for name, _mb in BASE_IMAGES:
            self.svc_image.addItem(name)
        self.svc_ports = QLineEdit(); self.svc_ports.setPlaceholderText("8000:8000")
        self.svc_env = QLineEdit(); self.svc_env.setPlaceholderText(T("NAME=value,NAME2=value2 | الاسم=القيمة"))
        addb = QPushButton("+ خدمة | add service")
        addb.setObjectName("accent")
        addb.clicked.connect(self._add_svc)
        for x in (self.svc_name, self.svc_image, self.svc_ports, self.svc_env, addb):
            row.addWidget(x)
        lay.addLayout(row)
        self.compose_out = QPlainTextEdit()
        self.compose_out.setReadOnly(True)
        lay.addWidget(self.compose_out, 1)
        saveb = QPushButton("حفظ docker-compose.yml | save")
        saveb.clicked.connect(lambda: self._save(self.compose_out.toPlainText(), "docker-compose.yml"))
        lay.addWidget(saveb)
        self._services = []
        return w

    def _add_svc(self):
        name = self.svc_name.text().strip()
        if not name:
            return
        svc = {"name": name, "image": self.svc_image.currentText().strip(),
               "ports": self.svc_ports.text().strip(), "env": self.svc_env.text().strip()}
        self._services.append(svc)
        self._render_compose()

    def _render_compose(self):
        # Compose v2 ignores the top-level version key and warns about it, so the
        # generated file no longer carries one.
        lines = ["services:"]
        for s in self._services:
            lines.append(f"  {s['name']}:")
            lines.append(f"    image: {s['image']}")
            if s["ports"]:
                lines.append("    ports:")
                lines.append(f'      - "{s["ports"]}"')
            if s["env"]:
                lines.append("    environment:")
                for kv in s["env"].split(","):
                    kv = kv.strip()
                    if "=" in kv:
                        k, v = kv.split("=", 1)
                        lines.append(f"      - {k.strip()}={v.strip()}")
            lines.append("    restart: unless-stopped")
        self.compose_out.setPlainText("\n".join(lines) + "\n")
