"""Anthropic client helpers. All agents go through here.

- Single source of model IDs (from settings).
- Client has an explicit 90 s timeout so a hung call cannot block a uvicorn
  worker indefinitely.
- `call_json` enforces JSON-only responses with one retry on parse failure.
- System prompt is sent as a cacheable block (`cache_control: ephemeral`)
  so repeated calls to the same agent reuse the system-prompt tokens when
  they exceed Anthropic's cache threshold.
- Never log full prompts or responses.
"""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from typing import Any, Optional

from anthropic import Anthropic, APIConnectionError, APIStatusError, APITimeoutError

from app.config import get_settings

log = logging.getLogger(__name__)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", re.DOTALL)

# Client-side timeout for a single LLM call. The Anthropic SDK default is 10
# minutes, which is much longer than any of our request handlers should wait.
_LLM_TIMEOUT_SECONDS = 90.0


class LLMError(RuntimeError):
    """Raised when the LLM call or its JSON parsing irrecoverably fails."""


@lru_cache(maxsize=1)
def get_client() -> Optional[Anthropic]:
    settings = get_settings()
    if not settings.has_anthropic:
        log.warning("Anthropic API key missing; LLM-backed endpoints will 503.")
        return None
    return Anthropic(
        api_key=settings.anthropic_api_key,
        timeout=_LLM_TIMEOUT_SECONDS,
        max_retries=1,
    )


def require_client() -> Anthropic:
    from fastapi import HTTPException

    client = get_client()
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="LLM not configured. Set ANTHROPIC_API_KEY in .env.",
        )
    return client


def _extract_text(message: Any) -> str:
    parts: list[str] = []
    for block in getattr(message, "content", []) or []:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    return "".join(parts).strip()


def _parse_json_loose(text: str) -> Any:
    """Try strict parse first; then fenced ```json``` block; then first {...}/[...] slice."""
    if not text:
        raise LLMError("Empty LLM response")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = _JSON_BLOCK_RE.search(text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    start = None
    for i, ch in enumerate(text):
        if ch in "{[":
            start = i
            break
    if start is not None:
        opener = text[start]
        closer = "}" if opener == "{" else "]"
        end = text.rfind(closer)
        if end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    raise LLMError("Could not parse LLM output as JSON")


def _system_blocks(system: str) -> list[dict[str, Any]]:
    """Wrap the system prompt in the Anthropic content-block shape with ephemeral
    caching. Below the 1024-token minimum Anthropic silently skips caching, so
    the marker is harmless for short prompts and beneficial once prompts grow.
    """
    return [
        {
            "type": "text",
            "text": system,
            "cache_control": {"type": "ephemeral"},
        }
    ]


def _wrap_sdk_errors(exc: Exception) -> "Exception":
    """Translate Anthropic SDK timeouts / network / status errors into an HTTP-friendly form."""
    from fastapi import HTTPException

    if isinstance(exc, APITimeoutError):
        return HTTPException(
            status_code=504,
            detail="LLM request timed out after 90 s. Try again in a moment.",
        )
    if isinstance(exc, APIConnectionError):
        return HTTPException(
            status_code=502,
            detail="Could not reach the Anthropic API.",
        )
    if isinstance(exc, APIStatusError):
        # Surface the upstream status so rate limits / 400s aren't masked as 500.
        return HTTPException(
            status_code=502 if exc.status_code >= 500 else exc.status_code,
            detail=f"LLM API error ({exc.status_code}).",
        )
    return exc


def call_json(
    *,
    system: str,
    user: str,
    model: Optional[str] = None,
    max_tokens: int = 4096,
    temperature: float = 0.2,
) -> Any:
    """Call Claude expecting a JSON object/array response.

    On parse failure, retries ONCE with a strict "return only valid JSON, no prose"
    nudge appended. Raises LLMError on irrecoverable failure; SDK errors are
    translated to FastAPI HTTPException by the surrounding helper.
    """
    client = require_client()
    settings = get_settings()
    model_id = model or settings.claude_model_default

    def _call(u: str) -> str:
        try:
            msg = client.messages.create(
                model=model_id,
                max_tokens=max_tokens,
                temperature=temperature,
                system=_system_blocks(system),
                messages=[{"role": "user", "content": u}],
            )
        except (APITimeoutError, APIConnectionError, APIStatusError) as e:
            raise _wrap_sdk_errors(e) from e
        return _extract_text(msg)

    try:
        raw = _call(user)
        return _parse_json_loose(raw)
    except LLMError:
        log.info("LLM JSON parse failed; retrying with strict instruction.")
        retry_user = (
            user
            + "\n\nYour previous response was not valid JSON. Return ONLY valid JSON "
            "matching the schema described. No prose, no code fences, no commentary."
        )
        raw = _call(retry_user)
        return _parse_json_loose(raw)


def call_text(
    *,
    system: str,
    user: str,
    model: Optional[str] = None,
    max_tokens: int = 4096,
    temperature: float = 0.3,
) -> str:
    client = require_client()
    settings = get_settings()
    model_id = model or settings.claude_model_default
    try:
        msg = client.messages.create(
            model=model_id,
            max_tokens=max_tokens,
            temperature=temperature,
            system=_system_blocks(system),
            messages=[{"role": "user", "content": user}],
        )
    except (APITimeoutError, APIConnectionError, APIStatusError) as e:
        raise _wrap_sdk_errors(e) from e
    return _extract_text(msg)
