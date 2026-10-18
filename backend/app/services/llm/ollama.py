"""Optional local model (``LLM_PROVIDER=ollama``) for typed replies, without OpenRouter."""

import json
from collections.abc import Sequence
from typing import Any

import httpx
from loguru import logger

from app.core.config import settings
from app.services.llm.openrouter import TEMPERATURE


async def ollama_json(messages: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    """The local model's JSON reply, or None when Ollama is not running."""
    url = settings.OLLAMA_BASE_URL.replace("host.docker.internal", "localhost")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=0.5)) as client:
            res = await client.post(
                f"{url}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": list(messages),
                    "format": "json",
                    "options": {"temperature": TEMPERATURE},
                },
            )
            if res.status_code == 200:
                return json.loads(res.json().get("message", {}).get("content", ""))
    except Exception as e:
        logger.debug(f"Local Ollama unreachable ({e}), using deterministic engine")
    return None
