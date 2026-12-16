"""Row 9: :name parameters are found where they are code, and only there.

The dialog asks for every :name in the statement before the run, and the driver binds the values.
What it must not do is ask for a name that is inside a string, a comment or a PostgreSQL
dollar-quoted body - and must not substitute a value into any of those.
"""
import sys
sys.path.insert(0, "src")
from zcode import dbclient as D

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

F, B = D.find_params, D.bind_params

# found where they are code
ck(F("SELECT * FROM t WHERE a=:a AND b=:b") == ["a", "b"], "two names, in order", F("SELECT * FROM t WHERE a=:a AND b=:b"))
ck(F("SELECT * FROM t WHERE a=:a AND b=:a") == ["a"], "a repeated name is asked once", F("SELECT a=:a, b=:a"))
ck(F("SELECT * FROM t WHERE n LIKE :p || '%'") == ["p"], "a name before a concatenated literal", "")
ck(F("SELECT x::text FROM t WHERE id=:v") == ["v"], "a PostgreSQL cast is not a parameter", F("SELECT x::text FROM t WHERE id=:v"))
ck(F("SELECT a:=1") == [], "an assignment is not a parameter", F("SELECT a:=1"))
ck(F("SELECT * FROM t WHERE s = ':a'") == [], "a name inside a string literal", F("WHERE s = ':a'"))
ck(F("SELECT 'it''s :a', :b") == ["b"], "a name after an escaped quote", F("SELECT 'it''s :a', :b"))

# and not where they are not code
ck(F("SELECT 1 -- :a in a comment\n, :b") == ["b"], "a name in a -- comment is not asked for", F("SELECT 1 -- :a in a comment\n, :b"))
ck(F("SELECT /* :a */ :b") == ["b"], "a name in a /* */ comment is not asked for", F("SELECT /* :a */ :b"))
ck(F("SELECT $$ :a $$, :b") == ["b"], "a name in a $$ body is not asked for", F("SELECT $$ :a $$, :b"))
ck(F("SELECT $f$ :a $f$, :b") == ["b"], "a name in a tagged $f$ body is not asked for", "")

# binding: the value goes in as a driver parameter, never into the text
sql, args = B("SELECT * FROM t WHERE a=:a", {"a": 5}, "SQLite")
ck(sql == "SELECT * FROM t WHERE a=?" and args == [5], "SQLite binds a ? and the value travels separately", (sql, args))
sql, args = B("SELECT * FROM t WHERE a=:a", {"a": "x'; DROP TABLE t; --"}, "MySQL")
ck(sql == "SELECT * FROM t WHERE a=%s" and args == ["x'; DROP TABLE t; --"], "a value with quotes is never pasted in", (sql, args))
sql, args = B("SELECT 1 -- :a\n, :b", {"a": 1, "b": 2}, "SQLite")
ck(sql == "SELECT 1 -- :a\n, ?" and args == [2], "a commented name is left alone in the text", (sql, args))
sql, args = B("SELECT $$ :a $$, :b", {"a": 1, "b": 2}, "SQLite")
ck(sql == "SELECT $$ :a $$, ?" and args == [2], "a $$ body is left alone in the text", (sql, args))

# values are typed, not all strings
ck(D.param_value("") is None, "an empty box is NULL", repr(D.param_value("")))
ck(D.param_value("42") == 42 and isinstance(D.param_value("42"), int), "digits are a number", repr(D.param_value("42")))
ck(D.param_value("4.5") == 4.5, "a decimal is a float", repr(D.param_value("4.5")))
ck(D.param_value("  abc ") == "abc", "text is text", repr(D.param_value("  abc ")))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
