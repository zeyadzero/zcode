#!/usr/bin/env python3
"""Minimal LSP server over stdio for tests: real framing, real JSON-RPC.
Answers initialize (echoes the client capabilities back so tests can assert
what we advertised), pushes diagnostics on didOpen, answers hover,
definition and textDocument/rename (canned WorkspaceEdit), and
shutdown/exit. Everything else gets a null result."""
import json, sys


def read_msg():
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        k, _, v = line.partition(b":")
        headers[k.strip().lower()] = v.strip()
    n = int(headers.get(b"content-length", 0))
    body = sys.stdin.buffer.read(n)
    return json.loads(body.decode("utf-8"))


def send(payload):
    data = json.dumps(payload).encode("utf-8")
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
    sys.stdout.buffer.flush()


while True:
    msg = read_msg()
    if msg is None:
        break
    method = msg.get("method")
    if method == "exit":
        break
    if method == "textDocument/didOpen":
        uri = msg["params"]["textDocument"]["uri"]
        send({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
              "params": {"uri": uri, "diagnostics": [{
                  "range": {"start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 4}},
                  "severity": 1, "source": "fakelsp",
                  "message": "fake error from test server"}]}})
        continue
    if "id" not in msg:
        continue
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {
            "capabilities": {"textDocumentSync": 1, "hoverProvider": True,
                             "definitionProvider": True,
                             "renameProvider": True},
            "seenClientCapabilities": msg["params"].get("capabilities", {}),
        }})
    elif method == "textDocument/hover":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {
            "contents": {"kind": "plaintext", "value": "fake hover text"}}})
    elif method == "textDocument/definition":
        uri = msg["params"]["textDocument"]["uri"]
        send({"jsonrpc": "2.0", "id": msg["id"], "result": [{
            "uri": uri,
            "range": {"start": {"line": 2, "character": 4},
                      "end": {"line": 2, "character": 9}}}]})
    elif method == "textDocument/rename":
        p = msg["params"]
        uri = p["textDocument"]["uri"]
        new = p["newName"]
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {
            "changes": {uri: [
                {"range": {"start": {"line": 0, "character": 0},
                           "end": {"line": 0, "character": 3}}, "newText": new},
                {"range": {"start": {"line": 0, "character": 6},
                           "end": {"line": 0, "character": 9}}, "newText": new},
                {"range": {"start": {"line": 0, "character": 12},
                           "end": {"line": 0, "character": 15}}, "newText": new},
                {"range": {"start": {"line": 1, "character": 0},
                           "end": {"line": 1, "character": 3}}, "newText": new},
            ]}}})
    elif method == "shutdown":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
    else:
        send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
