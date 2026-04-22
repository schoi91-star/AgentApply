"""Supabase client wrapper.

Kept intentionally thin. Returns None if credentials are not configured so the
server can still boot for local UI work; route handlers must check before use.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Optional

from supabase import Client, create_client

from app.config import get_settings

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_supabase() -> Optional[Client]:
    settings = get_settings()
    if not settings.has_supabase:
        log.warning("Supabase credentials missing; DB-backed endpoints will 503.")
        return None
    try:
        return create_client(settings.supabase_url, settings.supabase_key)
    except Exception:
        log.exception("Failed to initialize Supabase client")
        return None


def require_db() -> Client:
    """Use inside route handlers that need the DB. Raises 503 on misconfig."""
    from fastapi import HTTPException

    client = get_supabase()
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Database not configured. Set SUPABASE_URL and SUPABASE_KEY in .env.",
        )
    return client
