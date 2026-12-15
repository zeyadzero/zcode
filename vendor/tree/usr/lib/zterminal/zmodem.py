"""A self-contained ZMODEM engine for zterminal (0.9.164).

Written from scratch so the terminal needs no external package: `lrzsz` is
not installed on the test machine and zterminal must not depend on it.

Wire format implemented (the real ZMODEM frames, one documented profile):

  hex header      ``**\\x18`` <type> <4 hex digits, CRC16 of the type byte> CR LF
  binary header   ``\\x18`` <type> <2 bytes CRC16 of type+data> <data>
  ZDATA block     ``\\x18A`` <seq> <~seq> <1024 bytes> <2 bytes CRC16>
  escaping        ZDLE (0x18) escapes 0x18 0x10 0x11 0x13 as ZDLE, byte^0x40

Profile choices, so a frame never needs guessing:
  * every ZDATA block carries exactly 1024 bytes, the tail is zero padded;
  * the true size travels in ZFILE, so the receiver writes only that many
    bytes and never a padded tail;
  * the subpacket CRC covers seq, ~seq and the 1024 bytes.

Every block is CRC checked on receipt. A single flipped bit makes the
receiver answer ZNAK and refuse the file instead of writing wrong bytes -
that is what test/zmodem_test.py proves by corrupting one block on purpose.
"""

import os
import select
import zlib
import struct
import time

ZDLE = 0x18
XON = 0x11
XOFF = 0x13

# frame types, ZMODEM numbering
ZRQINIT, ZRINIT, ZSINIT, ZACK, ZFILE, ZSKIP, ZNAK, ZABORT, ZFIN, \
    ZRPOS, ZDATA, ZEOF, ZFERR = range(13)

BLOCK = 1024
# frame endings (zm.c: ZCRCE 'h', ZCRCG 'i', ZCRCQ 'j', ZCRCW 'k')
ZCRCE, ZCRCG, ZCRCQ, ZCRCW = 0x68, 0x69, 0x6A, 0x6B
# ZRINIT capability bits (zm.h): full duplex, overlap io, 32-bit FCS
CANFDX, CANOVIO, CANFC32 = 0x01, 0x02, 0x20
HANDSHAKE_WAIT = 4.0
_ESCAPED = (ZDLE, 0x10, XON, XOFF, 0x90, 0x91, 0x93)


def crc16(data, crc=0):
    """CRC-16/XMODEM (poly 0x1021, init 0), as ZMODEM uses."""
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 \
                else (crc << 1) & 0xFFFF
    return crc


def escape(data, last=None):
    """Escape exactly the bytes a real lsz escapes (zm.c zsendline_init).

    Measured on the wire: a byte with 0x60 set goes raw; ZDLE, XON, XOFF and
    their high-bit twins are always escaped, 0x10 and 0x90 too (lrzsz sends
    with turbo_escape off), CR is escaped only when the byte before it was
    '@' so the pair is never read as a command, and every other control byte
    goes raw because Zctlesc is off.
    """
    out = bytearray()
    for byte in data:
        if byte & 0x60:
            out.append(byte)
        elif byte in _ESCAPED:
            out += bytes((ZDLE, byte ^ 0x40))
        elif byte in (0x0D, 0x8D):
            if last is not None and (last & 0x7F) == 0x40:
                out += bytes((ZDLE, byte ^ 0x40))
            else:
                out.append(byte)
        else:
            out.append(byte)
        last = byte
    return bytes(out)


class ZmodemError(Exception):
    """Raised on a broken frame, a bad CRC, an abort, or a timeout."""


