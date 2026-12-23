<p align="center"><img src="assets/stay-here.png" width="112" alt="Stay Here"></p>

# Stay Here

Your iPhone on your Windows desktop at its **true physical size**, controlled with mouse and keyboard over USB or Wi-Fi. No jailbreak, and no app to install on the phone.

**[Download the latest release](https://github.com/abanoubnasser1/stay-here/releases/latest)** · [Website](https://abanoubnasser.com/stay-here)

The program's interface is in Arabic, so this guide gives each menu item in Arabic with its meaning.

## Requirements

| | |
|---|---|
| PC | Windows 10 or 11, 64-bit, with [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k) installed |
| iOS 27 or newer | Live video and full control |
| iOS 17.4 to 26 | A series of screenshots (slower), and the keyboard may not work. Not yet tried on a real device |
| Older than 17.4, or Android | Not supported |

Real sizes are built in from the iPhone XS to the iPhone 17 family and iPhone Air. Any other model gets an approximate size worked out from its screen. The program has been tried on an iPhone 13 Pro with iOS 27.2.1.

## Installation

Download `Stay-Here-Setup` from the [releases page](https://github.com/abanoubnasser1/stay-here/releases/latest) and run it. It needs neither Python nor administrator rights. The file isn't code-signed, so Windows may show a SmartScreen warning.

To run from source instead, install [Python 3.12](https://www.python.org/downloads/), download this repository and double-click `Stay Here.bat`.

### First time (USB cable, once)

1. Open **Apple Devices** on the PC.
2. Connect the iPhone, unlock it and tap **Trust**.
3. On the iPhone, open `Settings > Privacy & Security > Developer Mode` and turn it on. After the restart, tap **Turn On**.
4. The screen appears by itself. The first time, Apple's developer files are downloaded, so you need an internet connection.

### Wi-Fi

While the screen is showing over the cable, right-click the phone's frame, then choose **الاتصال** (Connection) and **تجهيز الـWi-Fi** (Set up Wi-Fi). Unplug the cable and keep both devices on the same network. The program finds the iPhone even if the router gives it a new address.

### Can I turn Developer Mode off?

No. It has to stay on for as long as you use the program, because Apple's screen and touch services don't work without it. It lowers the phone's protection a little, so turn it off if you won't be using the program for a while.

## Controls

| On the PC | On the iPhone |
|---|---|
| Click / drag | Tap / drag |
| Mouse wheel | Scroll |
| Right-click on the screen | Home screen |
| Wheel click | Lock / wake the screen |
| The side buttons drawn on the phone | Volume and lock |
| Keyboard | Typing. Set Windows and the iPhone to the same language; Arabic letters come out as printed on a Windows keyboard |
| Ctrl+V | Paste text from the PC |
| Drag the phone's frame | Move the window |
| Ctrl + wheel | Zoom in / out |
| Right-click on the frame | Menu, including **إيقاف العرض** (Stop showing) |

## Not connecting?

Click **مش بيوصل؟ افحص** (Not connecting? Check) on the screen, or choose **فحص وحل مشاكل الاتصال** (Check and fix connection problems) from the menu. It checks Apple's service, the cable, Trust, the iOS version, Developer Mode and Wi-Fi, and tells you exactly what to do.

- **The picture stutters on Wi-Fi:** use a 5 GHz network and move closer to the router, or go back to the cable.
- **The screen stopped:** the iPhone's camera or microphone is in use, or the phone is locked.
- **The size is off:** in the menu, open **الحجم** (Size) and choose **ضبط المقاس بكارت بنك** (Calibrate with a bank card).
- **Technical details:** see `stay_here.log` in `%LOCALAPPDATA%\Stay Here Data`, or next to the code when running from source. Screenshots are saved in `Pictures\Stay Here`, or in `screenshots` when running from source.

Sound stays on the iPhone, and protected content such as Netflix may appear black.

## Coming soon

These are in the program but still have to be confirmed on a real iPhone:

- **The iPhone's own keyboard.** iOS hides it while the PC's keyboard is attached. The PC's keyboard detaches after 4 seconds without typing, which should bring it back. If it stays hidden, close Stay Here.
- **Arabic letters in Windows order.** Since 0.1.3 the د key should type د, and the same for the other letters that Apple keeps on different keys. If you chose the **Arabic PC** layout on the iPhone before, switch off **حروف عربي بترتيب ويندوز** (Arabic letters in Windows order) in the menu.
- **A notification on the iPhone with a stop button.** You can try it now: right-click the frame, choose **إشعار على الآيفون بزرار إيقاف** (Notification on the iPhone with a stop button) and follow the steps. It's off by default and needs the free [ntfy](https://ntfy.sh) app. The PC side is tested; the button on the iPhone isn't yet.

## Privacy

The picture and your touches travel directly between the iPhone and the PC, and the program has no server. It goes online to download the developer files (from GitHub) and have them signed for your device by Apple's servers. If the usual search for the iPhone fails, the program looks for Apple devices on your local network only.

If you turn on the iPhone notification, a short "your screen is being shown" message and the stop command pass through ntfy.sh. Nothing from your screen is sent.

## Development

```
python -m stay_here --demo       # simulated phone
python tests/test_window.py      # also: test_video, test_doctor, test_refresh, test_keyboard, test_arabic, test_notify, test_engine_idle
python tests/probe_live.py 20    # measure a real iPhone's stream

pip install -r requirements-build.txt
python build.py                  # standalone version in dist/
iscc /DAppVersion=0.1.3 installer.iss   # installer, needs Inno Setup 6
```

## License

[GPL-3.0](LICENSE). Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [Qt for Python](https://doc.qt.io/qtforpython-6/) and [PyAV](https://github.com/PyAV-Org/PyAV). Not affiliated with Apple; iPhone is a trademark of Apple Inc.
