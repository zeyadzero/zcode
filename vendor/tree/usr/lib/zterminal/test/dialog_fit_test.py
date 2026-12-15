#!/usr/bin/env python3
"""0.9.313: does the text a dialog asks for actually fit the box it got?

dialog_text_test proves the words are Arabic. It cannot see that the box is too
narrow, so "user@host (أو /dev/ttyUSB0 للسيريال" and a "ملف مفتاح..." button
shipped cut off. This measures what a person sees, in every dialog:

  * every visible entry's placeholder must fit the entry
  * every visible button's label must fit the button
  * every visible label's text must fit the label (unless it wraps or elides
    on purpose, which the widget says)
  * no visible combo box may be empty (no items and no title)

usage:
  dialog_fit_test.py --all              every dialog, one process each
  dialog_fit_test.py --one <name>       one dialog (names from ACTIONS)
exit 0 = everything fits, 1 = something is cut or empty.
Needs a display (run it under Xvfb).
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, "/usr/lib/zterminal")
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import GLib, Gtk

import zterminal as ZT

# the same list dialog_text_test sweeps, plus the dialog that has no action
ACTIONS = ["main", "settings", "secrets", "ssh", "vms", "runbooks", "workspace",
           "sync", "palette", "tab-color", "rename-tab", "about",
           "plugins", "shell-settings", "remote"]

PAD = 8          # borders and internal padding, roughly
WINDOW = (900, 620)   # the size the frames are shot in


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.01)


def walk(w, out):
    out.append(w)
    if isinstance(w, Gtk.Container):
        for c in w.get_children():
            walk(c, out)


def needed(w, text):
    """What GTK itself says the widget needs, padding included.

    Comparing raw text pixels to the allocation double-counted the padding and
    flagged buttons that were fine. get_preferred_width() is the number GTK
    uses to decide it has to squeeze the content."""
    try:
        return w.get_preferred_width()[1]
    except Exception:
        return 0


def check_window(where, win):
    fails = 0
    widgets = []
    walk(win, widgets)

    for w in widgets:
        if not w.get_visible():
            continue
        have = w.get_allocated_width() - PAD
        if have <= 1:
            continue

        if isinstance(w, Gtk.Entry):
            ph = w.get_placeholder_text()
            if not ph:
                continue
            keep = w.get_text()
            w.set_text(ph)
            pump(0.03)
            need = w.get_layout().get_pixel_size()[0]
            w.set_text(keep)
            pump(0.03)
            ok = need <= have
            print("%s %s entry: %r needs %dpx, has %dpx"
                  % ("FIT " if ok else "CUT ", where, ph, need, have), flush=True)
            fails += 0 if ok else 1

        elif isinstance(w, Gtk.Button):
            txt = w.get_label() or ""
            if not txt.strip():
                continue
            need = needed(w, txt)
            ok = need <= w.get_allocated_width()
            print("%s %s button: %r needs %dpx, has %dpx"
                  % ("FIT " if ok else "CUT ", where, txt, need,
                     w.get_allocated_width()), flush=True)
            fails += 0 if ok else 1

        elif isinstance(w, Gtk.Label):
            txt = w.get_text() or ""
            if not txt.strip():
                continue
            if w.get_line_wrap():
                continue                      # it wraps: height, not width
            # get_preferred_width() adds the widget's margins (8+8 on a
            # hint label) but the allocation is the content box, so comparing
            # the two flagged labels that render exactly. Measure the text.
            need = w.get_layout().get_pixel_size()[0]
            ok = need <= w.get_allocated_width()
            print("%s %s label: %r needs %dpx, has %dpx"
                  % ("FIT " if ok else "CUT ", where, txt, need,
                     w.get_allocated_width()), flush=True)
            fails += 0 if ok else 1

        elif isinstance(w, Gtk.ComboBoxText):
            model = w.get_model()
            n = model.iter_n_children(None) if model is not None else 0
            if n == 0:
                print("EMPTY %s: a visible combo box with 0 items" % where,
                      flush=True)
                fails += 1
            else:
                print("OK    %s: combo box with %d item(s)" % (where, n),
                      flush=True)

    print("FITS %s %d" % (where, fails), flush=True)
    return fails


def dialog_of(app):
    for w in Gtk.Window.list_toplevels():
        if w is not app.win and w.get_visible():
            return w
    return None


def child(one):
    app = ZT.ZTerminalApp()

    def open_it():
        try:
            if one == "plugins":
                d = ZT.PluginsDialog(app.win)
                d.show_all()
            elif one == "remote":
                app.filepanel._connect_remote(None)
            else:
                app.activate_action(one, None)
        except Exception as e:
            print("NOOPEN %s (%s)" % (one, e), flush=True)
            os._exit(2)
        return False

    def grab():
        if one == "main":
            win = app.win
        else:
            win = dialog_of(app)
        if win is None:
            print("NOOPEN %s" % one, flush=True)
            os._exit(2)
        pump(0.6)
        fails = check_window(one, win)
        print("dialog_fit: %s, %d problem(s)" % (one, fails), flush=True)
        os._exit(1 if fails else 0)

    def on_activate(a):
        try:
            app.win.resize(*WINDOW)
        except Exception:
            pass
        GLib.timeout_add(900, open_it)
        GLib.timeout_add(3000, grab)
        return False

    app.connect("activate", on_activate)
    app.run(["zterminal-dialog-fit"])
    return 0


def driver():
    total = 0
    failures = []
    for one in ACTIONS:
        try:
            p = subprocess.run([sys.executable, "-u", os.path.abspath(__file__),
                                "--one", one],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=60)
            out = p.stdout or ""
        except subprocess.TimeoutExpired:
            failures.append("%s: hung" % one)
            print("%-16s HUNG" % one)
            continue
        if "NOOPEN" in out:
            failures.append("%s: did not open" % one)
            print("%-16s DID NOT OPEN" % one)
            continue
        bad = [l for l in out.splitlines() if l.startswith(("CUT ", "EMPTY "))]
        m = None
        for line in out.splitlines():
            if line.startswith("dialog_fit: "):
                m = line
        if m is None:
            failures.append("%s: no result (rc=%s)" % (one, p.returncode))
            print("%-16s NO RESULT rc=%s" % (one, p.returncode))
            tail = [l for l in out.splitlines() if l.strip()][-3:]
            for l in tail:
                print("    | " + l[:160])
            continue
        total += 1
        if bad:
            failures.append("%s: %d problem(s)" % (one, len(bad)))
        print("%-16s %d problem(s)" % (one, len(bad)))
        for line in bad:
            print("   " + line)
    print("%d dialog(s) measured, %d failure(s)" % (total, len(failures)))
    for f in failures:
        print("FAIL %s" % f)
    return 1 if failures else 0


if "--one" in sys.argv:
    sys.exit(child(sys.argv[sys.argv.index("--one") + 1]))
sys.exit(driver())
