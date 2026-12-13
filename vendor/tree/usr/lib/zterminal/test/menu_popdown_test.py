#!/usr/bin/env python3
"""A menu row that opens a dialog must close the menu first.

0.9.293: the hamburger's ScrollMenuButton activated the action and popped the
popover down afterwards. For an action that opens a modal dialog the popdown
never took effect, so the menu stayed on top of the dialog and covered its
right side, and the dialog could not be clicked (MENU-POPOVER-1). The fix is
ordering, so this checks the order in the source: inside _activate, the
popdown call must come before the activate call.

usage: menu_popdown_test.py [path-to-zterminal.py]
exit 0 = the order is right, 1 = the popover is closed too late (or not at all).
"""
import os
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")


def body_of(text, name):
    i = text.find("def %s(" % name)
    if i < 0:
        return None
    j = i + 1
    while True:
        j = text.find("\n    def ", j)
        if j < 0:
            return text[i:]
        return text[i:j]


def main():
    text = open(SRC, encoding="utf-8").read()
    body = body_of(text, "_activate")
    if body is None:
        print("FAIL _activate not found in %s" % SRC)
        return 1
    bad = 0
    pop = body.find("self._pop.popdown()")
    act = body.find("act.activate(")
    if pop < 0:
        print("FAIL _activate never pops the menu down")
        bad += 1
    elif act < 0:
        print("FAIL _activate never activates the action")
        bad += 1
    elif pop > act:
        line = body[:pop].count("\n") + 1
        print("FAIL the popdown is after act.activate (offset line %d): the "
              "menu stays over the dialog" % line)
        bad += 1
    else:
        print("PASS the menu closes before the action runs")
    # one assertion: the popdown comes before the action is activated
    return _gate.finish("menu_popdown_test", 1, bad)


if __name__ == "__main__":
    sys.exit(main())
