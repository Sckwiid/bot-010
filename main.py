from __future__ import annotations

import argparse
import asyncio
import logging
from typing import Sequence

from config import ConfigError, Settings, load_settings
from github_fetcher import load_url_targets
from loader import run_monitoring
from logger_utils import ResultWriter, setup_logging
from proxy_manager import ProxyManager, load_proxies
from user_agents import UserAgentRotator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Charge et monitore une liste de sites avec Playwright."
    )
    parser.add_argument(
        "--urls",
        dest="local_urls_file",
        help="Chemin du fichier local urls.json a utiliser.",
    )
    parser.add_argument(
        "--proxies",
        dest="proxies_file",
        help="Chemin du fichier proxies.txt a utiliser.",
    )
    parser.add_argument(
        "--concurrency",
        dest="max_concurrency",
        type=int,
        help="Nombre maximum de chargements simultanes.",
    )
    parser.add_argument(
        "--screenshots",
        dest="take_screenshots",
        action="store_true",
        help="Active la capture d'ecran pour chaque site charge.",
    )
    parser.add_argument(
        "--proxy-mode",
        dest="proxy_mode",
        choices=("round_robin", "random"),
        help="Mode de rotation des proxies.",
    )
    return parser


async def async_main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        settings: Settings = load_settings(args)
    except ConfigError as exc:
        print(f"Erreur de configuration: {exc}")
        return 2

    log_file = setup_logging(settings.logs_dir)
    logging.info("Demarrage du monitoring. Log applicatif: %s", log_file)

    try:
        all_targets = await load_url_targets(settings)
    except Exception as exc:
        logging.exception("Impossible de charger la liste des URLs.")
        print(f"Impossible de charger la liste des URLs: {exc}")
        return 1

    targets = [target for target in all_targets if target.enabled]
    if not targets:
        logging.warning("Aucune URL active trouvee.")
        print("Aucune URL active trouvee dans la source configuree.")
        return 1

    proxies = load_proxies(settings)
    proxy_manager = ProxyManager(proxies=proxies, mode=settings.proxy_mode)
    user_agents = UserAgentRotator(mode=settings.proxy_mode)
    result_writer = ResultWriter(settings.logs_dir)

    try:
        summary = await run_monitoring(
            settings=settings,
            targets=targets,
            proxy_manager=proxy_manager,
            user_agents=user_agents,
            result_writer=result_writer,
        )
    except RuntimeError as exc:
        logging.exception("Erreur fatale pendant l'execution.")
        print(str(exc))
        return 1
    except Exception as exc:
        logging.exception("Erreur fatale pendant l'execution.")
        print(f"Erreur fatale pendant l'execution: {exc}")
        return 1
    finally:
        result_writer.write_json()

    print("")
    print("Resume final")
    print(f"- Sites traites: {summary.total_sites}")
    print(f"- Succes: {summary.success_count}")
    print(f"- Erreurs: {summary.error_count}")
    print(f"- Proxies invalides: {summary.invalid_proxy_count}")
    print(f"- CSV: {result_writer.csv_path}")
    print(f"- JSON: {result_writer.json_path}")

    return 0 if summary.error_count == 0 else 1


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    raise SystemExit(main())
