# صفوف بتتقفل — سجل الشغل

## 84 (BUILD_STATUS.md stale: says notes library has "no graph")
- فحصت الكود: `grep -rn "graph" src/zcode/*.py` → المطابقات كلها تعليقات عن اتجاه النص، مفيش أي ميزة graph.
- **النتيجة: BUILD_STATUS.md صح، والصف نفسه غلط.** اللي ناقص فعلًا: تصحيح نص الصف، مش الكود.
- الدليل: `grep -n "no graph" BUILD_STATUS.md` سطر 33.

## 84 — مقفول
- التصحيح: `BUILD_STATUS.md` كان بيقول «no graph» والكود فيه `class GraphCanvas` في `src/zcode/linkpanel.py:275` ومستخدم في سطر 110.
- اتصلح نص الملف: «no graph» اتشالت، واتكتب «a link graph drawn by linkpanel.GraphCanvas».
- الدليل: `grep -n GraphCanvas BUILD_STATUS.md` + `grep -n "class GraphCanvas" src/zcode/linkpanel.py`.

## 85 — مقفول
- `python3 tools/i18n_audit.py` → `prose 0 (0 unique)` و`work left: 0`، والـ76 اللي فاضلة كلها `token/brand/sample/command` مش جُمل.
- يعني شرط `DONE_CHECKLIST.md` («i18n scan 0 prose flags») متحقق، والـ«1» اللي في الصف اتقفل.
- الدليل: مخرَج الأمر فوق (files scanned: 1531 · data pair gaps work left: 0 · prose 0).

## 83 — مقفول
- `REQUESTS.md` سطور 9–20 فيها مراجعة 8 ديسمبر: R34/R35 اتصلحوا، والـ14 P والـ3 BU اتراجعوا، والصف 72 و212 اتقفلوا.
- الدليل: `grep -n "Audit 8 Dec 2026" REQUESTS.md` → 3 مراجعات مكتوبة بأرقام الصفوف.
