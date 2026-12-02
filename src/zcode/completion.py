"""Suggestion engines for Z Code: whole-line templates, keywords, document
words and filesystem paths."""
import os
import re

# Whole-line templates: when the current line prefix matches the start of a
# template, the remainder is offered as an inline (ghost) completion.
TEMPLATES = {
    "bash": [
        "#!/bin/bash", "set -euo pipefail",
        'if [ -z "$1" ]; then', "for f in $(ls); do", "while read -r line; do",
        'echo "Done"', 'read -p "Continue? [y/N] " ans',
        'if [ ! -f "$file" ]; then', "sudo systemctl restart ",
        "sudo systemctl enable --now ", "sudo apt update && sudo apt install -y ",
        "docker run -d --name ", "docker exec -it ", "docker logs -f ",
        "kubectl get pods -n ", "kubectl apply -f ", "git add . && git commit -m ",
        "git push origin main", 'curl -fsSL ',
    ],
    "python": [
        "#!/usr/bin/env python3", "import os", "import sys", "import json",
        "import subprocess", "import argparse",
        "def main():", 'if __name__ == "__main__":', "def __init__(self):",
        "try:", "except Exception as e:", "with open(path) as f:",
        "for line in f:", "return ", "print(", "logging.basicConfig(level=logging.INFO)",
        'parser.add_argument("--',
    ],
    "yaml": [
        "apiVersion: v1", "kind: Deployment", "kind: Service", "kind: Ingress",
        "kind: ConfigMap", "metadata:", "spec:", "containers:",
        "- name: ", "image: ", "ports:", "- containerPort: ", "replicas: 1",
        "selector:", "labels:", "app: ", "resources:", "requests:", "limits:",
        "env:", "- name: ", "value: ", "version: '3.8'", "services:",
        "volumes:", "networks:", "restart: unless-stopped",
    ],
    "dockerfile": [
        "FROM ", "WORKDIR /app", "COPY . .", "RUN ", "CMD ", "ENTRYPOINT ",
        "EXPOSE ", "ENV ", "ARG ", "LABEL maintainer=\"Zeyad Hossam\"",
        "RUN apt-get update && apt-get install -y ", "USER ",
        "HEALTHCHECK CMD ", "VOLUME ", "ADD ",
    ],
    "rust": [
        "fn main() {", "println!(\"", "let mut ", "use std::", "struct ",
        "impl ", "fn new() -> Self {", "match ", "Ok(", "Err(",
        "#[derive(Debug)]", "pub fn ",
    ],
    "terraform": [
        'provider "aws" {', 'resource "aws_instance" "main" {',
        'resource "aws_s3_bucket" "bucket" {', 'variable "', 'output "',
        "terraform {", "required_providers {", "region = ",
        'instance_type = "t3.micro"', "tags = {",
    ],
    "nginx": [
        "server {", "listen 80;", "server_name ", "location / {",
        "proxy_pass http://127.0.0.1:8000;", "proxy_set_header Host $host;",
        "root /var/www/html;", "index index.html;", "try_files $uri $uri/ =404;",
        "ssl_certificate ", "ssl_certificate_key ",
    ],
    "cpp": [
        "#include <iostream>", "#include <string>", "#include <vector>",
        "int main() {", 'std::cout << "Hello" << std::endl;', "return 0;",
        "for (int i = 0; i < n; i++) {", 'std::string name = "";',
    ],
    "csharp": [
        "using System;", "namespace App {", "class Program {",
        "static void Main(string[] args) {", 'Console.WriteLine("Hello");',
        "public static void ", "for (int i = 0; i < n; i++) {",
    ],
    "go": [
        "package main", 'import "fmt"', "func main() {",
        'fmt.Println("Hello")', "if err != nil {", "return err",
        "for i := 0; i < n; i++ {", "func (s *Server) ",
    ],
    "sql": [
        "SELECT * FROM ", "WHERE ", "ORDER BY ", "GROUP BY ",
        "INSERT INTO ", "UPDATE ", "DELETE FROM ",
        "CREATE TABLE ", "ALTER TABLE ", "CREATE INDEX ",
    ],
    "markdown": [
        "# ", "## ", "```bash", "```python", "- [ ] ", "| --- |",
    ],
    "html": [
        ("html", "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"UTF-8\">\n  <title></title>\n</head>\n<body>\n\n</body>\n</html>"),
        ("div", '<div class="">\n  \n</div>'),
        ("form", '<form action="/submit" method="post">\n  <input type="text" name="name">\n  <button type="submit">Send</button>\n</form>'),
        ("table", "<table>\n  <tr><th></th></tr>\n  <tr><td></td></tr>\n</table>"),
        ("a", '<a href=""></a>'),
        ("img", '<img src="" alt="">'),
        ("script", '<script src="app.js"></script>'),
        ("style", '<link rel="stylesheet" href="style.css">'),
        ("ul", "<ul>\n  <li></li>\n</ul>"),
    ],
    "css": [
        ("flex", "display: flex;\njustify-content: center;\nalign-items: center;\ngap: 1rem;"),
        ("grid", "display: grid;\ngrid-template-columns: repeat(auto-fit, minmax(200px, 1fr));\ngap: 1rem;"),
        ("media", "@media (max-width: 768px) {\n  \n}"),
        ("root", ":root {\n  --bg: #0e1626;\n  --fg: #e8edf5;\n  --accent: #d4af37;\n}"),
        ("btn", ".btn {\n  padding: 0.6rem 1.2rem;\n  border: none;\n  border-radius: 8px;\n  background: var(--accent);\n  color: #10131a;\n  cursor: pointer;\n  transition: opacity 0.2s;\n}\n.btn:hover {\n  opacity: 0.85;\n}"),
        ("card", ".card {\n  background: #151f31;\n  border: 1px solid #26324a;\n  border-radius: 12px;\n  padding: 1.5rem;\n  box-shadow: 0 4px 14px rgba(0,0,0,0.35);\n}"),
        ("anim", "@keyframes fadeIn {\n  from { opacity: 0; }\n  to { opacity: 1; }\n}"),
    ],
    "js": [
        ("fn", "function name() {\n  \n}"),
        ("afn", "const name = async () => {\n  \n};"),
        ("fetch", 'fetch("/api")\n  .then((r) => r.json())\n  .then((data) => console.log(data))\n  .catch((err) => console.error(err));'),
        ("afetch", 'async function load() {\n  const res = await fetch("/api");\n  const data = await res.json();\n  return data;\n}'),
        ("dom", 'document.querySelector(".el").addEventListener("click", (e) => {\n  \n});'),
        ("ready", 'document.addEventListener("DOMContentLoaded", () => {\n  \n});'),
        ("class", "class Name {\n  constructor() {\n    \n  }\n}"),
        ("forof", "for (const item of items) {\n  \n}"),
        ("try", "try {\n  \n} catch (err) {\n  console.error(err);\n}"),
        ("timer", "setTimeout(() => {\n  \n}, 1000);"),
    ],
    "json": ['"name": ', '"version": "1.0.0"', '"scripts": {', '"main": '],
}

