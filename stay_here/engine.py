"""Device side: find the iPhone (USB / Wi-Fi), open the tunnel, stream the screen, send input.

Runs an asyncio loop on its own thread. Talks to the window through Qt signals only.
"""

import asyncio
import contextlib
import logging
import threading
import time
from collections import deque

import numpy as np
from packaging.version import Version
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage

from pymobiledevice3 import exceptions as ex
from pymobiledevice3 import usbmux
from pymobiledevice3.lockdown import create_using_mobdev2, create_using_usbmux
from pymobiledevice3.remote.core_device.device_info import DeviceInfoService, select_display
from pymobiledevice3.remote.core_device.display_service import (
    VIDEO_STREAM_MIN_VERSION,
    DisplayService,
    is_media_in_use_error,
)
from pymobiledevice3.remote.core_device.hevc_av import HevcToBgraTranscoder
from pymobiledevice3.remote.core_device.hid_service import (
    DIGITIZER_EVENT_END,
    DIGITIZER_EVENT_POSITION,
    DIGITIZER_EVENT_START,
    TOUCHSCREEN_STATE_CONTACT,
    TOUCHSCREEN_STATE_RELEASE,
    UniversalHIDServiceService,
)
from pymobiledevice3.remote.core_device.pasteboard_service import PasteboardService
from pymobiledevice3.remote.core_device.vnc_server import VncStreamServer, _VncClient, content_size
from pymobiledevice3.remote.tunnel_service import CoreDeviceTunnelProxy, RemotePairingLockdownService
from pymobiledevice3.remote.userspace_tunnel import TunnelProvider, UserspaceRsdTunnel
from pymobiledevice3.services.amfi import AmfiService
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.screenshot import Screenshot
from pymobiledevice3.services.mobile_image_mounter import CRYPTEX_IMAGE_MIN_VERSION, auto_mount

from . import net

log = logging.getLogger("stay_here")

BUTTONS = {
    "home": (0x0C, 0x40),
    "lock": (0x0C, 0x30),
    "volume-up": (0x0C, 0xE9),
    "volume-down": (0x0C, 0xEA),
    "siri": (0x0C, 0xCF),
}


# iOS hides its own on-screen keyboard while a hardware keyboard is attached, so ours is detached after
# this many seconds without typing. Attaching it again takes about 0.3 s on the next key.
KEYBOARD_IDLE_SECONDS = 4


class UserError(Exception):
    """A problem the user can fix; the text is shown on the phone's screen."""


def describe(e: BaseException) -> str:
    if isinstance(e, UserError):
        return str(e)
    if isinstance(e, ex.ConnectionFailedToUsbmuxdError):
        return "افتح برنامج Apple Devices\nعلشان خدمة الـUSB تشتغل"
    if isinstance(e, ex.PasswordRequiredError):
        return "افتح قفل الآيفون"
    if isinstance(e, ex.PairingDialogResponsePendingError):
        return "اضغط Trust على الآيفون\nواكتب كود القفل"
    if isinstance(e, ex.UserDeniedPairingError):
        return "اتضغط Don't Trust\nافصل الكابل ووصّله واختار Trust"
    if is_media_in_use_error(e):
        return "اقفل الكاميرا أو أي تطبيق\nبيستخدم المايك على الآيفون"
    if isinstance(e, ex.DeveloperModeIsNotEnabledError):
        return DEV_MODE_HELP
    return f"الاتصال وقف، بحاول تاني\n{type(e).__name__}"


DEV_MODE_HELP = (
    "فعّل Developer Mode على الآيفون:\nSettings\nPrivacy & Security\nDeveloper Mode\n\nالآيفون هيعمل ريستارت"
)
SEARCHING = {
    "auto": "وصّل الآيفون بكابل USB\nأو خليه على نفس الـWi-Fi",
    "usb": "وصّل الآيفون بكابل USB\nوافتح القفل",
    "wifi": "بدوّر على الآيفون على الـWi-Fi\n\nأول مرة لازم توصيلة USB:\nكليك يمين على الإطار\nثم «تجهيز الـWi-Fi»",
}


