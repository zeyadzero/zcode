"""Icon Packs: indexed SVG icon library for Z Draw and Net Lab.
Bundled packs ship in assets/icons/ (licenses: k8s Apache-2.0, devicon MIT,
simple-icons CC0 - see PACK_LICENSES). Official vendor packs (AWS/Azure/GCP)
are NOT bundled (their terms allow diagram use, not redistribution): the user
imports a downloaded pack folder/zip himself via import_pack()."""
import base64
import os
import shutil
import zipfile
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtGui import QPixmap, QPainter
from PyQt5.QtCore import Qt, QSize

PACK_LICENSES = {
    "net": ("ecceman/affinity network symbols (Cisco-style, blue)", "Unlicense (public domain)"),
    "k8s": ("Kubernetes community icons", "Apache-2.0"),
    "devops": ("devicon (konpa)", "MIT"),
    "brands": ("simple-icons", "CC0-1.0"),
}
USER_PACKS_DIR = os.path.expanduser("~/.local/share/z-code/iconpacks")


def _builtin_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "..", "..", "assets", "icons"),
                 os.path.join(here, "..", "assets", "icons"),
                 "/opt/z-code/assets/icons"):
        c = os.path.abspath(cand)
        if os.path.isdir(c):
            return c
    return None


def dest_dir(path):
    """The user pack folder an import path lands in. None when the path can't be imported."""
    if not os.path.exists(path):
        return None
    name = os.path.splitext(os.path.basename(path.rstrip("/")))[0]
    return os.path.join(USER_PACKS_DIR, name)


class IconLib:
    def __init__(self):
        self.icons = []  # dicts: id, name, cat, path, license, pack
        self._pix = {}
        self._load_dir(_builtin_dir(), bundled=True)
        self._load_dir(USER_PACKS_DIR, bundled=False)

    def _load_dir(self, root, bundled):
        if not root or not os.path.isdir(root):
            return
        for pack in sorted(os.listdir(root)):
            pdir = os.path.join(root, pack)
            if not os.path.isdir(pdir):
                continue
            for fn in sorted(os.listdir(pdir)):
                if not fn.lower().endswith(".svg"):
                    continue
                name = os.path.splitext(fn)[0].replace("-", " ").replace("_", " ")
                lic = PACK_LICENSES.get(pack, (pack, "user-imported"))[1] if bundled else "user-imported"
                self.icons.append({"id": "%s/%s" % (pack, fn), "name": name,
                                   "cat": pack, "path": os.path.join(pdir, fn),
                                   "license": lic, "pack": pack})

    def categories(self):
        return sorted({i["cat"] for i in self.icons})

    def search(self, query="", cat=None):
        q = query.strip().lower()
        out = []
        for i in self.icons:
            if cat and cat != "all" and i["cat"] != cat:
                continue
            if q and q not in i["name"].lower() and q not in i["id"].lower():
                continue
            out.append(i)
        return out

    def pixmap(self, icon_id, size=48):
        key = (icon_id, size)
        if key in self._pix:
            return self._pix[key]
        rec = next((i for i in self.icons if i["id"] == icon_id), None)
        if not rec:
            return QPixmap()
        r = QSvgRenderer(rec["path"])
        if not r.isValid():
            return QPixmap()
        pm = QPixmap(QSize(size, size))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p)
        p.end()
        self._pix[key] = pm
        return pm

    def svg_base64(self, icon_id):
        rec = next((i for i in self.icons if i["id"] == icon_id), None)
        if not rec:
            return ""
        try:
            with open(rec["path"], "rb") as f:
                return base64.b64encode(f.read()).decode()
        except OSError:
            return ""

    def import_pack(self, path):
        """Import a folder or zip of SVGs into the user packs dir. Returns (count, msg)."""
        if not os.path.exists(path):
            return 0, "not found | غير موجود"
        name = os.path.splitext(os.path.basename(path.rstrip("/")))[0]
        dest = dest_dir(path)
        os.makedirs(dest, exist_ok=True)
        count = 0
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                for member in z.namelist():
                    if member.lower().endswith(".svg") and not member.startswith("__MACOSX"):
                        data = z.read(member)
                        out = os.path.join(dest, os.path.basename(member))
                        with open(out, "wb") as f:
                            f.write(data)
                        count += 1
        elif os.path.isdir(path):
            for dirpath, _d, files in os.walk(path):
                for fn in files:
                    if fn.lower().endswith(".svg"):
                        shutil.copy2(os.path.join(dirpath, fn), os.path.join(dest, fn))
                        count += 1
        else:
            return 0, "يلزم مجلد أو zip | need a folder or zip"
        before = len(self.icons)
        self._load_dir(USER_PACKS_DIR, bundled=False)
        # dedupe by id
        seen, uniq = set(), []
        for i in self.icons:
            if i["id"] in seen and i["path"].startswith(USER_PACKS_DIR):
                continue
            seen.add(i["id"])
            uniq.append(i)
        self.icons = uniq
        return count, "تمت إضافة %d أيقونة من %s | imported" % (count, name)

    def licenses_text(self):
        lines = []
        for pack, (title, lic) in PACK_LICENSES.items():
            if any(i["cat"] == pack for i in self.icons):
                lines.append("%s: %s (%s)" % (pack, title, lic))
        en = list(lines)
        # legal attributions stay verbatim in both languages; the Arabic side
        # gets an Arabic header/footer so pick() can tell the two sides apart
        ar = ["التراخيص:"] + list(lines)
        en.append("AWS/Azure/GCP official packs: import only (vendor terms)")
        ar.append("حزم AWS/Azure/GCP الرسمية: استيراد فقط (شروط المزوّد نفسه)")
        if any(i["license"] == "user-imported" for i in self.icons):
            en.append("user packs: imported by the user; the pack's own license applies")
            ar.append("حزم المستخدم: المستخدم هو من استوردها؛ وتُطبَّق رخصة كل حزمة.")
        return "\n".join(en) + " | " + "\n".join(ar)
