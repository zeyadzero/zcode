"""Text DSL for ER diagrams (dbdiagram.io parity, row 197).

The canvas in erdcanvas.py already draws a real ERD, but its data came only
from a live SQL connection. This module turns a text description into the same
model, so a diagram can be written down, kept in a file and drawn with no
server at all.

Grammar (a working subset of dbdiagram.io / DBML):

    // comment
    Table users {
      id integer [pk, increment]
      email varchar(255) [not null, unique]
      org_id integer [ref: > orgs.id]
    }

    Table orgs {
      id integer [pk]
      name varchar(120)
    }

    Ref: users.org_id > orgs.id        // also < and -

Every parse error carries the line and the column it was found at, because a
diagram that silently drops a table is worse than one that refuses to draw.

Pure Python, no Qt, so it can be tested on its own.
"""
import re

REL_MANY_TO_ONE = ">"
REL_ONE_TO_MANY = "<"
REL_ONE_TO_ONE = "-"

_TABLE_RE = re.compile(r"^\s*[Tt]able\s+([A-Za-z_][\w$]*)\s*(?:as\s+([A-Za-z_][\w$]*))?\s*\{\s*$")
_REF_RE = re.compile(r"^\s*[Rr]ef\s*:?\s*([A-Za-z_][\w$]*)\s*\.\s*([A-Za-z_][\w$]*)\s*([<>-])\s*"
                     r"([A-Za-z_][\w$]*)\s*\.\s*([A-Za-z_][\w$]*)\s*$")
_COL_RE = re.compile(r"^\s*([A-Za-z_][\w$]*)\s+([A-Za-z_][\w$]*(?:\s*\([^)]*\))?)\s*(\[[^\]]*\])?\s*$")
_REF_FLAG_RE = re.compile(r"^ref\s*:\s*([<>-])\s*([A-Za-z_][\w$]*)\s*\.\s*([A-Za-z_][\w$]*)$", re.I)


class DslError(Exception):
    """A parse error that knows where it happened (1-based line and column)."""

    def __init__(self, line, col, msg):
        self.line = line
        self.col = col
        self.msg = msg
        super().__init__("line %d column %d: %s" % (line, col, msg))


# Table-level note: DBML's Note: 'text' (single or double quotes).
# Where a box sits, kept in the text itself so the layout travels with the schema:
#   // @pos users 60 120
_POS_RE = re.compile(r"""^\s*//\s*@pos\s+(\S+)\s+(-?[0-9]+(?:\.[0-9]+)?)\s+(-?[0-9]+(?:\.[0-9]+)?)\s*$""")

# TableGroup: DBML's way of naming a set of tables as one block
# enum: DBML's named set of values
# indexes block inside a table:
#   indexes {
#     (a, b) [pk]
#     c [unique, name: idx_c]
#   }
_IDX_START = re.compile(r"""^\s*indexes\s*\{\s*$""", re.IGNORECASE)
_IDX_ENTRY = re.compile(r"""^\s*(\([^)]*\)|\S+)\s*(?:\[([^\]]*)\])?\s*$""")

_ENUM_RE = re.compile(r"""^\s*enum\s+(\S+)\s*\{\s*$""", re.IGNORECASE)

_GROUP_RE = re.compile(r"""^\s*TableGroup\s+(\S+)\s*\{\s*$""", re.IGNORECASE)

_NOTE_RE = re.compile(r"""^\s*Note\s*:\s*(?:'([^']*)'|"([^"]*)"|(\S.*))?\s*$""", re.IGNORECASE)


def _strip_comment(raw):
    """Remove a // comment, keeping the column numbering of the rest intact."""
    in_str = None
    for i, ch in enumerate(raw):
        if in_str:
            if ch == in_str:
                in_str = None
        elif ch in "'\"":
            in_str = ch
        elif ch == "/" and raw[i:i + 2] == "//":
            return raw[:i]
    return raw


def _split_flags(body):
    """Split the inside of [...] on commas that are not inside quotes."""
    out, cur, in_str = [], [], None
    for ch in body:
        if in_str:
            cur.append(ch)
            if ch == in_str:
                in_str = None
        elif ch in "'\"":
            in_str = ch
            cur.append(ch)
        elif ch == ",":
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return [f for f in out if f]


