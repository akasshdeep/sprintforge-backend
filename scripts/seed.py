from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from sprintforge.config import Settings  # noqa: E402
from sprintforge.database import Database  # noqa: E402
from sprintforge.services import SprintForgeService  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed SprintForge with demonstration data")
    parser.add_argument("--db", type=Path, default=Path("data/sprintforge.db"))
    args = parser.parse_args()
    settings = Settings(database_path=args.db, token_secret="seed-only-secret")
    database = Database(settings.database_path)
    database.initialize()
    service = SprintForgeService(database, settings)

    try:
        session = service.register(
            {"name": "Demo Owner", "email": "owner@sprintforge.local", "password": "DemoOwner123"}
        )
        owner = session["user"]
    except Exception:
        with database.connection() as connection:
            owner = dict(connection.execute("SELECT * FROM users WHERE email = ?", ("owner@sprintforge.local",)).fetchone())

    with database.connection() as connection:
        existing = connection.execute("SELECT * FROM projects WHERE slug = 'website-launch'").fetchone()
    if existing:
        print(f"Seed data already exists in {settings.database_path}")
        return

    project = service.create_project(
        owner["id"],
        {
            "name": "Website Launch",
            "slug": "website-launch",
            "description": "Coordinate the public launch of a redesigned product website.",
        },
    )
    service.create_task(
        owner["id"], project["id"],
        {"title": "Finalize API contract", "priority": "critical", "status": "in_progress"},
    )
    service.create_task(
        owner["id"], project["id"],
        {"title": "Prepare launch checklist", "priority": "high", "status": "backlog"},
    )
    print(f"Seeded {settings.database_path} with owner@sprintforge.local / DemoOwner123")


if __name__ == "__main__":
    main()
