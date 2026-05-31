from __future__ import annotations

import asyncio
import random

from config import ProxyMode


USER_AGENTS: list[str] = [
    # Chrome Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    # Chrome Linux
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    # Safari macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    # Firefox Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) "
    "Gecko/20100101 Firefox/126.0",
    # Edge Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
]


VIEWPORTS: list[dict[str, int]] = [
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
    {"width": 1600, "height": 900},
    {"width": 1920, "height": 1080},
    {"width": 1280, "height": 800},
    {"width": 390, "height": 844},
    {"width": 412, "height": 915},
    {"width": 768, "height": 1024},
]


class UserAgentRotator:
    def __init__(self, mode: ProxyMode = "round_robin") -> None:
        self._mode = mode
        self._index = 0
        self._lock = asyncio.Lock()

    async def next(self) -> str:
        async with self._lock:
            if self._mode == "random":
                return random.choice(USER_AGENTS)

            user_agent = USER_AGENTS[self._index % len(USER_AGENTS)]
            self._index += 1
            return user_agent


def random_viewport() -> dict[str, int]:
    return dict(random.choice(VIEWPORTS))


def format_viewport(viewport: dict[str, int]) -> str:
    return f"{viewport['width']}x{viewport['height']}"