def parse(text):
    """Parse DBML-ish text.

    Returns dict(tables={name: [ {name, type, flags:[...], pk, ref} ]},
                 fks=[(table, col, ref_table, ref_col, rel)],
                 aliases={alias: name}).
    Raises DslError with .line/.col/.msg on the first problem found.
    """
    tables = {}
    notes = {}                # table -> note text, DBML's table-level Note
    indexes = {}              # table -> [ {cols, pk, unique, name, line} ]
    cur_idx = None            # table whose indexes block is open
    enums = {}                # enum name -> [values]
    enum_at = {}              # enum name -> line
    cur_enum = None
    groups = {}               # group name -> [tables]
    group_at = {}             # group name -> line number
    cur_group = None
    positions = {}            # table -> (x, y) from a // @pos line
    pos_at = {}               # table -> line number of that @pos, for the error
    order = []
    aliases = {}
    opened = {}               # table -> (line, col) where it was declared
    fks = []                  # (table, col, ref_table, ref_col, rel, line, col)
    current = None            # table name being read
    current_alias = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        mpos = _POS_RE.match(raw)
        if mpos:
            positions[mpos.group(1)] = (float(mpos.group(2)), float(mpos.group(3)))
            pos_at[mpos.group(1)] = lineno
            continue
        line = _strip_comment(raw)
        if not line.strip():
            continue
        if current is None:
            m = _ENUM_RE.match(line)
            if m:
                cur_enum = m.group(1)
                enums[cur_enum] = []
                enum_at[cur_enum] = lineno
                continue
            if cur_enum is not None:
                if line.strip().startswith("}"):
                    if not enums[cur_enum]:
                        raise DslError(enum_at[cur_enum], 1,
                                       "enum %r has no values" % cur_enum)
                    cur_enum = None
                    continue
                for _v in line.replace(",", " ").split():
                    enums[cur_enum].append(_v)
                continue
            m = _GROUP_RE.match(line)
            if m:
                cur_group = m.group(1)
                groups[cur_group] = []
                group_at[cur_group] = lineno
                continue
            if cur_group is not None:
                if line.strip().startswith("}"):
                    cur_group = None
                    continue
                groups[cur_group].append(line.strip())
                continue
            m = _TABLE_RE.match(line)
            if m:
                current = m.group(1)
                current_alias = m.group(2)
                if current in tables:
                    raise DslError(lineno, line.index(current) + 1,
                                   "table %r is defined twice" % current)
                tables[current] = []
                opened[current] = (lineno, line.index(m.group(1)) + 1)
                order.append(current)
                if current_alias:
                    aliases[current_alias] = current
                continue
            m = _REF_RE.match(line)
            if m:
                t, c, rel, rt, rc = m.groups()
                fks.append((t, c, rt, rc, rel, lineno, line.index(m.group(1)) + 1))
                continue
            raise DslError(lineno, len(line) - len(line.lstrip()) + 1,
                           "expected 'Table <name> {' or 'Ref: a.col > b.col'")
        # inside a table body
        if cur_idx is not None:
            if line.strip().startswith("}"):
                cur_idx = None
                continue
            mi = _IDX_ENTRY.match(line)
            if not mi:
                raise DslError(lineno, 1, "expected an index entry: 'col' or '(a, b) [pk]'")
            _cols = [c.strip() for c in mi.group(1).strip("() ").split(",") if c.strip()]
            _flags = [f.strip().lower() for f in (mi.group(2) or "").split(",") if f.strip()]
            _nm = None
            for _f in _flags:
                if _f.startswith("name:"):
                    _nm = _f.split(":", 1)[1].strip()
            indexes.setdefault(cur_idx, []).append(
                {"cols": _cols, "pk": "pk" in _flags, "unique": "unique" in _flags,
                 "name": _nm, "line": lineno})
            continue
        if _IDX_START.match(line):
            cur_idx = current
            indexes.setdefault(current, [])
            continue
        mnote = _NOTE_RE.match(line)
        if mnote:
            _g1, _g2, _g3 = mnote.groups()
            text_ = _g1 if _g1 is not None else _g2
            if text_ is None:
                raise DslError(lineno, line.index("Note") + 1,
                               "a note needs its text in quotes: Note: 'text'")
            notes[current] = text_
            continue
        if line.strip().startswith("}"):
            current = None
            current_alias = None
            continue
        m = _COL_RE.match(line)
        if not m:
            raise DslError(lineno, len(line) - len(line.lstrip()) + 1,
                           "expected '<column> <type> [flags]' or '}'")
        name, ctype, flagbody = m.group(1), m.group(2).replace(" ", ""), m.group(3)
        col = {"name": name, "type": ctype, "flags": [], "pk": False, "ref": None}
        if flagbody:
            inner = flagbody[1:-1]
            base = line.index("[") + 2
            for flag in _split_flags(inner):
                low = " ".join(flag.lower().split())
                if low in ("pk", "primary key"):
                    col["pk"] = True
                    col["flags"].append("pk")
                elif low in ("not null", "null", "unique", "increment", "index"):
                    col["flags"].append(low)
                elif low.startswith("ref"):
                    # match on the original text: lowercasing would fold table names
                    rm = _REF_FLAG_RE.match(" ".join(flag.split()))
                    if not rm:
                        raise DslError(lineno, line.lower().index("ref") + 1,
                                       "a ref needs the shape 'ref: > table.column'")
                    rel, rt, rc = rm.group(1), rm.group(2), rm.group(3)
                    col["ref"] = (rt, rc, rel, lineno,
                                  (line.lower().find("ref") if line.lower().find("ref") >= 0 else 0) + 1)
                elif low.startswith("note"):
                    col["flags"].append(flag)
                else:
                    where = line.lower().find(flag.split()[0].lower())
                    raise DslError(lineno, (where if where >= 0 else base) + 1,
                                   "unknown column setting %r" % flag)
        tables[current].append(col)
    if current is not None:
        ln, cl = opened.get(current, (1, 1))
        raise DslError(ln, cl, "table %r is never closed with '}'" % current)
    if not tables:
        raise DslError(1, 1, "no tables found - write 'Table name { ... }'")

    # fold column-level refs into the edge list, resolve aliases
    for t in order:
        for col in tables[t]:
            if col["ref"]:
                rt, rc, rel, ln, cl = col["ref"]
                fks.append((t, col["name"], rt, rc, rel, ln, cl))
    resolved, seen = [], set()
    for t, c, rt, rc, rel, ln, cl in fks:
        t2 = aliases.get(t, t)
        rt2 = aliases.get(rt, rt)
        if t2 not in tables:
            raise DslError(ln, cl, "ref points at unknown table %r" % t)
        if rt2 not in tables:
            raise DslError(ln, cl, "ref points at unknown table %r" % rt)
        cols_t = [x["name"] for x in tables[t2]]
        if c not in cols_t:
            raise DslError(ln, cl, "ref uses unknown column %s.%s" % (t2, c))
        if rc not in [x["name"] for x in tables[rt2]]:
            raise DslError(ln, cl, "ref uses unknown column %s.%s" % (rt2, rc))
        key = (t2, c, rt2, rc)
        if key in seen:
            continue          # the same edge written twice (column flag + Ref line)
        seen.add(key)
        resolved.append((t2, c, rt2, rc, rel))
    if cur_enum is not None:
        raise DslError(enum_at[cur_enum], 1, "enum %r is never closed with '}'" % cur_enum)
    for _g, _mem in groups.items():
        for _t in _mem:
            if _t not in tables:
                raise DslError(group_at[_g], 1,
                               "TableGroup %r names unknown table %r" % (_g, _t))
    for _t, _ln in pos_at.items():
        if _t not in tables:
            raise DslError(_ln, 1, "@pos names unknown table %r" % _t)
    for _t, _lst in indexes.items():
        for _e in _lst:
            for _c in _e["cols"]:
                if _c not in [x["name"] for x in tables.get(_t, [])]:
                    raise DslError(_e["line"], 1,
                                   "index names unknown column %s.%s" % (_t, _c))
    if cur_idx is not None:
        raise DslError(1, 1, "an indexes block is never closed with '}'")
    return {"tables": tables, "order": order, "fks": resolved, "aliases": aliases,
            "notes": notes, "positions": positions, "groups": groups,
            "enums": enums, "indexes": indexes}


