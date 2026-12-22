"""Optional: tell the iPhone that its screen is being shown, with a button that stops it.

iOS takes no notifications from a PC, so this goes through the free ntfy app (https://ntfy.sh). Two channels
with random names are used: one carries the notice to the phone, the other brings "stop" back. Nothing about
the phone or its screen is sent.
"""

import json
import logging
import secrets
import threading
import time
import urllib.request

from PySide6.QtCore import QObject, Signal

log = logging.getLogger("stay_here")

SERVER = "https://ntfy.sh"
QUIET_SECONDS = 600  # a dropped connection that comes back soon is not announced again


def new_channel() -> str:
    return "stay-here-" + secrets.token_hex(10)


class Notifier(QObject):
    stop_requested = Signal()
    failed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.channel = self.stop_channel = ""
        self._run: threading.Event | None = None  # set = that listener must end
        self._announced = 0.0

    def start(self, channel: str, stop_channel: str) -> None:
        """The screen is being shown: say so, and wait for "stop"."""
        if self._run and time.monotonic() - self._announced < QUIET_SECONDS:
            return
        self.stop()
        self.channel, self.stop_channel = channel, stop_channel
        self._announced = time.monotonic()
        self._run = threading.Event()
        threading.Thread(target=self._work, args=(self._run,), name="notifier", daemon=True).start()

    def stop(self) -> None:
        if self._run:
            self._run.set()
        self._run = None

    def _announce(self) -> int:
        """Returns the server's own time, so that only later "stop" presses count."""
        body = {
            "topic": self.channel,
            "title": "Stay Here",
            "message": "شاشة الآيفون معروضة دلوقتي على الكمبيوتر",
            "actions": [
                {
                    "action": "http",
                    "label": "إيقاف العرض",
                    "url": f"{SERVER}/{self.stop_channel}",
                    "method": "POST",
                    "body": "stop",
                    "clear": True,
                }
            ],
        }
        req = urllib.request.Request(SERVER, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return int(json.load(r)["time"])

    def _work(self, ended: threading.Event) -> None:
        since = None
        complained = False
        while not ended.is_set():
            try:
                if since is None:
                    since = self._announce()
                # The server sends a sign of life every 45 s or so; silence for longer means a dead connection.
                url = f"{SERVER}/{self.stop_channel}/json?since={since}"
                with urllib.request.urlopen(url, timeout=100) as stream:
                    for line in stream:
                        if ended.is_set():
                            return
                        event = json.loads(line)
                        if event.get("event") == "message" and event.get("message") == "stop":
                            self.stop_requested.emit()
                            return
            except Exception as e:
                log.warning("notification service: %s", type(e).__name__)
                if since is None and not complained and not ended.is_set():
                    complained = True
                    self.failed.emit()
            ended.wait(10)
