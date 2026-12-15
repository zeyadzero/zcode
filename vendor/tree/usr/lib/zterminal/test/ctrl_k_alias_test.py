"""Ctrl K belongs to the user's shortcut settings, not to the palette.

0.9.309 shipped no Ctrl K binding at all. Binding it straight to the palette
would be worse in one case: someone who moves the palette chord in Settings
still loses Ctrl K in the shell. The alias is allowed only while the palette
chord is the default one.

Run: python3 ctrl_k_alias_test.py [/path/to/zterminal.py]
"""
import sys
import types

SRC = sys.argv[1] if len(sys.argv) > 1 else "/usr/lib/zterminal/zterminal.py"

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def load(path):
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Vte", "2.91")
    mod = types.ModuleType("zt_under_test")
    mod.__file__ = path
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), mod.__dict__)
    return mod


_APP = None


def accels_for(mod, palette_chord):
    """One GApplication per process: a second register() on the same app id
    fails with "An object is already exported", which is what this test hit
    before. Register once and re-apply the shortcuts for each case."""
    global _APP
    import gi
    from gi.repository import Gtk
    if _APP is None:
        _APP = mod.ZTerminalApp()
        _APP.register(None)
    app = _APP
    app.conf = dict(getattr(app, "conf", {}) or {})
    sc = dict(app.conf.get("shortcuts") or {})
    sc["palette"] = palette_chord
    app.conf["shortcuts"] = sc
    app.apply_shortcuts()
    return list(app.get_accels_for_action("app.palette"))


def main():
    mod = load(SRC)
    default = mod.DEFAULT_SHORTCUTS["palette"]

    # GTK hands the accels back in "<Primary>" form whatever spelling we set.
    def has_ctrl_k(lst):
        return any(a.replace("<Primary>", "<Ctrl>") == "<Ctrl>k" for a in lst)

    a = accels_for(mod, default)
    check(has_ctrl_k(a),
          "the default palette chord also answers Ctrl K (accels: %s)" % a)

    moved = "<Ctrl><Shift>y"
    b = accels_for(mod, moved)
    check(not has_ctrl_k(b),
          "moving the palette chord in Settings gives Ctrl K back to the shell "
          "(accels: %s)" % b)
    check(any(x.replace("<Primary>", "<Ctrl>") == moved for x in b),
          "the chord the user chose is still bound (accels: %s)" % b)

    print("ctrl_k_alias: %d check(s), %d failed, exit %d"
          % (3, fails, 1 if fails else 0), flush=True)
    return 1 if fails else 0


sys.exit(main())
