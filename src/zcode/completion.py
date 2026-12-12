"""Suggestion engines for Z Code: whole-line templates, keywords, document
words and filesystem paths."""
import os
import re

from .i18n import T   # a snippet suggestion is labelled with T(); it was used without an import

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
        "EXPOSE ", "ENV ", "ARG ", "LABEL maintainer=\"you@example.com\"",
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


_SHELL_LANGS = ("bash", "sh", "shell", "zsh", "fish")


def shell_flag_suggestions(text_before, limit=30):
    """Flags of the command being typed, read from that command's own man page or --help
    (row 212). Only fires when the token being typed is already a flag, so typing a plain
    word never waits on a man page; manflags caches the page, so the cost is paid once per
    command rather than once per keystroke."""
    # only the command on the line being typed counts: a separator (a new line, a pipe, ; & ( )
    # starts a new command, and the arguments after it never cross into the previous line
    tail = re.split(r"[\n|;&(]", text_before)[-1]
    m = re.match(r"\s*([A-Za-z][\w.+-]*)(?:[ \t]+[^\s|;&]+)*[ \t]+(-{1,2}[\w-]*)$", tail)
    if not m:
        return []
    cmd, pref = m.group(1), m.group(2)
    if len(pref) < 2:
        return []
    from . import manflags
    try:
        opts = manflags.options(cmd)
    except Exception:
        return []
    out = []
    for flag in sorted(opts):
        if flag.startswith(pref) and flag != pref:
            desc = (opts[flag].get("text") or "").strip()
            # row 214: the whole description travels in the label; the popup elides it with an
            # ellipsis at its own edge and shows the full text as a tooltip, so no word is cut in half.
            out.append(Suggestion("flag", flag + ("  " + desc if desc else ""), flag[len(pref):]))
            if len(out) >= limit:
                break
    return out


def code_suggestions(lang, text_before, doc_words, doc_prefix=""):
    # context-aware engines first: HTML/XML tags+attributes, CSS/SCSS props+values
    if lang in ("html", "vue"):
        hs = html_suggestions(text_before)
        if hs:
            return hs
    if lang in ("css", "scss"):
        cs = css_suggestions(text_before, doc_prefix)
        if cs:
            return cs
    if lang in _SHELL_LANGS:
        fs = shell_flag_suggestions(text_before)
        if fs:
            return fs
    word_re = r"[A-Za-z_][A-Za-z0-9_-]*$" if lang in ("vue", "html", "css", "scss", "jsonc") else r"[A-Za-z_][A-Za-z0-9_]*$"
    word_m = re.search(word_re, text_before)
    word = word_m.group(0) if word_m else ""
    line_prefix = text_before.lstrip()
    out = []
    # Whole-line templates: ghost covers the rest of the line. Matching is
    # case-insensitive so "sel" completes SELECT in SQL; the canonical
    # casing of the template/keyword is what gets inserted.
    lp = line_prefix.lower()
    if line_prefix and (not line_prefix.startswith("#") or lang == "markdown"):
        for tpl in TEMPLATES.get(lang, ()):
            if tpl.lower().startswith(lp) and tpl.lower() != lp:
                ghost = tpl[len(line_prefix):]
                out.append(Suggestion("template", tpl.strip(), ghost, ghost))
        # also: template that starts with the current word
        if word and len(line_prefix) == len(word):
            for tpl in TEMPLATES.get(lang, ()):
                if tpl.lower().startswith(word.lower()) and tpl.lower() != word.lower() and not tpl.lower().startswith(lp + " "):
                    ghost = tpl[len(word):]
                    if all(s.insert != ghost for s in out):
                        out.append(Suggestion("template", tpl.strip(), ghost, ghost))
    if word:
        for trig, body in SNIPPETS.get(lang, {}).items():
            if trig.startswith(word) and trig != word:
                # popup-only entry: accepting inserts the body minus typed prefix
                out.append(Suggestion("snippet", trig + T("  (snippet) |  (مقتطف)"), body))
        for kw in KEYWORDS.get(lang, ()):
            if kw.lower().startswith(word.lower()) and kw.lower() != word.lower():
                out.append(Suggestion("word", kw, kw[len(word):]))
        for w in sorted(doc_words):
            if w.startswith(word) and w != word and w not in KEYWORDS.get(lang, ()):
                out.append(Suggestion("word", w, w[len(word):]))
    return out[:40]


# ================= 3.68: full-language coverage =================
# Context-aware engines (HTML/XML tags+attributes+values, CSS/SCSS
# properties+values) and keyword/template/snippet data for every
# remaining registry language, so no language falls back to bare
# document words.

