"""A second example zterminal plugin (row 192): it writes a file.

Same shape as demo.py - PLUGIN_NAME, PLUGIN_VERSION, register(api) - but this
one shows file work instead of typing into the terminal.
"""

import os
import time

PLUGIN_NAME = "notes"
PLUGIN_VERSION = "1.0"

PATH = os.path.expanduser("~/.config/zterminal/notes.txt")


def register(api):
    def add_note(app):
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        with open(PATH, "a") as f:
            f.write("%s  a note from the notes plugin\n"
                    % time.strftime("%Y-%m-%d %H:%M"))
        api.log("add a note: wrote %s" % PATH)

    api.add_command("add a note", add_note)
