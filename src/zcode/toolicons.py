"""One glyph per tool tab (row 75). The tab strip used to carry text only, and the
rail used eight glyphs between fifty-seven tools; this maps every tool tab to a
drawn motif, English and Arabic label both, so the icon survives a language switch
and is re-tinted with the theme like every other icon in the app."""
from PyQt5.QtCore import QSize

from . import icons

# (english label, arabic label, glyph)
TABS = [
    ("Command", "الأوامر", "chevron"),
    ("Git", "Git", "git"),
    ("SSH", "SSH", "sshkey"),
    ("Remote", "عن بعد", "remote"),
    ("Workspace", "مساحة العمل", "folder"),
    ("Servers", "الخوادم", "servers"),
    ("Docker", "Docker", "docker"),
    ("Containers", "حاويات", "docker"),   # row 331: the group tab in GEN_GROUPS says حاويات
    ("Docker build", "Docker build", "hammer"),
    ("Compose", "Compose", "compose"),
    ("Vagrant", "Vagrant", "vagrant"),
    ("K8s", "K8s", "k8s"),
    ("IaC", "IaC", "iac"),
    ("Cloud", "السحابة", "cloud"),
    ("Linux", "لينكس", "terminal_linux"),
    ("Logs", "السجلات", "logs"),
    ("Net", "الشبكة", "net"),
    ("Network", "Network", "net"),
    ("Monitor", "المراقبة", "monitor"),
    ("Cron", "Cron", "clock"),
    ("Packages", "الحزم", "package"),
    ("Security", "الأمان", "shield"),
    ("Web Servers", "خوادم الويب", "webserver"),
    ("API", "API", "api"),
    ("Browser", "المتصفح", "browser"),
    ("Web", "الويب", "globe"),
    ("Mermaid", "Mermaid", "flow"),
    ("Data", "البيانات", "grid"),
    ("Metrics", "المقاييس", "linechart"),
    ("Charts", "الرسوم البيانية", "bars"),
    ("ML", "التعلم الآلي", "ml"),
    ("AI", "الذكاء الاصطناعي", "ai"),
    ("Diff", "فروقات", "diff2"),
    ("Outline", "مخطط الرموز", "outline"),
    ("Snippets", "المقتطفات", "snippet"),
    ("TODO", "TODO", "checklist"),
    ("Runbook", "Runbook", "book"),
    ("DotNet", "دوت نت", "hexdot"),
    ("JSON⇄YAML", "JSON⇄YAML", "braces"),
    (".env", ".env", "keyvalue"),
    ("Crypto", "التشفير", "key"),
    ("Quick", "أدوات سريعة", "bolt"),
    ("Toolbox", "صندوق الأدوات", "box"),
    ("Tools", "الأدوات", "tools"),
    ("Link", "Link", "link"),
    ("Z Draw", "Z Draw", "pen"),
    ("Net Lab", "معمل الشبكات", "netlab"),
    ("ShTrace", "ShTrace", "trace"),
    ("PDF", "PDF", "pdf"),
    ("Notes", "الملاحظات", "note"),
    ("Counter", "عداد", "counter"),
    ("Word Count", "عدد الكلمات", "words"),
    ("Plugins", "الإضافات", "puzzle"),
    ("Tool Installer", "مثبّت الأدوات", "plug"),
    ("Explain", "اشرح", "explain"),
    ("JWT", "توكن", "token"),
    ("Digest", "دايجست", "digest"),
    ("JSON graph", "رسم JSON", "graph"),
    ("ERD from text", "رسم ERD من نص", "erd"),
    ("Repo architecture", "رسم معمارية الريبو", "arch"),
    # labels that had drifted from the ones in the tab strip, and two tools that
    # never had an entry: without these four the tabs fell back to a letter badge
    ("Word Count", "عداد الكلمات", "words"),
    ("Quick", "أوامر سريعة", "bolt"),
    ("JSON format", "تنسيق JSON", "braces"),
    ("ID / time", "معرّف ووقت", "clock"),
    # the eight core panels, which fell back to a letter badge: they are not
    # "tools" in the pack's sense, so each gets one of the drawn motifs instead
    ("Canvas", "اللوحة", "pen"),
    ("Canvas", "كانفاس", "pen"),          # row 331: the dock tab says كانفاس, not اللوحة
    ("Server features", "ميزات السيرفر", "server"),   # row 331: had no entry at all
    ("Terminal", "الطرفية", "terminal"),
    ("Search", "بحث", "search"),
    ("Problems", "المشاكل", "warn"),
    ("Errors", "الأخطاء", "errorx"),
    ("Debug", "التنقيح", "debug"),
    ("Tasks", "المهام", "checklist"),
    ("Files", "الملفات", "files"),
]

_BY_LABEL = {}
for _en, _ar, _g in TABS:
    _BY_LABEL[_en.strip().lower()] = _g
    _BY_LABEL[_ar.strip().lower()] = _g


MOTIFS = sorted({_g for _en, _ar, _g in TABS})


def glyph_named(name):
    """The motif a plugin asked for by name, or '' when it is not one of ours.

    A plugin cannot reach into TABS, so it names a motif ("docker", "server")
    and gets the same drawing the built-in tab of that tool carries. An unknown
    name returns '' rather than a wrong picture, so the caller falls back to the
    label instead of lying about the tool.
    """
    if not name:
        return ""
    return name.strip().lower() if name.strip().lower() in MOTIFS else ""


def glyph_for(label):
    """The motif for a tab label, whether it is still an "EN | AR" pair or already
    one language. '' when the label is not one of ours."""
    if not label:
        return ""
    if "|" in label:
        label = label.split("|")[0]
    return _BY_LABEL.get(label.strip().lower(), "")


def apply(tabs, accent):
    """Set one icon per tool tab. Returns (tabs, with_icon, shared) so a caller can
    print what happened instead of claiming it."""
    seen = {}
    with_icon = 0
    for i in range(tabs.count()):
        g = glyph_for(tabs.tabText(i))
        if not g:
            continue
        tabs.setTabIcon(i, icons.icon(g, accent, 18))
        with_icon += 1
        seen.setdefault(g, []).append(i)
    tabs.setIconSize(QSize(18, 18))
    shared = {g: v for g, v in seen.items() if len(v) > 1}
    return tabs.count(), with_icon, shared