KEYWORDS.update({
    "php": ("echo print if else elseif for foreach while do switch case break continue function return class "
            "public private protected static const new this self parent extends implements namespace use require "
            "include require_once include_once try catch finally throw array list isset empty unset true false null "
            "var global strlen count explode implode str_replace array_map array_filter json_encode json_decode").split(),
    "java": ("public private protected static final void int long double boolean char String class interface extends "
             "implements new this super return if else for while do switch case break continue try catch finally throw "
             "throws import package abstract enum instanceof synchronized volatile transient native strictfp var "
             "System out println print printf StringBuilder ArrayList HashMap List Map Optional Stream").split(),
    "lua": ("local function end if then else elseif for while do repeat until return break goto in and or not nil "
            "true false require module pairs ipairs print type tostring tonumber string table math io os coroutine "
            "pcall xpcall error setmetatable getmetatable rawget rawset select unpack").split(),
    "perl": ("my our local sub return if elsif else unless while until for foreach given when last next redo goto "
             "and or not xor use require package strict warnings print say chomp push pop shift unshift splice keys "
             "values each grep map sort split join length defined undef ref die eval wantarray").split(),
    "ruby": ("def end if else elsif unless while until for do begin rescue ensure raise return yield block class "
             "module attr_accessor attr_reader attr_writer initialize new puts print p require require_relative include "
             "extend self nil true false and or not lambda proc each map select reject reduce times upto downto").split(),
    "elixir": ("def defp defmodule defstruct defimpl defprotocol do end if else unless case cond when with for try "
               "rescue catch after raise throw fn pipe alias import require use quote unquote receive send spawn "
               "true false nil and or not in is_atom is_binary is_integer is_list is_map inspect").split(),
    "kotlin": ("fun val var class object interface enum data sealed inner open abstract override private protected "
               "public internal this super return if else when for while do break continue try catch finally throw "
               "import package as is in out by lazy init constructor companion apply let run also with it null true "
               "false println listOf mapOf setOf mutableListOf").split(),
    "swift": ("func let var class struct enum protocol extension init deinit self Self super return if else guard "
              "switch case default for while repeat break continue do try catch throw throws import typealias "
              "associatedtype where in is as private public internal fileprivate open static final lazy weak unowned "
              "optional nil true false print map filter reduce").split(),
    "scala": ("def val var class object trait extends with new this super return if else match case for while do "
              "yield try catch finally throw import package private protected abstract final sealed lazy implicit "
              "override type true false null println List Map Set Option Some None Future").split(),
    "dart": ("void int double num bool String var final const late dynamic class extends implements with mixin enum "
             "abstract static get set this super return if else switch case default for while do break continue try "
             "catch finally throw rethrow assert import export library part as show hide is new async await yield "
             "true false null print List Map Set Future Stream required").split(),
    "groovy": ("def class interface enum trait extends implements new this super return if else switch case default "
               "for while do break continue try catch finally throw throws import package static final abstract "
               "synchronized as in instanceof assert true false null println print each collect findAll inject").split(),
    "zig": ("const var fn pub return if else switch while for break continue defer errdefer try catch unreachable "
            "comptime inline noinline asm struct enum union error anytype void bool u8 u16 u32 u64 i8 i16 i32 i64 "
            "f32 f64 usize isize true false null undefined and or not orelse usingnamespace test std debug print "
            "mem Allocator ArrayList").split(),
    "proto": ("syntax package import option message enum service rpc returns repeated optional required oneof map "
              "reserved extensions to max extend string bytes bool int32 int64 uint32 uint64 sint32 sint64 fixed32 "
              "fixed64 sfixed32 sfixed64 float double stream true false").split(),
    "solidity": ("pragma contract interface library abstract is struct enum event modifier function constructor "
                 "receive fallback public private internal external pure view payable virtual override returns return "
                 "if else for while do break continue try catch new delete using mapping address bool string bytes "
                 "uint int uint256 bytes32 memory storage calldata immutable constant require revert assert emit "
                 "msg sender value block timestamp keccak256 abi true false").split(),
    "r": ("function if else repeat while for in break next return TRUE FALSE NULL NA NaN Inf library require source "
          "print cat paste paste0 sprintf length nrow ncol names colnames rownames c list data.frame matrix array "
          "factor vector seq rep sapply lapply apply tapply mapply summary head tail str class typeof which unique "
          "sort order table merge subset read.csv write.csv ggplot aes geom_point geom_line theme").split(),
    "julia": ("function end if elseif else for while do break continue return let const global local struct "
              "mutable abstract primitive type where in isa module baremodule import using export try catch finally "
              "throw begin quote macro true false nothing missing print println push! pop! length size map filter "
              "reduce collect range zeros ones rand Dict Set Vector Matrix").split(),
    "powershell": ("function param begin process end if else elseif switch for foreach while do until break continue "
                   "return try catch finally throw trap in Get-ChildItem Get-Content Set-Content Get-Process "
                   "Get-Service Start-Service Stop-Service Restart-Service Test-Path New-Item Remove-Item Copy-Item "
                   "Move-Item Rename-Item Select-Object Where-Object ForEach-Object Sort-Object Measure-Object "
                   "Export-Csv Import-Csv ConvertTo-Json ConvertFrom-Json Invoke-RestMethod Invoke-WebRequest "
                   "Write-Host Write-Output Write-Error Read-Host").split(),
    "batch": ("echo set setlocal endlocal if else exist not defined equ neq lss leq gtr geq for do in call goto exit "
              "pause rem cls cd dir copy move del ren md rd type findstr xcopy robocopy start tasklist taskkill "
              "sc reg ipconfig ping choice errorlevel shift").split(),
    "makefile": ("all clean install uninstall test build run CC CFLAGS LDFLAGS LDLIBS TARGET SRCS OBJS DEPS PREFIX "
                 "DESTDIR PHONY SHELL MAKE MAKEFLAGS ifeq ifneq ifdef ifndef else endif define endef include export "
                 "override vpath wildcard patsubst subst dir notdir basename addprefix addsuffix foreach call eval "
                 "shell error warning info").split(),
    "cmake": ("cmake_minimum_required project add_executable add_library target_link_libraries target_include_directories "
              "target_compile_definitions target_compile_options find_package find_library find_path find_file "
              "include_directories link_directories link_libraries add_subdirectory add_custom_command "
              "add_custom_target set unset option if elseif else endif foreach endforeach while endwhile function "
              "endfunction macro endmacro message return install enable_testing add_test include string list math "
              "file configure_file execute_process VERSION DESCRIPTION LANGUAGES CXX C STATIC SHARED MODULE "
              "REQUIRED PRIVATE PUBLIC INTERFACE STATUS FATAL_ERROR WARNING").split(),
    "config": ("server host port user password database ssl timeout retries enabled debug log level path url key "
               "secret token name value default true false yes no on off workers threads max min size").split(),
    "hcl": ("resource provider variable output locals module data terraform backend required_providers source "
            "version region profile access_key secret_key tags count for_each depends_on lifecycle precondition "
            "postcondition dynamic content true false null string number bool list map set object tuple any").split(),
    "graphql": ("query mutation subscription fragment on schema type interface union enum input extend scalar "
                "implements directive repeatable id String Int Float Boolean ID true false null").split(),
    "tcl": ("proc set unset if elseif else switch default for foreach while break continue return expr puts gets "
            "string list lappend lindex llength lsort dict array incr append global variable namespace source package "
            "catch error eval uplevel upvar regexp regsub split join scan format clock file glob pwd cd open close "
            "read info exists rename after vwait").split(),
    "tex": ("documentclass usepackage begin end section subsection subsubsection paragraph chapter part title author "
            "date maketitle tableofcontents label ref cite bibliography bibliographystyle includegraphics caption "
            "textbf textit emph underline frac sqrt sum int item enumerate itemize figure table equation align center "
            "newcommand renewcommand input include footnote marginpar href url verbatim lstlisting").split(),
    "matlab": ("function end if elseif else for while switch case otherwise break continue return try catch global "
               "persistent classdef properties methods events enumeration parfor spmd sprintf fprintf disp error "
               "warning num2str str2num length size zeros ones eye rand randn linspace logspace plot figure subplot "
               "xlabel ylabel title legend grid hold axis save load clear clc close find unique sort sum mean std").split(),
    "fortran": ("program module use implicit none integer real double precision complex logical character parameter "
                "dimension allocatable allocate deallocate intent in out inout subroutine function return call if "
                "then else elseif endif do while enddo cycle exit select case default where forall contains interface "
                "public private save common data format write read print open close rewind stop end allocate").split(),
    "pascal": ("program unit uses interface implementation type var const begin end if then else case of for to "
               "downto while do repeat until break continue exit procedure function record array set string integer "
               "real boolean char write writeln read readln new dispose length copy pos delete insert inc dec ord chr "
               "true false nil and or not xor div mod shr shl").split(),
    "d": ("import module class struct union enum interface template mixin alias this super return if else switch "
          "case default for foreach foreach_reverse while do break continue goto try catch finally throw assert "
          "new delete cast in out inout ref scope const immutable shared static final abstract override synchronized "
          "public private protected package export extern void bool int uint long ulong float double char string "
          "true false null writeln writefln std stdio array map").split(),
    "verilog": ("module endmodule input output inout wire reg logic parameter localparam always always_ff always_comb "
                "always_latch initial begin end if else case casez casex default for while repeat forever generate "
                "endgenerate assign function endfunction task endtask posedge negedge clk rst enable display monitor "
                "finish timescale define include signed unsigned typedef struct enum package import").split(),
    "vhdl": ("entity architecture port signal variable constant type subtype record array process begin end if then "
             "elsif else case when for while loop next exit wait until rising_edge falling_edge std_logic std_logic_vector "
             "unsigned signed integer boolean bit true false library use ieee std_logic_1164 numeric_std component "
             "generic map configuration package body function procedure report severity assert").split(),
    "coffee": ("if else unless switch when then for in of while until loop break continue return try catch finally "
               "throw class extends super new this delete typeof instanceof do and or not is isnt yes no on off true "
               "false null undefined require module exports console log").split(),
    "asm": ("mov lea push pop call ret jmp je jne jz jnz jl jle jg jge jb jbe ja jae cmp test add sub mul imul div "
            "idiv inc dec neg and or xor not shl shr sal sar rol ror nop int syscall sysenter section global extern "
            "text data bss rodata db dw dd dq equ times resb resw resd resq rax rbx rcx rdx rsi rdi rbp rsp r8 r9 "
            "eax ebx ecx edx esi edi esp ebp").split(),
    "vue": ("template script style setup scoped export default data methods computed watch mounted created props "
            "emit components directives mixins ref reactive computed watchEffect onMounted onUnmounted defineProps "
            "defineEmits v-if v-else v-for v-bind v-on v-model v-show v-slot key lang name").split(),
    "scss": ("color background background-color font-size font-family font-weight margin padding border border-radius "
             "display flex grid gap width height position transition box-shadow media hover justify-content "
             "align-items flex-direction text-align line-height overflow cursor mixin include extend function return "
             "if else for each while use import variable content nth map-get lighten darken rgba").split(),
    "haskell": ("module where import qualified as hiding data type newtype class instance deriving show read eq ord "
                "enum bounded functor applicative monad foldable traversable let in case of do if then else where "
                "otherwise return pure fmap map filter foldl foldr zip unzip take drop head tail length reverse "
                "concat sum product maximum minimum elem notElem lookup maybe either fst snd curry uncurry flip const "
                "id error undefined putStrLn getLine print main IO Maybe Just Nothing Either Left Right").split(),
    "jsonc": ("true false null name version description main scripts dependencies devDependencies author license "
              "private engines repository keywords config").split(),
    "diff": ("diff index new deleted similarity rename from to Binary GIT a b").split(),
})

