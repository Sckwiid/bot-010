from __future__ import annotations

import asyncio
import csv
import json
import logging
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


CSV_COLUMNS = [
    "timestamp",
    "site_name",
    "url",
    "final_url",
    "success",
    "status",
    "title",
    "load_time_ms",
    "proxy",
    "outgoing_ip",
    "user_agent",
    "viewport",
    "error",
]


@dataclass(frozen=True)
class LoadResult:
    timestamp: str
    site_name: str
    url: str
    final_url: str
    success: bool
    status: int | None
    title: str
    load_time_ms: int
    proxy: str
    outgoing_ip: str
    user_agent: str
    viewport: str
    error: str


class ResultWriter:
    def __init__(self, logs_dir: Path) -> None:
        logs_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.csv_path = logs_dir / f"results_{stamp}.csv"
        self.json_path = logs_dir / f"results_{stamp}.json"
        self._rows: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()

        with self.csv_path.open("w", newline="", encoding="utf-8") as file_obj:
            writer = csv.DictWriter(file_obj, fieldnames=CSV_COLUMNS)
            writer.writeheader()

    async def append(self, result: LoadResult) -> None:
        row = asdict(result)
        async with self._lock:
            self._rows.append(row)
            with self.csv_path.open("a", newline="", encoding="utf-8") as file_obj:
                writer = csv.DictWriter(file_obj, fieldnames=CSV_COLUMNS)
                writer.writerow(row)

    def write_json(self) -> None:
        with self.json_path.open("w", encoding="utf-8") as file_obj:
            json.dump(self._rows, file_obj, indent=2, ensure_ascii=False)


def setup_logging(logs_dir: Path) -> Path:
    logs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = logs_dir / f"app_{stamp}.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )
    return log_file


def utc_timestamp() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def sanitize_filename(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    normalized = normalized.strip("._-")
    return normalized[:80] or "site"
