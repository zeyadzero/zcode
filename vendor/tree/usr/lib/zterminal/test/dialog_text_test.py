#!/usr/bin/env python3
"""0.9.273: walk every dialog in Arabic mode and fail on English text.

The source-level guard (ui_strings_test.py) only sees literals handed to a
widget setter. A string built at runtime - a counter, a status word, a dialog
that is opened from inside another dialog - never passes through it. The
plugins dialog shipped a fully English body for releases because of exactly
that: nobody opened it in Arabic and read it.

0.9.304: each dialog now opens in its OWN process with a hard timeout. The
single-process sweep hung here: one dialog runs its own nested main loop, the
sweep that opened it never came back, and the test printed nothing at all and
never exited - on 0.9.303 and on every version before it. A dialog that hangs
is now a failure named in the summary, not a run that quietly disappears.

Needs a display: run it under Xvfb.
usage: dialog_text_test.py [--verbose]
exit 0 = every dialog opened and no English line, 1 = something failed or
nothing was examined.
"""
import getpass
import re
import subprocess
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import GLib, Gtk
import zterminal as ZT

ARABIC = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]{2,}")

# values, not sentences: commands, protocols, keys, paths, the app name
ALLOWED = {
    "zterminal", "Developed by Eng. Zeyad Hossam", "Monospace Regular",
    "AR", "EN", "Ctrl", "Esc", "Tab", "Home", "End", "PgUp", "PgDn",
    "Z Dark", "Z Light", "SSH", "SFTP", "FTP", "FTPS", "ZMODEM", "VTE",
    "GTK", "TERM", "PATH", "HOME", "UTF-8", "A-z", "c>", "cd", "ls", "hex",
    "root", "bash", "zsh", "fish", "sh", "csh", "INSERT", "NORMAL",
    "loaded", "saved", "running", "on", "off", "true", "false",
    "Close", "OK", "Cancel",
}
ALLOWED_PREFIX = ("gsettings ", "sudo ", "ssh ", "virsh ", "vmrun ", "vagrant ",
                  "bash ",
                  "xdg-", "file://", "http://", "https://", "~/", "/", "-",
                  # the footer is the brand and the version, Latin by design:
                  # "Developed by Eng. Zeyad Hossam   .   v0.9.303"
                  "Developed by Eng. Zeyad Hossam")

# Only dialogs that open without running their own nested main loop: a
# Gtk.Dialog.run() blocks the loop, so a sweep that called one would hang
# instead of failing. The ones that do run a loop (the plugins dialog) are
# built directly and read without run(). Each name is opened in its own
# process below, so a name that turns out to block is reported and the sweep
# still finishes.
ACTIONS = ["main", "settings", "secrets", "ssh", "vms", "runbooks", "workspace",
           "sync", "palette", "tab-color", "rename-tab", "about",
           "plugins", "shell-settings", "remote"]

PER_DIALOG_TIMEOUT = 20          # seconds, per dialog process
TOTAL_TIMEOUT = 40 * len(ACTIONS)  # the whole sweep, in seconds


def texts(w, out):
    for cls in (Gtk.Label, Gtk.Button, Gtk.Entry, Gtk.CheckButton):
        if isinstance(w, cls):
            for getter in ("get_text", "get_label", "get_placeholder_text"):
                fn = getattr(w, getter, None)
                if fn is None:
                    continue
                try:
                    v = fn()
                except Exception:
                    continue
                if isinstance(v, str) and v.strip():
                    out.append(v.strip())
            tip = w.get_tooltip_text()
            if isinstance(tip, str) and tip.strip():
                out.append(tip.strip())
    if isinstance(w, Gtk.Container):
        for c in w.get_children():
            texts(c, out)
    return out


KEYCHORD = re.compile(r"^(<[^>]+>)+[A-Za-z0-9]*$")
PLUGINROW = re.compile(r"^[A-Za-z0-9_.\-]+ v[0-9][A-Za-z0-9_.\-]*$")
PROMPT = re.compile(r"^[\w.-]+@[\w.-]+:.*[$#>]$")
SWATCH = re.compile(r"^[\u25a0 ]*#[0-9a-fA-F]{3,8}$")
BRANDV = re.compile(r"^zterminal\s+v?\d")


def allowed(s):
    raw = s.strip()
    if KEYCHORD.match(raw):          # <Ctrl><Alt>Down is a key, not a sentence
        return True
    s = re.sub(r"<[^>]+>", "", raw)  # markup is not visible text
    s = (s.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
          .strip())
    if not s or len(s) < 2:
        return True
    # values that are Latin on purpose: key chords, a shell prompt, a colour
    # swatch with its hex, the brand with its version, the user and the host
    if KEYCHORD.match(s) or PROMPT.match(s) or SWATCH.match(s):
        return True
    try:
        me = getpass.getuser()
    except Exception:
        me = ""
    if (BRANDV.match(s) or s == me or s == os.uname().nodename
            or s == os.path.basename(os.path.expanduser("~"))):
        return True
    if ARABIC.search(s):
        return True
    if s in ALLOWED or s.startswith(ALLOWED_PREFIX):
        return True
    if PLUGINROW.match(s):           # a plugin name with its version: data
        return True
    if re.fullmatch(r"[0-9%.,:/ +-]+", s):
        return True
    if not LATIN.search(s):
        return True
    return False


