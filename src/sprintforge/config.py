from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    token_secret: str
    token_ttl_seconds: int = 8 * 60 * 60
    host: str = "127.0.0.1"
    port: int = 8080
    max_body_bytes: int = 1_000_000

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_path=Path(os.getenv("SPRINTFORGE_DB", "data/sprintforge.db")),
            token_secret=os.getenv("SPRINTFORGE_TOKEN_SECRET", "change-me-in-production"),
            token_ttl_seconds=int(os.getenv("SPRINTFORGE_TOKEN_TTL", str(8 * 60 * 60))),
            host=os.getenv("SPRINTFORGE_HOST", "127.0.0.1"),
            port=int(os.getenv("SPRINTFORGE_PORT", "8080")),
            max_body_bytes=int(os.getenv("SPRINTFORGE_MAX_BODY_BYTES", "1000000")),
        )

