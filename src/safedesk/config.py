"""Settings loaded once from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Settings:
    model: str = os.getenv("MODEL", "fake")
    max_model_calls: int = _int("MAX_MODEL_CALLS", 8)
    max_tool_calls: int = _int("MAX_TOOL_CALLS", 6)
    summarize_after: int = _int("SUMMARIZE_AFTER", 30)
    keep_messages: int = _int("KEEP_MESSAGES", 10)
    db_path: str = os.getenv("DB_PATH", "data/state.sqlite")


settings = Settings()