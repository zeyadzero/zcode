"""Command builder engine | محرك بناء الأوامر.

Python port of the Zeyad DevOps Command (2.0.1) engine. Same DSL:
  line:  LEVEL§English§Arabic§template§opt1¶opt2
  {key} required, {key=def} default, {key?} optional, {key=@a,b,c} dropdown,
  {key=@@LIST} dropdown from OPTS, {*} where ticked options go, <<NAME>> shared groups.
build() returns colored segments: kind 0 plain, 1 user value, 2 option, 3 missing.
"""
import json
import os
import re

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "devops_command.json")
# The Arabic explanation of each command lives in its own file, keyed by the same
# command id (tool:index) the engine already hands out, so a translation can be
# added without touching the command data or the code that reads it.
AR_DESC_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "devops_command_ar.json")

KEYRE = re.compile(r"^\{([A-Za-z_]\w*)(?:(=)|(\?)|(\}))")

DANGER = re.compile(
    r"(\brm\s+(-[a-zA-Z]*[rf]|--recursive|--force)|\bmkfs|\bdd\s+if=|\bwipefs|\bshred\b|\bfdisk\b|\bparted\b|"
    r"\bdestroy\b|\bprune\b|\bdrain\b|reset\s+--hard|git\s+clean|\bdelete\b|\bkill\s+-9|\bkillall\b|\bpkill\b|"
    r"\breboot\b|\bpoweroff\b|\bhalt\b|\bshutdown\b|\bswapoff\b|\blvremove|\bvgremove|\bpvremove|\buserdel\b|"
    r"\bflushall|\bflushdb|\bterraform\s+apply|\bhelm\s+uninstall|kubeadm\s+reset|iptables\s+-F|nft\s+flush|"
    r"ufw\s+--force\s+reset|\bumount\s+-f|chmod\s+-R|chown\s+-R|--force\b|\buninstall\b|\bpurge\b|\bremove\b|"
    r"\bautoremove\b|\bdrop\s+(table|database)|DROP\s|--rmi|\bterminate-instances|\brb\s)", re.I)

_DATA = None


_AR_DESC = None
_FLAGS = None
_PKGS = {}