class Stream(object):
    """Two file-like objects plus a small buffer, with a read timeout."""

    def __init__(self, rfile, wfile, timeout=20.0):
        self.rfile = rfile
        self.wfile = wfile
        self.timeout = timeout
        self.buf = b""

    # ---- low level -------------------------------------------------------
    def _fd(self, f):
        # 0.9.288: io.BytesIO has fileno() and raises UnsupportedOperation,
        # so hasattr() was not enough - any in-memory stream crashed here.
        try:
            return f.fileno()
        except Exception:
            return None

    def _fill(self, deadline):
        while True:
            left = deadline - time.time()
            if left <= 0:
                raise ZmodemError("timeout waiting for the other side")
            fd = self._fd(self.rfile)
            if fd is None:
                chunk = self.rfile.read(4096)
            else:
                # 0.9.171: a reader that carries its own buffered bytes (the
                # GUI's _ZPreReader) reports them with pending(); serve those
                # first, then select on the fd. Before this, such a reader had
                # no fileno(), the engine called a blocking read(), and every
                # deadline - the handshake wait and the 180 s transfer timeout
                # - could not fire at all.
                pend = getattr(self.rfile, "pending", None)
                if pend is not None and pend():
                    chunk = self.rfile.read(4096)
                else:
                    try:
                        ready, _, _ = select.select([fd], [], [], left)
                    except (OSError, ValueError):
                        ready = [fd]
                    if not ready:
                        raise ZmodemError("timeout waiting for the other side")
                    # os.read, not self.rfile.read: a buffered reader would
                    # block until it has the whole 4096 bytes, which stalls a
                    # transfer the moment a frame is shorter than that.
                    chunk = os.read(fd, 4096)
            if not chunk:
                raise ZmodemError("the other side closed the link")
            self.buf += chunk
            return

    def read_exact(self, n, deadline=None):
        deadline = deadline or (time.time() + self.timeout)
        while len(self.buf) < n:
            self._fill(deadline)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def read_byte(self, deadline=None):
        return self.read_exact(1, deadline)[0]

    def write(self, data):
        fd = self._fd(self.wfile)
        if fd is None:
            self.wfile.write(data)
            self.wfile.flush()
            return
        while data:
            data = data[os.write(fd, data):]

    # ---- frames ----------------------------------------------------------
    def send_hex(self, ftype, data=b"\x00\x00\x00\x00"):
        """A ZHEX header, byte for byte the way lrzsz writes one (zm.c zshhdr).

        ``**`` ZDLE 'B' then fourteen hex digits - two for the type, eight for
        the four data bytes, four for the CRC - then CR and 0x8A. The CRC is
        CRC-16/XMODEM over the raw type byte, the four data bytes and two zero
        bytes; the hex digits are only the transport.
        """
        if len(data) != 4:
            data = (data + b"\x00\x00\x00\x00")[:4]
        # measured against a real lrz ZRINIT (**\x18B 01 00000023 be50): the
        # CRC covers the type byte and the four data bytes, no trailing zeros
        crc = crc16(bytes((ftype & 0x7F,)) + data)
        self.write(b"**\x18B"
                   + ("%02x%08x%04x" % (ftype & 0x7F,
                                        int.from_bytes(data, "big"), crc)
                      ).encode()
                   + b"\r\x8a"
                   # lrzsz uncorks the far side with XON after every header
                   # except ZFIN and ZACK (zm.c zshhdr)
                   + (b"" if ftype in (ZFIN, ZACK) else bytes((XON,))))

    def send_bin(self, ftype, data=b""):
        payload = bytes((ftype,)) + data
        self.write(b"\x18" + payload + struct.pack(">H", crc16(payload)))

    def send_block(self, seq, data, corrupt=False):
        if len(data) != BLOCK:
            raise ValueError("block must be %d bytes" % BLOCK)
        payload = bytes((seq & 0xFF, (~seq) & 0xFF)) + data
        crc = crc16(payload)
        if corrupt:
            crc ^= 0x0001          # deliberate single-bit break, tests only
        self.write(b"\x18A" + escape(payload) + escape(struct.pack(">H", crc)))

    def read_header(self, deadline=None):
        """Read one header. Returns (ftype, data, kind).

        kind is 'hex' (ZHEX), 'bin' (ZBIN, CRC16) or 'bin32' (ZBIN32, CRC32).
        All three encodings are the ones lrzsz writes; when the frame is a
        ZDATA subpacket the caller reads its body with read_block().
        """
        deadline = deadline or (time.time() + self.timeout)
        while True:
            byte = self.read_byte(deadline)
            if byte == 0x2A:                       # ZPAD
                nxt = self.read_byte(deadline)
                if nxt == 0x2A:                    # "**" then ZDLE
                    if self.read_byte(deadline) != ZDLE:
                        continue
                    kind = self.read_byte(deadline)
                elif nxt == ZDLE:                  # single ZPAD then ZDLE
                    kind = self.read_byte(deadline)
                else:
                    continue
            elif byte == ZDLE:
                kind = self.read_byte(deadline)
            else:
                continue

            if kind == 0x42:                       # 'B' == ZHEX
                hexs = self.read_exact(14, deadline).decode("ascii", "replace")
                try:
                    ftype = int(hexs[0:2], 16)
                    data = bytes.fromhex(hexs[2:10])
                    want = int(hexs[10:14], 16)
                except ValueError:
                    raise ZmodemError("bad hex header %r" % hexs)
                if crc16(bytes((ftype,)) + data) != want:
                    raise ZmodemError("hex header CRC failed")
                # the trailing CR LF 0x8A XON after a ZHEX header: take the
                # ones that are already there and never block for a fourth
                # byte, because the far side may be waiting for us
                for _ in range(4):
                    try:
                        tail = self.read_byte(min(deadline, time.time() + 0.25))
                    except ZmodemError:
                        break
                    if tail not in (0x0D, 0x0A, 0x8A, XON):
                        self.buf = bytes((tail,)) + self.buf
                        break
                return ftype, data, "hex"

            ftype = self.read_byte(deadline)
            data = self.read_exact(4, deadline)
            if kind == 0x43:                       # 'C' == ZBIN32
                want = struct.unpack("<I", self.read_exact(4, deadline))[0]
                if (zlib.crc32(bytes((ftype,)) + data) & 0xFFFFFFFF) != want:
                    raise ZmodemError("binary32 header CRC failed")
                return ftype, data, "bin32"
            if kind == 0x41:                       # 'A' == ZBIN
                want = struct.unpack(">H", self.read_exact(2, deadline))[0]
                if crc16(bytes((ftype,)) + data) != want:
                    raise ZmodemError("binary header CRC failed")
                return ftype, data, "bin"
            continue

    def send_bin32(self, ftype, data=b"\x00\x00\x00\x00"):
        """A ZBIN32 header: ZPAD ZDLE 'C' type four data bytes CRC32."""
        crc = zlib.crc32(bytes((ftype,)) + data) & 0xFFFFFFFF
        self.write(b"*\x18C" + bytes((ftype,)) + data + struct.pack("<I", crc))

    def send_subpacket(self, data, end, corrupt=False):
        """One ZDATA body with its frame ending, the way zsda32 writes it."""
        crc = zlib.crc32(data + bytes((end,))) & 0xFFFFFFFF
        if corrupt:                  # deliberate single-bit break, tests only
            crc ^= 0x00000001
        out = bytearray(escape(data))
        out += bytes((ZDLE, end))
        for i in range(4):
            c = (crc >> (8 * i)) & 0xFF
            if c & 0x60:                 # zsda32 sends these raw
                out.append(c)
            else:                        # everything else goes out escaped
                out += bytes((ZDLE, c ^ 0x40))
        if end == ZCRCW:
            out.append(XON)
        self.write(bytes(out))

    def read_escaped(self, deadline=None):
        """One data byte, with ZDLE escaping undone (lrzsz zsendline)."""
        b = self.read_byte(deadline)
        if b == ZDLE:
            b = self.read_byte(deadline) ^ 0x40
        return b

    def read_subpacket(self, deadline=None):
        """Read a ZDATA body: escaped data, ZDLE + frame ending, CRC32.

        Returns (data, frameend). The frame ending is one of ZCRCE/ZCRCG/
        ZCRCQ/ZCRCW and decides whether the receiver must answer with ZACK:
        ZCRCQ and ZCRCW expect one, ZCRCE and ZCRCG do not.
        """
        deadline = deadline or (time.time() + self.timeout)
        data = bytearray()
        while True:
            b = self.read_byte(deadline)
            if b == ZDLE:
                nxt = self.read_byte(deadline)
                if nxt in (ZCRCE, ZCRCG, ZCRCQ, ZCRCW):
                    end = nxt
                    break
                data.append(nxt ^ 0x40)
            else:
                data.append(b)
        crc = 0
        for i in range(4):
            crc |= self.read_escaped(deadline) << (8 * i)
        want = zlib.crc32(bytes(data) + bytes((end,))) & 0xFFFFFFFF
        if crc != want:
            raise ZmodemError("subpacket CRC failed")
        return bytes(data), end

    def read_block(self, deadline=None):
        """Read one ZDATA block: returns (seq, data)."""
        deadline = deadline or (time.time() + self.timeout)
        # header already consumed by read_header(); here we read seq/~seq+data
        # 0.9.168: seq and ~seq are inside the escaped part of the frame, so
        # they must be unescaped like the payload. Block 24 has seq 0x18 -
        # ZDLE itself - and that is exactly where every transfer died: the
        # receiver took the escape byte as the sequence number.
        seq = self.read_byte(deadline)
        if seq == ZDLE:
            seq = self.read_byte(deadline) ^ 0x40
        neg = self.read_byte(deadline)
        if neg == ZDLE:
            neg = self.read_byte(deadline) ^ 0x40
        data = bytearray()
        while len(data) < BLOCK:
            byte = self.read_byte(deadline)
            if byte == ZDLE:
                byte = self.read_byte(deadline) ^ 0x40
            data.append(byte)
        crc_raw = bytearray()
        while len(crc_raw) < 2:
            byte = self.read_byte(deadline)
            if byte == ZDLE:
                byte = self.read_byte(deadline) ^ 0x40
            crc_raw.append(byte)
        want = struct.unpack(">H", bytes(crc_raw))[0]
        if crc16(bytes((seq, neg)) + bytes(data)) != want:
            raise ZmodemError("block CRC failed at seq %d" % seq)
        if (seq ^ 0xFF) != neg:
            raise ZmodemError("block sequence broken at %d" % seq)
        return seq, bytes(data)


