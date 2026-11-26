from __future__ import annotations

import argparse
import statistics
import sys
import tempfile
import time
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from sprintforge.config import Settings  # noqa: E402
from sprintforge.database import Database  # noqa: E402
from sprintforge.services import SprintForgeService  # noqa: E402


def percentile(values: list[float], percent: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * percent))
    return ordered[index]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a repeatable SprintForge service benchmark")
    parser.add_argument("--iterations", type=int, default=200)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as temp_dir:
        settings = Settings(database_path=Path(temp_dir) / "bench.db", token_secret="benchmark-secret")
        database = Database(settings.database_path)
        database.initialize()
        service = SprintForgeService(database, settings)
        owner = service.register(
            {"name": "Benchmark User", "email": "bench@example.com", "password": "Benchmark123"}
        )["user"]
        project = service.create_project(
            owner["id"], {"name": "Benchmark Project", "slug": "benchmark-project", "description": ""}
        )
        for index in range(100):
            service.create_task(
                owner["id"], project["id"],
                {"title": f"Benchmark task {index:03d}", "priority": "high" if index % 4 == 0 else "medium"},
            )

        timings: list[float] = []
        for _ in range(args.iterations):
            start = time.perf_counter()
            result = service.list_tasks(
                owner["id"], project["id"], status=None, assignee_id=None,
                search="Benchmark", page=1, page_size=20,
            )
            timings.append((time.perf_counter() - start) * 1000)
            assert result["total"] == 100

    print(f"iterations={args.iterations}")
    print(f"mean_ms={statistics.fmean(timings):.3f}")
    print(f"median_ms={statistics.median(timings):.3f}")
    print(f"p95_ms={percentile(timings, 0.95):.3f}")
    print(f"min_ms={min(timings):.3f}")
    print(f"max_ms={max(timings):.3f}")


if __name__ == "__main__":
    main()
