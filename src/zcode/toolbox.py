"""Toolbox tab: time tools, URL encoder, YAML/JSON/TOML converter, schema validator.

Everything here is pure stdlib (+ PyYAML, already a dependency of the app via
other panels, and optional `toml`/`tomli`/`tomllib` for TOML parsing).
"""
import json
import time
import datetime
from urllib.parse import quote, unquote, urlsplit, urlunsplit, parse_qsl, urlencode
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QLineEdit,
    QPushButton, QPlainTextEdit, QComboBox, QSpinBox, QTableWidget,
    QTableWidgetItem, QSplitter, QFileDialog,
)
from .i18n import T
from .panels import OutputBox
from . import icons

try:
    import yaml
except ImportError:
    yaml = None

# TOML: prefer stdlib (3.11+), then tomli, then the `toml` package.
_toml_loads = None
_toml_dumps = None
try:
    import tomllib as _tomllib
    _toml_loads = lambda s: _tomllib.loads(s)
except ImportError:
    try:
        import tomli as _tomli
        _toml_loads = _tomli.loads
    except ImportError:
        try:
            import toml as _tomlmod
            _toml_loads = _tomlmod.loads
            _toml_dumps = _tomlmod.dumps
        except ImportError:
            pass


def _mini_toml_dumps(obj, prefix=""):
    """Small TOML writer fallback covering dicts, lists, str/int/float/bool."""
    lines = []
    scalars = {k: v for k, v in obj.items() if not isinstance(v, dict)}
    tables = {k: v for k, v in obj.items() if isinstance(v, dict)}
    for k, v in scalars.items():
        if isinstance(v, bool):
            lines.append("%s = %s" % (k, "true" if v else "false"))
        elif isinstance(v, (int, float)):
            lines.append("%s = %s" % (k, v))
        elif isinstance(v, list):
            lines.append("%s = %s" % (k, json.dumps(v)))
        else:
            lines.append('%s = %s' % (k, json.dumps(str(v))))
    for k, v in tables.items():
        section = ("%s.%s" % (prefix, k)).lstrip(".")
        lines.append("")
        lines.append("[%s]" % section)
        lines.extend(_mini_toml_dumps(v, section))
    return lines


def toml_dumps(obj):
    if _toml_dumps:
        return _toml_dumps(obj)
    return "\n".join(_mini_toml_dumps(obj)).strip() + "\n"


# ---------------------------------------------------------------- cron ----
def cron_next(expr, count=5, base=None):
    """Compute next run times for a 5-field cron expression. Returns
    list[datetime] or raises ValueError."""
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError("cron needs 5 fields (min hour day month weekday)")
    ranges = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]

    def parse(field, lo, hi):
        vals = set()
        for part in field.split(","):
            step = 1
            if "/" in part:
                part, st = part.split("/", 1)
                step = max(1, int(st))
            if part == "*":
                a, b = lo, hi
            elif "-" in part:
                a, b = part.split("-", 1)
                a, b = int(a), int(b)
            else:
                a = b = int(part)
            if a < lo or b > hi:
                raise ValueError("value out of range in '%s'" % field)
            vals.update(range(a, b + 1, step))
        if hi == 6 and 0 in vals and 7 in vals:
            vals.discard(7)  # both 0 and 7 mean Sunday
        return vals

    mins, hours, days, months, wdays = (parse(f, *r) for f, r in zip(fields, ranges))
    base = base or datetime.datetime.now()
    cur = base.replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)
    out = []
    for _ in range(400000):
        if len(out) >= count:
            break
        if (cur.minute in mins and cur.hour in hours and cur.day in days
                and cur.month in months and (cur.weekday() + 1) % 7 in wdays):
            out.append(cur)
        cur += datetime.timedelta(minutes=1)
    if not out:
        raise ValueError("no run found within 400000 minutes")
    return out


