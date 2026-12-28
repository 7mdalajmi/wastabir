# مساجد الكويت · The mosques of Kuwait

من هنا يقرأ تطبيق وَاصْطَبِرْ أسماء المساجد وأماكنها وإقاماتها. يصل التعديل كل جهاز عند فتح «المساجد»، خلال ساعة على الأكثر، بدون تحديث للتطبيق.

## تصحيح مسجد واحد

1. افتح `kw.json` واضغط القلم.
2. ابحث عن اسم المسجد وعدّل سطره فقط:

```json
{"i": 1, "n": "عثمان عبدالوهاب عبدالعزيز العثمان", "a": "السرة", "la": 29.313295, "lo": 48.00159, "q": [21, 15, 15, 8, 10]}
```

| المفتاح | معناه |
|---|---|
| `i` | رقم المسجد، ولا يتغير |
| `n` | الاسم |
| `a` | المنطقة |
| `la`, `lo` | المكان على الخريطة |
| `q` | الإقامات بالترتيب: الفجر، الظهر، العصر، المغرب، العشاء. دقائق بعد الأذان، أو `"12:15"` لوقت ثابت، أو `null` إذا كانت غير معروفة |
| `x` | `1` للمسجد المغلق، ويُحذف لغيره |

3. احفظ (Commit changes). بعد دقيقة تقريبًا يُنشر التعديل. وإذا كان في السطر خطأ يتوقف النشر ويذكر رقم السطر في صفحة Actions، وتبقى الأجهزة على ما عندها.

## التحديث الشهري

يُستبدل `kw.json` كله من ملف المساجد الجديد، ويتغير `on` إلى يوم أخذ الإقامات. الملف نفسه لا يُرفع هنا.

## بلاغات المصلين

من يقف عند المسجد يرسل الإقامة الجديدة من التطبيق. إذا أرسل 3 أشخاص نفس الوقت خلال 30 يومًا يفتح `reports.py` طلبًا هنا (Pull request) باسم المسجد والوقتين. الموافقة Merge والرفض Close، من تطبيق GitHub أو من داخل التطبيق. لا ينزل شيء للأجهزة قبل الموافقة، والبلاغات تُعد من جديد بعد كل قرار.

الموافَق عليه يُحفظ في `changes`. يبقى ما دام `kw.json` على الوقت القديم، وإذا جاء التحديث الشهري بوقت آخر أُخذ بالتحديث.

---

What وَاصْطَبِرْ downloads to show the mosques of Kuwait and their iqamas. It reads `v1/index.json`
when its mosques page opens, and `v1/KW.json` when the index names another one.

- `kw.json`: the list, one mosque a line. The only file to edit by hand.
- `reports.py`, `reports.ckdb`, `changes/`: what worshippers report (CloudKit), and what was agreed to. A report is a
  mosque's number, a prayer and minutes; no place and no name.
- `build.py`: checks it and writes `v1`. A mistake stops it, and nothing is published.
- `v1/index.json`: the day the iqamas were taken on, and the start of the list's SHA-256. The app keeps a list only when
  its own hash begins with it.
- `.github/workflows/mosques.yml`: runs `build.py` when `kw.json` changes.
