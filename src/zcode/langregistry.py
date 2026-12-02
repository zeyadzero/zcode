"""Language registry: one record per language - extensions, lexer, comment
string, auto-close pairs and file icon, with completion data living in
completion.py keyed by the same language id.

Every file gets a language; unknown types fall back to "text", the
word-based floor: no lexer, no keywords or templates, just document-word
completion and standard auto-close pairs. Plugins can call
register_language() to add their own.
"""
import os
from dataclasses import dataclass, field

STD_PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
_MD_PAIRS = dict(STD_PAIRS, **{"`": "`"})


@dataclass
class Language:
    id: str
    label: str                    # "English | عربي"
    extensions: tuple = ()        # lowercase, with dot
    filenames: tuple = ()         # exact lowercase basenames
    lexer: str = None             # key into the editor's lexer factory map
    comment: str = "#"            # None -> comment toggle disabled
    pairs: dict = None            # auto-close map; defaults to STD_PAIRS
    icon: str = None              # bundled devicon svg name


LANGS = {}
_EXT_TO_LANG = {}
_NAME_TO_LANG = {}


def register_language(lang):
    """Add or replace a language. Extensions/filenames must not collide with
    an existing different language (last one wins on extension conflicts is
    a bug we avoid by refusing duplicates)."""
    for other in LANGS.values():
        if other.id == lang.id:
            continue
        clash = set(lang.extensions) & set(other.extensions)
        clash |= set(lang.filenames) & set(other.filenames)
        if clash:
            raise ValueError("language %s conflicts with %s: %s"
                             % (lang.id, other.id, sorted(clash)[0]))
    old = LANGS.get(lang.id)
    if old:
        for e in old.extensions:
            _EXT_TO_LANG.pop(e, None)
        for n in old.filenames:
            _NAME_TO_LANG.pop(n, None)
    LANGS[lang.id] = lang
    for e in lang.extensions:
        _EXT_TO_LANG[e] = lang.id
    for n in lang.filenames:
        _NAME_TO_LANG[n] = lang.id
    return lang


def _L(*args, **kw):
    return register_language(Language(*args, **kw))


# the floor: plain text - word-based completion only, no lexer, no comments
_L("text", "Plain text | نص عادي",
   extensions=(".txt", ".text"), comment=None)
_L("python", "Python | بايثون", extensions=(".py",), lexer="python",
   icon="python")
_L("bash", "Bash | باش", extensions=(".sh", ".bash"), lexer="bash",
   icon="bash")
_L("yaml", "YAML | يامل", extensions=(".yml", ".yaml"), lexer="yaml",
   icon="yaml")
_L("dockerfile", "Dockerfile | دوكرفايل", extensions=(".dockerfile",),
   filenames=("dockerfile", "containerfile"), lexer="bash", icon="docker")
_L("rust", "Rust | راست", extensions=(".rs",), lexer="cpp", comment="//", icon="rust")
_L("terraform", "Terraform | تيرافورم", extensions=(".tf",), lexer="bash",
   icon="terraform")
_L("nginx", "Nginx | إنجنكس", extensions=(".nginx", ".conf"),
   filenames=("nginx.conf",), lexer="bash", icon="nginx")
_L("cpp", "C/C++ | سي/سي++",
   extensions=(".c", ".h", ".cpp", ".cc", ".cxx", ".hpp"), lexer="cpp",
   comment="//")
_L("java", "Java | جافا", extensions=(".java",), lexer="cpp", comment="//")
_L("php", "PHP | بي إتش بي", extensions=(".php", ".phtml"), lexer="html", comment="//")
_L("csharp", "C# | سي شارب", extensions=(".cs",), lexer="cpp", comment="//")
_L("go", "Go | جو", extensions=(".go",), lexer="cpp", comment="//", icon="go")
_L("sql", "SQL | إس كيو إل", extensions=(".sql",), lexer="sql", icon="mysql")
_L("json", "JSON | جيسون", extensions=(".json",), lexer="json", icon="json")
_L("markdown", "Markdown | ماركداون", extensions=(".md", ".markdown"),
   lexer="markdown", comment=None, pairs=_MD_PAIRS, icon="markdown")
_L("html", "HTML | إتش تي إم إل", extensions=(".html", ".htm", ".xml"),
   lexer="html", comment=None, icon="html5")
_L("css", "CSS | سي إس إس", extensions=(".css",), lexer="css", comment="//",
   icon="css3")
_L("js", "JavaScript | جافاسكربت",
   extensions=(".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"), lexer="js",
   comment="//", icon="javascript")
_L("diff", "Diff | فرق", extensions=(".diff", ".patch"), lexer="diff",
   comment=None)

def lang_for_path(path):
    """Language id for a path; unknown types get 'text' (word-based floor)."""
    name = os.path.basename(path or "").lower()
    if name in _NAME_TO_LANG:
        return _NAME_TO_LANG[name]
    if name.startswith("dockerfile."):
        return "dockerfile"
    return _EXT_TO_LANG.get(os.path.splitext(name)[1], "text")


def get(lang_id):
    return LANGS.get(lang_id) or LANGS["text"]


def pairs_for(lang_id):
    lang = get(lang_id)
    return lang.pairs if lang.pairs is not None else STD_PAIRS


def comment_for(lang_id):
    return get(lang_id).comment


def lexer_for(lang_id):
    return get(lang_id).lexer


def icon_for(lang_id):
    return get(lang_id).icon


def icon_for_path(path):
    """Bundled devicon svg name for a path's language, or None."""
    return icon_for(lang_for_path(path))
