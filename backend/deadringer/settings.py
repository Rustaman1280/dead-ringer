"""Runtime settings, read from environment variables only (no secrets in code)."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Mode = Literal["local", "public"]


@dataclass(frozen=True)
class Settings:
    mode: Mode
    static_dir: Path | None


def load_settings() -> Settings:
    mode = os.environ.get("RINGER_MODE", "local")
    if mode not in ("local", "public"):
        raise ValueError(f"RINGER_MODE must be 'local' or 'public', got {mode!r}")
    static = os.environ.get("RINGER_STATIC_DIR")
    return Settings(mode=mode, static_dir=Path(static) if static else None)
