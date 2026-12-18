"""Read a PDF as code: the file's own objects, page by page, with a best-effort
text layer. Pure Python (re + zlib), nothing to install.

  parse_pdf(path)        -> PdfDoc(objects, pages, info, version)
  PdfDoc.object_text(n)  -> the object's source as written in the file
  PdfDoc.page_text(n)    -> the strings drawn on that page, in order

This reads the file's syntax, not a rendering, and it is honest about the limit:
text drawn with a subset font and a custom encoding may come out unreadable - the
bytes are there, the mapping lives in the font program, and this reader does not
decode font programs.
"""
import re
import zlib

_OBJ = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)
_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.S)
_TEXT_STR = re.compile(rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]+>")
_OP = re.compile(
    rb"/([A-Za-z0-9#]+)\s+([\d.]+)\s+Tf"
    rb"|([-\d.]+)\s+([-\d.]+)\s+(?:Td|TD)"
    rb"|(T\*)"
    rb"|(\[(?:\\.|[^\]])*\]\s*TJ)"
    rb"|<([0-9A-Fa-f\s]+)>\s*Tj"
    rb"|(\((?:\\.|[^\\()])*\)\s*Tj)", re.S)

_SHOW = re.compile(rb"\[(.*?)\]\s*TJ|\((?:\\.|[^\\()])*\)\s*Tj|<([0-9A-Fa-f\s]+)>\s*Tj", re.S)


def _unescape(raw):
    out = bytearray()
    i = 0
    while i < len(raw):
        c = raw[i:i + 1]
        if c == b"\\" and i + 1 < len(raw):
            n = raw[i + 1:i + 2]
            table = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b",
                     b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}
            if n in table:
                out += table[n]; i += 2; continue
            if n.isdigit():
                m = re.match(rb"[0-7]{1,3}", raw[i + 1:i + 4])
                out.append(int(m.group(0), 8) & 0xFF); i += 1 + len(m.group(0)); continue
            out += n; i += 2; continue
        out += c; i += 1
    return bytes(out)


def _decode_stream(dict_text, body):
    if b"FlateDecode" in dict_text:
        try:
            return zlib.decompress(body)
        except Exception:
            try:
                return zlib.decompressobj().decompress(body)
            except Exception:
                return b""
    return body


class PdfObject(object):
    def __init__(self, num, gen, dict_text, stream):
        self.num, self.gen = num, gen
        self.dict_text = dict_text
        self.stream = stream

    @property
    def is_page(self):
        return re.search(rb"/Type\s*/Page\b", self.dict_text) is not None

    @property
    def kind(self):
        for tag in (b"/Page", b"/Pages", b"/Font", b"/Catalog", b"/XObject",
                    b"/Image", b"/FontDescriptor", b"/Outlines"):
            if re.search(tag + rb"\b", self.dict_text):
                return tag.decode("latin-1").lstrip("/")
        return "object"