TEMPLATES.update({
    "php": ["<?php", 'declare(strict_types=1);', "function name($arg) {",
            'if ($x) {', "foreach ($items as $item) {", 'echo $name;',
            'try {', "} catch (Throwable $e) {", 'header("Content-Type: application/json");',
            'json_encode($data)', "$pdo = new PDO(", "$stmt->execute(["],
    "java": ["public class Main {", "public static void main(String[] args) {",
             "System.out.println(", "private final String ", "for (int i = 0; i < n; i++) {",
             "try {", "} catch (Exception e) {", "return ", "import java.util.",
             "List<String> items = new ArrayList<>();", "if (x != null) {", "@Override"],
    "lua": ["local function name(arg)", "for i = 1, #t do", 'for k, v in pairs(t) do',
            'if x then', "local M = {}", "return M", 'print(', "local ok, err = pcall(function()",
            'table.insert(t, ', 'string.format("%s", '],
    "perl": ["#!/usr/bin/env perl", "use strict;", "use warnings;", "sub name {", 'my ($arg) = @_;',
             'my $x = ', 'for my $item (@items) {', 'if ($x) {', 'print "$x\\n";',
             'open my $fh, "<", $file or die $!;'],
    "ruby": ["#!/usr/bin/env ruby", "def name(arg)", "end", 'if x', "items.each do |item|",
             'puts ', 'class Name', 'attr_accessor :', 'begin', 'rescue StandardError => e',
             'require "json"', 'raise ArgumentError, '],
    "kotlin": ["fun main() {", 'println("Hello")', "class Name(", "data class ",
               "for (item in items) {", "if (x != null) {", "val items = listOf(",
               "fun name(arg: String): Int {", "try {", "} catch (e: Exception) {", "object ", "companion object {"],
    "swift": ["import Foundation", "func name(_ arg: String) -> Int {", "struct Name {",
              "class Name {", "let x = ", "var items = [", "for item in items {",
              "if let x = opt {", "guard let x = opt else {", 'print(', "return "],
    "dart": ["void main() {", 'print("Hello");', "class Name {", "final String name;",
             "for (final item in items) {", "if (x != null) {", "return ", "Future<void> load() async {",
             "try {", "} catch (e) {", "import 'package:"],
    "r": ["library(tidyverse)", "data <- read.csv(", "name <- function(arg) {", "if (x) {",
          "for (item in items) {", "print(", "ggplot(data, aes(x = x, y = y)) +", "geom_point()",
          "sapply(items, function(x) ", "summary(data)", "df %>% filter(", "%>% mutate("],
    "powershell": ["param(", "function Get-Name {", "if ($x) {", "foreach ($item in $items) {",
                   "try {", "} catch {", "Write-Host ", "Get-ChildItem -Path ", "Test-Path ",
                   "$ErrorActionPreference = \"Stop\""],
    "makefile": [".PHONY: all clean test", "all: build", "CC ?= gcc", "CFLAGS += -Wall -Wextra",
                 "TARGET = app", "SRCS = $(wildcard src/*.c)", "OBJS = $(SRCS:.c=.o)",
                 "$(TARGET): $(OBJS)", "\t$(CC) $(CFLAGS) -o $@ $^", "clean:", "\trm -f $(OBJS) $(TARGET)",
                 "test: $(TARGET)", "\t./$(TARGET) --test"],
    "cmake": ["cmake_minimum_required(VERSION 3.20)", "project(MyApp VERSION 1.0 LANGUAGES CXX)",
              "set(CMAKE_CXX_STANDARD 17)", "add_executable(app src/main.cpp)",
              "target_link_libraries(app PRIVATE ", "find_package(", "target_include_directories(app PRIVATE ",
              "install(TARGETS app DESTINATION bin)", "enable_testing()", "add_test(NAME app COMMAND app)"],
    "config": ["[server]", "host = localhost", "port = 8080", "[database]", "url = ",
               "debug = false", "# comment", "KEY=value", "export PATH="],
    "hcl": ['resource "aws_instance" "main" {', 'ami           = "', 'instance_type = "t3.micro"',
            'variable "', 'default = "', 'output "', 'value = ', 'tags = {', 'Name = "'],
    "graphql": ["type Query {", "type Mutation {", "type User {", "id: ID!", "name: String!",
                "input CreateUserInput {", "query GetUser($id: ID!) {", "mutation CreateUser($input: CreateUserInput!) {",
                "fragment UserFields on User {"],
    "tex": ["\\documentclass{article}", "\\usepackage{graphicx}", "\\begin{document}",
            "\\section{", "\\begin{itemize}", "\\item ", "\\begin{figure}[h]", "\\includegraphics[width=\\textwidth]{",
            "\\caption{", "\\label{fig:", "\\textbf{", "\\frac{a}{b}", "\\end{document}"],
    "asm": ["section .text", "global _start", "_start:", "mov rax, 1", "mov rdi, 1", "syscall",
            "section .data", "msg db ", "mov rax, 60", "xor rdi, rdi", "push rbp", "mov rbp, rsp", "pop rbp", "ret"],
    "verilog": ["module top(", "input wire clk,", "input wire rst,", "output reg [7:0] data", ");",
                "always @(posedge clk) begin", "if (rst) begin", "end else begin", "endmodule",
                "parameter WIDTH = 8;", "localparam IDLE = 2'b00;"],
    "vhdl": ["library ieee;", "use ieee.std_logic_1164.all;", "use ieee.numeric_std.all;",
             "entity top is", "port (", "clk : in std_logic;", "end entity;",
             "architecture rtl of top is", "begin", "process(clk) begin", "if rising_edge(clk) then", "end architecture;"],
    "batch": ["@echo off", "setlocal enabledelayedexpansion", 'if "%1"=="" (', "if errorlevel 1 (",
              "for %%f in (*.txt) do (", "echo %VAR%", 'set "VAR=value"', "goto :eof", "exit /b 0", "call :func arg"],
    "fortran": ["program main", "implicit none", "integer :: i", "real(8) :: x", "do i = 1, 10",
                "if (x > 0.0) then", "print *, ", "contains", "subroutine name(arg)", "end program main"],
    "pascal": ["program Main;", "uses SysUtils;", "var", "  x: Integer;", "begin", "if x > 0 then",
               "for i := 1 to 10 do", "writeln(", "procedure Name(arg: Integer);", "end."],
    "d": ["import std.stdio;", "void main() {", 'writeln("Hello");', "int add(int a, int b) {",
          "foreach (item; items) {", "if (x > 0) {", "return ", "class Name {", "struct Point {", "auto x = "],
    "haskell": ["module Main where", "main :: IO ()", "main = do", 'putStrLn "Hello"', "import Data.List",
                "name :: Int -> Int", "name x = x + 1", "case x of", "let y = ", "where", "data Point = Point { x :: Int, y :: Int }"],
    "coffee": ["square = (x) -> x * x", "if x?", "for item in items", "console.log ", "class Name",
               "constructor: (@arg) ->", "module.exports = ", "try", "catch err"],
    "zig": ['const std = @import("std");', "pub fn main() !void {", 'std.debug.print("Hello\\n", .{});',
            "const x: i32 = ", "if (x > 0) {", "for (items) |item| {", "return error.Failed;",
            "var list = std.ArrayList(u8).init(allocator);", 'test "basic" {'],
    "proto": ['syntax = "proto3";', "package app.v1;", "message User {", "  string name = 1;",
              "  int32 id = 2;", "service UserService {", "  rpc GetUser(GetUserRequest) returns (User);",
              "repeated string tags = 3;"],
    "solidity": ['pragma solidity ^0.8.0;', "contract Token {", "uint256 public totalSupply;",
                 "mapping(address => uint256) public balanceOf;", "constructor() {",
                 "function transfer(address to, uint256 amount) public returns (bool) {",
                 "require(amount > 0, \"amount\");", "emit Transfer(msg.sender, to, amount);",
                 "event Transfer(address indexed from, address indexed to, uint256 value);"],
    "scala": ["object Main extends App {", 'println("Hello")', "def name(arg: String): Int = {",
              "val items = List(", "for (item <- items) {", "if (x != null) {", "case class ",
              "items.map(x => x * 2)", "match {", "case Some(x) =>", "case None =>"],
    "groovy": ["def name(arg) {", 'println "Hello"', "class Name {", "items.each { item ->",
               "if (x) {", "def list = [1, 2, 3]", "def map = [key: 'value']", "try {", "} catch (Exception e) {"],
    "elixir": ["defmodule Name do", "def name(arg) do", "end", "if x do", "Enum.map(items, fn x ->",
               "case result do", "{:ok, value} ->", "{:error, reason} ->", 'IO.puts(', "@spec name(String.t()) :: integer()"],
    "matlab": ["function y = name(x)", "if x > 0", "for i = 1:10", "plot(x, y)", "xlabel('x');",
               "title('Title');", "A = zeros(3, 3);", "b = [1; 2; 3];", "x = A\\b;", "fprintf('%f\\n', x);"],
    "tcl": ["proc name {arg} {", "if {$x > 0} {", "foreach item $items {", "puts $x", "set x 1",
            "expr {$a + $b}", "open $file r", "gets $fh line", "close $fh", "return $result"],
    "vue": ["<template>", "<script setup>", 'import { ref } from "vue"', "const count = ref(0)",
            "</script>", "<style scoped>", "defineProps({", "defineEmits([", "onMounted(() => {"],
    "scss": ["@use 'sass:math';", "@mixin center {", "@include center;", "$primary: #0af;",
             ".card {", "  &:hover {", "@media (max-width: 768px) {", "@each $name in $list {", "@function rem($px) {"],
    "jsonc": ['"compilerOptions": {', '"target": "es2020"', '"strict": true,', '"extends": "'],
    "julia": ["function name(x)", "if x > 0", "for i in 1:10", "println(", "push!(arr, x)",
              "using LinearAlgebra", "struct Point", "end", "map(x -> x^2, arr)", "Dict(\"a\" => 1)"],
    "sql": [],  # already has data above
})

