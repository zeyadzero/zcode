#!/usr/bin/env python3
"""Quality gate on the Arabic command explanations themselves.

A description is a sentence for a beginner, not a word-for-word gloss. These are the
rules, checked on the data the card actually renders (devcmd_engine.load_tools):

  1. 4 to 30 words.
  2. contains a verb from the lexicon below (a sentence without a verb is a fragment).
  3. parentheses balanced and never nested.
  4. no glued constructions: "غير بـ", "مش هتغير", "مش هتغيّر".
  5. every Latin run (a command, flag, path) sits inside backticks.
  6. ends with . or ؟ or !, no double space, no stray backtick.

  python3 tools/check_cmd_ar_text.py            -> one line, exit 0
  python3 tools/check_cmd_ar_text.py --strict   -> exit 1 when any description breaks a rule
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import devcmd_engine as E          # noqa: E402

VERBS = ("بيعرض بينقل بيعمل بينسخ بيمسح بيغير بيغيّر بيحسب بيدور بيطبع بيفتح بيوري بيقول بيولّد "
         "بيوقف بيشغّل بيقيس بيرتّب بيضغط بيفك بيدير بيجمّد بيصلّح بيثبت بيشيل بيرقّي بينزّل بيفحص "
         "بيعدّل بيستبدل بيحوّل بيكتب بياخد بيرجّع بيبعت بيقفل بيتتبّع بيعيد بيحدد بيحط بيلف بيمشي "
         "بيجيب بيضيف بيبني بيقطع بيختار بيشرح بيسمح بيرفض بيستنى بيوصل بيقارن بيمنع بيحفظ بيلم "
         "بيقدر بيحتاج بيراقب بيعلن بيستخدم بيحسب بيتحقق بيشتغل بيستعمل بينشئ بيوقف بيحرر بيقرا "
         "بيعد بيستخرج بيخمّن بيتجاهل بيقسّم بيحدّد بيفضّل بيسأل بيحل بيطبق بيوقف "
         "بيرسم بيجمع بيطلع بيشوف بيدي بيدّي بيقفل بيحسب بيشرح بيفضّي بيلم بيعلّق "
         "بينفذ بيكمل بيصدر بيفعل بيتعامل بيوصف").split()
BANNED = ("غير بـ", "مش هتغير", "مش هتغيّر", "مش هيتغير", "باللي", "اللي على",
          "ما يبقاش.", "الشكوكات", "تعزيز")
LEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ar_lexicon.txt")
ARW = re.compile("[\u0621-\u064a\u064b-\u0652]+")
DIAC = re.compile("[\u064b-\u0652\u0670\u0640]")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9_.:/=+@-]*")


LEXICON = set()
if os.path.exists(LEX):
    LEXICON = set(x.strip() for x in open(LEX, encoding="utf-8") if x.strip())


def problems(txt):
    out = []
    if not txt.strip():
        return ["empty"]
    words = txt.split()
    if not 4 <= len(words) <= 30:
        out.append("words=%d" % len(words))
    plain = DIAC.sub("", txt)
    if not any(DIAC.sub("", v) in plain for v in VERBS):
        out.append("no verb")
    if txt.count("(") != txt.count(")"):
        out.append("unbalanced ()")
    depth = m = 0
    for ch in txt:
        if ch == "(":
            depth += 1
            m = max(m, depth)
        elif ch == ")":
            depth -= 1
    if m > 1:
        out.append("nested ()")
    for b in BANNED:
        if b in txt:
            out.append("banned %r" % b)
    bare = re.sub(r"`[^`]*`", "", txt)
    if LATIN.search(bare):
        out.append("latin outside backticks: %s" % LATIN.search(bare).group(0))
    if txt.count("`") % 2:
        out.append("odd backticks")
    if not txt.rstrip().endswith((".", "؟", "!", "…")):
        out.append("no closing punctuation")
    if "  " in txt:
        out.append("double space")
    if LEXICON:
        for w in ARW.findall(txt):
            if w not in LEXICON:
                out.append("word not in lexicon: %s" % w)
    return out


def main(argv):
    bad = []
    done = 0
    for t in E.load_tools():
        for c in t["cmds"]:
            ar = (c.get("ard") or "").strip()
            if not ar:
                continue
            done += 1
            p = problems(ar)
            if p:
                bad.append((c["id"], p, ar[:70]))
    fl_total = fl_bad = 0
    for cid, fl in E.data().get("_flags_ar", {}).items() if False else []:
        pass
    print("cmd_ar_text: checked=%d problems=%d lexicon=%d" % (done, len(bad), len(LEXICON)))
    for cid, p, txt in bad[:40]:
        print("  %-12s %s | %s" % (cid, ", ".join(p), txt))
    if "--strict" in argv and bad:
        print("BUILD STOPPED: %d Arabic description(s) break the writing rules" % len(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