KEYWORDS = {
    "bash": ("if then else elif fi for while until do done case esac function "
             "in echo printf read exit return local export source set unset shift "
             "break continue true false test sudo apt dpkg systemctl docker kubectl "
             "git grep awk sed find xargs tar curl wget chmod chown mkdir rsync").split(),
    "python": ("and as assert async await break class continue def del elif else "
               "except finally for from global if import in is lambda nonlocal not "
               "or pass raise return try while with yield True False None self "
               "print len range str int float list dict set tuple open super "
               "Exception ValueError KeyError os sys json re subprocess logging").split(),
    "yaml": ("apiVersion kind metadata spec data stringData template containers "
             "image ports env volumes volumeMounts configMap secret service "
             "deployment ingress namespace labels annotations selector strategy "
             "rollingUpdate replicas resources limits requests cpu memory").split(),
    "dockerfile": ("FROM RUN CMD ENTRYPOINT COPY ADD WORKDIR EXPOSE ENV ARG "
                   "VOLUME USER LABEL HEALTHCHECK SHELL ONBUILD STOPSIGNAL").split(),
    "html": ("html head body header footer main section article nav div span p a img ul ol li table form "
             "input button script link meta title h1 h2 h3 label select option textarea br hr").split(),
    "css": ("color background background-color font-size font-family font-weight margin padding border "
            "border-radius display flex grid gap width height position transition box-shadow media hover "
            "justify-content align-items flex-direction text-align line-height overflow cursor").split(),
    "js": ("function const let var return if else for while console document window fetch async await "
           "export import default JSON Promise setTimeout setInterval addEventListener querySelector "
           "getElementById classList map filter reduce forEach push pop length typeof new this try catch").split(),
    "rust": ("fn let mut pub struct enum impl trait match if else while for loop "
             "in use mod crate self Self super return break continue const static "
             "ref move async await dyn where unsafe extern type Box Vec String "
             "Option Result Some None Ok Err println eprintln format vec").split(),
    "terraform": ("provider resource variable output locals module data terraform "
                  "required_providers backend source version region ami instance_type "
                  "tags count for_each depends_on lifecycle").split(),
    "nginx": ("server listen server_name location root index proxy_pass "
              "proxy_set_header try_files return rewrite error_page access_log "
              "ssl_certificate ssl_certificate_key include upstream gzip").split(),
    "json": ("true false null name version description main scripts dependencies "
             "devDependencies author license private").split(),
    "cpp": ("int void return if else for while class struct public private static const "
            "include namespace std cout cin endl vector string map auto new delete this "
            "template typename virtual override main printf using").split(),
    "csharp": ("using namespace public private static void int string bool var class return "
               "if else for foreach while new this Console WriteLine ReadLine List Dictionary "
               "async await Task override virtual get set").split(),
    "go": ("package import func return if else for range var const type struct interface "
           "map slice chan go defer select fmt Println Printf Errorf main make append len "
           "nil true false error string int bool").split(),
    "sql": ("SELECT FROM WHERE INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE ALTER DROP "
            "JOIN LEFT RIGHT INNER OUTER ON GROUP BY ORDER HAVING LIMIT DISTINCT COUNT SUM "
            "AVG MAX MIN AS AND OR NOT NULL PRIMARY KEY FOREIGN REFERENCES INDEX").split(),
    "markdown": (),
}

