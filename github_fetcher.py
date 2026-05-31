from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from config import Settings, SiteTarget


async def load_url_targets(settings: Settings) -> list[SiteTarget]:
    if settings.github_urls_raw_url:
        logging.info("Chargement des URLs depuis GitHub RAW: %s", settings.github_urls_raw_url)
        raw_data = await _fetch_github_raw_json(settings.github_urls_raw_url)
    else:
        logging.info("Chargement des URLs depuis le fichier local: %s", settings.local_urls_file)
        raw_data = _read_local_json(settings.local_urls_file)

    targets = _parse_targets(raw_data)
    logging.info("%s URL(s) chargee(s), dont %s active(s).", len(targets), sum(t.enabled for t in targets))
    return targets


async def _fetch_github_raw_json(raw_url: str) -> Any:
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(20.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": "playwright-monitor/1.0"},
    ) as client:
        response = await client.get(raw_url)
        response.raise_for_status()
        return response.json()


def _read_local_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Fichier d'URLs introuvable: {path}")
    with path.open("r", encoding="utf-8") as file_obj:
        return json.load(file_obj)


def _parse_targets(raw_data: Any) -> list[SiteTarget]:
    if not isinstance(raw_data, list):
        raise ValueError("La source d'URLs doit contenir une liste JSON.")

    targets: list[SiteTarget] = []
    for index, item in enumerate(raw_data, start=1):
        if not isinstance(item, dict):
            logging.warning("Entree URL ignoree a l'index %s: objet JSON attendu.", index)
            continue

        url = str(item.get("url", "")).strip()
        if not _is_http_url(url):
            logging.warning("URL ignoree a l'index %s: %r", index, url)
            continue

        name = str(item.get("name") or _name_from_url(url)).strip()
        enabled = bool(item.get("enabled", True))
        targets.append(SiteTarget(name=name, url=url, enabled=enabled))

    if not targets:
        raise ValueError("Aucune URL valide trouvee dans la source configuree.")

    return targets


def _is_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _name_from_url(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc or "site"