class PdfDoc(object):
    def __init__(self, path, raw):
        self.path = path
        self.raw = raw
        m = re.search(rb"%PDF-(\d\.\d)", raw[:1024])
        self.version = m.group(1).decode() if m else "?"
        self.objects = []
        for num, gen, body in _OBJ.findall(raw):
            sm = _STREAM.search(body)
            stream = _decode_stream(body, sm.group(1)) if sm else b""
            dict_text = body.split(b"stream", 1)[0]
            self.objects.append(PdfObject(int(num), int(gen), dict_text.strip(), stream))
        self.pages = [o for o in self.objects if o.is_page]
        self.info = self._info()
        self.font_cmaps = self._font_cmaps()
        self.cmap = {}
        for m in self.font_cmaps.values():
            for k, v in m.items():
                self.cmap.setdefault(k, v)

    def _font_cmaps(self):
        """{font object number: {code: character}} from each font's own ToUnicode CMap.
        Kept per font: two subset fonts reuse the same codes for different letters."""
        table = {}
        for o in self.objects:
            if b"beginbfchar" not in o.stream and b"beginbfrange" not in o.stream:
                continue
            owner = None
            for f in self.objects:
                if re.search(rb"/ToUnicode\s+%d\s+0\s+R" % o.num, f.dict_text):
                    owner = f.num
                    break
            if owner is None:
                continue
            body = o.stream
            cmap = table.setdefault(owner, {})
            for block in re.findall(rb"beginbfchar(.*?)endbfchar", body, re.S):
                for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                    try:
                        cmap[int(src, 16)] = _utf16(dst)
                    except Exception:
                        pass
            for block in re.findall(rb"beginbfrange(.*?)endbfrange", body, re.S):
                # the array form: <lo> <hi> [<d0> <d1> ...] - one destination per code
                for lo, hi, arr in re.findall(
                        rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", block, re.S):
                    try:
                        start = int(lo, 16)
                        for i, dst in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", arr)):
                            cmap[start + i] = _utf16(dst)
                    except Exception:
                        pass
                block = re.sub(rb"<[0-9A-Fa-f]+>\s*<[0-9A-Fa-f]+>\s*\[.*?\]", b"", block, flags=re.S)
                for lo, hi, dst in re.findall(
                        rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                    try:
                        start, end = int(lo, 16), int(hi, 16)
                        base = int(dst, 16)
                        for i in range(min(end - start + 1, 65536)):
                            cmap[start + i] = chr(base + i)
                    except Exception:
                        pass
        return table

    def _info(self):
        out = {}
        for key in ("Title", "Author", "Subject", "Creator", "Producer"):
            m = re.search(rb"/" + key.encode() + rb"\s*\(([^)]*)\)", self.raw)
            if not m:
                continue
            try:
                out[key] = _decode_text_string(_unescape(m.group(1))).strip()
            except Exception:
                pass
        return out

    def object_text(self, index):
        o = self.objects[index]
        head = "%d %d obj\n" % (o.num, o.gen)
        body = o.dict_text.decode("latin-1", "replace")
        if o.stream:
            body += "\nstream  (%d bytes, decoded)" % len(o.stream)
        return head + body + "\nendobj"

    def page_fonts(self, page):
        """{resource name: {code: character}} for the fonts this page lists."""
        out = {}
        holder = page.dict_text
        ref = re.search(rb"/Resources\s+(\d+)\s+0\s+R", holder)
        if ref:
            for o in self.objects:
                if o.num == int(ref.group(1)):
                    holder = o.dict_text
                    break
        m = re.search(rb"/Font\s*<<(.*?)>>", holder, re.S)
        if not m:
            # /Font can point at a dictionary object instead of holding one inline - LibreOffice
            # writes it that way - and then the page's fonts, and their ToUnicode tables, were
            # invisible to the reader and the page came out with no text at all (row 443).
            fr = re.search(rb"/Font\s+(\d+)\s+0\s+R", holder)
            if fr:
                for o in self.objects:
                    if o.num == int(fr.group(1)):
                        m = re.search(rb"<<(.*?)>>", o.dict_text, re.S)
                        break
        if m:
            for name, num in re.findall(rb"/([A-Za-z0-9#]+)\s+(\d+)\s+0\s+R", m.group(1)):
                out[name.decode("latin-1")] = self.font_cmaps.get(int(num), {})
        return out

    def page_text(self, index):
        """The strings drawn on page `index` (0-based), font by font, with the spaces
        and line breaks the drawing operators imply."""
        page = self.pages[index]
        fonts = self.page_fonts(page)
        refs = re.findall(rb"/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)", page.dict_text)
        chunks = []
        for ref in refs:
            for num in re.findall(rb"(\d+)\s+\d+\s+R", ref):
                for o in self.objects:
                    if o.num == int(num) and o.stream:
                        chunks.append(o.stream)
        out = []
        font_size = 10.0
        for ch in chunks:
            cmap = {}
            for m in _OP.finditer(ch):
                font_name, size, x, y, star, arr, hexs, lit = m.groups()
                if font_name:
                    cmap = fonts.get(font_name.decode("latin-1"), cmap)
                    try:
                        font_size = float(size)
                    except ValueError:
                        font_size = 10.0
                elif star:
                    out.append("\n")
                elif x is not None:
                    # a move down the page is a new line; a wide move across it is a
                    # space; the small move before every glyph is just the advance
                    try:
                        dx, dy = abs(float(x)), abs(float(y))
                    except ValueError:
                        dx = dy = 0.0
                    if dy > 0.5:
                        out.append("\n")      # moved down the page: a new line
                    # a move across the page is just the next glyph's advance; the
                    # space characters themselves come through as drawn glyphs
                elif arr is not None:
                    for tok in _TEXT_STR.findall(arr):
                        out.append(_codes_to_text(tok[1:-1], cmap) if tok.startswith(b"<")
                                   else _clean(tok))
                elif hexs is not None:
                    out.append(_codes_to_text(hexs, cmap))
                elif lit is not None:
                    out.append(_clean(lit[:lit.rindex(b")") + 1]))
        text = "".join(out)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" ?\n ?", "\n", text)
        return text.strip()


def _utf16(hex_bytes):
    return bytes.fromhex(hex_bytes.decode()).decode("utf-16-be", "replace")


def _decode_text_string(raw):
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    # A BOM-less UTF-16BE literal: the writer stores two bytes per character, so
    # every other byte is zero. Reading those bytes as latin-1 kept the zeros, and
    # the page's words were there but no search could find them and the saved text
    # was twice its real length (row 28, 18 Dec).
    if len(raw) >= 4 and len(raw) % 2 == 0 and raw[0::2].count(0) > len(raw) // 4:
        return raw.decode("utf-16-be", "replace")
    return raw.decode("latin-1", "replace")


def _codes_to_text(hex_str, cmap):
    """Decode a hex string with the font's own code table.

    A subset font writes one or two bytes per glyph, and which one is a property of the font,
    not of the file: a Word or LibreOffice PDF whose ToUnicode maps only codes below 256 is
    writing one byte per glyph, and reading it as two-byte codes turned every glyph into a
    code that is not in the table - the page then drew no text at all (row 443)."""
    data = bytes.fromhex(hex_str.decode().replace(" ", ""))
    if cmap and max(cmap) < 256:
        # The table can declare one-byte codes while the stream writes two bytes
        # per glyph with a zero high byte. Reading it one byte per glyph turned
        # every other character into U+0000, so the page's words were there and
        # no search could find them (row 28, 18 Dec).
        if len(data) >= 2 and len(data) % 2 == 0 and not any(data[0::2]):
            return "".join(cmap.get(b, "") for b in data[1::2])
        return "".join(cmap.get(b, "") for b in data)
    out = []
    for i in range(0, len(data) - 1, 2):
        code = (data[i] << 8) | data[i + 1]
        out.append(cmap.get(code, ""))
    return "".join(out)


def _clean(token):
    if token.startswith(b"<"):
        try:
            return bytes.fromhex(token[1:-1].decode().replace(" ", "")).decode("latin-1")
        except Exception:
            return ""
    return _decode_text_string(_unescape(token[1:-1]))


def parse_pdf(path):
    with open(path, "rb") as f:
        raw = f.read()
    if not raw.startswith(b"%PDF"):
        raise ValueError("هذا ليس ملف PDF | this is not a PDF file")
    return PdfDoc(path, raw)
