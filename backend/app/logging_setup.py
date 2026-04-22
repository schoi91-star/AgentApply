"""Central logging config. Never log secrets or full resume/JD contents."""
from __future__ import annotations

import logging

from app.config import get_settings


def configure_logging() -> None:
    level_name = get_settings().log_level.upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
    )
    # Keep third-party loggers at WARNING to avoid leaking payloads via debug logs.
    for noisy in ("httpx", "httpcore", "anthropic", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
