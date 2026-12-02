"""Official logos (3.66.1): the bundled pack in assets/icons/logos
(devicon MIT + simple-icons CC0, licenses ship beside the svgs). Logos are
trademarks of their owners. Where the pack has no mark (Assembly, Lisp,
SaltStack, Zabbix, Nagios, Tcl, Scheme, Raku, Windows, Rollup, Parcel, and
C / C# whose pack file is shared) the own drawn glyphs in glyphs.py are used."""
import os
import re
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPixmap, QPainter, QColor
from PyQt5.QtSvg import QSvgRenderer
from .iconpack import _builtin_dir

# language id -> logo stem
LANG = {
    "bash": "bash", "cmake": "cmake", "cpp": "cplusplus", "csharp": "csharp", "css": "css", "d": "d", "dart": "dart",
    "dockerfile": "docker", "elixir": "elixir", "fortran": "fortran", "go": "go",
    "graphql": "graphql", "groovy": "groovy", "haskell": "haskell", "html": "html",
    "java": "java", "js": "javascript", "json": "json", "jsonc": "json", "julia": "julia",
    "kotlin": "kotlin", "lua": "lua", "makefile": "make", "markdown": "markdown",
    "matlab": "matlab", "nginx": "nginx", "pascal": "delphi", "perl": "perl", "php": "php",
    "powershell": "powershell", "python": "python", "r": "r", "ruby": "ruby", "rust": "rust",
    "scala": "scala", "scss": "sass", "solidity": "solidity", "sql": "sql", "swift": "swift",
    "terraform": "terraform", "hcl": "terraform", "vue": "vue", "yaml": "yaml", "zig": "zig",
    "coffee": None, "batch": None,
}
EXT = {
    ".ts": "typescript", ".tsx": "typescript", ".jsx": "react", ".mjs": "javascript",
    ".cpp": "cplusplus", ".cc": "cplusplus", ".cxx": "cplusplus", ".hpp": "cplusplus", ".hh": "cplusplus", ".h": "c", ".c": "c", ".cs": "csharp",
    ".ipynb": "jupyter", ".toml": "toml", ".xml": "xml", ".svelte": "svelte", ".astro": "astro",
    ".less": "less", ".styl": "stylus", ".pug": "pug", ".hbs": "handlebars", ".clj": "clojure",
    ".erl": "erlang", ".ex": "elixir", ".exs": "elixir", ".elm": "elm", ".ml": "ocaml",
    ".nim": "nim", ".nix": "nix", ".cr": "crystal", ".hx": "haxe", ".pl": "perl", ".pm": "perl",
    ".vb": "visualbasic", ".wasm": "webassembly", ".wat": "webassembly", ".gradle": "gradle",
    ".tf": "terraform", ".tfvars": "terraform", ".proto": None, ".fish": "fish", ".zsh": "zsh",
    ".rb": "ruby", ".rake": "ruby", ".gleam": "gleam", ".sol": "solidity", ".lock": None,
    ".rkt": "racket", ".pro": "prolog", ".cob": "cobol", ".cbl": "cobol", ".ada": "ada",
    ".adb": "ada", ".m": "objective-c", ".mm": "objective-c", ".gd": "godot", ".r": "r",
    ".ps1": "powershell", ".psm1": "powershell", ".sh": "bash", ".bash": "bash", ".zeroshell": "bash",
}
NAME = {
    "dockerfile": "docker", "docker-compose.yml": "docker-compose", "docker-compose.yaml": "docker-compose",
    "compose.yml": "docker-compose", "compose.yaml": "docker-compose", "makefile": "make",
    "gnumakefile": "make", "package.json": "npm", "package-lock.json": "npm", "yarn.lock": "yarn",
    "pnpm-lock.yaml": "pnpm", "cargo.toml": "cargo", "cargo.lock": "cargo", "go.mod": "go",
    "go.sum": "go", "pom.xml": "maven", "build.gradle": "gradle", "settings.gradle": "gradle",
    "composer.json": "composer", "gemfile": "ruby", "rakefile": "ruby", "vagrantfile": "vagrant",
    "jenkinsfile": "jenkins", "cmakelists.txt": "cmake", ".gitignore": "git", ".gitattributes": "git",
    ".gitmodules": "git", "nginx.conf": "nginx", "playbook.yml": "ansible", "main.tf": "terraform",
    "requirements.txt": "pip", "pyproject.toml": "python", "setup.py": "python", "pipfile": "pip",
    "vite.config.js": "vite", "vite.config.ts": "vite", "webpack.config.js": "webpack",
    "tailwind.config.js": "tailwind-css", ".eslintrc": "eslint", ".eslintrc.json": "eslint",
    ".prettierrc": "prettier", "gulpfile.js": "gulp", "gruntfile.js": "grunt", "haproxy.cfg": "haproxy",
    "prometheus.yml": "prometheus", ".travis.yml": "travis-ci", "chart.yaml": "helm", "values.yaml": "helm",
    "kustomization.yaml": "kubernetes", "readme.md": "markdown", ".env": None,
}
DIR = {".git": "git", "node_modules": "node-js", ".github": "github", ".gitlab": "gitlab",
       ".vscode": "vscode", ".idea": "jetbrains", ".docker": "docker", "k8s": "kubernetes",
       "terraform": "terraform", ".terraform": "terraform", "ansible": "ansible", "helm": "helm"}
