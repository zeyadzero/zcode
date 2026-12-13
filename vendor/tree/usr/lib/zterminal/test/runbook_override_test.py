#!/usr/bin/env python3
"""Save explanation must store an override only for a real edit.

0.9.302: RunbookDialog._save_expl handed the box text straight to
RB.set_override, and set_override stored anything non-empty. Pressing Save
without touching the box therefore wrote an override identical to the generated
explanation, and the step was then labelled [edited] / "Explanation: edited by
you" for a step nobody edited. The only way back was Reset to generated.

This test works on the JSON on disk, not on the screen:
  1. save with the generated text untouched  -> no "overrides" key at all
  2. save after an edit                      -> the key is there, marked edited
  3. type the generated text back, then save  -> the key is gone again

usage: runbook_override_test.py [lib-dir]
exit 0 = all three hold, 1 = one of them does not.
"""
import json
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile

LIB = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_LIB") or "/usr/lib/zterminal")
sys.path.insert(0, LIB)

import runbook_engine as RB  # noqa: E402


def overrides(meta):
    try:
        with open(meta, encoding="utf-8") as f:
            return json.load(f).get("overrides") or {}
    except (OSError, ValueError):
        return {}


def main():
    tmp = tempfile.mkdtemp(prefix="zt-ov-")
    log = os.path.join(tmp, "s1.jsonl")
    meta = os.path.join(tmp, "s1.meta.json")
    with open(log, "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "cmd", "t": 1.0, "cmd": "echo one",
                            "cwd": "/home/zeyad", "exit": 0}) + "\n")

    rows = RB.clean_steps(RB.load(log))
    if not rows:
        print("FAIL the fixture session has no steps")
        return 1
    key = RB.step_key(rows[0])
    gen = RB.generated_explanation(rows[0])

    bad = 0

    # 1. Save without touching the box.
    saved = RB.save_explanation(log, key, gen[0], gen[1])
    if saved:
        print("FAIL save without an edit reported that it saved something")
        bad += 1
    if os.path.exists(meta):
        print("FAIL save without an edit wrote %s" % meta)
        bad += 1
    step = [r for r in RB.annotated_steps(log) if r["key"] == key][0]
    if step.get("edited"):
        print("FAIL the step is marked edited after a save with no edit")
        bad += 1
    if step["shown"]["en"] != gen[0] or step["shown"]["ar"] != gen[1]:
        print("FAIL the shown explanation is not the generated one")
        bad += 1

    # 2. Save a real edit.
    edited = gen[0] + " (my own note)"
    saved = RB.save_explanation(log, key, edited, gen[1])
    if not saved:
        print("FAIL a real edit was not saved")
        bad += 1
    ov = overrides(meta)
    if key not in ov:
        print("FAIL the override key is missing from the meta file")
        bad += 1
    step = [r for r in RB.annotated_steps(log) if r["key"] == key][0]
    if not step.get("edited"):
        print("FAIL the edited step is not marked edited")
        bad += 1
    if step["shown"]["en"] != edited:
        print("FAIL the edited text is not the one shown")
        bad += 1

    # 3. Type the generated text back and save: the override goes away.
    saved = RB.save_explanation(log, key, gen[0], gen[1])
    if saved:
        print("FAIL typing the generated text back reported a save")
        bad += 1
    if key in overrides(meta):
        print("FAIL the old override survived the generated text being typed back")
        bad += 1
    step = [r for r in RB.annotated_steps(log) if r["key"] == key][0]
    if step.get("edited"):
        print("FAIL the step is still marked edited")
        bad += 1

    if bad:
        print("runbook_override_test: %d failure(s)" % bad)
    return _gate.finish("runbook_override_test", 3, bad,
                        "3 checks: no override without an edit, an override "
                        "for a real edit, none again once the text matches")


if __name__ == "__main__":
    sys.exit(main())