SNIPPETS.update({
    "php": {"func": _j("function myFunc($arg) {", "    return $arg;", "}"),
            "class": _j("class MyClass {", "    public function __construct() {", "    }", "}"),
            "try": _j("try {", "    ", "} catch (Throwable $e) {", "    echo $e->getMessage();", "}")},
    "java": {"main": _j("public static void main(String[] args) {", "    ", "}"),
             "class": _j("public class MyClass {", "    ", "}"),
             "try": _j("try {", "    ", "} catch (Exception e) {", "    e.printStackTrace();", "}")},
    "ruby": {"def": _j("def my_method(arg)", "  arg", "end"),
             "class": _j("class MyClass", "  def initialize", "  end", "end"),
             "each": "items.each { |item| puts item }"},
    "lua": {"func": _j("local function myFunc(arg)", "  return arg", "end"),
            "module": _j("local M = {}", "", "function M.run()", "end", "", "return M")},
    "perl": {"sub": _j("sub my_func {", "    my ($arg) = @_;", "    return $arg;", "}"),
             "open": _j('open my $fh, "<", $file or die $!;', "while (my $line = <$fh>) {",
                        "    chomp $line;", "}", "close $fh;")},
    "powershell": {"func": _j("function Get-MyThing {", "    param(", "        [string]$Name", "    )",
                              "    ", "}"),
                   "try": _j("try {", "    ", "} catch {", "    Write-Error $_", "}")},
    "kotlin": {"fun": _j("fun myFunc(arg: String): Int {", "    return 0", "}"),
               "data": _j("data class Item(", "    val name: String,", "    val value: Int", ")")},
    "swift": {"func": _j("func myFunc(_ arg: String) -> Int {", "    return 0", "}"),
              "struct": _j("struct Item {", "    let name: String", "}")},
    "r": {"func": _j("my_func <- function(arg) {", "    arg", "}"),
          "ggplot": _j("ggplot(data, aes(x = x, y = y)) +", "    geom_point() +", "    theme_minimal()")},
    "makefile": {"rule": _j("$(TARGET): $(OBJS)", "\t$(CC) $(CFLAGS) -o $@ $^"),
                 "phony": _j(".PHONY: all clean test")},
    "cmake": {"exe": _j("add_executable(app src/main.cpp)", "target_link_libraries(app PRIVATE ${LIBS})"),
              "find": _j("find_package(Boost REQUIRED)", "target_link_libraries(app PRIVATE Boost::boost)")},
    "tex": {"fig": _j("\\begin{figure}[h]", "    \\centering", "    \\includegraphics[width=\\textwidth]{image}",
                      "    \\caption{Caption}", "    \\label{fig:label}", "\\end{figure}"),
            "eq": _j("\\begin{equation}", "    E = mc^2", "\\end{equation}")},
    "dart": {"class": _j("class MyClass {", "  MyClass();", "}"),
             "main": _j("void main() {", "  ", "}")},
    "scala": {"obj": _j("object Main extends App {", "  ", "}"),
              "case": _j("case class Item(name: String, value: Int)")},
    "groovy": {"cls": _j("class MyClass {", "    static void main(String[] args) {", "    }", "}")},
    "haskell": {"main": _j("main :: IO ()", 'main = putStrLn "Hello"'),
                "data": "data Item = Item { name :: String, value :: Int }"},
    "zig": {"main": _j('const std = @import("std");', "", "pub fn main() !void {",
                       '    std.debug.print("Hello\\n", .{});', "}")},
    "proto": {"msg": _j("message MyMessage {", "  string name = 1;", "}")},
    "solidity": {"contract": _j("// SPDX-License-Identifier: MIT", "pragma solidity ^0.8.0;", "",
                                "contract MyContract {", "    ", "}")},
})

