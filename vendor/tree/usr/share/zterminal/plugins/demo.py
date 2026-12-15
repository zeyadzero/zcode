"""An example zterminal plugin (row 192).

A plugin is a plain .py file in either plugin folder:

    ~/.config/zterminal/plugins     (yours)
    /usr/share/zterminal/plugins    (shipped examples, this one)

It sets PLUGIN_NAME and PLUGIN_VERSION and defines register(api).
api.add_command(label, callback) adds "Plugin: <label>" to the app menu (the
hamburger), and the callback receives the running app. api.log(msg) writes a
line to plugins.log beside the plugins folder.

Copy this file into your own plugins folder and change it.
"""

PLUGIN_NAME = "demo"
PLUGIN_VERSION = "1.0"


def register(api):
    def say_hello(app):
        # Whatever has the keyboard focus; if that is a terminal, type a line
        # into it. Nothing is executed unless you press Enter.
        w = app.win.get_focus()
        if hasattr(w, "feed_child"):
            w.feed_child(b"echo hello from the demo plugin")
        api.log("say hello: typed into the focused terminal")

    api.add_command("say hello", say_hello)
