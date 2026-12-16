"""SQL script debugger adapter (3.80.0). Real debugging of .sql scripts
against SQLite using the Python standard library sqlite3 module - no
external database server or package needed. The adapter itself is the
engine: it parses the script into statements (respecting quotes and
comments), then executes them one by one with breakpoints, stepping,
result inspection and expression evaluation.

DAP mapping:
  - setBreakpoints        lines must be statement start lines
  - continue/next         run to next breakpoint / execute one statement
  - stepIn/stepOut        same as next (plain SQL has no calls - honest)
  - stackTrace            single "script" frame at the current statement
  - scopes/variables      last result (columns, row count, first rows) +
                          database tables with row counts
  - evaluate              runs arbitrary SQL and shows the result
  - errors                stop with the failing line; continue skips it

Launch args: program (the .sql script), database (optional SQLite file;
default :memory:), args ignored.

Honest limits (stated, never silent):
  - SQLite only (Python stdlib sqlite3); other engines (postgres/mysql)
    are not debuggable here
  - stepIn/stepOut behave as next - plain SQL scripts have no call stack
  - conditional breakpoints are not supported
"""
import os
import re
import sqlite3
import sys

from .jsadapter import DAPIO
from .i18n import T, rows_ar

SQL_EXT = (".sql",)


def sql_available():
    return True  # stdlib sqlite3 is always there


def split_statements(text):
    """Split a SQL script into (start_line, statement) respecting quotes
    and -- / /* */ comments. 1-based lines."""
    out = []
    buf = []
    line = 1
    start = None
    i = 0
    n = len(text)
    state = None  # None | "'" | '"' | 'line_comment' | 'block_comment'
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "line_comment":
            buf.append(c)
            if c == "\n":
                state = None
                line += 1
            i += 1
            continue
        if state == "block_comment":
            buf.append(c)
            if c == "\n":
                line += 1
            if c == "*" and nxt == "/":
                buf.append(nxt)
                i += 2
                state = None
                continue
            i += 1
            continue
        if state in ("'", '"'):
            buf.append(c)
            if c == "\n":
                line += 1
            if c == state:
                if nxt == state:  # escaped quote '' or ""
                    buf.append(nxt)
                    i += 2
                    continue
                state = None
            i += 1
            continue
        # normal state
        if c == "-" and nxt == "-":
            state = "line_comment"
            buf.append(c)
            i += 1
            continue
        if c == "/" and nxt == "*":
            state = "block_comment"
            buf.append(c)
            i += 1
            continue
        if c in ("'", '"'):
            state = c
            if start is None and not c.isspace():
                start = line
            buf.append(c)
            i += 1
            continue
        if c == ";":
            stmt = "".join(buf).strip()
            if stmt and start is not None:
                out.append((start, stmt))
            buf = []
            start = None
            i += 1
            continue
        if start is None and not c.isspace():
            start = line
        buf.append(c)
        if c == "\n":
            line += 1
        i += 1
    stmt = "".join(buf).strip()
    if stmt and start is not None:
        out.append((start, stmt))
    return out


def _fmt_value(v):
    if v is None:
        return "NULL"
    if isinstance(v, bytes):
        return "<blob %d bytes>" % len(v)
    return str(v)


