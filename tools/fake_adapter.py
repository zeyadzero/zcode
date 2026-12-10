#!/usr/bin/env python3
"""Fake DAP adapter for smoke_348: real framing, real JSON, scripted behavior.

It speaks genuine DAP over stdio (Content-Length framed) so the client's
transport is honestly exercised; the 'session' is scripted: initialize ->
capabilities, setBreakpoints -> verified, configurationDone -> stopped event
on the first requested line, stackTrace/scopes/variables -> canned frames.
"""
import json, sys


def read_msg():
    length = None
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
    body = sys.stdin.buffer.read(length)
    return json.loads(body.decode())


def send(msg):
    payload = json.dumps(msg).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
    sys.stdout.buffer.flush()


seq = 0


def respond(req, body=None, success=True, message=None):
    r = {"seq": 0, "type": "response", "request_seq": req["seq"],
         "command": req["command"], "success": success}
    if body is not None:
        r["body"] = body
    if message:
        r["message"] = message
    send(r)


def event(name, body=None):
    send({"seq": 0, "type": "event", "event": name, "body": body or {}})


def main():
    bps = []
    while True:
        req = read_msg()
        if req is None:
            return
        cmd = req["command"]
        args = req.get("arguments") or {}
        if cmd == "initialize":
            respond(req, {"supportsConfigurationDoneRequest": True,
                          "supportsStepInRequest": True})
        elif cmd == "setBreakpoints":
            bps = [b["line"] for b in args.get("breakpoints", [])]
            respond(req, {"breakpoints": [
                {"verified": True, "line": l} for l in bps]})
        elif cmd == "launch":
            respond(req)
            event("initialized")
        elif cmd == "configurationDone":
            respond(req)
            if bps:
                event("stopped", {"reason": "breakpoint", "threadId": 1,
                                  "allThreadsStopped": True})
        elif cmd == "threads":
            respond(req, {"threads": [{"id": 1, "name": "MainThread"}]})
        elif cmd == "stackTrace":
            respond(req, {"stackFrames": [
                {"id": 100, "name": "main", "line": bps[0] if bps else 1,
                 "column": 1, "source": {"path": "/tmp/demo.py", "name": "demo.py"}}]})
        elif cmd == "scopes":
            respond(req, {"scopes": [
                {"name": "Locals", "variablesReference": 50, "expensive": False}]})
        elif cmd == "variables":
            respond(req, {"variables": [
                {"name": "x", "value": "42", "type": "int", "variablesReference": 0}]})
        elif cmd in ("continue", "next", "stepIn", "stepOut", "pause"):
            respond(req)
            if cmd == "continue":
                event("continued", {"threadId": 1, "allThreadsContinued": True})
        elif cmd == "disconnect":
            respond(req)
            event("terminated")
            return
        else:
            respond(req, success=False, message="unsupported: " + cmd)


if __name__ == "__main__":
    main()
