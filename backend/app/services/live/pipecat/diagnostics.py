"""Privacy-safe voice diagnostics (.logs/mira-voice.jsonl): timings and counts, never audio or text."""

import json
import os
import time
from pathlib import Path
from typing import Any

from loguru import logger

_voice_log_sink: int | None = None


def ensure_voice_log() -> None:
    """Keep bounded, text-free diagnostics available after a call ends."""
    global _voice_log_sink
    if _voice_log_sink is None:
        log_dir = Path(os.environ.get("MIRA_LOG_DIR", ".logs"))
        log_dir.mkdir(parents=True, exist_ok=True)
        _voice_log_sink = logger.add(
            log_dir / "mira-voice.jsonl",
            filter=lambda record: record["extra"].get("mira_voice", False),
            format="{message}",
            rotation="5 MB",
            retention=3,
            level="INFO",
        )


def log_event(
    event: str,
    *,
    session_id: str,
    level: str = "info",
    **fields: Any,
) -> None:
    """Write compact JSON diagnostics without retaining transcripts or audio."""
    payload = {"event": event, "session_id": session_id, "timestamp": time.time(), **fields}
    getattr(logger.bind(mira_voice=True), level)(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
    )
