from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv


ProxyMode = Literal["round_robin", "random"]
WaitUntil = Literal["domcontentloaded", "networkidle"]


class ConfigError(ValueError):
    """Raised when the runtime configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    github_urls_raw_url: str
    local_urls_file: Path
    proxies_file: Path
    proxies_inline: str
    proxy_mode: ProxyMode
    max_concurrency: int
    request_delay_seconds: float
    page_timeout_ms: int
    wait_until: WaitUntil
    take_screenshots: bool
    headless: bool
    locale: str
    timezone: str
    logs_dir: Path = Path("logs")


@dataclass(frozen=True)
class SiteTarget:
    name: str
    url: str
    enabled: bool = True


def load_settings(args: object | None = None) -> Settings:
    load_dotenv()

    local_urls_file = _arg_or_env(args, "local_urls_file", "LOCAL_URLS_FILE", "urls.json")
    proxies_file = _arg_or_env(args, "proxies_file", "PROXIES_FILE", "proxies.txt")
    proxy_mode = _arg_or_env(args, "proxy_mode", "PROXY_MODE", "round_robin")
    max_concurrency = _arg_or_env(args, "max_concurrency", "MAX_CONCURRENCY", "2")

    screenshots_override = bool(_get_arg(args, "take_screenshots"))
    take_screenshots = screenshots_override or _parse_bool(
        os.getenv("TAKE_SCREENSHOTS", "false")
    )

    settings = Settings(
        github_urls_raw_url=os.getenv("GITHUB_URLS_RAW_URL", "").strip(),
        local_urls_file=Path(str(local_urls_file)),
        proxies_file=Path(str(proxies_file)),
        proxies_inline=os.getenv("PROXIES", "").strip(),
        proxy_mode=_parse_proxy_mode(str(proxy_mode)),
        max_concurrency=_parse_positive_int(max_concurrency, "MAX_CONCURRENCY"),
        request_delay_seconds=_parse_non_negative_float(
            os.getenv("REQUEST_DELAY_SECONDS", "3"), "REQUEST_DELAY_SECONDS"
        ),
        page_timeout_ms=_parse_positive_int(
            os.getenv("PAGE_TIMEOUT_MS", "60000"), "PAGE_TIMEOUT_MS"
        ),
        wait_until=_parse_wait_until(os.getenv("WAIT_UNTIL", "domcontentloaded")),
        take_screenshots=take_screenshots,
        headless=_parse_bool(os.getenv("HEADLESS", "true")),
        locale=os.getenv("LOCALE", "fr-FR").strip() or "fr-FR",
        timezone=os.getenv("TIMEZONE", "Europe/Paris").strip() or "Europe/Paris",
    )
    return settings


def _arg_or_env(args: object | None, arg_name: str, env_name: str, default: str) -> object:
    arg_value = _get_arg(args, arg_name)
    if arg_value is not None:
        return arg_value
    return os.getenv(env_name, default)


def _get_arg(args: object | None, name: str) -> object | None:
    if args is None:
        return None
    value = getattr(args, name, None)
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    raise ConfigError(f"Valeur booleenne invalide: {value!r}")


def _parse_proxy_mode(value: str) -> ProxyMode:
    normalized = value.strip().lower()
    if normalized in {"round_robin", "random"}:
        return normalized  # type: ignore[return-value]
    raise ConfigError("PROXY_MODE doit etre 'round_robin' ou 'random'.")


def _parse_wait_until(value: str) -> WaitUntil:
    normalized = value.strip().lower()
    if normalized in {"domcontentloaded", "networkidle"}:
        return normalized  # type: ignore[return-value]
    raise ConfigError("WAIT_UNTIL doit etre 'domcontentloaded' ou 'networkidle'.")


def _parse_positive_int(value: object, name: str) -> int:
    try:
        parsed = int(str(value).strip())
    except ValueError as exc:
        raise ConfigError(f"{name} doit etre un entier positif.") from exc
    if parsed <= 0:
        raise ConfigError(f"{name} doit etre superieur a 0.")
    return parsed


def _parse_non_negative_float(value: object, name: str) -> float:
    try:
        parsed = float(str(value).strip())
    except ValueError as exc:
        raise ConfigError(f"{name} doit etre un nombre positif ou nul.") from exc
    if parsed < 0:
        raise ConfigError(f"{name} doit etre positif ou nul.")
    return parsed
