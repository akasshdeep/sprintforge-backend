from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from .config import Settings
from .database import Database
from .router import Router
from .server import serve
from .services import SprintForgeService


def build_router(settings: Settings) -> Router:
    database = Database(settings.database_path)
    database.initialize()
    return Router(SprintForgeService(database, settings))


def parse_args() -> argparse.Namespace:
    defaults = Settings.from_env()
    parser = argparse.ArgumentParser(description="Run the SprintForge REST API")
    parser.add_argument("--host", default=defaults.host)
    parser.add_argument("--port", type=int, default=defaults.port)
    parser.add_argument("--db", type=Path, default=defaults.database_path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = replace(Settings.from_env(), host=args.host, port=args.port, database_path=args.db)
    router = build_router(settings)
    serve(router, settings.host, settings.port, settings.max_body_bytes)


if __name__ == "__main__":
    main()

