"""One live call relayed to Google Gemini Live: browser audio in, Mira's audio and transcript out."""

import asyncio
import json
from contextlib import suppress
from typing import Any

import websockets
from fastapi import WebSocket
from loguru import logger
from websockets.asyncio.client import ClientConnection

from app.core.config import settings
from app.schemas.live import LiveStart
from app.services.live.call_setup import AudioModelCallSetup
from app.services.live.gemini import (
    GEMINI_LIVE_URL,
    make_client_text_payload,
    make_realtime_audio_payload,
    make_setup_payload,
    stream_gemini_events,
)
from app.services.live.persistence import relay_board_notes

IDLE_TIMEOUT_SECS = 180
# Trailing silence sent on "commit" so Gemini's own VAD ends the learner's turn.
END_OF_TURN_SILENCE_SECS = 0.8


class GeminiLiveCall:
    """Relays one call both ways; turn ids come from the browser."""

    def __init__(
        self,
        socket: WebSocket,
        gemini: ClientConnection,
        start: LiveStart,
        setup: AudioModelCallSetup,
    ) -> None:
        self.socket = socket
        self.gemini = gemini
        self.start = start
        self.setup = setup
        self.current_turn_id = 1
        self.last_response_id: int | None = None
        self.reply_text = ""

    async def serve(self) -> None:
        relay = asyncio.create_task(self._relay_from_gemini())
        try:
            while True:
                packet = await asyncio.wait_for(self.socket.receive(), timeout=IDLE_TIMEOUT_SECS)
                if packet["type"] == "websocket.disconnect":
                    break
                if packet.get("bytes") is not None:
                    await self._send_audio(packet["bytes"])
                else:
                    await self._receive_message(json.loads(packet.get("text") or "{}"))
        finally:
            relay.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await relay

    # ── Browser → Gemini ──────────────────────────────────────────────────

    async def _send_audio(self, chunk: bytes) -> None:
        if chunk:
            await self.gemini.send(
                json.dumps(make_realtime_audio_payload(chunk, self.start.sample_rate))
            )

    async def _receive_message(self, data: dict[str, Any]) -> None:
        kind = data.get("type")
        turn_id = data.get("turn_id")
        if kind == "ping":
            await self.socket.send_json({"type": "pong"})
            return
        if kind not in {"speech_start", "cancel", "commit", "text"}:
            return
        if isinstance(turn_id, int):
            self.current_turn_id = turn_id
        if kind in {"speech_start", "cancel"}:
            self.last_response_id = None
        elif kind == "commit":
            silence = b"\x00" * int(self.start.sample_rate * 2 * END_OF_TURN_SILENCE_SECS)
            await self.gemini.send(
                json.dumps(make_realtime_audio_payload(silence, self.start.sample_rate))
            )
        else:
            content = str(data.get("text", "")).strip()[:2000]
            if content:
                await self.gemini.send(json.dumps(make_client_text_payload(content)))

    # ── Gemini → browser ──────────────────────────────────────────────────

    async def _relay_from_gemini(self) -> None:
        try:
            async for event in stream_gemini_events(self.gemini):
                await self._relay_event(event)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.bind(event="mira_gemini_stream_error", error=str(e)).warning(
                "Error in from_gemini stream"
            )

    async def _relay_event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        turn_id = self.current_turn_id
        if kind == "transcript":
            self.reply_text += event.get("delta", "")
            await self.socket.send_json(
                {"type": "transcript", "delta": event["delta"], "turn_id": turn_id}
            )
        elif kind == "audio":
            if self.last_response_id != turn_id:
                self.last_response_id = turn_id
                await self.socket.send_json({"type": "response_start", "turn_id": turn_id})
            await self.socket.send_json(
                {"type": "audio", "data": event["data"], "turn_id": turn_id}
            )
        elif kind == "interrupted":
            self.reply_text = ""
            await self.socket.send_json({"type": "interrupted", "turn_id": turn_id})
        elif kind == "response_done":
            await relay_board_notes(
                self.socket.send_json,
                self.reply_text,
                turn_id=turn_id,
                user_id=self.setup.user_id,
                scenario_id=self.start.scenario,
            )
            self.reply_text = ""
            await self.socket.send_json({"type": "response_done", "turn_id": turn_id})
        elif kind == "error":
            await self.socket.send_json(
                {"type": "error", "message": event["message"], "turn_id": turn_id}
            )


async def run_gemini_live_call(
    socket: WebSocket, start: LiveStart, setup: AudioModelCallSetup
) -> None:
    """Connect to Gemini Live, complete its setup handshake, then relay until the browser hangs up."""
    async with websockets.connect(f"{GEMINI_LIVE_URL}?key={settings.GEMINI_API_KEY}") as gemini:
        setup_payload = make_setup_payload(
            settings.MIRA_GEMINI_LIVE_MODEL, settings.MIRA_GEMINI_VOICE, setup.instructions
        )
        await gemini.send(json.dumps(setup_payload))
        handshake = json.loads(await asyncio.wait_for(gemini.recv(), timeout=15.0))
        if "setupComplete" not in handshake:
            raise ValueError(f"Gemini setup handshake failed: {handshake}")
        await socket.send_json(
            {
                "type": "ready",
                "sample_rate": start.sample_rate,
                "model": settings.MIRA_GEMINI_LIVE_MODEL,
                "provider": "gemini",
            }
        )
        await GeminiLiveCall(socket, gemini, start, setup).serve()
