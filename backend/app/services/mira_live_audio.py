"""Incremental OpenRouter audio; no separate transcription or TTS on the critical path."""

import base64
import io
import json
import wave
from collections.abc import AsyncIterator
from typing import Any

import httpx


def pcm_message(pcm: bytes, sample_rate: int) -> dict[str, Any]:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return {
        "role": "user",
        "content": [
            {
                "type": "input_audio",
                "input_audio": {
                    "data": base64.b64encode(buffer.getvalue()).decode("ascii"),
                    "format": "wav",
                },
            }
        ],
    }


async def stream_audio_reply(
    client: httpx.AsyncClient,
    api_key: str,
    model: str,
    voice: str,
    messages: list[dict[str, Any]],
) -> AsyncIterator[dict[str, Any]]:
    async with client.stream(
        "POST",
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "X-Title": "Mira Live German"},
        json={
            "model": model,
            "messages": messages,
            "stream": True,
            "modalities": ["text", "audio"],
            "audio": {"voice": voice, "format": "pcm16"},
            "temperature": 0.1,
            "max_tokens": 300,
        },
    ) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                return
            event = json.loads(payload)
            if event.get("error"):
                raise ValueError("Audio provider reported a streaming error")
            for choice in event.get("choices", []):
                delta = choice.get("delta") or {}
                audio = delta.get("audio") or {}
                if audio.get("transcript"):
                    yield {"type": "transcript", "delta": audio["transcript"]}
                if audio.get("data"):
                    yield {"type": "audio", "data": audio["data"]}
