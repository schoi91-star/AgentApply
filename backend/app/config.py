"""Environment-backed settings. Loaded once at startup."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = two levels up from this file: backend/app/config.py -> repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILE = _REPO_ROOT / ".env"
_DEFAULT_SQLITE_PATH = _REPO_ROOT / "data" / "agentapply.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    anthropic_api_key: str = Field(default="")

    claude_model_default: str = "claude-sonnet-4-6"
    claude_model_heavy: str = "claude-opus-4-7"
    claude_model_light: str = "claude-haiku-4-5"

    # Filesystem path to the SQLite database file. Created on first use.
    sqlite_path: str = Field(default=str(_DEFAULT_SQLITE_PATH))

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    # Stored as comma-separated string to keep .env parsing dead simple;
    # exposed as list via `cors_origins` property.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    max_upload_mb: int = 5
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def has_anthropic(self) -> bool:
        return bool(self.anthropic_api_key) and not self.anthropic_api_key.endswith(
            "REPLACE_ME"
        )

    @property
    def has_db(self) -> bool:
        # SQLite is always available; this flag stays in the health payload for
        # parity with the old schema but has no failure mode short of a
        # filesystem permission error (surfaced at first query).
        return bool(self.sqlite_path)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
