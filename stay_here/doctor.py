"""Connection check-up: finds what is stopping the iPhone from connecting and says how to fix it."""

import asyncio
import contextlib
from dataclasses import dataclass

from packaging.version import Version

from pymobiledevice3 import usbmux
from pymobiledevice3.lockdown import create_using_mobdev2, create_using_usbmux

from . import net

OK, BAD, INFO = "ok", "bad", "info"


@dataclass(frozen=True)
class Check:
    state: str
    title: str
    fix: str = ""


def judge(
    *,
    service: bool,
    usb: bool,
    usb_paired: bool,
    ios: str | None,
    dev_mode: bool | None,
    wifi_enabled: bool | None,
    wifi_paired: bool,
    phones: int,
) -> list[Check]:
    """Turn the raw findings into advice. Separate from the measuring, so it can be tested without a phone."""
    out: list[Check] = []
    if wifi_paired:
        out.append(Check(OK, "الآيفون متصل ومقترن على الـWi-Fi"))
    elif not service:
        out.append(Check(BAD, "خدمة أبل مش شغالة على الكمبيوتر",
                         "ثبّت برنامج Apple Devices من Microsoft Store، وافتحه مرة وسيبه مفتوح."))
    if service and usb:
        out.append(Check(OK, "الكابل شغال والآيفون ظاهر"))
        if usb_paired:
            out.append(Check(OK, "الآيفون واثق في الكمبيوتر"))
        else:
            out.append(Check(BAD, "الآيفون لسه مش واثق في الكمبيوتر",
                             "افتح قفل الآيفون واضغط Trust واكتب الكود. لو السؤال مش بيظهر، افصل الكابل ووصّله تاني."))
    elif service:
        out.append(Check(INFO if wifi_paired else BAD, "مفيش آيفون متوصل بالكابل",
                         "" if wifi_paired else
                         "أول مرة لازم كابل. لو متوصل فعلًا: افتح القفل، وجرّب منفذ USB تاني، أو كابل تاني "
                         "(فيه كابلات للشحن بس)."))
    if ios:
        v = Version(ios)
        if v >= Version("27"):
            out.append(Check(OK, f"iOS {ios}: فيديو مباشر وتحكم كامل"))
        elif v >= Version("17.4"):
            out.append(Check(INFO, f"iOS {ios}: عرض بلقطات متتالية",
                             "شغال بس أبطأ، والكيبورد ممكن ما يشتغلش. حدّث لـiOS 27 للفيديو المباشر."))
        else:
            out.append(Check(BAD, f"iOS {ios} مش مدعوم", "حدّث الآيفون لـiOS 17.4 على الأقل."))
    if dev_mode is True:
        out.append(Check(OK, "Developer Mode شغال"))
    elif dev_mode is False:
        out.append(Check(BAD, "Developer Mode مقفول",
                         "على الآيفون: Settings > Privacy & Security > Developer Mode وشغّله، وبعد الريستارت "
                         "اضغط Turn On. لازم يفضل شغال طول ما بتستخدم الأداة."))
    if not wifi_paired:
        if wifi_enabled is False:
            out.append(Check(INFO, "الـWi-Fi لسه متجهزش",
                             "والشاشة ظاهرة بالكابل: كليك يمين على الإطار ← الاتصال ← تجهيز الـWi-Fi."))
        elif phones:
            out.append(Check(INFO, "فيه جهاز أبل على الشبكة بس مش مقترن بالكمبيوتر ده",
                             "وصّله بالكابل مرة واحدة، وبعدها اختار «تجهيز الـWi-Fi»."))
        else:
            out.append(Check(INFO, "مفيش آيفون بيرد على الـWi-Fi",
                             "اتأكد إن الجهازين على نفس الشبكة (مش Guest)، وإن شاشة الآيفون مفتوحة والـVPN مقفول. "
                             "لو لسه: اكتب عنوان الآيفون من القائمة ← الاتصال ← عنوان الآيفون."))
    return out


async def _details(lockdown) -> dict:
    return {
        "ios": lockdown.product_version,
        "dev_mode": await lockdown.get_developer_mode_status(),
        "wifi_enabled": await lockdown.get_enable_wifi_connections(),
    }


async def _examine(host: str) -> list[Check]:
    found = dict(usb=False, usb_paired=False, ios=None, dev_mode=None, wifi_enabled=None, wifi_paired=False, phones=0)
    # Apple's Windows service answers on this port of the PC itself.
    service = await net.is_open("127.0.0.1", 27015)
    if service:
        with contextlib.suppress(Exception):
            for d in await usbmux.list_devices():
                if d.connection_type != "USB":
                    continue
                found["usb"] = True
                async with await create_using_usbmux(serial=d.serial, connection_type="USB", autopair=False) as ld:
                    found["usb_paired"] = bool(ld.paired)
                    found["ios"] = ld.product_version
                    if ld.paired:
                        found |= await _details(ld)
                break
    candidates = [host] if host and await net.is_open(host) else await net.find_phones()
    found["phones"] = len(candidates)
    for h in candidates[:4]:
        with contextlib.suppress(Exception):
            async with await asyncio.wait_for(create_using_mobdev2(h), 8) as ld:
                found["wifi_paired"] = True
                found |= await _details(ld)
                break
    return judge(service=service, **found)


def examine(host: str = "") -> list[Check]:
    return asyncio.run(_examine(host))
