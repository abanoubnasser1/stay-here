"""Find a known iPhone on the local network when Bonjour is blocked or the router changed its address."""

import asyncio
import contextlib
import ipaddress
import os
import socket

LOCKDOWN_PORT = 62078  # open on every iPhone and iPad that is awake on Wi-Fi


async def is_open(host: str, port: int = LOCKDOWN_PORT, timeout: float = 1.5) -> bool:
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    with contextlib.suppress(Exception):
        await writer.wait_closed()
    return True


def local_ip() -> str | None:
    """This PC's address on its main network. Connecting a UDP socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


def neighbours(ip: str | None) -> list[str]:
    """The /24 around ``ip``; only ever a private home or office network. STAY_HERE_NO_SCAN=1 turns it off."""
    if os.environ.get("STAY_HERE_NO_SCAN") or not ip or not ipaddress.ip_address(ip).is_private or ip.startswith(("127.", "169.254.")):
        return []
    net = ipaddress.ip_network(f"{ip}/24", strict=False)
    return [str(h) for h in net.hosts() if str(h) != ip]


async def find_phones() -> list[str]:
    limit = asyncio.Semaphore(64)

    async def probe(host: str) -> str | None:
        async with limit:
            return host if await is_open(host) else None

    return [h for h in await asyncio.gather(*map(probe, neighbours(local_ip()))) if h]
