"""Extensions: small Python files that add commands to the notes panel.

A file in <library>/.zcode/extensions/ that defines `register(api)` is offered the
API below and can add commands, read and write notes, and say something on the
status line. Nothing is sandboxed: an extension runs inside Z Code with the same
reach as the app, which is why the panel names the file it loaded and refuses to
load anything with a syntax error instead of half-running it.
"""
import os
import traceback


class ExtensionError(Exception):
    """An extension that could not be loaded, with the file that caused it."""


class Api:
    """What an extension is handed. Small on purpose: everything here is something
    the panel itself does."""

    def __init__(self, vault, status=None, current=None):
        self.vault = vault
        self._status = status
        self._current = current
        self.commands = []

    # -- what an extension can do --------------------------------------
    def add_command(self, name, run, keys=""):
        """Offer a command in the palette: `run()` is called with no arguments."""
        if not callable(run):
            raise ExtensionError("the command %r has nothing to run" % name)
        self.commands.append({"name": name, "run": run, "keys": keys})
        return run

    def current_note(self):
        """The note open in the panel, or "" when none is. A command that cannot
        tell which note is open cannot act on the one the person is looking at."""
        try:
            return (self._current() or "") if callable(self._current) else ""
        except Exception:
            return ""

    def list_notes(self):
        return self.vault.notes()

    def read_note(self, rel):
        return self.vault.read(rel)

    def write_note(self, rel, text):
        return self.vault.write(rel, text)

    def say(self, text):
        """Say something on the panel's status line."""
        if self._status is not None:
            try:
                self._status.setText(str(text))
            except Exception:
                pass
        return text


def extension_dir(vault_root):
    return os.path.join(vault_root, ".zcode", "extensions")


def discover(vault_root):
    """The extension files in a library, sorted so loading order is predictable."""
    d = extension_dir(vault_root)
    try:
        names = [f for f in os.listdir(d) if f.endswith(".py") and not f.startswith("_")]
    except OSError:
        return []
    return [os.path.join(d, f) for f in sorted(names)]


def load(vault, status=None, current=None):
    """Run every extension in the library and collect what they registered.

    Returns (commands, problems). A file that fails to load is reported in
    `problems` and skipped: one broken extension does not stop the others, and it
    never stops the panel."""
    api = Api(vault, status, current)
    problems = []
    for path in discover(vault.root):
        name = os.path.basename(path)
        try:
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
        except OSError as e:
            problems.append((name, "could not be read: %s" % e))
            continue
        space = {"__name__": "zcode_extension_%s" % name[:-3], "__file__": path}
        try:
            exec(compile(source, path, "exec"), space)
        except Exception:
            problems.append((name, traceback.format_exc(limit=2).strip().splitlines()[-1]))
            continue
        register = space.get("register")
        if not callable(register):
            problems.append((name, "no register(api) function"))
            continue
        before = len(api.commands)
        try:
            register(api)
        except Exception:
            problems.append((name, traceback.format_exc(limit=2).strip().splitlines()[-1]))
            del api.commands[before:]
    return api.commands, problems


def run_command(command):
    """Run one command an extension added, turning a crash into a sentence."""
    try:
        command["run"]()
        return None
    except Exception as e:
        return "%s: %s" % (type(e).__name__, e)