# ---- HTML / XML: tags, per-tag attributes, attribute values ----
HTML_TAGS = ("html head body title meta link style script noscript base header footer main nav aside section "
             "article div span p a img picture figure figcaption ul ol li dl dt dd table thead tbody tfoot tr "
             "th td caption colgroup col form input button select option optgroup textarea label fieldset legend "
             "datalist output progress meter details summary dialog h1 h2 h3 h4 h5 h6 blockquote q cite code pre "
             "kbd samp var mark small strong em b i u s sub sup abbr address time data ruby rt rp bdi bdo wbr br "
             "hr iframe embed object param video audio source track canvas svg map area template slot portal "
             "search").split()

HTML_ATTRS = {
    "*": ("class id style title hidden tabindex accesskey contenteditable dir lang draggable spellcheck "
          "translate slot part data-* aria-label aria-hidden role onclick onchange oninput onsubmit onload "
          "onerror onfocus onblur onkeydown onkeyup onmouseover").split(),
    "a": "href target rel download hreflang type ping referrerpolicy".split(),
    "img": "src alt width height loading srcset sizes decoding fetchpriority crossorigin usemap ismap referrerpolicy".split(),
    "input": ("type name value placeholder required disabled readonly checked minlength maxlength min max step "
              "pattern autocomplete autofocus multiple accept list form formaction formmethod formnovalidate "
              "formtarget size src alt width height").split(),
    "form": "action method enctype target novalidate autocomplete name rel".split(),
    "button": "type name value disabled formaction formmethod formnovalidate formtarget autofocus popovertarget".split(),
    "script": "src type async defer crossorigin integrity nomodule referrerpolicy fetchpriority".split(),
    "link": "href rel type media sizes crossorigin integrity as disabled fetchpriority hreflang referrerpolicy".split(),
    "meta": "name content charset http-equiv media".split(),
    "video": "src controls autoplay loop muted poster preload width height playsinline crossorigin disablepictureinpicture".split(),
    "audio": "src controls autoplay loop muted preload crossorigin".split(),
    "source": "src srcset type media sizes width height".split(),
    "track": "kind src srclang label default".split(),
    "iframe": ("src srcdoc name width height allow allowfullscreen loading sandbox referrerpolicy "
               "credentialless").split(),
    "img srcset": [],
    "select": "name multiple size required disabled autofocus form".split(),
    "option": "value selected disabled label".split(),
    "optgroup": "label disabled".split(),
    "textarea": "name rows cols placeholder required disabled readonly maxlength minlength wrap autofocus form".split(),
    "label": "for form".split(),
    "table": "border cellpadding cellspacing summary".split(),
    "td": "colspan rowspan headers abbr".split(),
    "th": "colspan rowspan headers abbr scope".split(),
    "col": "span width".split(),
    "colgroup": "span width".split(),
    "ol": "reversed start type".split(),
    "li": "value".split(),
    "time": "datetime".split(),
    "data": "value".split(),
    "details": "open name".split(),
    "dialog": "open".split(),
    "embed": "src type width height".split(),
    "object": "data type width height name form usemap".split(),
    "param": "name value".split(),
    "area": "alt coords shape href target rel download ping referrerpolicy".split(),
    "map": "name".split(),
    "blockquote": "cite".split(),
    "q": "cite".split(),
    "del": "cite datetime".split(),
    "ins": "cite datetime".split(),
    "base": "href target".split(),
    "html": "lang dir".split(),
    "style": "media type nonce title".split(),
    "canvas": "width height".split(),
    "fieldset": "disabled form name".split(),
    "legend": [],
    "meter": "value min max low high optimum form".split(),
    "progress": "value max".split(),
    "output": "for form name".split(),
}

