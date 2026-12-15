#!/usr/bin/env python3
"""Row 99: the pack manager must search, refuse duplicates, and verify the source.

A pack manager downloads code and the app then runs it, so the three things this
checks are the difference between a feature and an open door:

  * search — a long index is unusable without a filter over name + description
  * duplicate names — two entries called the same thing would install over each
    other; the first wins and the rest are refused with a line that says why
  * source verification — an entry may publish a sha256; a file that does not
    match must never be installed, and an entry with no checksum installs as
    "unverified" instead of pretending

Everything runs against a real index file and real plugin files in a throwaway
HOME; nothing here talks to the network.

exit 0 = every check holds, 1 = one does not.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile

HOME = tempfile.mkdtemp(prefix="zt-pack-")
os.environ["HOME"] = HOME
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
import zterminal as ZT  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate  # noqa: E402

fails = 0
checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def plugin_file(name, body):
    path = os.path.join(HOME, name)
    with open(path, "w") as f:
        f.write(body)
    return path


GOOD = "PLUGIN_NAME = 'good'\n\ndef register(api):\n    api.add_command('good hi', lambda: None)\n"
OTHER = "PLUGIN_NAME = 'other'\n\ndef register(api):\n    api.add_command('other hi', lambda: None)\n"

good_path = plugin_file("good.py", GOOD)
other_path = plugin_file("other.py", OTHER)
good_sha = hashlib.sha256(GOOD.encode()).hexdigest()

index = {
    "plugins": [
        {"name": "good", "url": good_path, "version": "1.0",
         "sha256": good_sha, "description": "a plugin that says hi"},
        {"name": "good", "url": other_path, "version": "2.0",
         "sha256": hashlib.sha256(OTHER.encode()).hexdigest(),
         "description": "a second entry with the same name"},
        {"name": "unchecked", "url": other_path, "version": "0.1",
         "description": "no checksum published"},
        {"name": "wrongsum", "url": other_path, "version": "1.0",
         "sha256": "0" * 64, "description": "the index publishes a bad checksum"},
    ]
}
idx_path = os.path.join(HOME, "index.json")
with open(idx_path, "w") as f:
    json.dump(index, f)

entries, err = ZT.pack_load_index(idx_path)
check(not err and len(entries) == 4,
      "the index loads four entries (%d, err=%r)" % (len(entries), err))

by_name = {}
for e in entries:
    by_name.setdefault(e["name"], []).append(e)

check(by_name["good"][0].get("sha256") == good_sha,
      "the published sha256 is kept on the entry (%r)"
      % (by_name["good"][0].get("sha256", "")[:12],))
check(by_name["good"][0].get("duplicate") is False
      and by_name["good"][1].get("duplicate") is True,
      "the second entry with the same name is marked as a duplicate")
check(by_name["wrongsum"][0].get("sha256") == "0" * 64,
      "a well-formed checksum is kept even when it will not match")
check(by_name["unchecked"][0].get("sha256") == "",
      "an entry with no checksum has none, rather than a fake one")

# search: name and description, case-insensitive
found = ZT.pack_filter_entries(entries, "GOOD")
check([e["name"] for e in found] == ["good", "good"],
      "search matches the name, case-insensitively (%r)"
      % ([e["name"] for e in found],))
found = ZT.pack_filter_entries(entries, "checksum published")
check([e["name"] for e in found] == ["unchecked"],
      "search matches the description too (%r)" % ([e["name"] for e in found],))
check(len(ZT.pack_filter_entries(entries, "")) == 4,
      "an empty search shows everything")
check(ZT.pack_filter_entries(entries, "nothing-matches-this") == [],
      "a search with no hits returns nothing")

dest = os.path.join(HOME, "plugins")
os.makedirs(dest, exist_ok=True)

# a good entry with a matching checksum installs and is recorded as verified
path, err = ZT.pack_install(by_name["good"][0], dest)
check(path is not None and not err, "a matching checksum installs (%r)" % (err,))
rec = ZT.pack_installed(dest)
check(rec.get("good", {}).get("verified") is True,
      "the record says the install was verified (%r)"
      % (rec.get("good", {}).get("verified"),))
check(rec.get("good", {}).get("sha256") == good_sha,
      "and keeps the checksum it checked")

# a mismatching checksum must not install anything
before = sorted(os.listdir(dest))
path, err = ZT.pack_install(by_name["wrongsum"][0], dest)
after = sorted(os.listdir(dest))
check(path is None and "checksum mismatch" in (err or ""),
      "a wrong checksum is refused with a clear line (%r)" % (err,))
check(before == after,
      "and nothing was written (%r vs %r)" % (before, after))
check(not os.path.exists(os.path.join(dest, "wrongsum.py.part")),
      "and no .part file was left behind")

# no checksum: installs, but never claims to be verified
path, err = ZT.pack_install(by_name["unchecked"][0], dest)
rec = ZT.pack_installed(dest)
check(path is not None and not err, "an entry with no checksum installs (%r)" % (err,))
check(rec.get("unchecked", {}).get("verified") is False,
      "and its record says it was not verified")

# a duplicate entry is refused
path, err = ZT.pack_install(by_name["good"][1], dest)
check(path is None and "already called" in (err or ""),
      "a duplicate-name entry is refused (%r)" % (err,))

# and the list shows the states it has
rows = ZT.pack_status(entries, dest)
states = [(r["name"], r["state"]) for r in rows]
check(("good", "installed") in states and ("good", "duplicate") in states,
      "the list separates the installed entry from the duplicate (%r)" % (states,))

shutil.rmtree(HOME, ignore_errors=True)
sys.exit(_gate.finish("pack_index_test", checks, fails))
