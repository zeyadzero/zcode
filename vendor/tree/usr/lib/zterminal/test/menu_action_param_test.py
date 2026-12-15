#!/usr/bin/env python3
"""A menu row that carries a parameter must keep it.

0.9.310: the hamburger's Themes submenu built rows from Gio.Menu items and read
only MENU_ATTRIBUTE_ACTION. Gio keeps the parameter in MENU_ATTRIBUTE_TARGET, so
"app.theme::tokyo" arrived as "app.theme", _activate called activate(None) on a
string-typed action, GLib refused it silently, and all 11 theme rows in all
three menus did nothing when clicked.

This is a source check, the same shape as menu_popdown_test: ScrollMenuButton._add
must read MENU_ATTRIBUTE_TARGET and put the value back in the "::" form that
_activate splits on.

usage: menu_action_param_test.py [path-to-zterminal.py]
exit 0 = the parameter survives the menu build, 1 = it is dropped again.
"""
import os
import sys

SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")


def body_of(text, cls, name):
    base = text.find("class %s(" % cls)
    if base < 0:
        return None
    i = text.find("def %s(" % name, base)
    if i < 0:
        return None
    j = text.find("\n    def ", i + 1)
    # a method that ends the class runs to the end of the file, and the next
    # class's code would answer for it: stop at the first top-level definition
    k = text.find("\nclass ", i + 1)
    d = text.find("\ndef ", i + 1)
    ends = [x for x in (j, k, d) if x > 0]
    return text[i:] if not ends else text[i:min(ends)]


def main():
    try:
        text = open(SRC, encoding="utf-8").read()
    except OSError as e:
        print("FAIL cannot read %s: %s" % (SRC, e))
        return 1

    add = body_of(text, "ScrollMenuButton", "_add")
    act = body_of(text, "ScrollMenuButton", "_activate")
    checks = 0
    bad = 0

    checks += 1
    if not add:
        print("FAIL ScrollMenuButton._add not found")
        bad += 1
    checks += 1
    if not act:
        print("FAIL ScrollMenuButton._activate not found")
        bad += 1
    if add and act:
        checks += 1
        if "Gio.MENU_ATTRIBUTE_TARGET" in add:
            print("PASS _add reads the action parameter (MENU_ATTRIBUTE_TARGET)")
        else:
            print("FAIL _add reads only MENU_ATTRIBUTE_ACTION: the parameter "
                  "in TARGET is dropped and every parameterised row calls "
                  "activate(None)")
            bad += 1
        checks += 1
        if 'detailed + "::"' in add or "detailed + '::'" in add:
            print("PASS _add puts the parameter back in the '::' form")
        else:
            print("FAIL _add never builds the '::' form _activate splits on")
            bad += 1
        checks += 1
        if '"::"' in act or "'::'" in act:
            print("PASS _activate splits the '::' form")
        else:
            print("FAIL _activate does not split the '::' form")
            bad += 1
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