HTML_VALUES = {
    "type": ("text email password number tel url search date time datetime-local month week color range checkbox "
             "radio file hidden submit reset button image stylesheet module text/javascript application/javascript "
             "text/css video/mp4 audio/mpeg image/png image/jpeg image/webp image/svg+xml").split(),
    "rel": ("stylesheet icon preload prefetch preconnect modulepreload manifest noopener noreferrer nofollow "
            "alternate canonical author license next prev").split(),
    "target": "_blank _self _parent _top".split(),
    "method": "get post dialog".split(),
    "enctype": "application/x-www-form-urlencoded multipart/form-data text/plain".split(),
    "loading": "lazy eager".split(),
    "dir": "ltr rtl auto".split(),
    "charset": ("UTF-8",),
    "crossorigin": "anonymous use-credentials".split(),
    "referrerpolicy": ("no-referrer no-referrer-when-downgrade origin origin-when-cross-origin "
                       "same-origin strict-origin strict-origin-when-cross-origin unsafe-url").split(),
    "autocomplete": "on off name email username current-password new-password tel url".split(),
    "contenteditable": "true false plaintext-only".split(),
    "draggable": "true false".split(),
    "spellcheck": "true false".split(),
    "translate": "yes no".split(),
    "wrap": "soft hard off".split(),
    "preload": "none metadata auto".split(),
    "as": "script style font image fetch document audio video worker".split(),
    "scope": "col row colgroup rowgroup".split(),
    "kind": "subtitles captions descriptions chapters metadata".split(),
    "shape": "rect circle poly default".split(),
    "decoding": "sync async auto".split(),
    "fetchpriority": "high low auto".split(),
    "inputmode": "none text decimal numeric tel search email url".split(),
    "popovertargetaction": "toggle show hide".split(),
    "formmethod": "get post dialog".split(),
    "formtarget": "_blank _self _parent _top".split(),
    "http-equiv": "refresh content-type content-security-policy x-ua-compatible".split(),
    "name": "viewport description keywords author theme-color robots generator".split(),
    "sandbox": "allow-scripts allow-same-origin allow-forms allow-popups allow-modals allow-top-navigation".split(),
}

_ATTR_WORD_RE = re.compile(r"([a-zA-Z*-]*)$")


def html_suggestions(text_before):
    """Context-aware HTML completions: tag names, per-tag attributes, and
    attribute values. Returns a list (possibly empty) when the cursor is in
    tag context, else None."""
    m = re.search(r"<([a-zA-Z][a-zA-Z0-9-]*)((?:\s[^<>]*)?)$", text_before)
    if m and m.group(2):
        tag = m.group(1).lower()
        attrs_part = m.group(2)
        # attribute value context: attr="partial / attr='partial / attr=partial
        vm = re.search(r"([a-zA-Z*-]+)\s*=\s*([\"'])([a-zA-Z0-9\-_./:#% ]*)$", attrs_part)
        if vm:
            attr, val = vm.group(1).lower(), vm.group(3)
            vals = HTML_VALUES.get(attr, ())
            out = [Suggestion("word", v, v[len(val):])
                   for v in vals if v.lower().startswith(val.lower()) and v != val]
            return out
        vm = re.search(r"([a-zA-Z*-]+)\s*=\s*([a-zA-Z0-9\-_./:]+)$", attrs_part)
        if vm:
            attr, val = vm.group(1).lower(), vm.group(2)
            vals = HTML_VALUES.get(attr, ())
            out = [Suggestion("word", v, v[len(val):])
                   for v in vals if v.lower().startswith(val.lower()) and v != val]
            return out
        # attribute name context
        word = _ATTR_WORD_RE.search(attrs_part).group(1).lower()
        used = set(a.lower() for a in re.findall(r"([a-zA-Z*-]+)\s*=", attrs_part))
        attrs = list(dict.fromkeys(list(HTML_ATTRS.get("*", ())) + list(HTML_ATTRS.get(tag, ()))))
        out = []
        for a in attrs:
            al = a.lower()
            if al in used or (word and not al.startswith(word)) or al == word:
                continue
            out.append(Suggestion("word", a + '=""', a[len(word):] + '=""'))
        return out[:40]
    # closing tag context </pa
    m = re.search(r"</([a-zA-Z][a-zA-Z0-9-]*)?$", text_before)
    if m:
        pre = (m.group(1) or "").lower()
        return [Suggestion("word", "</" + t + ">", t[len(pre):] + ">")
                for t in HTML_TAGS if t.startswith(pre) and t != pre][:40]
    # opening tag context <di
    m = re.search(r"<([a-zA-Z][a-zA-Z0-9-]*)?$", text_before)
    if m:
        pre = (m.group(1) or "").lower()
        return [Suggestion("word", "<" + t + ">", t[len(pre):] + ">")
                for t in HTML_TAGS if t.startswith(pre) and t != pre][:40]
    return None


# ---- CSS / SCSS: properties inside blocks, values after "prop:" ----
CSS_PROPERTIES = ("accent-color align-content align-items align-self all animation animation-delay "
    "animation-direction animation-duration animation-fill-mode animation-name animation-timing-function "
    "appearance aspect-ratio backdrop-filter backface-visibility background background-attachment "
    "background-blend-mode background-clip background-color background-image background-origin "
    "background-position background-repeat background-size border border-bottom border-bottom-color "
    "border-bottom-left-radius border-bottom-right-radius border-bottom-width border-collapse border-color "
    "border-left border-left-color border-left-width border-radius border-right border-right-color "
    "border-right-width border-spacing border-style border-top border-top-color border-top-left-radius "
    "border-top-right-radius border-top-width border-width bottom box-decoration-break box-shadow box-sizing "
    "break-after break-before break-inside caption-side caret-color clear clip clip-path color color-scheme "
    "column-count column-fill column-gap column-rule column-span column-width columns content counter-increment "
    "counter-reset cursor direction display empty-cells filter flex flex-basis flex-direction flex-flow "
    "flex-grow flex-shrink flex-wrap float font font-family font-feature-settings font-kerning font-optical-sizing "
    "font-size font-size-adjust font-stretch font-style font-variant font-variant-caps font-weight gap "
    "grid grid-area grid-auto-columns grid-auto-flow grid-auto-rows grid-column grid-column-end "
    "grid-column-start grid-gap grid-row grid-row-end grid-row-start grid-template grid-template-areas "
    "grid-template-columns grid-template-rows height hyphens image-rendering inset inline-size isolation "
    "justify-content justify-items justify-self left letter-spacing line-clamp line-height list-style "
    "list-style-image list-style-position list-style-type margin margin-bottom margin-left margin-right "
    "margin-top mask max-height max-width min-height min-width mix-blend-mode object-fit object-position "
    "opacity order orphans outline outline-color outline-offset outline-style outline-width overflow "
    "overflow-wrap overflow-x overflow-y overscroll-behavior padding padding-bottom padding-left padding-right "
    "padding-top page-break-after page-break-before perspective place-content place-items place-self "
    "pointer-events position print-color-adjust quotes resize right rotate row-gap scale scroll-behavior "
    "scroll-margin scroll-padding scroll-snap-align scroll-snap-type scrollbar-color scrollbar-width "
    "tab-size table-layout text-align text-align-last text-decoration text-decoration-color "
    "text-decoration-line text-decoration-style text-decoration-thickness text-indent text-justify "
    "text-overflow text-shadow text-transform text-underline-offset top touch-action transform "
    "transform-origin transform-style transition transition-delay transition-duration transition-property "
    "transition-timing-function translate unicode-bidi user-select vertical-align visibility white-space "
    "widows width will-change word-break word-spacing word-wrap writing-mode z-index zoom").split()

