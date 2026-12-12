# Frames and other evidence

Rules learned the hard way, each with the day it cost.

## A screenshot is only evidence if the window was allowed to paint (12 Dec 17:20)

`time.sleep()` inside a Qt driver does not let Qt repaint. The X server keeps the last frame
that was drawn, so `scrot` photographs the state from *before* the last layout change. Three
captures of three different builds came out byte-identical for exactly this reason, and the
frame was read as proof of a fix that was not on screen.

A driver that has to stay alive while the screen is photographed pumps events in a loop:

```python
end = time.time() + 40
while time.time() < end:
    app.processEvents()
    time.sleep(0.05)
```

And the capture is checked before it is sent: `tools/frames_unique.py` fails the build when two
frame files hold the same bytes, and it runs in `tools/pre-commit` next to the register check.

## A guard measures the surface the user sees, at every size (12 Dec 17:21)

57 panels in a 1600px main window measured clean while the same headers were cut in a 320px
side panel. Row 275's guard is now a matrix: three window widths x both languages x every
panel, plus the side panel at two widths, failing on a cut header **or** a horizontal
scrollbar.
