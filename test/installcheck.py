"""Shared check for row 71's install button, so every panel inherits it.

A control can pass every check that asks whether it exists and still be laid out below
the bottom of its panel (measured: y=735 inside a 694-pixel debug panel). Every panel
test that adds an install button calls on_screen().
"""


def on_screen(panel, btn):
    """True when the button lies entirely inside its panel's own rect."""
    if btn is None or not btn.isVisible():
        return False
    tl = btn.mapTo(panel, btn.rect().topLeft())
    return tl.x() >= 0 and tl.y() >= 0 and tl.x() + btn.width() <= panel.width() \
        and tl.y() + btn.height() <= panel.height()


def where(panel, btn):
    tl = btn.mapTo(panel, btn.rect().topLeft())
    return "%d,%d %dx%d inside %dx%d" % (tl.x(), tl.y(), btn.width(), btn.height(),
                                         panel.width(), panel.height())
