"""The pairs row 217 looks for, and the matching rules. Shared by the test and the combiner."""
import re

BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

def clean(t):
    """Qt inserts bidi marks around Latin inside Arabic; they are not part of the text a person sees."""
    return BIDI.sub("", t)

PAIRS = [
    "listen port: | منفذ الاستماع:",
    "peer pubkey: | مفتاح الطرف:",
    "datasource uid: | معرّف مصدر البيانات:",
    "YAML syntax check | فحص صيغة YAML",
    "document (JSON) | مستند (JSON)",
    "zoom reset 100% | إعادة التكبير ١٠٠٪",
    "schema error: %s | خطأ في المخطط: %s",
    "USE failed: %s | فشل USE: %s",
    "+%d / -%d / %d unchanged lines | +%d / -%d / %d سطر بدون تغيير",
    "HTTP %d — %d bytes | HTTP %d — %d بايت",
    "error: %s | خطأ: %s",
    "method (btree/hash/gin) | الطريقة (btree/hash/gin)",
    "* = all namespaces | * = كل النطاقات",
    "up ✓ | شغّال ✓",
    "down ✗ | واقف ✗",
    "→ %s → %s (ttl %s) | → %s → %s (مدة %s)",
    "✓ deliver at %s | ✓ يوصل عند %s",
    "✗ drop at %s (%s) | ✗ يسقط عند %s (%s)",
    "✗ loop at %s | ✗ لفة عند %s",
    "Root | الجذر",
    "input: a URL or text, or key=value lines for join | المدخل: رابط أو نص، أو أسطر key=value للدمج",
    "Subject: %s\\nIssuer: %s\\nValid: %s → %s  %s | الموضوع: %s\\nالمُصدر: %s\\nصالح: %s → %s  %s",
    "~$%.2f / month%s | ~$%.2f / شهر%s",
    "%s  |  %d x %d px  |  %d bytes | %s  |  %d x %d px  |  %d بايت",
    "querying %s ... | جارٍ الاستعلام من %s ...",
    "%d machine(s). | %d ماكينة.",
    "zoom %d%% | تكبير %d%%",
    "%s%s   [%s · ns %s] | %s%s   [%s · نطاق %s]",
    "+ Markdown | + ماركداون",
    "Shell: | الشل:",
]

def prefix(side):
    """The longest run of literal text between placeholders -- what must be on screen verbatim.

    A pair like "+%d / -%d / %d unchanged lines" has no useful text before its first placeholder,
    so the matcher takes the longest literal chunk instead of the head of the string.
    """
    chunks = [c.strip() for c in re.split(r"%[-+ #0-9.]*[a-zA-Z]|\\n", side)]
    return [c for c in chunks if len(c) >= 3]