class SqlSession:
    MAX_ROWS = 20

    def __init__(self, io):
        self.io = io
        self.db = None
        self.prog = None
        self.statements = []     # [(line, sql)]
        self.pos = 0             # next statement index
        self.bp_lines = set()
        self.bp_cond = {}        # line -> condition SQL ("" = unconditional)
        self.exited = False
        self.stopped = False
        self.last_desc = None
        self.last_rows = None
        self.last_rowcount = None
        self.last_sql = None
        self.err_line = None

    def launch(self, args):
        self.prog = args.get("program", "")
        dbpath = args.get("database") or ":memory:"
        with open(self.prog, "r", encoding="utf-8") as f:
            self.statements = split_statements(f.read())
        if not self.statements:
            raise RuntimeError(T("no SQL statements found in | لا توجد جمل SQL في ") + self.prog)
        self.db = sqlite3.connect(dbpath)
        self.pos = 0
        # entry stop before the first statement
        self.stopped = True
        self.io.event("stopped", {"reason": "entry", "threadId": 1})

    def cur_line(self):
        if self.err_line is not None:
            return self.err_line
        if 0 <= self.pos < len(self.statements):
            return self.statements[self.pos][0]
        return self.statements[-1][0] if self.statements else 1

    def set_breakpoints(self, path, bps):
        stmt_lines = {ln for ln, _s in self.statements}
        res = []
        self.bp_lines = set()
        self.bp_cond = {}
        for b in bps:
            ln = int(b.get("line", 0))
            cond = (b.get("condition") or "").strip()
            ok = ln in stmt_lines
            if ok:
                self.bp_lines.add(ln)
                self.bp_cond[ln] = cond
            res.append({"verified": ok, "line": ln})
        return res

    def _cond_true(self, line):
        """Evaluate the breakpoint condition for a line: a SQL scalar
        expression run against the live database. True when it returns a
        nonzero, non-NULL value; errors and NULL count as false."""
        cond = (self.bp_cond.get(line) or "").strip()
        if not cond:
            return True
        try:
            cur = self.db.execute("SELECT " + cond)
            row = cur.fetchone()
            if row is None:
                return False
            return bool(row[0])
        except sqlite3.Error:
            return False

    def _exec_one(self):
        line, sql = self.statements[self.pos]
        self.last_sql = sql
        try:
            cur = self.db.execute(sql)
            if cur.description:
                self.last_desc = [d[0] for d in cur.description]
                self.last_rows = cur.fetchmany(self.MAX_ROWS)
                self.last_rowcount = len(self.last_rows)
            else:
                self.db.commit()
                self.last_desc = None
                self.last_rows = None
                self.last_rowcount = cur.rowcount
            self.io.event("output", {"category": "console",
                                     "output": T("ok: | موافق: ") + "%s\n" % sql.split("\n", 1)[0][:120]})
            return None
        except sqlite3.Error as e:
            return str(e)

    def _finish(self):
        self.exited = True
        self.stopped = False
        self.io.event("terminated")
        try:
            self.db.close()
        except Exception:
            pass

    def resume(self, how):
        if self.exited:
            self.io.event("terminated")
            return
        step = how in ("next", "stepIn", "stepOut")
        self.err_line = None
        while True:
            if self.pos >= len(self.statements):
                self._finish()
                return
            line = self.statements[self.pos][0]
            err = self._exec_one()
            self.pos += 1
            if err is not None:
                self.err_line = line
                self.stopped = True
                self.io.event("output", {"category": "stderr",
                                         "output": T("line %d: %s | سطر %d: %s" % (line, err, line, err)) + "\n"})
                self.io.event("stopped", {"reason": "exception", "threadId": 1})
                return
            if step:
                self.stopped = True
                self.io.event("stopped", {"reason": "step", "threadId": 1})
                return
            if (self.pos < len(self.statements)
                    and self.statements[self.pos][0] in self.bp_lines
                    and self._cond_true(self.statements[self.pos][0])):
                self.stopped = True
                self.io.event("stopped", {"reason": "breakpoint", "threadId": 1})
                return
            if self.pos >= len(self.statements):
                self._finish()
                return

    def stack(self):
        return [{"id": 1, "name": os.path.basename(self.prog or "script"),
                 "line": self.cur_line(), "column": 1,
                 "source": {"path": self.prog}}]

    def scopes(self, frame_id):
        return [{"name": "Last result", "variablesReference": 1, "expensive": False},
                {"name": "Tables", "variablesReference": 2, "expensive": False}]

    def variables(self, ref):
        out = []
        if ref == 1:
            out.append({"name": "statement", "value": (self.last_sql or "").split("\n", 1)[0][:120],
                        "variablesReference": 0})
            if self.last_desc:
                out.append({"name": "columns", "value": ", ".join(self.last_desc),
                            "variablesReference": 0})
                for i, row in enumerate(self.last_rows or []):
                    out.append({"name": "row %d" % (i + 1),
                                "value": " | ".join(_fmt_value(v) for v in row),
                                "variablesReference": 0})
                if self.last_rows is not None and len(self.last_rows) == self.MAX_ROWS:
                    out.append({"name": "...", "value": "first %d rows shown" % self.MAX_ROWS,
                                "variablesReference": 0})
            elif self.last_rowcount is not None:
                out.append({"name": "rowcount", "value": str(self.last_rowcount),
                            "variablesReference": 0})
        elif ref == 2 and self.db is not None:
            try:
                tables = [r[0] for r in self.db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
                for t in tables:
                    try:
                        cnt = self.db.execute("SELECT COUNT(*) FROM \"%s\"" % t.replace('"', '""')).fetchone()[0]
                    except sqlite3.Error:
                        cnt = "?"
                    out.append({"name": t, "value": "%s rows" % cnt, "variablesReference": 0})
            except sqlite3.Error as e:
                out.append({"name": "error", "value": str(e), "variablesReference": 0})
        return out

    def evaluate(self, expr, frame_id=None):
        expr = expr.strip().rstrip(";")
        if not expr:
            return ""
        try:
            cur = self.db.execute(expr)
            if cur.description:
                cols = [d[0] for d in cur.description]
                rows = cur.fetchmany(self.MAX_ROWS)
                lines = [" | ".join(cols)]
                for row in rows:
                    lines.append(" | ".join(_fmt_value(v) for v in row))
                return "\n".join(lines)
            self.db.commit()
            return T("ok (%s rows affected) | تمام (%s متأثر)" % (cur.rowcount, rows_ar(cur.rowcount)))
        except sqlite3.Error as e:
            return T("Error: %s | خطأ: %s" % (e, e))

    def close(self):
        try:
            if self.db is not None:
                self.db.close()
        except Exception:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = SqlSession(io)
    while True:
        req = io.read()
        if req is None:
            break
        cmd = req.get("command")
        args = req.get("arguments") or {}
        try:
            if cmd == "initialize":
                io.response(req, {"supportsConfigurationDoneRequest": True,
                                  "supportsEvaluateForHovers": True,
                                  "supportsConditionalBreakpoints": True})
            elif cmd == "launch":
                sess.launch(args)
                io.response(req)
                io.event("initialized")
            elif cmd == "setBreakpoints":
                bps = args.get("breakpoints") or [{"line": ln} for ln in args.get("lines", [])]
                io.response(req, {"breakpoints": sess.set_breakpoints(
                    args.get("source", {}).get("path", ""), bps)})
            elif cmd == "setExceptionBreakpoints":
                io.response(req)
            elif cmd == "configurationDone":
                io.response(req)
                sess.resume("continue")
            elif cmd == "threads":
                io.response(req, {"threads": [{"id": 1, "name": "script"}]})
            elif cmd == "stackTrace":
                st = sess.stack()
                io.response(req, {"stackFrames": st, "totalFrames": len(st)})
            elif cmd == "scopes":
                io.response(req, {"scopes": sess.scopes(int(args.get("frameId", 0)))})
            elif cmd == "variables":
                io.response(req, {"variables": sess.variables(int(args.get("variablesReference", 0)))})
            elif cmd == "evaluate":
                io.response(req, {"result": sess.evaluate(args.get("expression", ""), args.get("frameId")),
                                  "variablesReference": 0})
            elif cmd in ("continue", "next", "stepIn", "stepOut"):
                sess.resume(cmd)
                io.response(req, {"allThreadsContinued": True})
            elif cmd == "disconnect":
                sess.close()
                io.response(req)
                break
            else:
                io.response(req, {})
        except Exception as exc:
            io.response(req, success=False, message=str(exc))
    sess.close()


if __name__ == "__main__":
    main()
