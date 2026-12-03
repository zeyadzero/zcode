"""Context-aware SQL completion (3.90.4). Pure functions, no Qt: suggest(text, pos, schema, kind)
returns (prefix_length, [items]) for the cursor position.

schema = {"tables": [names], "columns": {table_lower: [column names]} or callable(table)->[names]}
Rules:
  alias.|  or  table.|    -> that table's columns (aliases come from FROM / JOIN / UPDATE / INTO)
  schema.|                 -> tables of that schema
  after FROM JOIN INTO UPDATE TABLE (and "," in a FROM list) -> tables
  elsewhere in a statement -> columns of the tables used in the statement, aliases, functions, keywords
"""
import re

KEYWORDS = [
    "SELECT", "FROM", "WHERE", "AND", "OR", "NOT", "IN", "IS", "NULL", "LIKE", "BETWEEN", "EXISTS",
    "JOIN", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN", "ON", "USING", "AS",
    "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET", "DISTINCT", "UNION", "UNION ALL", "ALL",
    "INSERT INTO", "VALUES", "UPDATE", "SET", "DELETE FROM", "CREATE TABLE", "ALTER TABLE", "DROP TABLE",
    "CREATE INDEX", "CREATE VIEW", "TRUNCATE", "ADD COLUMN", "PRIMARY KEY", "FOREIGN KEY", "REFERENCES",
    "DEFAULT", "UNIQUE", "CHECK", "CASE", "WHEN", "THEN", "ELSE", "END", "ASC", "DESC", "WITH", "EXPLAIN",
    "BEGIN", "COMMIT", "ROLLBACK", "RETURNING", "IF EXISTS", "IF NOT EXISTS",
]
FUNCTIONS = ["COUNT(", "SUM(", "AVG(", "MIN(", "MAX(", "COALESCE(", "NULLIF(", "CAST(", "LOWER(", "UPPER(",
             "LENGTH(", "TRIM(", "SUBSTR(", "REPLACE(", "ROUND(", "ABS(", "NOW()", "CONCAT(", "DATE("]
TABLE_AFTER = {"FROM", "JOIN", "INTO", "UPDATE", "TABLE", "TRUNCATE"}
STOP = {"WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "UNION", "ON", "SET", "VALUES", "JOIN", "INNER", "LEFT",
        "RIGHT", "FULL", "CROSS", "USING", "SELECT", "FROM", "AND", "OR", "RETURNING", "OFFSET", "WINDOW",
        "NATURAL", "OUTER", "WHEN", "THEN", "ELSE", "END"}
_ID = r'[`"\[]?([A-Za-z_][\w$]*)[`"\]]?'


def statement_at(text, pos):
    """The ';'-delimited statement that contains pos (ignores ; inside quotes is not attempted)."""
    start = text.rfind(";", 0, pos) + 1
    end = text.find(";", pos)
    return text[start:end if end >= 0 else len(text)]


def parse_tables(stmt):
    """{alias_or_name_lower: table_name} for every table reference in the statement."""
    found = {}
    pat = re.compile(r'\b(?:FROM|JOIN|UPDATE|INTO)\s+((?:[`"\[]?[\w$]+[`"\]]?\s*\.\s*)?' + _ID +
                     r')(?:\s+(?:AS\s+)?' + _ID + r')?', re.I)
    for m in pat.finditer(stmt):
        table = m.group(2)
        alias = m.group(3)
        found[table.lower()] = table
        if alias and alias.upper() not in STOP:
            found[alias.lower()] = table
    # "FROM a, b c" comma lists
    for m in re.finditer(r'\bFROM\s+([^()]*?)(?=\bWHERE\b|\bGROUP\b|\bORDER\b|\bLIMIT\b|\bJOIN\b|\bHAVING\b|;|$)',
                         stmt, re.I | re.S):
        for part in m.group(1).split(",")[1:]:
            mm = re.match(r'\s*(?:[`"\[]?[\w$]+[`"\]]?\s*\.\s*)?' + _ID + r'(?:\s+(?:AS\s+)?' + _ID + r')?\s*$',
                          part, re.I)
            if mm:
                found[mm.group(1).lower()] = mm.group(1)
                if mm.group(2) and mm.group(2).upper() not in STOP:
                    found[mm.group(2).lower()] = mm.group(1)
    return found


def _cols(schema, table):
    c = schema.get("columns") or {}
    if callable(c):
        try:
            return list(c(table) or [])
        except Exception:
            return []
    return list(c.get(table.lower(), []) or c.get(table, []))


def _filter(items, prefix):
    p = prefix.lower()
    seen, out = set(), []
    for it in items:
        k = it.lower()
        if k in seen:
            continue
        if not p or k.startswith(p):
            seen.add(k)
            out.append(it)
    return out


def suggest(text, pos, schema, kind="", force=False):
    before = text[:pos]
    m = re.search(r'[A-Za-z_][\w$]*$', before)
    prefix = m.group(0) if m else ""
    head = before[:len(before) - len(prefix)]
    stmt = statement_at(text, pos)
    tables = list(schema.get("tables") or [])
    q = re.search(_ID + r'\s*\.\s*$', head)
    if head.rstrip().endswith(".") and q:
        qual = q.group(1)
        sub = [x.split(".", 1)[1] for x in tables if x.lower().startswith(qual.lower() + ".")]
        if sub:
            return len(prefix), _filter(sorted(sub, key=str.lower), prefix)
        refs = parse_tables(stmt)
        t = refs.get(qual.lower())
        if t is None:
            for name in tables:
                if name.lower() == qual.lower():
                    t = name
        if t is not None:
            return len(prefix), _filter(sorted(_cols(schema, t), key=str.lower) + ["*"], prefix)
        sub = [x.split(".", 1)[1] for x in tables if x.lower().startswith(qual.lower() + ".")]
        return len(prefix), _filter(sorted(sub, key=str.lower), prefix)
    if not prefix and not force and not head.rstrip().endswith((",", "(")):
        return 0, []
    words = re.findall(r"[A-Za-z_]+|[,()]", head)
    last_kw = None
    for w in reversed(words):
        u = w.upper()
        if u in TABLE_AFTER or u in ("SELECT", "WHERE", "ON", "BY", "SET", "HAVING", "AND", "OR", "VALUES", "WHEN",
                                     "THEN", "ELSE", "CASE"):
            last_kw = u
            break
    if last_kw in TABLE_AFTER:
        items = sorted(tables, key=str.lower)
        # a table list also accepts keywords that follow it (WHERE, JOIN, ...) once something was typed
        return len(prefix), _filter(items, prefix)
    refs = parse_tables(stmt)
    cols = []
    for t in sorted(set(refs.values())):
        cols += _cols(schema, t)
    if not refs:   # nothing to anchor on: offer every known column and table
        c = schema.get("columns")
        if isinstance(c, dict):
            for v in c.values():
                cols += v
        cols += tables
    aliases = [a for a in refs if a not in {t.lower() for t in refs.values()}] + sorted(set(refs.values()))
    items = sorted(cols, key=str.lower) + sorted(aliases, key=str.lower) + FUNCTIONS + KEYWORDS
    return len(prefix), _filter(items, prefix)