class TimePage(QWidget):
    """Epoch <-> datetime, timezone converter, cron next runs."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        # epoch
        row = QHBoxLayout()
        row.addWidget(QLabel("epoch | إيبوخ:"))
        self.epoch = QLineEdit(str(int(time.time())))
        row.addWidget(self.epoch, 1)
        b = QPushButton("now | الآن")
        b.clicked.connect(lambda: self.epoch.setText(str(int(time.time()))))
        row.addWidget(b)
        b2 = QPushButton("to date | إلى تاريخ")
        b2.clicked.connect(self.to_date)
        row.addWidget(b2)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("date (YYYY-MM-DD HH:MM) | التاريخ:"))
        self.date = QLineEdit(datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
        row.addWidget(self.date, 1)
        b3 = QPushButton("to epoch | إلى Epoch")
        b3.clicked.connect(self.to_epoch)
        row.addWidget(b3)
        lay.addLayout(row)
        # timezone converter
        row = QHBoxLayout()
        row.addWidget(QLabel("convert | تحويل:"))
        self.tz_from = QComboBox()
        self.tz_to = QComboBox()
        zones = ["UTC", "Africa/Cairo", "Europe/London", "Europe/Berlin",
                 "America/New_York", "America/Los_Angeles", "Asia/Dubai",
                 "Asia/Kolkata", "Asia/Tokyo", "Australia/Sydney"]
        self.tz_from.addItems(zones)
        self.tz_to.addItems(zones)
        self.tz_from.setCurrentText("Africa/Cairo")
        self.tz_to.setCurrentText("UTC")
        row.addWidget(self.tz_from)
        row.addWidget(QLabel("->"))
        row.addWidget(self.tz_to)
        b4 = QPushButton("Convert | تحويل")
        b4.clicked.connect(self.tz_convert)
        row.addWidget(b4)
        row.addStretch(1)
        lay.addLayout(row)
        # cron
        row = QHBoxLayout()
        row.addWidget(QLabel("cron | كرون:"))
        self.cron = QLineEdit("*/15 9-17 * * 1-5")
        row.addWidget(self.cron, 1)
        self.cron_n = QSpinBox()
        self.cron_n.setRange(1, 50)
        self.cron_n.setValue(5)
        row.addWidget(self.cron_n)
        b5 = QPushButton("Next runs | المواعيد القادمة")
        b5.clicked.connect(self.cron_runs)
        row.addWidget(b5)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        self.tz_convert()

    def to_date(self):
        try:
            ts = int(self.epoch.text().strip())
            dt = datetime.datetime.fromtimestamp(ts)
            utc = datetime.datetime.utcfromtimestamp(ts)
            self.date.setText(dt.strftime("%Y-%m-%d %H:%M:%S"))
            self.out.setPlainText("local: %s\nutc:   %s" % (dt, utc))
        except Exception as e:
            self.out.setPlainText("error: %s" % e)

    def to_epoch(self):
        try:
            dt = datetime.datetime.strptime(self.date.text().strip(),
                                            "%Y-%m-%d %H:%M")
            self.epoch.setText(str(int(dt.timestamp())))
            self.out.setPlainText("epoch: %d" % int(dt.timestamp()))
        except Exception as e:
            self.out.setPlainText("error: %s" % e)

    def tz_convert(self):
        try:
            from zoneinfo import ZoneInfo
            dt = datetime.datetime.strptime(self.date.text().strip(),
                                            "%Y-%m-%d %H:%M")
            src = dt.replace(tzinfo=ZoneInfo(self.tz_from.currentText()))
            dst = src.astimezone(ZoneInfo(self.tz_to.currentText()))
            self.out.setPlainText("%s %s\n= %s %s" % (
                src.strftime("%Y-%m-%d %H:%M"), self.tz_from.currentText(),
                dst.strftime("%Y-%m-%d %H:%M"), self.tz_to.currentText()))
        except Exception as e:
            self.out.setPlainText("error: %s" % e)

    def cron_runs(self):
        try:
            runs = cron_next(self.cron.text().strip(), self.cron_n.value())
            self.out.setPlainText("\n".join(r.strftime("%Y-%m-%d %H:%M (%a)")
                                            for r in runs))
        except Exception as e:
            self.out.setPlainText("error: %s" % e)


class UrlPage(QWidget):
    """URL encode/decode and query-string work."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        for label, fn in ((T("encode | ترميز"), self.do_enc), (T("decode | فك الترميز"), self.do_dec),
                          (T("split | تقسيم"), self.do_split), (T("join | دمج"), self.do_join)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.src = QPlainTextEdit()
        self.src.setPlaceholderText(
            "input: a URL or text, or key=value lines for join | المدخل: رابط أو نص، أو أسطر key=value للدمج")
        self.dst = OutputBox()
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.src)
        sp.addWidget(self.dst)
        sp.setSizes([220, 220])
        lay.addWidget(sp, 1)

    def do_enc(self):
        self.dst.setPlainText(quote(self.src.toPlainText(), safe=""))

    def do_dec(self):
        self.dst.setPlainText(unquote(self.src.toPlainText()))

    def do_split(self):
        try:
            u = urlsplit(self.src.toPlainText().strip())
            lines = ["scheme:   %s" % u.scheme, "host:     %s" % u.hostname,
                     "port:     %s" % (u.port or ""), "path:     %s" % u.path,
                     "fragment: %s" % u.fragment, "", "query:"]
            for k, v in parse_qsl(u.query, keep_blank_values=True):
                lines.append("  %s = %s" % (k, v))
            self.dst.setPlainText("\n".join(lines))
        except Exception as e:
            self.dst.setPlainText("error: %s" % e)

    def do_join(self):
        pairs = []
        for line in self.src.toPlainText().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                pairs.append((k.strip(), v.strip()))
        self.dst.setPlainText("?" + urlencode(pairs) if pairs else "")