CSS_VALUES = {
    "display": ("block inline inline-block flex inline-flex grid inline-grid flow-root none contents "
                "table table-row table-cell list-item").split(),
    "position": "static relative absolute fixed sticky".split(),
    "flex-direction": "row row-reverse column column-reverse".split(),
    "flex-wrap": "nowrap wrap wrap-reverse".split(),
    "justify-content": ("flex-start flex-end center space-between space-around space-evenly start end "
                        "left right normal stretch").split(),
    "align-items": "stretch flex-start flex-end center baseline start end normal".split(),
    "align-content": ("stretch flex-start flex-end center space-between space-around space-evenly "
                      "start end baseline").split(),
    "align-self": "auto stretch flex-start flex-end center baseline start end".split(),
    "justify-items": "stretch start end center baseline normal".split(),
    "justify-self": "auto stretch start end center baseline".split(),
    "text-align": "left right center justify start end".split(),
    "vertical-align": "baseline sub super top text-top middle bottom text-bottom".split(),
    "font-weight": "normal bold bolder lighter 100 200 300 400 500 600 700 800 900".split(),
    "font-style": "normal italic oblique".split(),
    "text-transform": "none capitalize uppercase lowercase full-width".split(),
    "text-decoration-line": "none underline overline line-through blink".split(),
    "text-decoration": "none underline overline line-through underline dotted".split(),
    "white-space": "normal nowrap pre pre-wrap pre-line break-spaces".split(),
    "word-break": "normal break-all keep-all break-word".split(),
    "overflow": "visible hidden clip scroll auto".split(),
    "overflow-x": "visible hidden clip scroll auto".split(),
    "overflow-y": "visible hidden clip scroll auto".split(),
    "visibility": "visible hidden collapse".split(),
    "cursor": ("auto default pointer text move not-allowed grab grabbing wait help crosshair cell "
               "zoom-in zoom-out ew-resize ns-resize nesw-resize nwse-resize").split(),
    "float": "left right none inline-start inline-end".split(),
    "clear": "none left right both inline-start inline-end".split(),
    "box-sizing": "content-box border-box".split(),
    "border-style": "none hidden dotted dashed solid double groove ridge inset outset".split(),
    "background-repeat": "repeat repeat-x repeat-y no-repeat space round".split(),
    "background-attachment": "scroll fixed local".split(),
    "background-size": "auto cover contain".split(),
    "background-position": ("left top center bottom right left top left center left bottom center top "
                            "center center center bottom right top right center right bottom").split(),
    "background-clip": "border-box padding-box content-box text".split(),
    "object-fit": "fill contain cover none scale-down".split(),
    "object-position": "center top bottom left right".split(),
    "list-style-type": "disc circle square decimal decimal-leading-zero lower-roman upper-roman lower-alpha upper-alpha none".split(),
    "list-style-position": "inside outside".split(),
    "table-layout": "auto fixed".split(),
    "border-collapse": "separate collapse".split(),
    "caption-side": "top bottom".split(),
    "empty-cells": "show hide".split(),
    "pointer-events": "auto none visiblePainted visibleFill visibleStroke visible painted fill stroke all".split(),
    "user-select": "auto text none contain all".split(),
    "resize": "none both horizontal vertical block inline".split(),
    "scroll-behavior": "auto smooth".split(),
    "scroll-snap-type": "none x y block inline both mandatory proximity".split(),
    "scroll-snap-align": "none start end center".split(),
    "overscroll-behavior": "auto contain none".split(),
    "touch-action": "auto none pan-x pan-y manipulation".split(),
    "isolation": "auto isolate".split(),
    "mix-blend-mode": ("normal multiply screen overlay darken lighten color-dodge color-burn hard-light "
                       "soft-light difference exclusion hue saturation color luminosity").split(),
    "background-blend-mode": ("normal multiply screen overlay darken lighten color-dodge color-burn "
                              "hard-light soft-light difference exclusion hue saturation color luminosity").split(),
    "filter": "none blur(4px) brightness(0.5) contrast(150%) grayscale(100%) invert(100%) opacity(50%) saturate(200%) sepia(100%)".split(),
    "backdrop-filter": "none blur(8px) brightness(0.8) contrast(1.2) grayscale(50%) opacity(0.7)".split(),
    "transform": "none translate(0, 0) translateX(10px) translateY(10px) scale(1.1) rotate(45deg) skew(10deg, 10deg)".split(),
    "transform-origin": "center top bottom left right top left top right bottom left bottom right".split(),
    "transition-timing-function": "ease linear ease-in ease-out ease-in-out step-start step-end".split(),
    "animation-timing-function": "ease linear ease-in ease-out ease-in-out step-start step-end".split(),
    "animation-direction": "normal reverse alternate alternate-reverse".split(),
    "animation-fill-mode": "none forwards backwards both".split(),
    "animation": "none fadeIn 0.3s ease forwards spin 1s linear infinite".split(),
    "transition": "none all 0.2s ease opacity 0.15s linear transform 0.3s ease".split(),
    "font-family": ("sans-serif serif monospace cursive fantasy system-ui ui-sans-serif ui-serif ui-monospace "
                    "Arial Helvetica 'Times New Roman' Georgia 'Courier New' Verdana").split(),
    "font-size": "xx-small x-small small medium large x-large xx-large smaller larger 12px 14px 16px 1rem 1.25rem 1.5rem 2rem".split(),
    "line-height": "normal 1 1.2 1.4 1.5 1.6 2".split(),
    "letter-spacing": "normal 0.5px 1px 2px -0.5px".split(),
    "word-spacing": "normal 2px 4px".split(),
    "text-indent": "0 1em 2em 10px".split(),
    "text-overflow": "clip ellipsis".split(),
    "text-shadow": "none 1px 1px 2px rgba(0,0,0,0.5) 0 2px 4px rgba(0,0,0,0.3)".split(),
    "box-shadow": "none 0 1px 3px rgba(0,0,0,0.12) 0 4px 6px rgba(0,0,0,0.1) 0 10px 15px rgba(0,0,0,0.1) inset 0 2px 4px rgba(0,0,0,0.06)".split(),
    "border-radius": "0 2px 4px 6px 8px 12px 16px 9999px 50%".split(),
    "border-width": "thin medium thick 1px 2px 4px".split(),
    "outline-style": "none solid dotted dashed double".split(),
    "width": "auto 100% 50% 25% 100vw fit-content min-content max-content 100px 200px 320px".split(),
    "height": "auto 100% 50% 100vh fit-content min-content max-content 100px 200px".split(),
    "max-width": "none 100% 640px 768px 1024px 1200px 100vw".split(),
    "min-height": "0 100vh 100% 100px".split(),
    "margin": "0 auto 0 auto 1rem 0.5rem 4px 8px 16px 24px".split(),
    "padding": "0 1rem 0.5rem 4px 8px 16px 24px 1rem 2rem".split(),
    "gap": "0 4px 8px 12px 16px 24px 0.5rem 1rem 1.5rem".split(),
    "row-gap": "normal 4px 8px 16px 1rem".split(),
    "column-gap": "normal 4px 8px 16px 1rem".split(),
    "grid-auto-flow": "row column dense row dense column dense".split(),
    "grid-template-columns": "none 1fr repeat(2, 1fr) repeat(3, 1fr) repeat(auto-fill, minmax(200px, 1fr)) repeat(auto-fit, minmax(250px, 1fr))".split(),
    "grid-template-rows": "none auto repeat(2, auto) minmax(100px, auto)".split(),
    "color": ("inherit currentColor transparent black white red green blue orange purple pink gray grey "
              "#000 #fff #333 #666 #999 #f0f0f0 rgb(0,0,0) rgba(0,0,0,0.5) var(--color)").split(),
    "background": ("none transparent inherit #fff #000 #f5f5f5 linear-gradient(to right, #000, #fff) "
                   "radial-gradient(circle, #000, #fff) url('image.png')").split(),
    "background-color": ("transparent inherit white black #fff #000 #f5f5f5 #e0e0e0 rgb(255,255,255) "
                         "rgba(0,0,0,0.5) var(--bg)").split(),
    "background-image": "none url('image.png') linear-gradient(to right, #000, #fff) radial-gradient(circle, #000, #fff)".split(),
    "content": "none normal '' \"\" attr(data-label) counter(section) open-quote close-quote no-open-quote".split(),
    "opacity": "0 0.25 0.5 0.75 1".split(),
    "z-index": "auto 0 1 10 100 1000 -1".split(),
    "direction": "ltr rtl".split(),
    "unicode-bidi": "normal embed isolate bidi-override isolate-override plaintext".split(),
    "writing-mode": "horizontal-tb vertical-rl vertical-lr sideways-rl sideways-lr".split(),
    "hyphens": "none manual auto".split(),
    "image-rendering": "auto smooth high-quality crisp-edges pixelated".split(),
    "appearance": "none auto button textfield menulist-button".split(),
    "aspect-ratio": "auto 1/1 4/3 16/9 21/9".split(),
    "order": "0 1 2 3 -1".split(),
    "flex": "none 1 1 auto 0 1 auto 1 1 0%".split(),
    "flex-grow": "0 1 2".split(),
    "flex-shrink": "0 1".split(),
    "flex-basis": "auto 0 100% 200px".split(),
    "columns": "auto 2 3 200px".split(),
    "column-count": "auto 2 3 4".split(),
    "column-gap": "normal 16px 1rem".split(),
    "break-inside": "auto avoid avoid-page avoid-column".split(),
    "place-content": "center start end space-between space-around stretch".split(),
    "place-items": "center start end stretch baseline".split(),
    "place-self": "auto center start end stretch".split(),
    "will-change": "auto transform opacity scroll-position contents".split(),
    "backface-visibility": "visible hidden".split(),
    "transform-style": "flat preserve-3d".split(),
    "perspective": "none 500px 1000px".split(),
    "clip-path": "none circle(50%) ellipse(50% 50%) inset(0) polygon(0 0, 100% 0, 100% 100%, 0 100%)".split(),
    "mask": "none url('mask.svg') linear-gradient(#fff, transparent)".split(),
    "caret-color": "auto currentColor red #000".split(),
    "color-scheme": "normal light dark only light".split(),
    "accent-color": "auto currentColor #0066cc".split(),
    "tab-size": "4 8 2".split(),
    "zoom": "normal reset 1 1.5 2".split(),
    "outline": "none 1px solid #000 2px dashed red".split(),
    "outline-offset": "0 2px 4px".split(),
    "inset": "auto 0 10px 50%".split(),
    "top": "auto 0 10px 50% 100%".split(),
    "right": "auto 0 10px 50% 100%".split(),
    "bottom": "auto 0 10px 50% 100%".split(),
    "left": "auto 0 10px 50% 100%".split(),
    "min-width": "0 auto 100px 100%".split(),
    "max-height": "none 100vh 100% 200px".split(),
    "quotes": "none auto \"\\201C\" \"\\201D\"".split(),
    "counter-reset": "none section item 0".split(),
    "counter-increment": "none section item 1".split(),
    "src": "url('font.woff2') format('woff2')".split(),
    "font-display": "auto block swap fallback optional".split(),
    "font-stretch": "normal condensed expanded ultra-condensed ultra-expanded".split(),
    "font-variant": "normal small-caps".split(),
    "font-kerning": "auto normal none".split(),
    "text-rendering": "auto optimizeSpeed optimizeLegibility geometricPrecision".split(),
    "-webkit-font-smoothing": "auto antialiased subpixel-antialiased".split(),
    "-moz-osx-font-smoothing": "auto grayscale".split(),
    "grid-column": "auto 1 1 / 2 1 / -1 span 2".split(),
    "grid-row": "auto 1 1 / 2 span 2".split(),
    "grid-area": "auto header main footer sidebar".split(),
    "grid-auto-columns": "auto min-content max-content 1fr 100px".split(),
    "grid-auto-rows": "auto min-content max-content 1fr 100px".split(),
    "scrollbar-width": "auto thin none".split(),
    "scroll-margin": "0 10px".split(),
    "scroll-padding": "0 10px".split(),
}

