Writing a zterminal plugin
==========================

Drop a .py file in this folder (system examples) or in
~/.config/zterminal/plugins (yours), then press "Reload plugins" in the
Plugins dialog (hamburger > Plugins).

The smallest working plugin:

    PLUGIN_NAME = "hello"
    PLUGIN_VERSION = "1.0"

    def register(api):
        api.add_command("say hi", lambda app: api.log("hi"))

What the app reads:
  PLUGIN_NAME      the name shown in the Plugins dialog
  PLUGIN_VERSION   the version shown after the name
  register(api)    required; called once at startup and on reload

api.add_command(label, callback) puts "Plugin: <label>" in the hamburger menu.
The callback gets the running app; api.log(msg) appends to plugins.log next to
the plugins folder. A plugin that raises is listed as an error and never stops
the app from starting.

demo.py and notes.py in this folder are working examples - copy either one.
