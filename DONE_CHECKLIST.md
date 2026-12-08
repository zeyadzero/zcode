# Done-checklist for every new tool or panel

A tool is not done until all of these are true (test/smoke_3222_icons.py enforces the icon items):

1. Icon: official logo from the bundled devicon (MIT) / simple-icons (CC0) packs when one exists and may ship (add it to assets/icons/devops, list it in TRADEMARKS.txt, add to `_OFFICIAL` in hub.py); otherwise an original glyph in icons.py (`_GLYPHS`). No letter badges.
2. Tab bar icon, Hub entry and Hub icon, in English and Arabic (add the Arabic half of the title to `AR_EN` in hub.py).
3. Inner tabs / selectors of the panel carry their own logos too (e.g. Packages ecosystems, Sec Tools sub-tabs).
4. Theme: theme colors only, checked in 2 dark + 1 light theme; no clipped tab labels or truncated headers.
5. i18n scan 0 prose flags, perf unchanged, packaged-deb run OK, honest tested/untested note.
   The scan is `python3 tools/i18n_audit.py`, and the line means its WORK figure is 0: no Arabic-able
   prose string with no Arabic and no translation call, and no untranslated data pair outside
   tools/i18n_allow.txt. Single-word technical names (bash, utf-8, json) are reported as tokens and
   stay Latin by the owner's rule - they are not prose and are not what this line counts. The scan is
   app-wide, so a tool claims this line when its own strings are at zero and the app-wide WORK number
   has not gone up because of it. The outstanding work is not asserted here: it is tracked in
   REGISTER rows 217 (the 91 prose literals) and 218 (the 88 allowlisted data pairs).
