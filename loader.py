from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from config import Settings, SiteTarget
from logger_utils import LoadResult, ResultWriter, sanitize_filename, utc_timestamp
from proxy_manager import ProxyManager
from user_agents import UserAgentRotator, format_viewport, random_viewport


@dataclass(frozen=True)
class MonitoringSummary:
    total_sites: int
    success_count: int
    error_count: int
    invalid_proxy_count: int
    csv_path: Path


async def run_monitoring(
    settings: Settings,
    targets: list[SiteTarget],
    proxy_manager: ProxyManager,
    user_agents: UserAgentRotator,
    result_writer: ResultWriter,
) -> MonitoringSummary:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright n'est pas installe. Lancez: pip install -r requirements.txt"
        ) from exc

    semaphore = asyncio.Semaphore(settings.max_concurrency)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=settings.headless,
            args=["--disable-dev-shm-usage"],
        )
        try:
            tasks: list[asyncio.Task[LoadResult]] = []
            for index, target in enumerate(targets):
                tasks.append(
                    asyncio.create_task(
                        _run_one_site(
                            browser=browser,
                            settings=settings,
                            target=target,
                            proxy_manager=proxy_manager,
                            user_agents=user_agents,
                            result_writer=result_writer,
                            semaphore=semaphore,
                        )
                    )
                )

                if settings.request_delay_seconds > 0 and index < len(targets) - 1:
                    await asyncio.sleep(settings.request_delay_seconds)

            results = await asyncio.gather(*tasks)
        finally:
            await browser.close()

    success_count = sum(1 for result in results if result.success)
    return MonitoringSummary(
        total_sites=len(targets),
        success_count=success_count,
        error_count=len(targets) - success_count,
        invalid_proxy_count=proxy_manager.invalid_count,
        csv_path=result_writer.csv_path,
    )


async def _run_one_site(
    browser: Any,
    settings: Settings,
    target: SiteTarget,
    proxy_manager: ProxyManager,
    user_agents: UserAgentRotator,
    result_writer: ResultWriter,
    semaphore: asyncio.Semaphore,
) -> LoadResult:
    async with semaphore:
        logging.info("Chargement de %s (%s)", target.name, target.url)

        user_agent = await user_agents.next()
        viewport = random_viewport()
        viewport_label = format_viewport(viewport)

        proxy, outgoing_ip = await proxy_manager.get_working_proxy()
        if proxy_manager.has_proxies and proxy is None:
            result = _build_result(
                target=target,
                user_agent=user_agent,
                viewport=viewport_label,
                proxy="",
                outgoing_ip="",
                final_url="",
                success=False,
                status=None,
                title="",
                load_time_ms=0,
                error="Aucun proxy valide disponible.",
            )
            await result_writer.append(result)
            return result

        proxy_label = proxy.raw if proxy else ""
        context_kwargs: dict[str, Any] = {
            "user_agent": user_agent,
            "viewport": viewport,
            "locale": settings.locale,
            "timezone_id": settings.timezone,
        }
        if proxy:
            context_kwargs["proxy"] = proxy.to_playwright()

        context = None
        start_time = time.perf_counter()
        try:
            context = await browser.new_context(**context_kwargs)
            page = await context.new_page()

            response = await page.goto(
                target.url,
                wait_until=settings.wait_until,
                timeout=settings.page_timeout_ms,
            )
            load_time_ms = int((time.perf_counter() - start_time) * 1000)
            status = response.status if response else None
            final_url = page.url
            title = await _safe_page_title(page)

            success, error = _status_to_success(status)
            if settings.take_screenshots:
                try:
                    await _take_screenshot(page, settings.logs_dir, target.name)
                except Exception as exc:
                    logging.warning("Impossible de capturer %s: %s", target.url, exc)
                    screenshot_error = f"Screenshot failed: {exc}"
                    error = f"{error}; {screenshot_error}" if error else screenshot_error

            result = _build_result(
                target=target,
                user_agent=user_agent,
                viewport=viewport_label,
                proxy=proxy_label,
                outgoing_ip=outgoing_ip or "",
                final_url=final_url,
                success=success,
                status=status,
                title=title,
                load_time_ms=load_time_ms,
                error=error,
            )
        except Exception as exc:
            load_time_ms = int((time.perf_counter() - start_time) * 1000)
            logging.warning("Erreur pendant le chargement de %s: %s", target.url, exc)
            result = _build_result(
                target=target,
                user_agent=user_agent,
                viewport=viewport_label,
                proxy=proxy_label,
                outgoing_ip=outgoing_ip or "",
                final_url="",
                success=False,
                status=None,
                title="",
                load_time_ms=load_time_ms,
                error=str(exc),
            )
        finally:
            if context is not None:
                try:
                    await context.close()
                except Exception as exc:
                    logging.warning("Impossible de fermer le contexte de %s: %s", target.url, exc)

        await result_writer.append(result)
        return result


def _status_to_success(status: int | None) -> tuple[bool, str]:
    if status is None:
        return True, ""
    if 200 <= status < 400:
        return True, ""
    return False, f"HTTP status {status}"


async def _safe_page_title(page: Any) -> str:
    try:
        return await page.title()
    except Exception as exc:
        logging.warning("Impossible de lire le titre de la page: %s", exc)
        return ""


async def _take_screenshot(page: Any, logs_dir: Path, site_name: str) -> Path:
    screenshots_dir = logs_dir / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    file_name = f"{stamp}_{sanitize_filename(site_name)}.png"
    path = screenshots_dir / file_name
    await page.screenshot(path=str(path), full_page=True)
    logging.info("Screenshot enregistre: %s", path)
    return path


def _build_result(
    target: SiteTarget,
    user_agent: str,
    viewport: str,
    proxy: str,
    outgoing_ip: str,
    final_url: str,
    success: bool,
    status: int | None,
    title: str,
    load_time_ms: int,
    error: str,
) -> LoadResult:
    return LoadResult(
        timestamp=utc_timestamp(),
        site_name=target.name,
        url=target.url,
        final_url=final_url,
        success=success,
        status=status,
        title=title,
        load_time_ms=load_time_ms,
        proxy=proxy,
        outgoing_ip=outgoing_ip,
        user_agent=user_agent,
        viewport=viewport,
        error=error,
    )
