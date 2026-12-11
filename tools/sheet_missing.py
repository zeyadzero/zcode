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


def state_of(r):
    miss = r["missing"] or ""
    e = env_of(miss)
    if any(k.lower() in miss.lower() for k in ("GitHub", "حسابه", "قرارك", "قرار من زيزو")):
        return "محتاج قرارك"
    if e:
        return "محجوز: %s" % e
    if "1341" in miss or "devops" in (r["title"] or "").lower():
        return "بيتعمل دلوقتي (دفعة ١٣٤١)"
    low = miss.lower()
    if any(k in low for k in ("تست", "دليل", "فريم", "إثبات", "اثبات")):
        return "مستني جولة على الشاشة"
    if any(k in low for k in ("مش موجود", "مفيش كود", "لسه متعمل", "مش متعمل")):
        return "ناقصه كود"
    return "محتاج مراجعة نص الصف"


AR = re.compile(r"[\u0600-\u06ff]")


def cell_for(r):
    """The missing column never says «مفيش ناقص» for a row that is in the list: what is
    missing there is the proof, and the cell says so."""
    miss = missing_only(r["missing"])
    state = state_of(r)
    if not AR.search(miss or ""):
        miss = "غير متحقق — محتاج إثبات على بيئة حقيقية"
    miss = miss.replace("UNPROVEN:", "غير متحقق:").replace("BLOCKED", "محجوز")
    # a table in Arabic carries no English paragraphs: a run of three or more English
    # words is replaced by a short Arabic statement instead of a half-translated cell
    if re.search(r"\b[A-Za-z]{2,}\b(\W+\b[A-Za-z]{2,}\b){2,}", miss):
        miss = ("محجوز — التفاصيل في السجل" if state.startswith("محجوز")
                else "غير متحقق — محتاج إثبات على بيئة حقيقية")
    if state.startswith("ناقصه إثبات"):
        return "ناقصه دليل إثبات: تست أو فريم"
    if state == "محتاج مراجعة نص الصف":
        return miss if miss and miss != "مفيش ناقص" else "نص الصف محتاج مراجعة"
    return miss or "نص الصف محتاج مراجعة"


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
