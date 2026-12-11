# -*- coding: utf-8 -*-
"""شيت منفصل: كل اللي ناقص في الشجرة، مقسّم، بجدول ٤ أعمدة."""
import csv, html, re, subprocess, sys

ROWS = list(csv.DictReader(open("/downloads/clipnotes/ZCODE-REGISTER-2026-12-11.tsv"), delimiter="\t"))
ENV = [
    ("ويندوز", "ويندوز"), ("Windows", "ويندوز"), ("SQL Server", "SQL Server"), ("MSSQL", "SQL Server"),
    ("VirtualBox", "VirtualBox"), ("GitHub", "GitHub"), ("VMware", "VMware"), ("Docker Desktop", "Docker Desktop"),
    ("جهاز", "جهاز/عتاد"), ("سيرفر حقيقي", "سيرفر حقيقي"), ("AWS", "حساب سحابي"), ("Azure", "حساب سحابي"),
]
DECIDE = [("GitHub", "نشر على GitHub"), ("حسابه", "محتاج حسابه"), ("قرارك", "قرار من زيزو")]


HIST = ("مراجعة", "بأمر البرنت", "الدرجة", "ديسمبر", "يناير", "رجعت مفتوح", "اتصححت",
        "كان مقفول من غير أثر", "قرار محرر", "اتفتح", "برنت", "حالته دلوقتي", "نهايات",
        "مفتوح بدرجة", "الصف كان", "وله تلات")


def missing_only(text):
    if (text or "").strip().startswith("مفيش ناقص"):
        return "مفيش ناقص"
    """The missing part only: sentences that describe it, without the review history."""
    parts = re.split(r"(?<=[.!؟])\s+|\n+", text or "")
    keep = [p for p in parts if p.strip() and not any(h in p for h in HIST)]
    out = " ".join(keep[:2]).strip()
    return (out[:150] + "…") if len(out) > 150 else out


def history_of(text):
    parts = re.split(r"(?<=[.!؟])\s+|\n+", text or "")
    return " ".join(p.strip() for p in parts if any(h in p for h in HIST))[:300]


def state_code(r):
    """(code, label). The code is what the rest of the file keys on, so changing the
    wording of a label can never switch a rule off again."""
    miss = r["missing"] or ""
    low = miss.lower()
    if any(k.lower() in low for k in ("GitHub", "حسابه", "قرارك", "قرار من زيزو")):
        return "DECIDE", "محتاج قرارك"
    e = env_of(miss)
    if e:
        return "ENV", "محجوز: %s" % e
    if "1341" in miss or "devops" in (r["title"] or "").lower():
        return "ACTIVE", "بيتعمل دلوقتي (دفعة ١٣٤١)"
    if any(k in low for k in ("تست", "دليل", "فريم", "إثبات", "اثبات")):
        return "PROOF", "مستني جولة على الشاشة"
    if any(k in low for k in ("مش موجود", "مفيش كود", "لسه متعمل", "مش متعمل")):
        return "CODE", "ناقصه كود"
    return "REVIEW", "محتاج مراجعة نص الصف"


def state_of(r):
    return state_code(r)[1]


AR = re.compile(r"[\u0600-\u06ff]")


def cell_for(r):
    """The missing column says what is missing, in the row's own words when they are Arabic.
    A row whose text is English only gets the sentence that matches its internal state."""
    miss = missing_only(r["missing"])
    code, state = state_code(r)
    if "مفيش ناقص" in (miss or ""):
        miss = ""
    if not (miss or "").strip():
        # nothing survived the history filter: use the row's own first Arabic sentence
        # rather than a generic line, so two rows never read the same by accident
        parts = [x.strip() for x in re.split(r"(?<=[.!؟])\s+|\n+", r["missing"] or "") if x.strip()]
        for x in parts:
            if AR.search(x) and "مفيش ناقص" not in x and not any(h in x for h in HIST):
                miss = x[:150]
                break
    if AR.search(miss or ""):
        # Arabic present: leave the cell alone, English command names inside it are fine
        return (miss.replace("UNPROVEN:", "غير متحقق:").replace("BLOCKED", "محجوز")
                    .replace("**", "").strip())
    by_code = {
        "PROOF": "ناقصه دليل إثبات: تست أو فريم",
        "REVIEW": "نص الصف محتاج مراجعة",
        "CODE": "ناقصه كود",
        "ACTIVE": "بيتعمل في دفعة الأوامر",
        "DECIDE": "محتاج قرارك",
        "ENV": "محجوز: %s" % (state.split(":", 1)[1].strip() if ":" in state else "بيئة مش متاحة"),
    }
    return by_code.get(code, "نص الصف محتاج مراجعة")


