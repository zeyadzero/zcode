"""Row 276: the user picks a tab's icon instead of taking the automatic one.

The automatic icon is a drawing per tool (toolglyphs / toolicons) or a plugin's named motif.
This adds the last word: a choice the user makes per tab, stored in QSettings by the tab's
English name so it survives a language switch, and cleared by "go back to the automatic one".

Only a motif name that `toolicons.glyph_named` recognises is stored; anything else is ignored
rather than saved as a broken choice.
"""
from . import toolicons

SETTINGS_KEY = "tab_icon_choices"          # {english tab name: motif}


def _settings():
    from PyQt5.QtCore import QSettings
    return QSettings("Zeyad", "Z Code")


def _all():
    raw = _settings().value(SETTINGS_KEY) or {}
    if isinstance(raw, str):               # QSettings hands back a str when it stored one
        return {}
    return dict(raw)


def english_name(label):
    """The English half of an "EN | AR" label, which is what a choice is keyed by."""
    if not label:
        return ""
    return label.split("|")[0].strip()


def get_choice(label):
    """The motif the user picked for this tab, or '' when they left it automatic."""
    import os
    if os.environ.get("ZC_MUTATE_276") == "1":
        return ""          # the state row 276 was about: the pick is stored and never read back
    name = english_name(label)
    motif = _all().get(name, "")
    return toolicons.glyph_named(motif)


def set_choice(label, motif):
    """Store (or clear, with an empty motif) the user's pick for this tab."""
    name = english_name(label)
    if not name:
        return False
    good = toolicons.glyph_named(motif)
    d = _all()
    if good:
        d[name] = good
    else:
        d.pop(name, None)
    _settings().setValue(SETTINGS_KEY, d)
    return True


def choices():
    return dict(_all())


def clear_all():
    _settings().setValue(SETTINGS_KEY, {})