def ar_descs():
    global _AR_DESC, _FLAGS, _PKGS
    if _AR_DESC is None:
        try:
            with open(AR_DESC_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
            _AR_DESC = d.get("cmds", {})
            _FLAGS = d.get("flags", {})
            _PKGS = d.get("pkgs", {})
        except (OSError, ValueError):
            _AR_DESC, _FLAGS, _PKGS = {}, {}, {}
    return _AR_DESC


def flag_descs(cid):
    """Per-flag Arabic: {flag: {"ar": ..., "src": ...}} for one command id."""
    return (json.load(open(AR_DESC_PATH, encoding="utf-8")).get("flags", {}).get(cid, {})
            if os.path.exists(AR_DESC_PATH) else {})


def cmd_pkgs():
    """{command id: package that provides the command} for commands the base package does not ship."""
    try:
        with open(AR_DESC_PATH, encoding="utf-8") as f:
            return json.load(f).get("pkgs", {})
    except (OSError, ValueError):
        return {}


def ar_desc(cid):
    """Arabic explanation for one command id (tool:index); '' while it is not written yet."""
    return ar_descs().get(cid, "")


def data():
    global _DATA
    if _DATA is None:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            _DATA = json.load(f)
    return _DATA


def scan(s):
    out = []
    buf = []
    i = 0
    n = len(s)

    def flush():
        if buf:
            out.append({"t": "text", "v": "".join(buf)})
            buf.clear()
    while i < n:
        c = s[i]
        if c == "{":
            if s[i + 1:i + 3] == "*}":
                flush()
                out.append({"t": "flags"})
                i += 3
                continue
            prev = s[i - 1] if i > 0 else ""
            if prev not in ("$", "%", "{"):
                m = KEYRE.match(s[i:i + 80])
                if m:
                    key = m.group(1)
                    default = ""
                    optional = False
                    if m.group(2):
                        d = 1
                        k = i + len(m.group(0))
                        while k < n and d > 0:
                            if s[k] == "{":
                                d += 1
                            elif s[k] == "}":
                                d -= 1
                            k += 1
                        default = s[i + len(m.group(0)):k - 1]
                        end = k
                    elif m.group(3):
                        if s[i + len(m.group(0)):i + len(m.group(0)) + 1] == "}":
                            optional = True
                            end = i + len(m.group(0)) + 1
                        else:
                            buf.append(c)
                            i += 1
                            continue
                    else:
                        end = i + len(m.group(0))
                    flush()
                    out.append({"t": "param", "key": key, "def": default,
                                "optional": bool(optional or (m.group(2) and default == ""))})
                    i = end
                    continue
        buf.append(c)
        i += 1
    flush()
    return out


def parse_flags(s, mac):
    flags = []
    if not s:
        return flags
    pieces = []
    for p in s.split("¶"):
        m = re.match(r"^<<(\w+)>>$", p.strip())
        if m and m.group(1) in mac:
            pieces.extend(mac[m.group(1)].split("¶"))
        elif p.strip():
            pieces.append(p)
    for p in pieces:
        parts = p.split("|")
        ar = parts.pop()
        en = parts.pop() if parts else ""
        text = "|".join(parts).strip()
        if text:
            flags.append({"text": text, "tokens": scan(text), "en": en, "ar": ar})
    return flags


def resolve_param(tk, opts_map):
    d = tk["def"]
    opts = None
    if d.startswith("@@"):
        opts = list(opts_map.get(d[2:], []))
    elif d.startswith("@"):
        opts = d[1:].split(",")
    if opts:
        d = opts[0]
    return {"key": tk["key"], "def": d, "opts": opts,
            "optional": bool(tk["optional"] or (opts and opts[0] == ""))}


def parse_cmd(line, mac, opts_map):
    p = line.split("§")
    if len(p) < 4:
        return None
    lvl, en, ar, tpl = p[0], p[1], p[2], p[3]
    fl = p[4] if len(p) > 4 else ""
    tokens = scan(tpl)
    flags = parse_flags(fl, mac)
    params = {}
    order = []

    def reg(tk):
        if tk["t"] == "param" and tk["key"] not in params:
            params[tk["key"]] = resolve_param(tk, opts_map)
            order.append(tk["key"])
    for tk in tokens:
        reg(tk)
    for f in flags:
        for tk in f["tokens"]:
            reg(tk)
    return {"lvl": int(lvl), "en": en, "ar": ar, "tpl": tpl, "tokens": tokens, "flags": flags,
            "params": params, "order": order}


def _sp(s):
    a = s.split("|")
    return [a[0], a[1] if len(a) > 1 else a[0]]


def parse_tool(meta, text, mac, opts_map):
    tid, icon, name, desc, cat, distro = meta[:6]
    ins = meta[6] if len(meta) > 6 and meta[6] else []
    tool = {"id": tid, "icon": icon, "name": _sp(name), "desc": _sp(desc), "cat": cat, "distro": distro,
            "ins": [{"en": i[0], "ar": i[1], "deb": i[2] if len(i) > 2 else "", "rpm": i[3] if len(i) > 3 else ""}
                    for i in ins],
            "sections": [], "cmds": []}
    sec = None
    for line in text.split("\n"):
        if not line.strip():
            continue
        if line[0] == "#":
            sec = {"title": _sp(line[1:]), "cmds": []}
            tool["sections"].append(sec)
            continue
        c = parse_cmd(line, mac, opts_map)
        if not c:
            continue
        c["id"] = "%s:%d" % (tid, len(tool["cmds"]))
        c["ard"] = ar_desc(c["id"])
        c["fard"] = _FLAGS.get(c["id"], {})
        c["pkg"] = _PKGS.get(c["id"], "")
        c["tool"] = tid
        tool["cmds"].append(c)
        if sec is None:
            sec = {"title": ["General", "عام"], "cmds": []}
            tool["sections"].append(sec)
        sec["cmds"].append(c)
    return tool


def load_tools():
    d = data()
    return [parse_tool(t["meta"], t["text"], d["MAC"], d["OPTS"]) for t in d["tools"]]


def build(cmd, st=None):
    """st: {vals:{}, fl:set, sudo, extra, pipe, redir, bg}. -> {plain, segs, missing}"""
    st = st or {}
    vals = st.get("vals") or {}
    fl = st.get("fl") or set()
    missing = []
    segs = []
    trim = [False]

    def push(s, k):
        if s == "":
            return
        if trim[0]:
            s = s.lstrip(" ")
            trim[0] = False
            if not s:
                return
        segs.append({"s": s, "k": k})

    def val(key):
        v = vals.get(key)
        if v is None:
            v = cmd["params"][key]["def"]
        return v

    def emit_param(tk):
        v = val(tk["key"])
        p = cmd["params"][tk["key"]]
        if v == "" or v is None:
            if p["optional"]:
                trim[0] = True
                if segs and segs[-1]["s"].endswith(" ") and segs[-1]["k"] == 0:
                    segs[-1]["s"] = segs[-1]["s"].rstrip(" ") + " "
                return
            missing.append(tk["key"])
            push("<" + tk["key"] + ">", 3)
        else:
            push(str(v), 1)

    def emit_tokens(tokens, k):
        for tk in tokens:
            if tk["t"] == "text":
                push(tk["v"], k)
            elif tk["t"] == "param":
                emit_param(tk)

    selected = [f for i, f in enumerate(cmd["flags"]) if i in fl]

    def emit_flags():
        for i, f in enumerate(selected):
            if i > 0 or (segs and not segs[-1]["s"].endswith(" ")):
                push(" ", 0)
            emit_tokens(f["tokens"], 2)
    has_flags = False
    for tk in cmd["tokens"]:
        if tk["t"] == "flags":
            has_flags = True
            if selected:
                emit_flags()
            else:
                trim[0] = True
        elif tk["t"] == "text":
            push(tk["v"], 0)
        else:
            emit_param(tk)
    if not has_flags and selected:
        push(" ", 0)
        for i, f in enumerate(selected):
            if i > 0:
                push(" ", 0)
            emit_tokens(f["tokens"], 2)
    out = [dict(s) for s in segs]
    if out:
        out[0]["s"] = out[0]["s"].lstrip(" ")
        out[-1]["s"] = out[-1]["s"].rstrip(" ")
    out = [x for x in out if x["s"] != ""]
    if st.get("sudo"):
        out.insert(0, {"s": "sudo ", "k": 2})
    if (st.get("extra") or "").strip():
        out.append({"s": " " + st["extra"].strip(), "k": 2})
    if (st.get("pipe") or "").strip():
        out.append({"s": " | " + st["pipe"].strip(), "k": 2})
    if (st.get("redir") or "").strip():
        out.append({"s": " > " + st["redir"].strip(), "k": 2})
    if st.get("bg"):
        out.append({"s": " &", "k": 2})
    seen = []
    for m in missing:
        if m not in seen:
            seen.append(m)
    return {"plain": "".join(x["s"] for x in out), "segs": out, "missing": seen}


def is_dangerous(plain):
    return bool(DANGER.search(plain))


# ---------- file generator templates ----------
SENT = re.compile("\u0001(\\w+)\u0002")


def templates():
    return data()["tpls"]


def template_fields():
    return data()["F"]


def render_template(tpl, values):
    return SENT.sub(lambda m: str(values.get(m.group(1), "")), tpl["body"])