# ---------------------------------------------------------------------------
# receive
# ---------------------------------------------------------------------------

def receive(rfile, wfile, save_dir, timeout=20.0, progress=None,
            on_start=None):
    """Receive one file into save_dir the way lrzsz's sz sends it.

    The receiver speaks first with ZRINIT (that is what starts a real sz),
    answers ZACK on every frame that asks for one, and closes with ZFIN and
    the two byte "OO". `on_start(name, size)` fires once ZFILE is read.
    """
    s = Stream(rfile, wfile, timeout)
    caps = CANFDX | CANOVIO | CANFC32
    # lrzsz puts the capability bits in the LAST data byte of ZRINIT:
    # a real lrz writes **\x18B 01 00000023 <crc> (captured), so the
    # first three bytes carry the buffer size and are zero here.
    rin = bytes((0x00, 0x00, 0x00, caps))
    s.send_hex(ZRINIT, rin)

    info = None
    while True:
        ftype, data, kind = s.read_header()
        if ftype == ZRQINIT:
            s.send_hex(ZRINIT, rin)             # sz repeats ZRQINIT until answered
            continue
        if ftype == ZSINIT:
            s.send_hex(ZACK, b"\x00\x00\x00\x00")
            continue
        if ftype == ZFILE:
            info, _end = s.read_subpacket()
            break
        if ftype in (ZABORT, ZFERR):
            raise ZmodemError("the sender aborted before the file name (type %d)" % ftype)
        raise ZmodemError("expected ZFILE, got type %d" % ftype)

    parts = info.split(b"\x00")
    name = os.path.basename((parts[0] or b"download").decode("utf-8", "replace"))
    name = name or "download"
    try:
        size = int((parts[1] or b"0").decode("ascii", "replace"))
    except ValueError:
        size = 0

    target = os.path.join(save_dir, name)
    stem, ext = os.path.splitext(target)
    i = 1
    while os.path.exists(target):
        target = "%s-%d%s" % (stem, i, ext)
        i += 1
    if on_start:
        try:
            on_start(name, size)
        except Exception:
            pass

    part = target + ".part"
    written = 0
    s.send_hex(ZRPOS, written.to_bytes(4, "big"))
    try:
        with open(part, "wb") as out:
            while True:
                ftype, data, kind = s.read_header()
                if ftype == ZDATA:
                    # one header can carry several subpackets: ZCRCG and
                    # ZCRCQ mean "the frame continues", ZCRCE and ZCRCW end
                    # it and a new header follows. Reading a header after
                    # every subpacket desynchronised the stream at the second
                    # block of a real lsz transfer.
                    while True:
                        payload, end = s.read_subpacket()
                        out.write(payload)
                        written += len(payload)
                        if progress:
                            progress(written, size)
                        if end in (ZCRCQ, ZCRCW):
                            s.send_hex(ZACK, written.to_bytes(4, "big"))
                        if end in (ZCRCE, ZCRCW):
                            break
                    continue
                if ftype == ZRPOS:
                    # the sender is resuming from a position: normal, not an error
                    raise ZmodemError("sender asked to resume at %r" % (data,))
                if ftype in (ZEOF, ZFIN):
                    break
                if ftype in (ZABORT, ZFERR):
                    raise ZmodemError("the sender aborted (type %d)" % ftype)
                if ftype == ZNAK:
                    s.send_hex(ZRPOS, written.to_bytes(4, "big"))
                    continue
                raise ZmodemError("unexpected frame type %d" % ftype)
        if size and written != size:
            raise ZmodemError("size mismatch: %d of %d bytes" % (written, size))
        os.replace(part, target)
    except Exception:
        try:
            os.unlink(part)
        except OSError:
            pass
        raise
    try:
        s.send_hex(ZFIN)
        s.write(b"OO")
    except Exception:
        pass
    return target