# Snippets: type the trigger, pick the entry in the dropdown (Tab accepts,
# as always). Never offered as ghost text, so the Tab contract stays exact.
def _j(*lines):
    return "\n".join(lines)

SNIPPETS = {
    "bash": {
        "for": _j('for f in "$@"; do', '    echo "$f"', 'done'),
        "func": _j('my_func() {', '    local arg1="$1"', '    echo "$arg1"', '}'),
        "args": _j('while [[ $# -gt 0 ]]; do', '  case "$1" in',
                   '    -h|--help) echo "usage"; exit 0;;', '    *) shift;;',
                   '  esac', 'done'),
        "safe": "set -euo pipefail",
        "checkroot": 'if [ "$EUID" -ne 0 ]; then echo "run as root"; exit 1; fi',
    },
    "python": {
        "main": _j('def main():', '    pass', '', '',
                   'if __name__ == "__main__":', '    main()'),
        "class": _j('class MyClass:', '    def __init__(self):', '        pass'),
        "try": _j('try:', '    pass', 'except Exception as e:', '    print(e)'),
        "argparse": _j('import argparse', 'p = argparse.ArgumentParser()',
                       'p.add_argument("--name", required=True)',
                       'args = p.parse_args()'),
    },
    "js": {
        "func": _j('function myFunc(arg) {', '  return arg;', '}'),
        "arrow": _j('const myFunc = (arg) => {', '  return arg;', '};'),
        "fetch": _j('const res = await fetch(url);',
                    'const data = await res.json();'),
        "express": _j('const express = require("express");',
                      'const app = express();',
                      'app.get("/", (req, res) => res.send("ok"));',
                      'app.listen(3000);'),
    },
    "cpp": {
        "main": _j('#include <iostream>', '', 'int main() {',
                   '    std::cout << "Hello" << std::endl;', '    return 0;', '}'),
        "class": _j('class MyClass {', 'public:', '    MyClass() {}', '};'),
    },
    "csharp": {
        "main": _j('using System;', '', 'class Program {',
                   '    static void Main(string[] args) {',
                   '        Console.WriteLine("Hello");', '    }', '}'),
    },
    "go": {
        "main": _j('package main', '', 'import "fmt"', '', 'func main() {',
                   '    fmt.Println("Hello")', '}'),
        "err": _j('if err != nil {', '    return err', '}'),
        "http": _j('http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {',
                   '    fmt.Fprintln(w, "ok")', '})',
                   'http.ListenAndServe(":8080", nil)'),
    },
    "dockerfile": {
        "dockerfile": _j('FROM ubuntu:22.04', 'WORKDIR /app', 'COPY . .',
                         'RUN apt-get update', 'CMD ["bash"]'),
        "compose": _j("version: '3.8'", 'services:', '  app:', '    build: .',
                      '    ports:', '      - "8080:8080"'),
    },
    "yaml": {
        "deploy": _j('apiVersion: apps/v1', 'kind: Deployment',
                     'metadata:', '  name: app', 'spec:', '  replicas: 1',
                     '  selector:', '    matchLabels:', '      app: app',
                     '  template:', '    metadata:', '      labels:',
                     '        app: app', '    spec:', '      containers:',
                     '        - name: app', '          image: app:latest'),
        "service": _j('apiVersion: v1', 'kind: Service', 'metadata:',
                      '  name: app', 'spec:', '  selector:', '    app: app',
                      '  ports:', '    - port: 80', '      targetPort: 8080'),
    },
}

WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
PATHISH_RE = re.compile(r"(~[^\s'\"|&;()]*|\.{1,2}/[^\s'\"|&;()]*|/[^\s'\"|&;()]*|[\w\.\-]+/[^\s'\"|&;()]*)$")

from . import langregistry as _lr

LANG_BY_EXT = dict(_lr._EXT_TO_LANG)  # kept for importers; registry owns it


def lang_for_path(path):
    return _lr.lang_for_path(path)


class Suggestion:
    __slots__ = ("kind", "label", "insert", "ghost", "is_dir")

    def __init__(self, kind, label, insert, ghost="", is_dir=False):
        self.kind = kind        # 'template' | 'word' | 'path'
        self.label = label      # shown in popup
        self.insert = insert    # text inserted on accept (rest of token/path)
        self.ghost = ghost      # inline preview text (rest of line)
        self.is_dir = is_dir


def path_context(text_before, home_fallback):
    """If text_before ends with a path-ish token, return (dir_part, prefix,
    token_start_col). Else None."""
    m = PATHISH_RE.search(text_before)
    if not m:
        return None
    token = m.group(1)
    if not token or token in (".", "..", "~"):
        return None
    start_col = len(text_before) - len(token)
    expanded = os.path.expanduser(token)
    if "/" in expanded:
        dir_part, prefix = expanded.rsplit("/", 1)
        dir_part = dir_part or "/"
    else:
        return None
    if not os.path.isabs(dir_part):
        base = home_fallback or os.path.expanduser("~")
        dir_part = os.path.join(base, dir_part)
    return (os.path.normpath(dir_part), prefix, start_col, token)


_DIR_CACHE = {}


def _listdir(d):
    import time as _t
    now = _t.monotonic()
    hit = _DIR_CACHE.get(d)
    if hit and now - hit[0] < 1.5:
        return hit[1]
    try:
        ents = list(os.scandir(d))
    except OSError:
        ents = []
    out = [(e.name, e.is_dir(follow_symlinks=False)) for e in ents]
    _DIR_CACHE[d] = (now, out)
    if len(_DIR_CACHE) > 200:
        _DIR_CACHE.clear()
    return out


def path_suggestions(dir_part, prefix, token):
    pre = prefix.lower()
    dirs, files = [], []
    for name, is_dir in _listdir(dir_part):
        if name.startswith(".") and not prefix.startswith("."):
            continue
        if pre and not name.lower().startswith(pre):
            continue
        insert = name[len(prefix):] + ("/" if is_dir else "")
        (dirs if is_dir else files).append(
            Suggestion("path", name + ("/" if is_dir else ""), insert, "", is_dir))
    dirs.sort(key=lambda s: s.label.lower())
    files.sort(key=lambda s: s.label.lower())
    return (dirs + files)[:60]


def code_suggestions(lang, text_before, doc_words):
    word_m = re.search(r"[A-Za-z_][A-Za-z0-9_]*$", text_before)
    word = word_m.group(0) if word_m else ""
    line_prefix = text_before.lstrip()
    out = []
    # Whole-line templates: ghost covers the rest of the line.
    if line_prefix and (not line_prefix.startswith("#") or lang == "markdown"):
        for tpl in TEMPLATES.get(lang, ()):
            if tpl.startswith(line_prefix) and tpl != line_prefix:
                ghost = tpl[len(line_prefix):]
                out.append(Suggestion("template", tpl.strip(), ghost, ghost))
        # also: template that starts with the current word
        if word and len(line_prefix) == len(word):
            for tpl in TEMPLATES.get(lang, ()):
                if tpl.startswith(word) and tpl != word and not tpl.startswith(line_prefix + " "):
                    ghost = tpl[len(word):]
                    if all(s.insert != ghost for s in out):
                        out.append(Suggestion("template", tpl.strip(), ghost, ghost))
    if word:
        for trig, body in SNIPPETS.get(lang, {}).items():
            if trig.startswith(word) and trig != word:
                # popup-only entry: accepting inserts the body minus typed prefix
                out.append(Suggestion("snippet", trig + "  (snippet)", body))
        for kw in KEYWORDS.get(lang, ()):
            if kw.startswith(word) and kw != word:
                out.append(Suggestion("word", kw, kw[len(word):]))
        for w in sorted(doc_words):
            if w.startswith(word) and w != word and w not in KEYWORDS.get(lang, ()):
                out.append(Suggestion("word", w, w[len(word):]))
    return out[:40]