def collapsed_size(frame) -> tuple[int, int] | None:
    """During fast motion iOS squeezes the screen into the top-left corner and pads with flat gray.

    Returns the size of the squeezed picture, or None for a normal frame. Same test as
    pymobiledevice3's own web viewer, but on the decoded YUV planes, where flat gray is 128/128/128.
    """
    w, h = frame.width, frame.height
    # (plane, pixels per sample)
    planes = [
        (np.frombuffer(p, np.uint8).reshape(p.height, p.line_size)[:, : p.width], sub)
        for p, sub in zip(frame.planes, (1, 2, 2))
    ]

    def is_gray(a):
        return np.abs(a.astype(np.int16) - 128) < 5

    # Cheap exit: a squeezed frame always has a gray bottom-right corner.
    if not all(is_gray(a[-24 // sub : -8 // sub, -24 // sub : -8 // sub]).all() for a, sub in planes):
        return None
    step = 8
    gray = np.logical_and.reduce([is_gray(a[:: step // sub, :: step // sub]) for a, sub in planes])
    cols = np.flatnonzero(gray.mean(axis=0) < 0.6)
    rows = np.flatnonzero(gray.mean(axis=1) < 0.6)
    if not len(cols) or not len(rows):
        return None
    cw, ch = int(cols[-1]) * step, int(rows[-1]) * step
    if 0.2 * w < cw < 0.92 * w and 0.2 * h < ch < 0.92 * h:
        return cw, ch
    return None


def frame_to_image(frame, crop: tuple[int, int], target: tuple[int, int] | None) -> QImage:
    """Turn the top-left ``crop`` of a decoded frame into an image of ``target`` size.

    Shrinking and colour conversion happen in one pass inside FFmpeg, which is what keeps 60 fps cheap.
    """
    cw, ch = crop
    tw, th = target or crop
    # Scale the whole frame so that its crop lands on the target, then cut the rest off.
    w, h = max(tw, round(frame.width * tw / cw)), max(th, round(frame.height * th / ch))
    out = frame.reformat(width=w, height=h, format="bgra", interpolation="AREA" if target else "POINT")
    plane = out.planes[0]
    return QImage(bytes(plane), w, h, plane.line_size, QImage.Format.Format_RGB32).copy(0, 0, tw, th)


class Decoder(HevcToBgraTranscoder):
    """The library's decoder, handing over decoded frames instead of full-size BGRA copies."""

    def _emit_frame(self, frame) -> None:
        self._on_frame(frame)


class VideoSession(VncStreamServer):
    """iOS 27+: live HEVC stream and real touchscreen / keyboard input.

    Reuses the library's stream and recovery machinery without opening its network server.
    """

    def __init__(self, rsd, engine: "Engine", wireless: bool = False) -> None:
        super().__init__(rsd, decoder="av")
        self._engine = engine
        self._wireless = wireless
        self._tasks: list[asyncio.Task] = []
        self._keyboard: UniversalHIDServiceService | None = None
        self._keyboard_id = 0
        self._keys_down = False
        self._last_key = 0.0
        # The refresh loop only runs while there is a viewer.
        self._clients.add(_VncClient(None, None))

    def _new_transcoder(self, vps: bytes, sps: bytes, pps: bytes) -> Decoder:
        return Decoder(vps, sps, pps, on_frame=self._on_decoded, on_decode_error=self._on_decode_error_from_worker)

    def _fire_decoder_refresh(self, now: float, *, reason: str) -> None:
        """Ask for a fresh keyframe, but keep showing pictures meanwhile.

        The library stops decoding until the keyframe arrives and never asks twice, so one unanswered
        request froze the picture for good. FFmpeg takes a new keyframe in its stride: no need to wait.

        On Wi-Fi the routine requests during and after motion are skipped. Keyframes are large, so on a
        slow network they pile up in the tunnel until the picture stops. Requests after an actual loss,
        and the idle heartbeat, still go out.
        """
        self._last_refresh_t = now
        if self._wireless and reason in ("active", "settled"):
            return
        task = asyncio.create_task(self._send_rtcp_pli())
        self._pli_tasks.add(task)
        task.add_done_callback(self._pli_tasks.discard)

    def _publish(self, frame) -> None:
        native = content_size(frame.width, frame.height, self._display_size)
        crop = collapsed_size(frame) or native
        target = self._engine.target_for(*native)
        image = frame_to_image(frame, crop, target)
        self._engine.publish(image, self._rotation, lambda: frame_to_image(frame, crop, None))

    def _on_decoded(self, frame) -> None:
        """Decoder thread."""
        loop = self._loop
        if loop is None:
            return
        self._latest_raw = frame
        self._publish(frame)
        with contextlib.suppress(RuntimeError):  # loop closed during shutdown
            loop.call_soon_threadsafe(self._broadcast_frame, b"", frame.width, frame.height, self._rotation)

    def _present_latest(self) -> None:
        if self._latest_raw is not None:
            self._publish(self._latest_raw)

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        async with DeviceInfoService(self._rsd) as info:
            self._apply_display(select_display(await info.get_display_info(), None))
        if self._display_size:
            self._engine.display.emit(*self._display_size)
        await self._start_video()
        self._tasks = [
            asyncio.create_task(self._decoder_refresh_loop()),
            asyncio.create_task(self._display_monitor_loop()),
        ]

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self._stop_hid(), 2)
        with contextlib.suppress(Exception):
            async with self._video_lock:
                await self._stop_video()
        # Frees the phone's camera and microphone and clears its "being viewed" indicator.
        with contextlib.suppress(Exception):
            await asyncio.wait_for(DisplayService.stop_all_streams(self._rsd), 4)

    async def touch(self, phase: str, u: float, v: float) -> None:
        await self._ensure_hid()
        state = TOUCHSCREEN_STATE_RELEASE if phase == "up" else TOUCHSCREEN_STATE_CONTACT
        await self._uhs.send_touchscreen(
            state, int(u * 65535), int(v * 65535), service_id=self._touch_service_id
        )

    async def keys(self, usages: frozenset[int]) -> None:
        """The keyboard has a connection of its own: the phone drops the keyboard when that closes."""
        if self._keyboard is None:
            if not usages:
                return  # a release with nothing attached
            await self._ensure_hid()
            keyboard = UniversalHIDServiceService(self._rsd)
            await keyboard.connect()
            self._keyboard = keyboard
            self._keyboard_id = await keyboard.create_keyboard_service()
        await self._keyboard.send_keyboard(self._keyboard_id, usages)
        self._keys_down, self._last_key = bool(usages), time.monotonic()

    async def release_keyboard(self) -> None:
        keyboard, self._keyboard, self._keys_down = self._keyboard, None, False
        if keyboard is not None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(keyboard.close(), 2)

    async def idle(self) -> None:
        """Called about twice a second: give the phone its own keyboard back once typing has stopped."""
        if self._keyboard and not self._keys_down and time.monotonic() - self._last_key > KEYBOARD_IDLE_SECONDS:
            await self.release_keyboard()

    async def _stop_hid(self) -> None:
        await self.release_keyboard()
        await super()._stop_hid()

    async def button(self, name: str) -> None:
        page, code = BUTTONS[name]
        await self._send_hid_button(page, code, down=True)
        await asyncio.sleep(0.05)
        await self._send_hid_button(page, code, down=False)

    async def reset_input(self) -> None:
        await self._stop_hid()


class ScreenshotSession(VideoSession):
    """Before iOS 27 the phone never sends video, so poll screenshots and use the simpler touch service."""

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._dvt = DvtProvider(self._rsd)
        await self._dvt.__aenter__()
        self._shot = Screenshot(self._dvt)
        await self._shot.__aenter__()
        self._tasks = [asyncio.create_task(self._poll())]

    async def _poll(self) -> None:
        while True:
            png = await self._shot.get_screenshot()
            img = await asyncio.to_thread(QImage.fromData, png)
            if not img.isNull():
                w, h = self._engine.target_for(img.width(), img.height())
                small = img.scaled(
                    w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                self._engine.publish(small, 0, lambda img=img: img)
            await asyncio.sleep(0.01)

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        for svc in (self._shot, self._dvt):
            with contextlib.suppress(Exception):
                await asyncio.wait_for(svc.__aexit__(None, None, None), 2)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self._stop_hid(), 2)

    async def touch(self, phase: str, u: float, v: float) -> None:
        await self._ensure_indigo()
        event = {"down": DIGITIZER_EVENT_START, "move": DIGITIZER_EVENT_POSITION, "up": DIGITIZER_EVENT_END}[phase]
        await self._indigo.send_digitizer(u, v, event)


class Engine(QObject):
    frame_ready = Signal()
    status = Signal(str)  # empty string = streaming
    device = Signal(str, str, str)  # product type, name, transport
    notice = Signal(str)
    display = Signal(int, int)  # the phone's own screen, in pixels
    host_found = Signal(str)
    sharing = Signal()  # the phone's screen is now being shown

    def __init__(self) -> None:
        super().__init__()
        self.mode = "auto"
        self.host = ""  # the iPhone's IP, for networks where automatic discovery is blocked
        self.target = (0, 0)  # wanted on-screen size in physical pixels, portrait
        self._lock = threading.Lock()
        self._frame: tuple[QImage, int] | None = None
        self.full_frame = None  # callable returning the latest full-resolution picture
        self._pending = False
        self._queue: deque = deque()
        self._loop: asyncio.AbstractEventLoop | None = None
        self.last_frame = 0.0
        self._next_scan = 0.0
        self._paused = False
        self._thread = threading.Thread(target=self._run, name="iphone-engine", daemon=True)

    # ----- called from the window's thread
    def start(self) -> None:
        self._thread.start()

    def shutdown(self) -> None:
        if self._loop and self._thread.is_alive():
            self._loop.call_soon_threadsafe(self._quit.set)
            self._loop.call_soon_threadsafe(self._restart.set)
            self._thread.join(timeout=12)

    def pause(self) -> None:
        """Disconnect and stay disconnected until resume()."""
        self._set_paused(True)

    def resume(self) -> None:
        self._set_paused(False)

    def _set_paused(self, paused: bool) -> None:
        # Both changes happen together on the engine's thread; otherwise it could connect twice in a row.
        def change() -> None:
            self._paused = paused
            self._restart.set()

        if self._loop:
            self._loop.call_soon_threadsafe(change)
        else:
            self._paused = paused

    def _wake_up(self) -> None:
        if self._loop:
            self._loop.call_soon_threadsafe(self._restart.set)

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self._wake_up()

    def set_host(self, host: str) -> None:
        self.host = host
        self.set_mode(self.mode)

    def send(self, *event) -> None:
        if self._loop:
            self._loop.call_soon_threadsafe(self._enqueue, event)

    def take_frame(self) -> tuple[QImage, int] | None:
        with self._lock:
            self._pending = False
            return self._frame

    # ----- engine thread
    def _enqueue(self, event: tuple) -> None:
        # Only the newest position of a drag matters.
        if event[:2] == ("touch", "move") and self._queue and self._queue[-1][:2] == ("touch", "move"):
            self._queue[-1] = event
        else:
            self._queue.append(event)
        self._wake.set()

    def target_for(self, w: int, h: int) -> tuple[int, int]:
        """Size to draw a w x h picture at: shrinking happens off the UI thread, straight to screen size."""
        tw, th = self.target
        if not tw or not th:
            return w, h
        return (th, tw) if w > h else (tw, th)

    def publish(self, img: QImage, rotation: int, full) -> None:
        """Hand a picture to the window. ``full`` makes the full-resolution version, for saving."""
        self.full_frame = full
        self.last_frame = time.monotonic()
        with self._lock:
            self._frame = (img, rotation)
            notify, self._pending = not self._pending, True
        if notify:
            self.frame_ready.emit()

    def _run(self) -> None:
        asyncio.run(self._main())

    async def _main(self) -> None:
        self._quit, self._restart, self._wake = asyncio.Event(), asyncio.Event(), asyncio.Event()
        self._loop = asyncio.get_running_loop()
        while not self._quit.is_set():
            self._restart.clear()
            if self._paused:
                self.status.emit("العرض متوقف")
                await self._restart.wait()
                continue
            try:
                await self._session()
            except Exception as e:
                # Known situations need one line, not a traceback every few seconds.
                log.warning("session ended: %s", describe(e).replace("\n", " "), exc_info=not isinstance(e, UserError))
                self.status.emit(describe(e))
            if not self._quit.is_set():
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self._restart.wait(), 3)

    async def _connect(self):
        """Returns (lockdown, transport), or (None, "") if no phone is around."""
        devices = []
        usb_error = None
        try:
            devices = await usbmux.list_devices()
        except ex.MuxException as e:
            usb_error = e
        kinds = {"auto": ("USB", "Network"), "usb": ("USB",), "wifi": ("Network",)}[self.mode]
        for kind in kinds:
            for d in devices:
                if d.connection_type == kind:
                    if kind == "USB":
                        self.status.emit("بوصّل…\nلو ظهر سؤال على الآيفون\nاضغط Trust")
                    lockdown = await create_using_usbmux(serial=d.serial, connection_type=kind, pair_timeout=60)
                    return lockdown, "USB" if kind == "USB" else "Wi-Fi"
        if self.mode != "usb" and self.host:
            try:
                return await asyncio.wait_for(create_using_mobdev2(self.host), 12), "Wi-Fi"
            except (ex.PyMobileDevice3Exception, OSError, asyncio.TimeoutError) as e:
                log.info("no Wi-Fi connection to the saved address: %s", type(e).__name__)
        if self.mode != "usb":
            with contextlib.suppress(ex.NoDeviceConnectedError, ex.DeviceNotFoundError):
                return await create_using_mobdev2(timeout=3), "Wi-Fi"
            if lockdown := await self._scan():
                return lockdown, "Wi-Fi"
            if self.host:
                raise UserError(await self._explain_host())
        if usb_error and self.mode == "usb":
            raise usb_error
        return None, ""

    async def _scan(self):
        """Bonjour is often blocked, and routers hand out new addresses: look for the paired phone directly."""
        if time.monotonic() < self._next_scan:
            return None
        self._next_scan = time.monotonic() + 30
        for host in await net.find_phones():
            try:
                # Only a phone already paired with this PC accepts this.
                lockdown = await asyncio.wait_for(create_using_mobdev2(host), 8)
            except (ex.PyMobileDevice3Exception, OSError, asyncio.TimeoutError):
                continue
            self.host = host
            self.host_found.emit(host)
            return lockdown
        return None

    async def _explain_host(self) -> str:
        """Tell a wrong address or sleeping phone apart from one that still needs the cable."""
        if not await net.is_open(self.host, timeout=3):
            return f"مفيش رد من\n{self.host}\n\nافتح قفل الآيفون\nواتأكد من العنوان"
        return "لقيت الآيفون على الـWi-Fi\nبس لسه مش مقترن\n\nوصّله بكابل USB\nمرة واحدة واضغط Trust"

    async def _session(self) -> None:
        self.status.emit(SEARCHING[self.mode])
        lockdown, transport = await self._connect()
        if lockdown is None:
            return
        try:
            version = Version(lockdown.product_version)
            values = lockdown.all_values
            self.device.emit(lockdown.product_type or "", values.get("DeviceName", "iPhone"), transport)
            if version < Version("17.4"):
                raise UserError(f"محتاج iOS 17.4 أو أحدث\nالموجود: {version}")
            if not await lockdown.get_developer_mode_status():
                with contextlib.suppress(Exception):
                    await AmfiService(lockdown).reveal_developer_mode_option_in_ui()
                raise UserError(DEV_MODE_HELP)
            if version >= CRYPTEX_IMAGE_MIN_VERSION:
                from pymobiledevice3.services.cryptexd import fetch_cryptex_ddi

                self.status.emit("بجهّز ملفات أبل للمطورين\n(تنزيل أول مرة فقط)")
                await asyncio.to_thread(fetch_cryptex_ddi)
            proxy = await CoreDeviceTunnelProxy.create(lockdown)
        except BaseException:
            await lockdown.close()
            raise

        async def provider() -> TunnelProvider:
            return TunnelProvider(proxy, lockdown)

        self.status.emit("بفتح الاتصال…")
        tunnel = UserspaceRsdTunnel(provider_factory=provider)
        rsd = await tunnel.aopen()
        try:
            with contextlib.suppress(ex.AlreadyMountedError):
                await auto_mount(rsd)
            live = version >= VIDEO_STREAM_MIN_VERSION
            session = (VideoSession if live else ScreenshotSession)(rsd, self, transport == "Wi-Fi")
            self.status.emit("بشغّل الشاشة…")
            try:
                await session.start()
                self.status.emit("")
                if not self._restart.is_set():
                    self.sharing.emit()
                if not live:
                    self.notice.emit(f"iOS {version}: العرض بلقطات متتالية (أبطأ). البث السلس محتاج iOS 27")
                await self._pump(tunnel, rsd, session, transport)
            finally:
                await session.stop()
        finally:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(tunnel.aclose(), 5)

    async def _pump(self, tunnel, rsd, session, transport: str) -> None:
        """Deliver input until the phone goes away, the mode changes, or the app closes."""
        self._queue.clear()
        udid = rsd.udid
        self.last_frame = time.monotonic()
        warned = False
        while not self._restart.is_set():
            if tunnel.rsd is None:
                raise UserError("الآيفون اتفصل")
            for t in session._tasks:
                if t.done() and not t.cancelled() and t.exception():
                    raise t.exception()
            stalled = time.monotonic() - self.last_frame > 4
            if stalled and not warned:
                slow = "الـWi-Fi بطيء (جرّب شبكة 5GHz)" if transport == "Wi-Fi" else "البث وقف"
                self.notice.emit(f"الصورة واقفة: {slow}\nأو الآيفون مقفول")
            warned = stalled
            self._wake.clear()
            while self._queue:
                kind, *args = self._queue.popleft()
                try:
                    if kind == "touch":
                        await session.touch(*args)
                    elif kind == "keys":
                        await session.keys(*args)
                    elif kind == "button":
                        await session.button(*args)
                    elif kind == "paste":
                        async with PasteboardService(rsd) as pb:
                            await pb.set_text(*args)
                    elif kind == "setup-wifi":
                        await self._setup_wifi(udid, transport)
                except Exception:
                    log.warning("input %s failed", kind, exc_info=True)
                    self.notice.emit("الأمر ماوصلش للآيفون")
                    with contextlib.suppress(Exception):
                        await session.reset_input()
            await session.idle()
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._wake.wait(), 0.5)

    async def _setup_wifi(self, udid: str, transport: str) -> None:
        if transport != "USB":
            self.notice.emit("الـWi-Fi شغّال فعلًا")
            return
        async with await create_using_usbmux(serial=udid, connection_type="USB") as lockdown:
            await lockdown.set_enable_wifi_connections(True)
            # Also store the newer pairing record; harmless if the phone already has it.
            with contextlib.suppress(Exception):
                service = await RemotePairingLockdownService.create(lockdown)
                try:
                    await service.connect(autopair=True)
                finally:
                    await service.close()
        self.notice.emit("تم. افصل الكابل وهيكمّل على الـWi-Fi")
