<p align="center"><img src="assets/stay-here.png" width="112" alt="Stay Here"></p>

# Stay Here

**[تحميل آخر إصدار](https://github.com/abanoubnasser1/stay-here/releases/latest)** · [صفحة الأداة](https://abanoubnasser.com/stay-here)

آيفون على شاشة الويندوز **بالحجم الحقيقي**، تتحكم فيه بالماوس والكيبورد، بالـUSB أو الـWi-Fi.

*Your iPhone on your Windows desktop at its true physical size, controlled with mouse and keyboard over USB or Wi-Fi. No jailbreak and no app on the phone. The interface is in Arabic; English instructions are [below](#english).*

## المتطلبات

| | |
|---|---|
| الكمبيوتر | ويندوز 10 أو 11، وبرنامج [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k) |
| iOS 27 أو أحدث | فيديو مباشر وتحكم كامل |
| iOS 17.4 لحد 26 | لقطات متتالية (أبطأ)، والكيبورد ممكن ما يشتغلش. لسه ما اتجربش على جهاز حقيقي |
| أقدم من 17.4 / أندرويد | مش مدعوم |

المقاسات الحقيقية متسجلة من iPhone XS لحد iPhone 17 وiPhone Air. أي موديل تاني مقاسه بيتحسب تقريبي من شاشته. الأداة اتجربت فعليًا على iPhone 13 Pro بإصدار iOS 27.2.1.

## التشغيل

نزّل ملف `Stay-Here-Setup` من [صفحة الإصدارات](https://github.com/abanoubnasser1/stay-here/releases/latest) وشغّله. مش محتاج Python ولا صلاحيات أدمن. الملف مش متوقّع رقميًا، فويندوز ممكن يظهر تحذير SmartScreen.

أو من الكود: ثبّت [Python 3.12](https://www.python.org/downloads/)، ونزّل الريبو، ودبل كليك على `Stay Here.bat`.

### أول مرة (كابل USB مرة واحدة)

1. افتح **Apple Devices** على الكمبيوتر.
2. وصّل الآيفون، افتح القفل، واضغط **Trust**.
3. على الآيفون افتح `Settings > Privacy & Security > Developer Mode` وشغّله. بعد الريستارت اضغط **Turn On**.
4. الشاشة هتظهر لوحدها. أول مرة بينزّل ملفات أبل للمطورين، فمحتاج نت.

### الـWi-Fi

والشاشة ظاهرة بالكابل: كليك يمين على إطار الموبايل، وبعدها **الاتصال**، وبعدها **تجهيز الـWi-Fi**. افصل الكابل وخلي الجهازين على نفس الشبكة. الأداة بتلاقي الآيفون حتى لو الراوتر غيّر عنوانه.

### ينفع أقفل Developer Mode؟

لأ، لازم يفضل شغال طول ما بتستخدم الأداة: خدمات أبل للعرض واللمس مش بتشتغل من غيره. الوضع ده بيقلل حماية الجهاز شوية، فاقفله لو مش هتستخدم الأداة فترة.

## التحكم

| على الكمبيوتر | على الآيفون |
|---|---|
| كليك / سحب | لمس / سحب |
| عجلة الماوس | سكرول |
| كليك يمين على الشاشة | الشاشة الرئيسية |
| كليك بالعجلة | قفل / فتح الشاشة |
| الأزرار الجانبية المرسومة | الصوت والقفل |
| الكيبورد | كتابة (اللغة حسب كيبورد الآيفون) |
| Ctrl+V | لصق نص الكمبيوتر |
| سحب إطار الموبايل | تحريك النافذة |
| Ctrl + عجلة | تكبير / تصغير |
| كليك يمين على الإطار | القائمة |

## مش بيوصل؟

اضغط **«مش بيوصل؟ افحص»** على الشاشة، أو من القائمة **فحص وحل مشاكل الاتصال**. الأداة بتفحص خدمة أبل والكابل والـTrust وإصدار iOS وDeveloper Mode والـWi-Fi، وبتقولك تعمل إيه بالظبط.

- **الصورة بتقطّع على الـWi-Fi:** استخدم شبكة 5GHz وقرّب من الراوتر، أو ارجع للكابل.
- **الشاشة وقفت:** الكاميرا أو المايك شغالين على الآيفون، أو الشاشة مقفولة.
- **المقاس مش مظبوط:** القائمة، وبعدها الحجم، وبعدها ضبط المقاس بكارت بنك.
- **تفاصيل تقنية:** ملف `stay_here.log` في `%LOCALAPPDATA%\Stay Here Data` (أو جنب الكود لو مشغّله منه). الـscreenshots بتتحفظ في `Pictures\Stay Here`.

الصوت بيفضل على الآيفون، والمحتوى المحمي (زي نتفليكس) ممكن يظهر أسود.

## الخصوصية

الصورة واللمس بين الآيفون والكمبيوتر مباشرة، ومفيش سيرفر للأداة. الاتصال بالنت بيحصل عشان تنزيل ملفات المطورين (من GitHub) وتوقيعها لجهازك من سيرفرات أبل. لو البحث العادي عن الآيفون فشل، الأداة بتدوّر على أجهزة أبل على شبكتك المحلية بس.

## English

1. Install [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k), then download and run `Stay-Here-Setup` from the [latest release](https://github.com/abanoubnasser1/stay-here/releases/latest). It is not code-signed, so Windows may show a SmartScreen warning.
2. Connect the iPhone by USB, unlock it and tap **Trust**.
3. Turn on `Settings > Privacy & Security > Developer Mode`, restart, tap **Turn On**. It has to stay on while you use the tool.
4. For Wi-Fi: right-click the phone's frame, open the second submenu (الاتصال) and pick the last item (تجهيز الـWi-Fi), then unplug.

Live video needs iOS 27; iOS 17.4 to 26 falls back to slower screenshots (untested on a real device). Android is not supported.

## Development

```
python -m stay_here --demo       # simulated phone
python tests/test_window.py      # also: test_video, test_doctor, test_refresh, test_engine_idle
python tests/probe_live.py 20    # measure a real iPhone's stream

pip install -r requirements-build.txt
python build.py                  # standalone version in dist/
iscc /DAppVersion=0.1.0 installer.iss   # installer, needs Inno Setup 6
```

## License

[GPL-3.0](LICENSE). Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [Qt for Python](https://doc.qt.io/qtforpython-6/) and [PyAV](https://github.com/PyAV-Org/PyAV). Not affiliated with Apple; iPhone is a trademark of Apple Inc.
