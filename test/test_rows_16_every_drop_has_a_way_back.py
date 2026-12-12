"""Row 16: every destructive statement DB Studio runs is journaled before it runs.

Drives each public destructive function against a backend that watches what reaches the server.
The moment a destructive statement is executed, the journal must already hold one more entry
than it did when the function was called. If it does not, that path is a one-way door.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import dbstudio

DESTRUCTIVE = re.compile(r"^\s*(DROP|TRUNCATE|KILL|ALTER\s+TABLE\s+\S+\s+DROP)", re.I)

fails = []


class Watch:
    """A backend that answers what the code asks and records every destructive statement."""

    def __init__(self, kind):
        self.kind = kind
        self.seen = []
        self.journal_before = 0
        self.violations = []

    def execute(self, sql, *a, **k):
        up = sql.upper()
        if DESTRUCTIVE.search(up):
            self.seen.append(sql)
            if len(dbstudio.UNDO_LOG) <= self.journal_before:
                self.violations.append(sql)
        # metadata the code reads before a drop
        if "SHOW CREATE VIEW" in up:
            return ([], [("v", "CREATE VIEW v AS SELECT 1")], "")
        if "SHOW CREATE PROCEDURE" in up or "SHOW CREATE FUNCTION" in up:
            return ([], [("p", "CREATE PROCEDURE p() SELECT 1")], "")
        if "SHOW CREATE EVENT" in up:
            return ([], [("e", "CREATE EVENT e ON SCHEDULE EVERY 1 DAY DO SELECT 1")], "")
        if "SHOW CREATE TABLE" in up:
            return ([], [("t", "CREATE TABLE t (\n  `id` int NOT NULL,\n"
                               "  KEY `idx_a` (`id`)\n)")], "")
        if "PG_ENUM" in up:
            return ([], [("red",), ("green",)], "")
        if "PG_INDEXES" in up:
            return ([], [("CREATE INDEX idx_a ON t USING btree (id)",)], "")
        if "INFORMATION_SCHEMA.COLUMNS" in up:
            return ([], [("col_a", "integer", "NO", None)], "")
        if "SHOW GRANTS" in up:
            return ([], [("GRANT USAGE ON *.* TO `u`@`%`",),
                         ("GRANT SELECT ON `test`.* TO `u`@`%`",)], "")
        if "SHOW CREATE TRIGGER" in up:
            return ([], [("t", "t", "CREATE TRIGGER t BEFORE INSERT ON x FOR EACH ROW SELECT 1")], "")
        if "PG_GET_TRIGGERDEF" in up:
            return ([], [("CREATE TRIGGER t BEFORE INSERT ON x FOR EACH ROW EXECUTE FUNCTION f()",)], "")
        if "INFORMATION_SCHEMA.SEQUENCES" in up:
            return ([], [("bigint", 1, 1, 1, 9223372036854775807, "NO")], "")
        return ([], [], "")


def drive(label, kind, fn, arg):
    b = Watch(kind)
    dbstudio.UNDO_LOG.clear()
    b.journal_before = 0
    try:
        fn(b, *arg)
    except Exception as e:
        fails.append("%s raised %s" % (label, e))
        return
    if not b.seen:
        fails.append("%s ran no destructive statement" % label)
        return
    if b.violations:
        fails.append("%s dropped without a journal line: %s" % (label, b.violations[0][:60]))
    if len(dbstudio.UNDO_LOG) < 1:
        fails.append("%s left the journal empty" % label)


drive("view_drop", "MySQL", dbstudio.view_drop, ("v1",))
drive("routine_drop", "MySQL", dbstudio.routine_drop, ("p1", "PROCEDURE"))
drive("event_drop", "MySQL", dbstudio.event_drop, ("e1",))
drive("drop_index (mysql)", "MySQL", dbstudio.drop_index, ("t1", "idx_a"))
drive("drop_index (pg)", "PostgreSQL", dbstudio.drop_index, ("t1", "idx_a"))
drive("alter_drop_column", "MySQL", dbstudio.alter_drop_column, ("t1", "col_a"))
drive("drop_sequence", "PostgreSQL", dbstudio.drop_sequence, ("s1",))
drive("drop_type", "PostgreSQL", dbstudio.drop_type, ("mood",))
drive("kill_session", "MySQL", dbstudio.kill_session, (42,))
drive("trigger_apply", "MySQL", dbstudio.trigger_apply,
      ("t1", "CREATE TRIGGER t1 BEFORE INSERT ON x FOR EACH ROW SELECT 1"))
drive("drop_user (mysql)", "MySQL", dbstudio.drop_user, ("u1",))

# a kill cannot be undone, but it must still leave a line: an empty journal reads as
# "nothing happened" and that is the one thing this tab must never say
dbstudio.UNDO_LOG.clear()
b = Watch("MySQL")
dbstudio.kill_session(b, 42)
irr = [e for e in dbstudio.UNDO_LOG if e.get("irreversible")]
print("kill journaled as irreversible: %d of %d" % (len(irr), len(dbstudio.UNDO_LOG)))
if not irr:
    fails.append("kill_session left no line saying it cannot be undone")

print("paths driven: 11")
for f in fails:
    print("  FAIL", f)
print("FAILS: %s" % (len(fails) if fails else "none"))
sys.exit(1 if fails else 0)
