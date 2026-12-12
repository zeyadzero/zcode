"""Row 140 -- users and roles are reachable from the tree, not only from a dialog.

The row's gap: dbadminui.UsersDialog existed but had no node, so users were the one kind of
object you could not reach by walking the tree. Now every engine that has a database node gets a
"Users & Roles" group, and each user in it opens the users dialog (kind "role", which the app
already maps to open_users).

Run: xvfb-run -a python3 test/test_rows_140_users_in_tree.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbtree  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


class Stub(object):
    """A MariaDB connection: no schemas level, one database, two users."""
    kind = "MySQL"
    def __init__(self):
        self.executed = []
    def list_databases(self):
        return ["shop"]
    def list_tables(self):
        return ["orders"]
    def execute(self, sql):
        self.executed.append(sql)
        if sql.strip().upper().startswith("SELECT USER"):
            return (["User", "Host", "Super_priv"],
                    [("root", "localhost", "Y"), ("shop", "%", "N")], "")
        return [], [], ""


b = Stub()
kids = dbtree.load_children(b, {"conn": "shop", "kind": "database", "database": "shop"})
keys = [k["data"].get("group") for k in kids if isinstance(k.get("data"), dict)]
print("   groups on a MariaDB database node: %s" % keys)
check("140 a Users & Roles group is on the tree", "users" in keys, True)

grp = [k for k in kids if isinstance(k.get("data"), dict) and k["data"].get("group") == "users"][0]
check("140 the group is labelled Users & Roles", "Users" in grp["label"] or "المستخدمون" in grp["label"], True, extra=grp["label"])

# expanding it lists the users the server knows
users = dbtree.load_children(b, {"conn": "shop", "kind": "group", "group": "users",
                                 "database": "shop", "node_group": True})
names = [u["label"] for u in users]
print("   users listed: %s" % names)
check("140 both users are listed", names, ["root", "shop"])
check("140 each one opens the users dialog", [u["data"].get("kind") for u in users],
      ["role", "role"])
check("140 and each carries its name", [u["data"].get("name") for u in users], ["root", "shop"])
check("140 a tooltip says what the row means", users[0].get("tip"), "localhost, Y")

# the app maps kind "role" to the users dialog (that binding is what makes the node usable)
src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "dbclient.py"), encoding="utf-8").read()
check("140 kind role opens the users dialog", 'elif kind == "role":\n            self.open_users(conn)' in src, True)

# a server that refuses the read shows a note instead of an empty group
class NoUsers(Stub):
    def execute(self, sql):
        raise RuntimeError("permission denied")
b2 = NoUsers()
kids2 = dbtree.load_children(b2, {"conn": "shop", "kind": "group", "group": "users",
                                  "database": "shop", "node_group": True})
labs = [k["label"] for k in kids2]
print("   refused read produced: %s" % labs)
check("140 a refused read is a visible note", any("permission denied" in x for x in labs), True, extra=str(labs)[:90])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