class ConvertPage(QWidget):
    """YAML / JSON / TOML conversion."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel(T("from: | من:")))
        self.frm = QComboBox()
        self.frm.addItems(["auto", "JSON", "YAML", "TOML"])
        row.addWidget(self.frm)
        row.addWidget(QLabel("to:"))
        self.to = QComboBox()
        self.to.addItems(["JSON", "YAML", "TOML"])
        row.addWidget(self.to)
        b = QPushButton("Convert | تحويل")
        b.clicked.connect(self.convert)
        row.addWidget(b)
        note = ""
        if yaml is None:
            note += " (PyYAML missing: YAML disabled) | (PyYAML غير مثبّت: YAML معطّل)"
        if _toml_loads is None:
            note += " (install python3-toml for TOML reading) | (ثبّت python3-toml لقراءة TOML)"
        if note:
            row.addWidget(QLabel(note))
        row.addStretch(1)
        lay.addLayout(row)
        self.src = QPlainTextEdit()
        self.src.setPlaceholderText("paste JSON, YAML or TOML | الصق JSON أو YAML أو TOML")
        self.dst = OutputBox()
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.src)
        sp.addWidget(self.dst)
        sp.setSizes([240, 240])
        lay.addWidget(sp, 1)

    def _load(self, text):
        fmt = self.frm.currentText()
        if fmt == "JSON" or (fmt == "auto" and text.lstrip()[:1] in "[{"):
            return json.loads(text)
        if fmt == "TOML":
            if _toml_loads is None:
                raise RuntimeError("no TOML reader available (install python3-toml)")
            return _toml_loads(text)
        if fmt == "YAML":
            if yaml is None:
                raise RuntimeError("PyYAML not installed")
            return yaml.safe_load(text)
        # auto: try json, yaml, toml
        for loader in (json.loads,
                       yaml.safe_load if yaml else None,
                       _toml_loads):
            if loader is None:
                continue
            try:
                return loader(text)
            except Exception:
                pass
        raise ValueError("could not parse input as JSON, YAML or TOML")

    def convert(self):
        try:
            obj = self._load(self.src.toPlainText())
            tgt = self.to.currentText()
            if tgt == "JSON":
                out = json.dumps(obj, indent=2, ensure_ascii=False)
            elif tgt == "YAML":
                if yaml is None:
                    raise RuntimeError("PyYAML not installed")
                out = yaml.safe_dump(obj, allow_unicode=True, sort_keys=False)
            else:
                out = toml_dumps(obj)
            self.dst.setPlainText(out)
        except Exception as e:
            self.dst.setPlainText("error: %s" % e)


class ValidatePage(QWidget):
    """Validate JSON against a JSON Schema (jsonschema if present, else a
    small built-in subset), and YAML syntax checks."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        b = QPushButton("Validate JSON vs schema | تحقق")
        b.clicked.connect(self.validate)
        row.addWidget(b)
        b2 = QPushButton("YAML syntax check | فحص صيغة YAML")
        b2.clicked.connect(self.yaml_check)
        row.addWidget(b2)
        # Row 309: ask whether jsonschema is installed without importing it.
        # The import pulls in rfc3987_syntax and costs 2.16s, and it used to be
        # paid while the window was being built for a page nobody had opened.
        # find_spec answers the same question from the path without executing
        # the module; the real import happens in validate(), on use.
        try:
            import importlib.util as _ilu
            self._js = _ilu.find_spec("jsonschema") is not None
        except Exception:
            self._js = False
            row.addWidget(QLabel("(jsonschema missing: using built-in subset) | (jsonschema غير مثبّت: يُستخدم المدقق المدمج)"))
        row.addStretch(1)
        lay.addLayout(row)
        self.doc = QPlainTextEdit()
        self.doc.setPlaceholderText("document (JSON) | مستند (JSON)")
        self.schema = QPlainTextEdit()
        self.schema.setPlaceholderText('schema (JSON), e.g. '
            '{"type":"object","required":["name"],"properties":{"name":{"type":"string"}}}')
        self.out = OutputBox()
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.doc)
        sp.addWidget(self.schema)
        sp.addWidget(self.out)
        sp.setSizes([180, 180, 120])
        lay.addWidget(sp, 1)

    @staticmethod
    def _mini_check(doc, schema, path="$"):
        """Minimal JSON-Schema subset: type, required, properties, items, enum."""
        errs = []
        t = schema.get("type")
        types = {"object": dict, "array": list, "string": str,
                 "integer": int, "number": (int, float), "boolean": bool}
        if t in types and not isinstance(doc, types[t]) or \
                (t == "integer" and isinstance(doc, bool)):
            errs.append("%s: expected %s" % (path, t))
            return errs
        if "enum" in schema and doc not in schema["enum"]:
            errs.append("%s: not in enum" % path)
        if isinstance(doc, dict):
            for req in schema.get("required", []):
                if req not in doc:
                    errs.append("%s: missing required '%s'" % (path, req))
            for k, sub in schema.get("properties", {}).items():
                if k in doc:
                    errs += ValidatePage._mini_check(doc[k], sub, path + "." + k)
        if isinstance(doc, list) and "items" in schema:
            for i, item in enumerate(doc):
                errs += ValidatePage._mini_check(item, schema["items"], "%s[%d]" % (path, i))
        return errs

    def validate(self):
        try:
            doc = json.loads(self.doc.toPlainText())
            schema = json.loads(self.schema.toPlainText())
        except Exception as e:
            self.out.setPlainText("error: invalid JSON: %s" % e)
            return
        if self._js:
            import jsonschema
            errs = ["%s: %s" % (e.json_path, e.message)
                    for e in jsonschema.Draft7Validator(schema).iter_errors(doc)]
        else:
            errs = self._mini_check(doc, schema)
        self.out.setPlainText("valid" if not errs else "\n".join(errs))

    def yaml_check(self):
        if yaml is None:
            self.out.setPlainText("PyYAML not installed")
            return
        try:
            yaml.safe_load(self.doc.toPlainText())
            self.out.setPlainText("YAML parses OK")
        except Exception as e:
            self.out.setPlainText("YAML error: %s" % e)


class ToolboxPanel(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.time_page = TimePage()
        self.url_page = UrlPage()
        self.convert_page = ConvertPage()
        self.validate_page = ValidatePage()
        self.tabs.addTab(self.time_page, icons.icon("clock"), "Time | وقت")
        self.tabs.addTab(self.url_page, icons.icon("link"), "URL")
        self.tabs.addTab(self.convert_page, icons.icon("flow"),
                         T("Convert | تحويل"))
        self.tabs.addTab(self.validate_page, icons.icon("checklist"),
                         T("Validate | تحقق"))
        lay.addWidget(self.tabs)