# devicon/old internal name -> logo stem (tools and menus)
ALIAS = {"html5": "html", "css3": "css", "nodejs": "node-js", "dotnet": "net", "cargo": "cargo",
         "kubernetes": "kubernetes", "docker": "docker", "mysql": "mysql"}
# tool title key -> logo stem for panels and menus
TOOL = {"Git": "git", "Docker": "docker", "Compose": "docker-compose", "Docker build": "docker",
        "K8s": "kubernetes", "Helm": "helm", "Terraform": "terraform", "IaC": "terraform",
        "Vagrant": "vagrant", "Vault": "vault", "Ansible": "ansible", "Jenkins": "jenkins",
        "nginx": "nginx", "Apache": "apache", "Prometheus": "prometheus", "Grafana": "grafana",
        "Linux": "linux", "SysAdmin": "linux", "pip": "pip", "npm": "npm", "cargo": "cargo",
        "go": "go", "Web": "node-js", "DotNet": "net", "Redis": "redis", "MongoDB": "mongodb",
        "PostgreSQL": "postgresql", "Postman": "postman", "Wireshark": "wireshark",
        "GitHub": "github", "GitLab": "gitlab", "Podman": "podman", "Packer": "packer",
        "Pulumi": "pulumi", "Puppet": "puppet", "Chef": "chef", "ArgoCD": "argocd",
        "Consul": "consul", "HAProxy": "haproxy", "Traefik": "traefik", "Caddy": "caddy",
        "Kafka": "kafka", "RabbitMQ": "rabbitmq", "Elasticsearch": "elasticsearch",
        "Kibana": "kibana", "Datadog": "datadog", "OpenStack": "openstack", "Python": "python",
        "Java": "java", "Node": "node-js", "Markdown": "markdown", "Web preview": "html",
        "Cloudflare": "cloudflare", "Netlify": "netlify", "Vercel": "vercel", "Heroku": "heroku",
        "DigitalOcean": "digitalocean", "Tmux": "tmux", "Vim": "vim", "Neovim": "neovim"}

_cache = {}


def _dir():
    return os.path.join(_builtin_dir(), "logos", "svg")


def path_for(stem):
    if not stem:
        return None
    stem = ALIAS.get(stem, stem)
    p = os.path.join(_dir(), stem + ".svg")
    return p if os.path.isfile(p) else None


def _lum(hexcol):
    c = QColor(hexcol)
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.redF()) + 0.7152 * f(c.greenF()) + 0.0722 * f(c.blueF())


def render(stem, fg, size):
    """Pixmap of a logo or None. A brand colour with poor contrast against the
    theme (judged from the foreground colour) gets a light/dark tile behind it."""
    p = path_for(stem)
    if p is None:
        return None
    key = (p, fg, size)
    if key in _cache:
        return _cache[key]
    data = open(p, "r", encoding="utf-8").read()
    dark_theme = _lum(fg) > 0.4
    r = QSvgRenderer(bytearray(data, "utf-8"))

    def draw(box_k, tile):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        pa = QPainter(pm)
        pa.setRenderHint(QPainter.Antialiasing)
        box = QRectF(0, 0, size, size)
        if tile:
            pa.setPen(Qt.NoPen); pa.setBrush(QColor(tile))
            pa.drawRoundedRect(box, size * 0.2, size * 0.2)
            box = QRectF(box_k, box_k, size - 2 * box_k, size - 2 * box_k)
        r.render(pa, box)
        pa.end()
        return pm

    pm = draw(0, None)
    # judge the real pixels: mean luminance of the opaque ink vs the theme background
    img = pm.toImage().scaled(24, 24)
    tot = n = 0.0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() > 128:
                tot += _lum(c.name()); n += 1
    if n:
        bl = tot / n
        bg = 0.01 if dark_theme else 0.9
        if (max(bl, bg) + 0.05) / (min(bl, bg) + 0.05) < 3.0:
            pm = draw(size * 0.14, "#F2F2F2" if dark_theme else "#222222")
    _cache[key] = pm
    return pm


def stem_for_file(name, ext, lang_id):
    n = name.lower()
    if n in NAME:
        return NAME[n]
    if ext in EXT:
        return EXT[ext]
    return LANG.get(lang_id)
