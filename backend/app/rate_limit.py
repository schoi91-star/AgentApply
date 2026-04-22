"""Shared slowapi Limiter instance.

All LLM-backed routers import this so their counters land in the same bucket
per client. Limits are generous for a personal tool but still protect against
a runaway client racking up Anthropic spend.
"""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=[])
