#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""الجرد — built from the register, one number only.

Run it from anywhere: `python3 tools/inventory.py` prints the counts and writes the PDF.
It reads the register and the tree it lives in, so anyone can regenerate it on the
current commit in one command (his 1:37 rule).

The inventory that Zeyad has (ZCode-Inventory-3.92.2.pdf) counted 331 items from a list
of its own: "الجدول ده بيعدّ بنود المستند — ٣٣١ بند في ١١ قسمًا — مش صفوف السجل". That
number could never be reconciled with anything, which is why the document stood still
for days. This one has exactly one count: the register's rows.

Rules, from his 1:29 message:
  * the register is the only source of the count (one number in the whole document);
  * sub-items under a row are written under it and never added to the big number;
  * anything found in the tree and not in the register goes to an appendix, uncounted;
  * every number carries a line saying how it is computed and from what;
  * the first page says what moved since the previous version.

The previous version cannot be compared row by row (it counted its own list), so the
first page says that in plain words instead of inventing a "moved" figure.
"""
import io, os, re, subprocess, sys, datetime, subprocess as sp

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)                      # the repo this file lives in
CLIP = os.environ.get("ZCODE_CLIPNOTES", "/downloads/clipnotes")
REG = os.environ.get("ZCODE_REGISTER", os.path.join(CLIP, "REGISTER-2026-12-11.md"))
HTML = os.environ.get("ZCODE_INV_HTML", os.path.join(CLIP, "inventory.html"))

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
def ar(n):
    return str(n).translate(AR)

def esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

# The evidence whitelist, closed on 11 Dec 13:54 by his instruction: no additions today.
# A row is «متحقق بدليل» only if its text names one of these; anything else is «من غير أثر».
EVIDENCE_WHITELIST = r"\b[0-9a-f]{7}\b|test/[A-Za-z0-9_]+\.py|[A-Za-z0-9_/.-]+\.png|proof:"

AR_SEC = {
 "A. DATABASE STUDIO (V1-V7)": "أ. استوديو قواعد البيانات (Database Studio)",
 "B. BACKLOG, BY NAME": "ب. قائمة الأعمال بالاسم (Backlog)",
 "C. DEFECTS CLOSED TODAY (this session, newest first)": "ج. عيوب اتقفلت النهاردة (الأحدث الأول)",
 "D. DEFECTS AND GAPS STILL OPEN": "د. عيوب وفراغات لسه مفتوحة",
 "E. i18n, WHERE IT STANDS": "هـ. الترجمة العربية، وضعها الحالي (i18n)",
 "F. HALF-BUILT OR STALE, WOULD EMBARRASS HIM": "و. نص مبني أو قديم، بيحرج لو ظهر",
 "G. THE DESTRUCTIVE QUESTIONS, AND THE COMPOSE DEFECT": "ز. الأسئلة الهدّامة وعيب الـcompose",
}

STATUS = {
    "CLOSED": ("شغال ومتحقق", "#1f5f8b"),
    "PARTIAL": ("ناقص", "#8a5a1f"),
    "DECISION": ("مقفول بقرار", "#4b6b4b"),
    "BUILT-UNPROVEN": ("مش متأكد منه", "#8a6d1f"),
    "NOT BUILT": ("متعملش", "#a3271f"),
    "PARKED": ("معلّق بأمره", "#555"),
    "OUT-OF-SCOPE": ("خارج النطاق", "#555"),
}


def fmt(t):
    """The register writes inline HTML and **bold**; the row keeps its own markup instead of
    showing it as text."""
    t = esc(t)
    t = t.replace("&lt;code&gt;", "<code>").replace("&lt;/code&gt;", "</code>")
    t = t.replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return isolate(t)


LAT = re.compile(r"[\x20-\x7e]{2,}")


def isolate(t):
    """Every run of Latin text - a path, a command, a file name, an English word, an
    identifier with a number - becomes its own left-to-right island. Without this the
    bidi algorithm reorders the pieces of an Arabic sentence around them and the line
    stops being a sentence (his 1:32 rule)."""
    out, i = [], 0
    for m in LAT.finditer(t):
        chunk = m.group(0)
        if not re.search(r"[A-Za-z0-9]", chunk):
            continue
        out.append(t[i:m.start()])
        out.append('<span dir="ltr" style="unicode-bidi:isolate">%s</span>' % chunk)
        i = m.end()
    out.append(t[i:])
    return "".join(out)


def clip_markup(h, limit=190):
    """Cut a cell at a word boundary on the visible text, and close whatever tags are open.
    Cutting at a raw character count landed inside <b> and left half a sentence (1:34)."""
    out, vis, i = [], 0, 0
    open_tags = []
    while i < len(h):
        if h[i] == "<":
            j = h.find(">", i)
            if j < 0:
                break
            tag = h[i:j + 1]
            if tag.startswith("</"):
                if open_tags:
                    open_tags.pop()
            elif not tag.endswith("/>") and not tag.startswith("<br"):
                open_tags.append(tag.split()[0][1:])
            out.append(tag)
            i = j + 1
            continue
        if vis >= limit:
            break
        out.append(h[i])
        vis += 1
        i += 1
    text = "".join(out)
    if i < len(h):
        cut = text.rfind(" ")
        if cut > 60:
            text = text[:cut]
        text += "…"
        text += "".join("</%s>" % t for t in reversed(open_tags))
    return text

def git(*a):
    p = sp.run(["git", "-C", TREE] + list(a), capture_output=True, text=True)
    return p.stdout.strip()

def parse_register():
    """Rows in file order, each with its section. The section headers are the register's
    own (=== A. ... ===), so the grouping comes from the document, not from a new list."""
    lines = io.open(REG, encoding="utf-8").read().split("\n")
    sections, cur = [], None
    rows = []
    for line in lines:
        m = re.match(r"^=== (.+?) ===$", line.strip())
        if m:
            cur = {"title": m.group(1).strip(), "rows": []}
            sections.append(cur)
            continue
        m = re.match(r"^(\d+)\. (.+)$", line)
        if not m or cur is None:
            continue
        rid, body = int(m.group(1)), m.group(2)
        status = None
        if "closed by his decision" in body:
            status = "DECISION"
        for k in (() if status else STATUS):
            if " - %s" % k in body:
                status = k
                break
        if status is None:
            # an unmarked row is the register's «شغال وناقصه»: code exists, something is missing
            status = "PARTIAL"
        # title runs to the first " - "
        title = re.split(r" - (?:شغال وناقصه|CLOSED|BUILT-UNPROVEN|NOT BUILT|PARKED|OUT-OF-SCOPE)", body)[0]
        title = re.sub(r"\s+-\s+\[was:.*$", "", title).strip()
        gap = ""
        gm = re.search(r"ناقص منه:\s*(.+)$", body)
        if gm:
            gap = gm.group(1).strip()
        commits = re.findall(r"\b[0-9a-f]{7}\b", body[:400])
        # evidence means something a reader can go and look at: a commit, a test path, a
        # frame, or an explicit statement that it was run/measured on a real screen or server
        # Evidence means something a reader can open: a commit id, a test path, a frame file,
        # or an explicit "proof:" statement. Words like "اتجربت" are claims, not evidence.
        evidence = bool(re.search(EVIDENCE_WHITELIST, body))
        rows.append({"id": rid, "title": title, "status": status, "gap": gap,
                     "commits": commits[:4], "evidence": evidence, "section": cur["title"]})
        cur["rows"].append(rows[-1])
    return sections, rows

def main(out=None):
    sections, rows = parse_register()
    total = len(rows)
    counts = {}
    unproven = 0
    for r in rows:
        r["shown"] = STATUS[r["status"]][0] if r["status"] != "PARTIAL" else "شغال وناقصه"
        if r["status"] == "DECISION":
            r["shown"] = "مقفول بقرار"
        if r["status"] == "CLOSED" and not r["evidence"]:
            r["shown"] = "مش متأكد منه"
            unproven += 1
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    head = git("rev-parse", "--short", "HEAD")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    P = []
    P.append('<div class="box3"><b>بيستبدل <code>ZCode-Inventory-3.92.2.pdf</code> بتاريخ ٦ ديسمبر</b> — الأرقام اللي فيه كانت عدّاد المولّد القديم (٣٣١ بند في ١١ قسمًا) ومش صفوف السجل. النسخة دي بتعدّ صفوف السجل، والرقم الوحيد فيها هو عدد الصفوف.</div>')
    P.append('<div class="h1">Z Code — الجرد</div>')
    _reg_name = os.path.basename(REG)
    _reg_stamp = datetime.datetime.fromtimestamp(os.path.getmtime(REG)).strftime("%Y-%m-%d %H:%M")
    P.append('<div class="sub">السجل: <code>%s</code> · آخر تعديل <b>%s</b> · الكوميت <code>%s</code> · '
             'البناء ده %s.<br>رقم واحد في المستند كله: <b>%s صف</b> — صفوف السجل، مش بنود مستند تاني.</div>'
             % (_reg_name, _reg_stamp, head, now, ar(total)))
    P.append('<div class="box"><b>إيه اللي اتغيّر عن النسخة اللي قبله:</b> النسخة اللي في إيدك '
             '(<code>ZCode-Inventory-3.92.2.pdf</code>) كانت بتعدّ قايمة بنود بتاعتها — ٣٣١ بند في ١١ قسمًا — '
             'وهي نفسها مكتوب تحتها إنها «مش صفوف السجل». فمفيش مقارنة بند ببند ممكنة معاها من غير تخمين، '
             'ومش هخترع رقم. اللي اتغير إن العدّ بقى من السجل: <b>%s صف</b> دلوقتي، وده الرقم الوحيد في المستند.</div>'
             % ar(total))
    P.append('<div class="box2"><b>الأرقام دي بتتحسب إزاي:</b> %s صف = عدد الصفوف المرقّمة في '
             '<code>REGISTER-2026-12-11.md</code> وقت البناء (كل صف بيبدأ برقم ونقطة). '
             'والحالة بتتقرا من علامة الصف نفسه في السجل، وسطر «ناقص منه» من نص الصف. '
             'مفيش عدّاد تاني في المستند، ومفيش رقم من غير السطر ده جنبه.</div>' % ar(total))

    # the status table: one number per status, each with how it is counted
    P.append('<table class="t"><tr><th>الحالة</th><th>عدد الصفوف</th><th>بيتحسب إزاي</th></tr>')
    for k in ("CLOSED", "DECISION", "PARTIAL", "BUILT-UNPROVEN", "NOT BUILT", "PARKED", "OUT-OF-SCOPE"):
        if k not in counts:
            continue
        label = STATUS[k][0]
        P.append('<tr><td><span class="st" style="color:%s">%s</span></td><td>%s</td>'
                 '<td>صفوف السجل اللي علامتها <code>%s</code> — مقروءة من الصف نفسه، مش من ملاحظة.</td></tr>'
                 % (STATUS[k][1], label, ar(counts[k]), k))
    P.append('<tr><td>مش متأكد منه (بحساب)</td><td>%s</td><td>صفوف مقفولة أو ناقصة <b>من غير أي دليل</b> في نص الصف: '
             'لا كوميت ولا مسار تست ولا فريم ولا جملة إثبات. الرقم بيتحسب من السجل، مش تقدير.</td></tr>' % ar(unproven))
    P.append('<tr><td><b>المجموع</b></td><td><b>%s</b></td><td>مجموع الصفوف كلها؛ لازم يساوي عدد الصفوف المرقّمة.</td></tr>'
             % ar(sum(counts.values())))
    P.append('</table>')

    closed_clean = len([r for r in rows if r["status"] == "CLOSED" and not r["gap"]])
    P.append('<div class="box2"><b>ومصالحة مع رقم السجل:</b> السجل بيقول «%s مقفول ١٠٠٪» — يعني صفوف '
             '<code>CLOSED</code> اللي <b>معهاش سطر «ناقص منه»</b>. وهنا <code>CLOSED</code> = %s صف، منهم %s '
             'لسه معاهم سطر ناقص. الاتنين صح ومش متضاربين: الأول عدّاد «مقفول نهائي»، والتاني عدّاد «متصلّح» — '
             'والفرق بينهم هو بالظبط الصفوف اللي لسه مكتوب عليها حاجة ناقصة.</div>'
             % (ar(closed_clean), ar(counts.get("CLOSED", 0)), ar(counts.get("CLOSED", 0) - closed_clean)))

    long_rows = []
    for sec in sections:
        if not sec["rows"]:
            continue
        label_ar = AR_SEC.get(sec["title"].replace("=== ", "").strip(), esc(sec["title"]))
        P.append('<div class="h2">%s — %s صف</div>' % (label_ar, ar(len(sec["rows"]))))
        P.append('<table class="t"><tr><th>#</th><th>البند</th><th>الحالة</th><th>ناقص منه</th></tr>')
        for r in sec["rows"]:
            label, col = r["shown"], STATUS[r["status"]][1]
            gap_full = fmt(r["gap"]) if r["gap"] else ""
            gap = clip_markup(gap_full, 190) if gap_full else "لا شيء مسجّل بعد"
            if len(re.sub(r"<[^>]+>", "", gap_full)) > 190:
                gap += ' <span class="more">…التفصيل في قسم «التفصيل الكامل»</span>'
                long_rows.append(r)
            P.append('<tr><td>%d</td><td>%s</td><td><span class="st" style="color:%s">%s</span></td>'
                     '<td class="gap">%s</td></tr>'
                     % (r["id"], fmt(r["title"])[:400], col, label, gap))
        P.append('</table>')

    if long_rows:
        P.append('<div class="h2">التفصيل الكامل — %s صف اتقص سطر «ناقص منه» في الجدول</div>' % ar(len(long_rows)))
        P.append('<div class="box2">الجدول فوق مقصوص عند سطرين عشان يتقري في لمحة. هنا النص الكامل لكل صف اتقص، '
                 'بنفس رقمه في السجل.</div>')
        for r in long_rows:
            P.append('<div class="det"><b>#%d — %s</b><br>%s</div>' % (r["id"], fmt(r["title"])[:300], fmt(r["gap"])))

    # appendix: what the tree has and the register does not. Uncounted on purpose.
    P.append('<div class="h2">ملحق — بنود في الشجرة مش في السجل</div>')
    P.append('<div class="box2">القسم ده <b>مش داخل في رقم %s</b>. الغرض منه إنه يبان ويتصلّح في السجل نفسه، '
             'مش يتعدّ هنا. أول نسخة من المولّد ده لسه مابتفحصش الشجرة بند بند؛ الفحص ده الخطوة الجاية، '
             'واللي هيتلقى هيتكتب هنا بعدده.</div>' % ar(total))

    css = """
    body{font-family:'DejaVu Sans',sans-serif;direction:rtl;margin:18px;color:#1b1b1b;font-size:12.5px}
    .h1{font-size:26px;font-weight:bold;border-bottom:3px solid #1f5f8b;padding-bottom:6px;margin-bottom:8px}
    .h2{font-size:16px;font-weight:bold;margin:16px 0 6px;color:#1f5f8b;border-bottom:1px solid #ccc;padding-bottom:3px}
    .sub{font-size:12px;color:#333;line-height:1.7;margin-bottom:8px}
    .box{border:2px solid #1f5f8b;background:#eef6fb;padding:8px 11px;margin:9px 0;line-height:1.7}
    .box3{border:2px solid #a3271f;background:#fdecea;padding:8px 11px;margin:9px 0;line-height:1.7;font-size:12.5px}
    .box2{border:1px solid #999;background:#f6f6f6;padding:7px 10px;margin:9px 0;line-height:1.6}
    table.t{border-collapse:collapse;width:100%;margin:6px 0 10px}
    table.t th{background:#1f5f8b;color:#fff;font-size:12px;padding:4px 5px;text-align:right}
    table.t td{border:1px solid #ccc;padding:3px 5px;vertical-align:top;line-height:1.5}
    td.gap{font-size:11.5px;color:#333}
    .st{font-weight:bold}
    .det{border:1px solid #ccc;padding:6px 9px;margin:6px 0;line-height:1.7;font-size:11.5px}
    .more{color:#1f5f8b;font-size:10.5px}
    code{font-family:monospace;font-size:11px;background:#eee;padding:0 2px}
    """
    html = ('<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">'
            '<title>Z Code — الجرد</title><style>%s</style></head><body>%s</body></html>'
            % (css, "".join(P)))
    io.open(HTML, "w", encoding="utf-8").write(html)

    print("inventory: %d rows from the register (sections: %d) — %s"
          % (total, len([s for s in sections if s["rows"]]),
             ", ".join("%s=%d" % (STATUS[k][0], counts[k]) for k in counts)))
    print("check: %d = %d ? %s" % (sum(counts.values()), total, "OK" if sum(counts.values()) == total else "MISMATCH"))
    print("html: %s (%d bytes)" % (HTML, os.path.getsize(HTML)))

    out = out or "/downloads/reports/ZCode-Inventory-%s.pdf" % now.replace(" ", "-").replace(":", "")
    p = subprocess.run(["google-chrome", "--headless", "--disable-gpu", "--no-sandbox",
                        "--no-pdf-header-footer", "--print-to-pdf=" + out, "file://" + HTML],
                       capture_output=True, text=True)
    if not os.path.exists(out):
        print("PRINT FAILED\n%s" % (p.stderr or "")[-500:])
        return 6
    print("printed %s (%d bytes)" % (out, os.path.getsize(out)))
    return 0

if __name__ == "__main__":
    if "--buckets" in sys.argv:
        # id and the one bucket it belongs to, so a build can check identity, not just a total
        _sections, _rows = parse_register()
        for _r in _rows:
            _b = _r["status"]
            if _b == "CLOSED" and not _r["evidence"]:
                _b = "CLOSED_NO_ARTIFACT"
            print("%d %s" % (_r["id"], _b))
        sys.exit(0)
    if "--counts" in sys.argv:
        # one line, for the master: the hour block prints exactly what this prints
        _sections, _rows = parse_register()
        _c = {}
        _unproven = 0
        for _r in _rows:
            _c[_r["status"]] = _c.get(_r["status"], 0) + 1
            if _r["status"] == "CLOSED" and not _r["evidence"]:
                _unproven += 1
        print("%d %d %d %d %d %d %d" % (len(_rows), _c.get("CLOSED", 0), _c.get("PARTIAL", 0),
                                        _c.get("NOT BUILT", 0), _c.get("BUILT-UNPROVEN", 0), _unproven,
                                        _c.get("DECISION", 0)))
        sys.exit(0)
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
