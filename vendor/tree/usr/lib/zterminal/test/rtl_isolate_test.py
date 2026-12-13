"""Every Arabic line that carries a Latin or numeric run must isolate it.

0.9.265/266 fixed the vault and plugin status lines by hand. This test guards
the funnel instead of the symptoms: all label text in Arabic mode passes
through zterminal.bi(), so bi() is what has to wrap each Latin/numeric run in
Unicode isolates (U+2066..U+2069). A run left outside them takes the
paragraph's right-to-left direction and jumps to the wrong end of the line.

Run: python3 test/rtl_isolate_test.py
"""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

sys.path.insert(0, "/usr/lib/zterminal")
import zterminal as Z  # noqa: E402

ISO = re.compile("\u2066[^\u2069]*\u2069|\u2067[^\u2069]*\u2069|\u2068[^\u2069]*\u2069")
RUN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/:~+-]*")

CASES = [
    "1 إضافة، 1 محمّلة\nالمجلد: /home/zeyad/.config/zterminal/plugins",
    "ملف الخزنة: 389 بايت",
    "آخر كتابة: 2026-12-11 10:41:52",
    "المفتاح: PBKDF2-SHA256, 200000 iterations",
    "الملح: 16 بايت",
    "خلي zterminal هو الطرفية الافتراضية",
    "التمريرات: 8080:localhost:80، R 9090:db:90",
    "الملفات المقروءة: ~/.zeroshell/colors، /etc/zeroshell/zeroshellrc",
    "اتثبتت في\n/home/zeyad/.config/zterminal/plugins",
    "مفيش خزنة لسه - أول فتح هو اللي هيعمل واحدة",
]


def bare(s):
    """Runs still outside an isolate pair."""
    return RUN.findall(ISO.sub(" ", s))


def main():
    ok = bad = 0
    for c in CASES:
        out = Z.bi(c)
        left = bare(out)
        if left:
            bad += 1
            print("FAIL not isolated: %r -> %r" % (left, c[:60]))
        else:
            ok += 1
            print("PASS isolated: %s" % c.splitlines()[0][:52])
    # a line with no Latin at all must come back untouched
    plain = "مفيش خزنة لسه"
    if Z.bi(plain) == plain:
        ok += 1
        print("PASS pure Arabic untouched")
    else:
        bad += 1
        print("FAIL pure Arabic was rewritten")
    return _gate.finish("rtl_isolate_test", ok + bad, bad)


if __name__ == "__main__":
    sys.exit(main())