_CSS_WORD_RE = re.compile(r"[a-zA-Z-]*$")


def css_suggestions(text_before, doc_prefix):
    """Context-aware CSS completions. doc_prefix is the document text before
    the current line (used to know if the caret sits inside a { } block).
    Returns a list (possibly empty) or None outside block context."""
    ctx = (doc_prefix or "") + text_before
    # strip comments so braces in /* } */ don't miscount
    ctx_clean = re.sub(r"/\*.*?\*/", "", ctx, flags=re.S)
    depth = 0
    in_block = False
    for ch in ctx_clean:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    in_block = depth > 0
    if not in_block:
        return None
    # value context: property: partial
    vm = re.search(r"([a-zA-Z-]+)\s*:\s*([^;:{}]*)$", text_before)
    if vm:
        prop, val = vm.group(1).lower(), vm.group(2).strip()
        if prop in CSS_VALUES and not prop.startswith("-"):
            # current value word being typed
            wm = re.search(r"[a-zA-Z0-9\-_#.%'\"]*$", val)
            word = wm.group(0)
            out = [Suggestion("word", v, v[len(word):])
                   for v in CSS_VALUES[prop] if v.lower().startswith(word.lower()) and v != word]
            if out:
                return out[:40]
            return None
    # property name context
    word = _CSS_WORD_RE.search(text_before).group(0)
    if text_before.rstrip().endswith((";", "{", ":")):
        word = ""
    out = [Suggestion("word", p + ": ", p[len(word):] + ": ")
           for p in CSS_PROPERTIES if p.startswith(word) and p != word]
    return out[:40]


# Normalize: tuple entries (name, body) in TEMPLATES are snippets; the
# generic template loop only understands strings. (Pre-3.68 they crashed
# the whole suggestion pass for html/css/js.)
for _lang, _entries in list(TEMPLATES.items()):
    _strs = []
    for _e in _entries:
        if isinstance(_e, tuple):
            SNIPPETS.setdefault(_lang, {})[_e[0]] = _e[1]
        else:
            _strs.append(_e)
    TEMPLATES[_lang] = _strs
del _lang, _entries, _strs, _e
