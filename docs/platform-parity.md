# Platform parity: Linux and Windows

Zeyad's rule (13 Dec, 19:14): anything that is updated or closed while working on
Linux has to land in the Windows build too. This file is the gate, not the
promise.

**The rule.** A row closes only when both sides are proven, or the missing side
is its own row with its own evidence. A row that is done on one system and
missing on the other is visible by number, never by memory.

## The tag on a register row

Every row carries its state on each system:

```
platform: linux=<state> windows=<state>
```

`<state>` is one of:

| state | means |
| --- | --- |
| `closed` | built and driven on that system, with a test and a frame |
| `not proven` | the code exists on both sides but was never driven on this one |
| `missing` | the feature is absent here; the row links the row that adds it |
| `broken` | driven here and it fails; the row carries the failure |

A row with no tag is read as `linux=closed windows=not proven`, so the default
is the honest one and never a silent pass.

## What the check compares

`tools/parity_report.py` prints the difference and exits non-zero when it finds
one. Four comparisons, in order of how much they can hide:

1. **Register.** For every row: its two states, and the four lists — closed on
   both, Linux only (by number), Windows only, unstated. A row that closes with
   `windows=not proven` and no link to its own Windows row is rejected by
   `normalize_register.py --check`.

2. **Branches.** Every `if os.name == "nt"` / `sys.platform` branch under
   `src/zcode/` must have its other side present, and must name the register row
   it serves (`# Row N`). A branch with no row is a feature living on one side
   with nothing tracking it.

3. **Imports and the bundle.** Every third-party module imported at load time by
   `mainwindow.py`, `terminal.py` and `adapters.py` must be in the pip line of
   `.github/workflows/windows.yml` and collected by
   `packaging/windows/zcode.spec`. This is the class that broke the exe twice:
   QScintilla and PyYAML missing, then winpty's own data files missing.

4. **The artifact.** `ZCODE_SELFTEST=<path>` makes the built exe write, for each
   platform-gated feature, whether its dependency imports and whether its widget
   constructs. The check diffs that file against the same file from a Linux run.
   This is the only comparison that measures the shipped thing rather than the
   source, and it is the one that would have caught rows 287, 288 and 304 before
   they reached a report.

## Where it runs

- In CI on every push (Linux job: comparisons 1-3; Windows job: 3-4 on the built
  exe).
- In the hourly build, so the master carries the same list the check printed.

## State on 13 Dec 19:15

Read from the register with the same parser that produces the counts:
**261 closed · 9 carry Windows evidence in their own row** (55, 61, 73, 128, 157,
158, 221, 234, 256) · **252 closed with Linux-side evidence only**.

That is not a claim that 252 rows are broken on Windows. It says their proof is
one-sided, and it is the list this gate exists to shrink row by row.
