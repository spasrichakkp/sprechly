"""Google AI Studio Gemini Multimodal Live API bidirectional audio streaming bridge."""

import base64
import json
from collections.abc import AsyncIterator
from typing import Any

from loguru import logger
from websockets.asyncio.client import ClientConnection

GEMINI_LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1alpha.GenerativeService.BidiGenerateContent"
)


def make_setup_payload(model: str, voice: str, instructions: str) -> dict[str, Any]:
    """Constructs the initial BidiGenerateContent setup handshake."""
    return {
        "setup": {
            "model": model,
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": voice
                        }
                    }
                },
                "thinkingConfig": {
                    "thinkingBudget": 0
                }
            },
            "systemInstruction": {
                "parts": [
                    {"text": instructions}
                ]
            },
            "outputAudioTranscription": {}
        }
    }


def make_realtime_audio_payload(pcm_bytes: bytes, sample_rate: int = 24000) -> dict[str, Any]:
    """Encodes a raw PCM16 mono chunk into a Gemini realtimeInput message."""
    return {
        "realtimeInput": {
            "mediaChunks": [
                {
                    "mimeType": f"audio/pcm;rate={sample_rate}",
                    "data": base64.b64encode(pcm_bytes).decode("ascii")
                }
            ]
        }
    }


def make_client_text_payload(text: str) -> dict[str, Any]:
    """Encodes a typed user message into a clientContent turn."""
    return {
        "clientContent": {
            "turns": [
                {
                    "role": "user",
                    "parts": [{"text": text}]
                }
            ],
            "turnComplete": True
        }
    }


async def stream_gemini_events(
    ws: ClientConnection
) -> AsyncIterator[dict[str, Any]]:
    """
    Streams server messages from Gemini Live WebSocket.
    Yields parsed events:
    - {"type": "transcript", "delta": str}
    - {"type": "audio", "data": base64_pcm_str}
    - {"type": "interrupted"}
    - {"type": "response_done"}
    """
    async for raw_msg in ws:
        try:
            data = json.loads(raw_msg)
        except ValueError:
            logger.debug("[MiraGemini] Skipped a message that is not JSON")
            continue

        if "error" in data:
            err_msg = data["error"].get("message", "Gemini Live API error")
            logger.bind(event="gemini_live_error", details=data["error"]).warning(
                f"Gemini Live error: {err_msg}"
            )
            yield {"type": "error", "message": err_msg}
            continue

        if "serverContent" in data:
            sc = data["serverContent"]
            if sc.get("interrupted"):
                yield {"type": "interrupted"}

            if "outputTranscription" in sc:
                text = sc["outputTranscription"].get("text", "")
                if text:
                    yield {"type": "transcript", "delta": text}

            if "modelTurn" in sc:
                for part in sc["modelTurn"].get("parts", []):
                    if "inlineData" in part:
                        audio_data = part["inlineData"].get("data")
                        if audio_data:
                            yield {"type": "audio", "data": audio_data}
                    elif "text" in part and not sc.get("outputTranscription"):
                        yield {"type": "transcript", "delta": part["text"]}

            if sc.get("turnComplete"):
                yield {"type": "response_done"}
