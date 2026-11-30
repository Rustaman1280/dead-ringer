"""Runtime settings, read from environment variables only (no secrets in code)."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Mode = Literal["local", "public"]

_REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    mode: Mode
    static_dir: Path | None
    data_dir: Path = _REPO / "var"
    corpses_dir: Path = _REPO / "corpses"
    workers: int = 2
    # Public mode limits
    max_cases: int = 300
    jobs_per_minute_per_client: int = 4
    max_active_jobs: int = 2

    @property
    def public(self) -> bool:
        return self.mode == "public"


def load_settings() -> Settings:
    mode = os.environ.get("RINGER_MODE", "local")
    if mode not in ("local", "public"):
        raise ValueError(f"RINGER_MODE must be 'local' or 'public', got {mode!r}")
    static = os.environ.get("RINGER_STATIC_DIR")
    return Settings(
        mode=mode,
        static_dir=Path(static) if static else None,
        data_dir=Path(os.environ.get("RINGER_DATA_DIR", _REPO / "var")),
        corpses_dir=Path(os.environ.get("RINGER_CORPSES_DIR", _REPO / "corpses")),
        workers=int(os.environ.get("RINGER_WORKERS", "2")),
    )