def esc(s):
    return html.escape(re.sub(r"\*\*|`", "", s or ""))


def env_of(text):
    hits = [label for key, label in ENV if key.lower() in (text or "").lower()]
    return "، ".join(dict.fromkeys(hits))


partial = [r for r in ROWS if r["status"] == "شغال وناقصه"]
notbuilt = [r for r in ROWS if r["status"] == "NOT BUILT"]
blocked = [r for r in ROWS if r["status"] == "BLOCKED"]
decide = [r for r in ROWS if any(k.lower() in (r["missing"] or "").lower() for k, _ in DECIDE)]


def table(rows, with_env=False):
    out = ['<table><thead><tr><th>#</th><th>الصف</th><th>اللي ناقص منه</th><th>الحالة / المستني</th></tr></thead><tbody>']
    for r in rows:
        state = state_of(r) if r["status"] != "NOT BUILT" else "متعملش"
        out.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                   % (r["id"], esc(r["title"]), esc(cell_for(r)), state))
    out.append("</tbody></table>")
    return "".join(out)


H = ['<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><style>',
     'body{font-family:"Noto Naskh Arabic","DejaVu Sans",sans-serif;font-size:9.8px;line-height:1.42;margin:14px}',
     'h1{font-size:20px;margin:0 0 4px}h2{font-size:14px;margin:16px 0 6px;color:#1f5f8b}',
     'table{border-collapse:collapse;width:100%;margin:4px 0 10px}',
     'th,td{border:1px solid #c9d6e2;padding:3px 5px;vertical-align:top;text-align:right}',
     'th{background:#eef6fb;font-size:11px}td:first-child{width:34px;text-align:center}',
     'td:nth-child(2){width:26%}td:nth-child(4){width:17%}',
     '.n{background:#eef6fb;border:1px solid #1f5f8b;padding:8px 11px;margin:8px 0;font-size:12px}',
     '</style></head><body>',
     '<h1>اللي ناقص في الشجرة — قايمة كاملة مقسّمة</h1>',
     '<div class="n">المصدر: سجل ١١ ديسمبر (<code>ZCODE-REGISTER-2026-12-11.tsv</code>) وقت الطبع. '
     'الإجمالي <b>%d صف</b>: <b>%d</b> شغال وناقصه · <b>%d</b> متعملش · <b>%d</b> محجوز · <b>%d</b> مقفول. '
     'عمود «اللي ناقص منه» فيه اللي ناقص بس — من غير تواريخ ولا درجات ولا «بأمر البرنت». وعمود الحالة بيفرّق بين خمس حالات: بيتعمل دلوقتي · ناقصه إثبات · ناقصه كود · محجوز (ومكتوب محتاج إيه) · محتاج قرارك.</div>'
     % (len(ROWS), len(partial), len(notbuilt), len(blocked), sum(1 for r in ROWS if r["status"] == "CLOSED")),
     '<h2>١) الشغال وناقصه (%d)</h2>' % len(partial), table(partial),
     '<h2>٢) اللي متعملش (%d)</h2>' % len(notbuilt), table(notbuilt),
     '<h2>٣) المحجوز بيئيًا (%d)</h2>' % len(blocked), table(blocked),
     '<h2>٤) محتاج قرار من زيزو (%d)</h2>' % len(decide),
     '<div class="n">دول اللي مش هيتعملوا من غير كلمة منه: نشر على GitHub، أو حاجة محتاجة حسابه أو جهازه.</div>',
     table(decide),
     '</body></html>']
open("/tmp/inv/missing.html", "w", encoding="utf-8").write("".join(H))
out = sys.argv[1] if len(sys.argv) > 1 else "/downloads/reports/ZCode-Missing-2026-12-11.pdf"
p = subprocess.run(["google-chrome", "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                    "--print-to-pdf=" + out, "file:///tmp/inv/missing.html"], capture_output=True, text=True)
print("printed" if p.returncode == 0 else p.stderr[-300:], out)