# ----------------------------------------------------------------- child ---
# one dialog, one process: it cannot block the sweep, and if it never comes
# back the parent kills it and names it.
def child(one):
    DUMP = "--verbose" in sys.argv
    found = []
    # the sweep is an Arabic-mode sweep: force the interface language before
    # the app reads its config, or every dialog reads English and the run is
    # meaningless (it used to depend on whatever config the machine had).
    cfg = os.path.join(os.path.expanduser("~"), ".config", "zterminal",
                       "config.json")
    try:
        os.makedirs(os.path.dirname(cfg), exist_ok=True)
        import json as _json
        data = {}
        if os.path.exists(cfg):
            with open(cfg, encoding="utf-8") as f:
                data = _json.load(f) or {}
        data["language"] = "ar"
        # a disabled plugin shows its bare Latin name (no version), which this
        # sweep would call an English line. That is config state left by an
        # earlier run, not text the app got wrong, so start clean.
        data["plugins_disabled"] = []
        with open(cfg, "w", encoding="utf-8") as f:
            _json.dump(data, f)
    except Exception as e:
        print("WARN could not force the Arabic interface: %s" % e)
    app = ZT.ZTerminalApp()

    def report(where, win):
        got = texts(win, [])
        bad = [s for s in got if not allowed(s)]
        if DUMP:
            for line in got:
                print("TEXT %s | %s" % (where, line))
        for s in bad:
            print("LEAK %s: %r" % (where, s))
        print("TEXTS %s %d %d" % (where, len(got), len(bad)))
        sys.stdout.flush()

    def grab():
        if one == "main":
            report("main", app.win)
            app.quit()
            return False
        d = None
        for w in Gtk.Window.list_toplevels():
            if w is not app.win and w.get_visible():
                d = w
                break
        if d is None:
            # a dialog that does not open is a failure, not "not applicable":
            # the SSH dialog shipped like this and nobody noticed.
            print("NOOPEN %s" % one)
            sys.stdout.flush()
            app.quit()
            return False
        report(one, d)
        try:
            d.destroy()
        except Exception:
            pass
        app.quit()
        return False

    def open_it(*_a):
        try:
            if one == "plugins":
                d = ZT.PluginsDialog(app.win)
                d.show_all()
            elif one == "remote":
                # 0.9.310: the remote-browse dialog (SFTP/FTP) is opened from
                # the file panel, not from an app action, so the sweep never
                # opened it - and its English placeholders shipped unseen.
                app.filepanel._connect_remote(None)
            else:
                app.activate_action(one, None)
        except Exception as e:
            print("NOOPEN %s (%s)" % (one, e))
            sys.stdout.flush()
            app.quit()
        return False

    def watchdog():
        print("HUNG %s (no answer in %d s)" % (one, PER_DIALOG_TIMEOUT - 4))
        sys.stdout.flush()
        os._exit(3)

    def on_activate(a):
        GLib.timeout_add(900, open_it)
        GLib.timeout_add(2600 if one != "plugins" else 1200, grab)
        GLib.timeout_add((PER_DIALOG_TIMEOUT - 4) * 1000, watchdog)

    app.connect("activate", on_activate)
    app.run(["zterminal-dialog-text"])
    return 0


# ---------------------------------------------------------------- driver ---
def driver():
    home = os.path.join("/tmp", "home")
    for sub in ("", ".config", ".local/share"):
        try:
            os.makedirs(os.path.join(home, sub), exist_ok=True)
        except OSError:
            pass
    env = dict(os.environ)
    env["HOME"] = home
    env["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
    env["XDG_DATA_HOME"] = os.path.join(home, ".local/share")
    total_texts = 0
    opened = 0
    failures = []
    for one in ACTIONS:
        try:
            p = subprocess.run([sys.executable, "-u", os.path.abspath(__file__),
                                "--one", one],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=PER_DIALOG_TIMEOUT, env=env)
            out = p.stdout or ""
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") if isinstance(e.stdout, str) else ""
            failures.append("%s: hung, killed after %d s" % (one, PER_DIALOG_TIMEOUT))
            print("%-16s HUNG (killed after %d s)" % (one, PER_DIALOG_TIMEOUT))
            continue
        if "HUNG " in out:
            failures.append("%s: hung inside the process" % one)
            print("%-16s HUNG inside the process" % one)
            continue
        if "NOOPEN " in out:
            failures.append("%s: the dialog did not open" % one)
            print("%-16s DID NOT OPEN" % one)
            continue
        m = re.search(r"^TEXTS \S+ (\d+) (\d+)$", out, re.M)
        if not m:
            failures.append("%s: no text count came back (exit %s)"
                            % (one, p.returncode))
            print("%-16s NO RESULT (exit %s)" % (one, p.returncode))
            for line in out.strip().splitlines()[-3:]:
                print("    | %s" % line)
            continue
        n, bad = int(m.group(1)), int(m.group(2))
        opened += 1
        total_texts += n
        if bad:
            failures.append("%s: %d English line(s)" % (one, bad))
            for line in out.splitlines():
                if line.startswith("LEAK "):
                    print("  " + line)
        print("%-16s %3d text(s), %d english%s"
              % (one, n, bad, "" if n else "  <- NO TEXT AT ALL"))
        if n == 0:
            failures.append("%s: opened but carried no text to examine" % one)

    checks = opened + total_texts
    print("%d dialog(s) opened, %d text(s) examined, %d failure(s)"
          % (opened, total_texts, len(failures)))
    for f in failures:
        print("FAIL %s" % f)
    return _gate.finish("dialog_text_test", checks, len(failures))


if "--one" in sys.argv:
    sys.exit(child(sys.argv[sys.argv.index("--one") + 1]))
sys.exit(driver())