def many_to_many(model):
    """[(left, junction, right)] for the tables that only exist to join two others.

    A junction is a table whose key is made of two foreign keys pointing at two different
    tables: `user_roles(user_id -> users.id, role_id -> roles.id)`. Drawing its two edges
    says "two one-to-many" when the model means one many-to-many, which is the difference
    the row is about. A table with a single foreign key is not a junction, and neither is
    one whose two foreign keys point at the same table (that is a tree, not a join).
    """
    by_table = {}
    for t, c, rt, rc, _rel in model["fks"]:
        by_table.setdefault(t, []).append((c, rt, rc))
    pk = {}
    for name, cols in model["tables"].items():
        pk[name] = [c["name"] for c in cols if c.get("pk")]
    out = []
    for name in model["order"]:
        fks = by_table.get(name) or []
        targets = {rt for _c, rt, _rc in fks}
        if len(fks) < 2 or len(targets) != 2:
            continue
        fk_cols = {c for c, _rt, _rc in fks}
        key_cols = set(pk.get(name) or [])
        # the joining columns have to be the key (or the whole table): otherwise this is a
        # real table that happens to hold two references, and flattening it would hide it
        if key_cols and not key_cols.issubset(fk_cols):
            continue
        other = [c["name"] for c in model["tables"][name] if c["name"] not in fk_cols]
        if len(other) > 2:      # payload columns: a real entity, not a link table
            continue
        left, right = sorted(targets)
        out.append((left, name, right))
    return out


def to_canvas_model(model):
    """Shape the parse result the way erdcanvas.ErdScene.show_tables expects."""
    columns = {}
    fk_cols = {}
    for name in model["order"]:
        cols = model["tables"][name]
        # erdcanvas.TableBox wants (name, type, notnull, pk)
        columns[name] = [(c["name"], c["type"], "not null" in c["flags"], c["pk"]) for c in cols]
    for t, c, rt, rc, rel in model["fks"]:
        fk_cols.setdefault(t, {})[c] = (rt, rc)
    return model["order"], columns, model["fks"], fk_cols
