from __future__ import annotations

import asyncio
import logging
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx

from config import ProxyMode, Settings


IPIFY_URL = "https://api.ipify.org?format=json"
SUPPORTED_PROXY_SCHEMES = {"http", "socks5"}


@dataclass(frozen=True)
class ProxyConfig:
    raw: str
    server: str
    username: str | None = None
    password: str | None = None

    def to_playwright(self) -> dict[str, str]:
        payload = {"server": self.server}
        if self.username:
            payload["username"] = self.username
        if self.password:
            payload["password"] = self.password
        return payload


class ProxyManager:
    def __init__(self, proxies: list[ProxyConfig], mode: ProxyMode = "round_robin") -> None:
        self._proxies = proxies
        self._mode = mode
        self._index = 0
        self._invalid: set[str] = set()
        self._lock = asyncio.Lock()
        self._direct_ip: str | None = None

    @property
    def has_proxies(self) -> bool:
        return bool(self._proxies)

    @property
    def invalid_count(self) -> int:
        return len(self._invalid)

    @property
    def invalid_proxies(self) -> list[str]:
        return sorted(self._invalid)

    async def get_working_proxy(self) -> tuple[ProxyConfig | None, str | None]:
        if not self._proxies:
            return None, await self.get_direct_outgoing_ip()

        for _ in range(len(self._proxies)):
            proxy = await self._next_candidate()
            if proxy is None:
                return None, None

            ok, outgoing_ip, error = await self._test_proxy(proxy)
            if ok:
                return proxy, outgoing_ip

            await self._mark_invalid(proxy.raw)
            logging.warning("Proxy invalide ignore: %s (%s)", proxy.raw, error or "erreur inconnue")

        return None, None

    async def get_direct_outgoing_ip(self) -> str | None:
        if self._direct_ip is not None:
            return self._direct_ip

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                response = await client.get(IPIFY_URL)
                response.raise_for_status()
                self._direct_ip = str(response.json().get("ip") or "")
        except Exception as exc:
            logging.warning("Impossible de detecter l'IP de sortie directe: %s", exc)
            self._direct_ip = ""

        return self._direct_ip or None

    async def _next_candidate(self) -> ProxyConfig | None:
        async with self._lock:
            available = [proxy for proxy in self._proxies if proxy.raw not in self._invalid]
            if not available:
                return None

            if self._mode == "random":
                return random.choice(available)

            for _ in range(len(self._proxies)):
                proxy = self._proxies[self._index % len(self._proxies)]
                self._index += 1
                if proxy.raw not in self._invalid:
                    return proxy

            return None

    async def _mark_invalid(self, raw_proxy: str) -> None:
        async with self._lock:
            self._invalid.add(raw_proxy)

    async def _test_proxy(self, proxy: ProxyConfig) -> tuple[bool, str | None, str | None]:
        try:
            async with httpx.AsyncClient(
                proxy=proxy.raw,
                timeout=httpx.Timeout(15.0, connect=8.0),
                follow_redirects=True,
            ) as client:
                response = await client.get(IPIFY_URL)
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
                outgoing_ip = str(payload.get("ip") or "")
                return True, outgoing_ip or None, None
        except Exception as exc:
            return False, None, str(exc)


def load_proxies(settings: Settings) -> list[ProxyConfig]:
    raw_entries: list[str] = []

    if settings.proxies_file.exists():
        raw_entries.extend(_read_proxy_file(settings.proxies_file))
    else:
        logging.info("Aucun fichier proxy trouve a %s.", settings.proxies_file)

    if settings.proxies_inline:
        raw_entries.extend(_split_inline_proxies(settings.proxies_inline))

    proxies: list[ProxyConfig] = []
    seen: set[str] = set()
    for entry in raw_entries:
        if entry in seen:
            continue
        seen.add(entry)

        try:
            proxies.append(parse_proxy(entry))
        except ValueError as exc:
            logging.warning("Proxy ignore: %s (%s)", entry, exc)

    logging.info("%s proxy(s) valide(s) charge(s).", len(proxies))
    return proxies


def parse_proxy(raw_proxy: str) -> ProxyConfig:
    raw_proxy = raw_proxy.strip()
    parsed = urlparse(raw_proxy)

    if parsed.scheme not in SUPPORTED_PROXY_SCHEMES:
        raise ValueError("scheme supporte attendu: http ou socks5")
    if not parsed.hostname or not parsed.port:
        raise ValueError("host et port obligatoires")

    server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
    username = unquote(parsed.username) if parsed.username else None
    password = unquote(parsed.password) if parsed.password else None
    return ProxyConfig(raw=raw_proxy, server=server, username=username, password=password)


def _read_proxy_file(path: Path) -> list[str]:
    proxies: list[str] = []
    with path.open("r", encoding="utf-8") as file_obj:
        for line in file_obj:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            proxies.append(line)
    return proxies


def _split_inline_proxies(raw_value: str) -> list[str]:
    return [
        value.strip()
        for value in re.split(r"[\s,;]+", raw_value)
        if value.strip()
    ]
