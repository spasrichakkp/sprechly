"""JSON helpers shared by every layer (stored JSON columns, prompts, model output)."""

import json
from typing import Any

from app.core.immutable import thaw


def load_json(text: str | bytes | None, default: Any = None) -> Any:
    """Parse stored JSON; ``default`` for empty or broken values instead of an exception."""
    if not text:
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return default


def dump_json(value: Any, *, readable: bool = False) -> str:
    """``json.dumps`` that also accepts frozen content (mappings, tuples).

    ``readable`` keeps non-ASCII characters (umlauts) as they are, as prompts need.
    """
    return json.dumps(thaw(value), ensure_ascii=not readable)
