"""Row 197: a join table is recognised as one many-to-many, not two one-to-manys.

The row's first open item was "many-to-many (needs a junction table, not an FK)". The model
already carries every foreign key, so the junction is derivable: a table whose key is two
foreign keys pointing at two different tables. This pins that reading, including the three
cases that must NOT be read as a junction.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import erddsl  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


DSL = """Table users {
  id int [pk]
  name varchar
}
Table roles {
  id int [pk]
  name varchar
}
Table user_roles {
  user_id int [pk, ref: > users.id]
  role_id int [pk, ref: > roles.id]
}
Table posts {
  id int [pk]
  author int [ref: > users.id]
}
Table follows {
  a int [pk, ref: > users.id]
  b int [pk, ref: > users.id]
}
Table enrollments {
  student_id int [pk, ref: > users.id]
  course_id int [pk, ref: > roles.id]
  grade varchar
  term varchar
  note varchar
}
Table memberships {
  id int [pk]
  user_id int [ref: > users.id]
  role_id int [ref: > roles.id]
  since date
  note varchar
  level int
}
"""
m = erddsl.parse(DSL)
found = erddsl.many_to_many(m)
names = {(l, j, r) for l, j, r in found}
check("the join table is read as one many-to-many", ("roles", "user_roles", "users") in names, names)
check("a table with one foreign key is not a junction",
      not any(j == "posts" for _l, j, _r in found), names)
check("two foreign keys into the SAME table are not a junction",
      not any(j == "follows" for _l, j, _r in found), names)
check("a real table holding two references is not flattened into a junction",
      not any(j == "memberships" for _l, j, _r in found), names)
# its key IS the two foreign keys, so only the payload rule keeps it a real table
check("a key of two foreign keys plus real columns stays a table",
      not any(j == "enrollments" for _l, j, _r in found), names)
check("exactly one junction was found", len(found) == 1, found)

# the left/right order is stable, so the canvas can draw the same edge twice without flipping
check("left and right are ordered, not arbitrary", ("roles", "user_roles", "users") in names)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