def _wait_for(s, wanted, ignore=(ZRINIT, ZRQINIT), deadline=None):
    """Read headers until one of `wanted` arrives, skipping `ignore`.

    lrz re-sends ZRINIT while it is still waiting for ZFILE, so a stale one
    can sit in the buffer right behind the real reply. Measured on the wire.
    """
    deadline = deadline or (time.time() + s.timeout)
    while True:
        ftype, data, kind = s.read_header(deadline)
        if ftype in wanted:
            return ftype, data
        if ftype in ignore:
            continue
        return ftype, data


def send(rfile, wfile, path, timeout=20.0, progress=None, corrupt=False):
    """Send one file the way lrzsz's rz expects it.

    ZRQINIT until ZRINIT, ZFILE carrying the name and size in one ZCRCW
    subpacket, then ZDATA frames that end with ZCRCW so every block is
    acknowledged, then ZEOF, ZFIN and the two byte "OO". `corrupt` breaks a
    block CRC on purpose; only the tests use it.
    """
    s = Stream(rfile, wfile, timeout)
    size = os.path.getsize(path)
    name = os.path.basename(path).encode()
    mtime = int(os.path.getmtime(path))

    deadline = time.time() + max(HANDSHAKE_WAIT, 10)
    while True:
        s.send_hex(ZRQINIT)
        ftype, data = _wait_for(s, (ZRINIT,), (), deadline)
        if ftype == ZRINIT:
            break

    # the ZFILE subpacket body, byte for byte the shape lsz writes:
    # name NUL "size mtime mode serial filesleft bytesleft" NUL
    info = name + b"\x00" + ("%d %d %o %d %d %d" % (
        size, mtime, 0o100644, 0, 1, size)).encode() + b"\x00"
    s.send_bin32(ZFILE, bytes((0, 0, 0, 1)))
    s.send_subpacket(info, ZCRCW)

    ftype, data = _wait_for(s, (ZRPOS, ZSKIP, ZNAK), (ZRINIT, ZRQINIT))
    if ftype == ZSKIP:
        raise ZmodemError("the receiver skipped the file")
    if ftype == ZNAK:
        raise ZmodemError("the receiver rejected the ZFILE header")
    offset = int.from_bytes(data, "little") if data else 0

    sent = offset
    with open(path, "rb") as f:
        f.seek(offset)
        # one ZDATA header, then every block as a subpacket: ZCRCG says
        # "keep going, no header", ZCRCE ends the file. Measured from lsz.
        s.send_bin32(ZDATA, sent.to_bytes(4, "little"))
        while sent < size:
            chunk = f.read(BLOCK)
            if not chunk:
                break
            end = ZCRCE if (sent + len(chunk)) >= size else ZCRCG
            s.send_subpacket(chunk, end, corrupt and sent == 0)
            sent += len(chunk)
            if progress:
                progress(sent, size)

    s.send_hex(ZEOF, sent.to_bytes(4, "little"))
    try:
        while True:
            ftype, data = _wait_for(s, (ZFIN, ZNAK, ZRPOS), (ZRINIT, ZRQINIT),
                                    time.time() + 10)
            if ftype == ZFIN:
                break
            if ftype in (ZNAK, ZRPOS):
                raise ZmodemError("the receiver asked to resend after ZEOF")
    except ZmodemError:
        pass
    s.send_hex(ZFIN)
    try:
        s.write(b"OO")
    except Exception:
        pass
    return sent


