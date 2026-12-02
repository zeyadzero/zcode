#!/usr/bin/env python3
"""Scripted stand-in for `php` + Xdebug: connects to the adapter and speaks DBGp.
The build sandbox has no php, so this is what the protocol test runs against."""
import base64, os, re, socket, sys
from urllib.parse import quote
port = int([a for a in sys.argv if a.startswith("-dxdebug.client_port=")][0].split("=")[1])
prog = [a for a in sys.argv[1:] if not a.startswith("-")][0]
log = open(os.environ["FAKE_PHP_LOG"], "a")
uri = "file://" + quote(prog)
s = socket.create_connection(("127.0.0.1", port))
HDR = '<?xml version="1.0" encoding="iso-8859-1"?>\n<response xmlns="urn:debugger_protocol_v1" xmlns:xdebug="https://xdebug.org/dbgp/xdebug" '
def send(xml):
    b = xml.encode()
    s.sendall(str(len(b)).encode() + b"\0" + b + b"\0")
send('<?xml version="1.0" encoding="iso-8859-1"?>\n<init xmlns="urn:debugger_protocol_v1" xmlns:xdebug="https://xdebug.org/dbgp/xdebug" fileuri="%s" language="PHP" protocol_version="1.0"><engine version="3.2.0"><![CDATA[Xdebug]]></engine></init>' % uri)
bps = []; state = {"line": 1, "pos": -1, "n": 0}
def brk(cmd, tid, line, extra=""):
    state["line"] = line
    send(HDR + 'command="%s" transaction_id="%s" status="break" reason="ok"><xdebug:message filename="%s" lineno="%d"%s></xdebug:message></response>' % (cmd, tid, uri, line, extra))
buf = b""
while True:
    d = s.recv(65536)
    if not d: break
    buf += d
    while b"\0" in buf:
        raw, _, buf = buf.partition(b"\0")
        raw = raw.decode()
        log.write(raw + "\n"); log.flush()
        m = re.match(r"(\S+)(.*?) -i (\d+)(?: -- (.*))?$", raw)
        if not m: continue
        cmd, args, tid, data = m.groups()
        cond = base64.b64decode(data).decode() if data else ""
        if cmd == "breakpoint_set":
            state["n"] += 1
            if "-t exception" in args:
                bps.append({"id": state["n"], "exc": True})
            else:
                bps.append({"id": state["n"], "line": int(re.search(r"-n (\d+)", args).group(1)), "cond": cond})
            send(HDR + 'command="breakpoint_set" transaction_id="%s" id="%d" state="enabled"></response>' % (tid, state["n"]))
        elif cmd == "breakpoint_remove":
            send(HDR + 'command="breakpoint_remove" transaction_id="%s"></response>' % tid)
        elif cmd in ("run", "step_into") and "-t" not in args:
            real = [b for b in bps if not b.get("exc")]
            state["pos"] += 1
            if cmd == "step_into" and state["pos"] == 0:
                brk(cmd, tid, 2)
            elif cmd == "run" and state["pos"] < len(real):
                brk(cmd, tid, real[state["pos"]]["line"])
            elif os.environ.get("FAKE_PHP_EXC") and state["pos"] == len(real):
                send(HDR + 'command="run" transaction_id="%s" status="break" reason="error"><xdebug:message filename="%s" lineno="4" exception="RuntimeException" code="0">boom 7</xdebug:message></response>' % (tid, uri))
            else:
                send(HDR + 'command="%s" transaction_id="%s" status="stopping" reason="ok"></response>' % (cmd, tid))
        elif cmd == "step_over":
            brk(cmd, tid, state["line"] + 1)
        elif cmd == "stack_get":
            send(HDR + 'command="stack_get" transaction_id="%s"><stack where="add" level="0" type="file" filename="%s" lineno="%d"></stack><stack where="{main}" level="1" type="file" filename="%s" lineno="8"></stack></response>' % (tid, uri, state["line"], uri))
        elif cmd == "context_get":
            send(HDR + 'command="context_get" transaction_id="%s" context="0"><property name="$a" fullname="$a" type="int"><![CDATA[2]]></property><property name="$name" fullname="$name" type="string" encoding="base64"><![CDATA[%s]]></property><property name="$list" fullname="$list" type="array" children="1" numchildren="3"></property></response>' % (tid, base64.b64encode(b"zcode").decode()))
        elif cmd == "eval":
            if "nosuch" in cond:
                send(HDR + 'command="eval" transaction_id="%s"><error code="206"><message><![CDATA[error evaluating code]]></message></error></response>' % tid)
            else:
                send(HDR + 'command="eval" transaction_id="%s"><property type="int"><![CDATA[5]]></property></response>' % tid)
        elif cmd == "stop":
            send(HDR + 'command="stop" transaction_id="%s" status="stopped" reason="ok"></response>' % tid)
            sys.exit(0)
        else:
            send(HDR + 'command="%s" transaction_id="%s"></response>' % (cmd, tid))
