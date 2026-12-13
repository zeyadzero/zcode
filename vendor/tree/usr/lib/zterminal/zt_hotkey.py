"""Global hotkey for the quake drop-down, X11 only.

No extra packages: this talks to libX11 through ctypes, grabs the key on the
root window so it fires even when another window has focus, and polls the
X connection from a GLib timeout.

Wayland is detected and reported, never faked: on Wayland a client cannot
grab a key globally, so the caller shows the compositor-binding route
instead of pretending the key works.
"""
import ctypes
import ctypes.util
import os

from gi.repository import GLib

# X11 constants
_KEY_PRESS = 2
_GRAB_MODE_ASYNC = 1
_MOD2_MASK = 1 << 4     # NumLock
_LOCK_MASK = 1 << 1     # CapsLock

_MODS = {
    "shift": 1 << 0,
    "ctrl": 1 << 2,
    "control": 1 << 2,
    "alt": 1 << 3,
    "mod1": 1 << 3,
    "mod4": 1 << 6,
    "super": 1 << 6,
}


def session_is_wayland():
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def parse_combo(combo):
    """"ctrl+alt+grave" -> (modifier mask, keysym name)."""
    parts = [p.strip().lower() for p in combo.replace("<", "").replace(
        ">", "").replace("-", "+").split("+") if p.strip()]
    if not parts:
        raise ValueError("empty hotkey")
    key = parts[-1]
    mask = 0
    for p in parts[:-1]:
        if p not in _MODS:
            raise ValueError("unknown modifier %r" % p)
        mask |= _MODS[p]
    return mask, key


class X11Hotkey:
    """Grab one key combination on the root window."""

    def __init__(self, combo, callback):
        self.combo = combo
        self.callback = callback
        self.ok = False
        self.problem = ""
        self._dpy = None
        self._x = None
        self._source = None
        self._keycode = 0
        self._mask = 0

    # -- libX11 -------------------------------------------------------
    def _lib(self):
        name = ctypes.util.find_library("X11") or "libX11.so.6"
        x = ctypes.CDLL(name)
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = ctypes.c_ulong
        x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x.XStringToKeysym.restype = ctypes.c_ulong
        x.XStringToKeysym.argtypes = [ctypes.c_char_p]
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x.XGrabKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint,
                               ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int]
        x.XUngrabKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint,
                                 ctypes.c_ulong]
        x.XPending.argtypes = [ctypes.c_void_p]
        x.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x.XSetErrorHandler.restype = ctypes.c_void_p
        x.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        return x

    def start(self):
        if session_is_wayland():
            self.problem = ("Wayland session: a client cannot grab a key "
                            "globally. Bind the command in the compositor "
                            "instead.")
            return False
        try:
            mask, keyname = parse_combo(self.combo)
        except ValueError as e:
            self.problem = str(e)
            return False
        try:
            x = self._lib()
            dpy = x.XOpenDisplay(None)
            if not dpy:
                self.problem = "no X display"
                return False
            sym = x.XStringToKeysym(keyname.encode())
            if not sym:
                self.problem = "unknown key name %r" % keyname
                return False
            keycode = x.XKeysymToKeycode(dpy, sym)
            if not keycode:
                self.problem = "key %r has no keycode on this layout" % keyname
                return False
            root = x.XDefaultRootWindow(dpy)
            errors = [0]

            def _handler(_dpy, _ev):
                errors[0] = 1
                return 0

            handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p,
                                       ctypes.c_void_p)(_handler)
            x.XSetErrorHandler(ctypes.cast(handler, ctypes.c_void_p))
            for extra in (0, _MOD2_MASK, _LOCK_MASK, _MOD2_MASK | _LOCK_MASK):
                x.XGrabKey(dpy, keycode, mask | extra, root, False,
                           _GRAB_MODE_ASYNC, _GRAB_MODE_ASYNC)
            x.XSync(dpy, False)
            self._handler_ref = handler      # keep the callback alive
            if errors[0]:
                self.problem = ("%s is already grabbed by another program"
                                % self.combo)
                return False
            self._x, self._dpy = x, dpy
            self._keycode, self._mask = keycode, mask
            self._source = GLib.timeout_add(120, self._poll)
            self.ok = True
            return True
        except OSError as e:
            self.problem = "libX11: %s" % e
            return False

    def _poll(self):
        try:
            buf = ctypes.create_string_buffer(192)
            while self._x.XPending(self._dpy):
                self._x.XNextEvent(self._dpy, buf)
                if int.from_bytes(buf.raw[:4], "little") == _KEY_PRESS:
                    try:
                        self.callback()
                    except Exception:
                        pass
        except Exception:
            return False
        return True

    def stop(self):
        if self._source is not None:
            try:
                GLib.source_remove(self._source)
            except Exception:
                pass
            self._source = None
        if self._dpy and self._x:
            try:
                self._x.XUngrabKey(self._dpy, self._keycode, self._mask,
                                   self._x.XDefaultRootWindow(self._dpy))
                self._x.XSync(self._dpy, False)
            except Exception:
                pass
        self.ok = False
