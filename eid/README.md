# مصلى العيد في الكويت · Where the Eid prayer is held

من هنا يقرأ تطبيق وَاصْطَبِرْ مصليات العيد ووقت الصلاة. يصل التعديل كل جهاز خلال ربع ساعة تقريبًا، بدون تحديث للتطبيق.

## بعد إعلان الأوقاف

1. افتح صفحة Actions، واختر «مصلى العيد»، واضغط Run workflow.
2. اختر العيد، واكتب وقت الصلاة مثل `6:19`، واختر أين تُقام: «المصليات والمساجد» أو «المساجد فقط».
3. اضغط Run workflow الأخضر. بعد دقيقة تقريبًا يُنشر.

قبل الإعلان يعرض التطبيق مصليات الأعياد الماضية ويقول إنه ينتظر الإعلان، ويحسب الوقت المتوقع: بعد الشروق بربع ساعة، كما كان في ستة أعياد من 2023 إلى 2026. وفي عيدي 2026 كانت الصلاة في المساجد فقط.

## تغيير مكان، أو إضافة مصلى

1. افتح `kw.json` واضغط القلم.
2. كل مصلى في سطر:

```json
{"i": 1932, "n": "الساحة الرياضية", "a": "السرة", "p": "قطعة 2، بجوار فرع الغاز", "la": 29.314146, "lo": 48.017389}
```

| المفتاح | معناه |
|---|---|
| `i` | رقم المصلى، ولا يتكرر. للجديد أي رقم لم يُستخدم، مثل 3001 |
| `n` | الاسم |
| `a` | المنطقة |
| `p` | وصف المكان، أو `""` |
| `la`, `lo` | المكان على الخريطة |

3. احذف السطر كله إذا أُلغي المصلى، وانتبه للفاصلة في آخر كل سطر ما عدا الأخير.
4. احفظ (Commit changes). إذا كان في السطر خطأ يتوقف النشر ويذكر رقم السطر في صفحة Actions، وتبقى الأجهزة على ما عندها.

السطر الأول فيه الإعلان وزكاة الفطر: `zakat` ما يخرجه الفرد، `kwd` بالدينار و`kg` بالكيلو من الأرز.

---

What وَاصْطَبِرْ downloads to show the nearest Eid prayer ground in Kuwait. It reads `v1/index.json` in the days of Eid, and
`v1/KW.json` when the index names another one.

- `kw.json`: the announcement on its first line, and one ground a line. The only file to edit by hand.
- `build.py`: checks it and writes `v1`. A mistake stops it, and nothing is published.
- `v1/index.json`: the day it was last changed on, and the start of the list's SHA-256. The app keeps a list only when its
  own hash begins with it.
- `.github/workflows/eid.yml`: runs `build.py` when `kw.json` changes, and as a form after the ministry's announcement.
