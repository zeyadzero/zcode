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

## When a test fails, prove the test before touching the code (12 Dec 17:28)

Three failures in one day were the instrument, not the program: `pdftotext` prints `fi` as the
single glyph `ﬁ` so a substring check missed it; `ast.dump()` writes `attr='append'`, so a
scanner looking for `UNDO_LOG.append` reported 11 of 22; `time.sleep()` without
`processEvents()` photographed a stale window. Each looked like a defect in the thing being
measured.

So the first move on a red test is to print what the tool actually produced — the extracted
text, the dump, the pixels — and check the check. Only then look at the code.

## Anything wider than the page is dropped in silence (12 Dec 17:30)

`QTextDocument` does not honour `width="100%"` on an image, and it does not scale an image that
is wider than the page — it leaves it off the page. A 2000px picture simply was not in the PDF,
with no error anywhere.

So every element that can overflow is measured before it is trusted: images get an explicit
pixel width taken from the page being printed to, and the exported file is read back
(`pdfimages -list`, `pdftotext`) rather than assumed.
