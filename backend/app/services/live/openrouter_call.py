"""One live call with an OpenRouter audio model: the browser sends PCM, Mira answers in audio.

Recent audio stays in memory only (never on disk) and is dropped when the call ends.
"""

import asyncio
import json
import time
from contextlib import suppress
from types import MappingProxyType
from typing import Any

import httpx
from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger

from app.core.config import settings
from app.schemas.live import LiveStart
from app.services.live.call_setup import AudioModelCallSetup
from app.services.live.openrouter_audio import pcm_message, stream_audio_reply
from app.services.live.persistence import relay_board_notes

MAX_TURN_SECONDS = 40
# Keep recent audio context in RAM only, bounded to three exchanges.
HISTORY_MESSAGES = 5
MIN_TURN_GAP_SECS = 0.3
IDLE_TIMEOUT_SECS = 180
INTERRUPTED_REPLY = (
    "[Interrupted before finishing; do not assume the learner heard the whole reply.]"
)
PROVIDER_ERRORS = MappingProxyType(
    {
        401: "OpenRouter rejected the API key.",
        402: "OpenRouter credits are insufficient for live voice.",
        429: "OpenRouter rate limit reached. Wait briefly and try again.",
    }
)


class OpenRouterAudioCall:
    """The turn protocol: buffer the learner's audio, then stream one reply at a time."""

    def __init__(
        self,
        socket: WebSocket,
        start: LiveStart,
        setup: AudioModelCallSetup,
        client: httpx.AsyncClient,
    ) -> None:
        self.socket = socket
        self.start = start
        self.setup = setup
        self.client = client
        self.reply_task: asyncio.Task | None = None
        self.history: list[dict] = []
        self.last_response_id: int | None = None
        self.completed_response_id: int | None = None
        self.pcm = bytearray()
        self.input_id: int | None = None
        self.last_turn_at = 0.0

    async def serve(self) -> None:
        """Handle the browser's messages until it hangs up (or stays silent for 3 minutes)."""
        try:
            while True:
                packet = await asyncio.wait_for(self.socket.receive(), timeout=IDLE_TIMEOUT_SECS)
                if packet["type"] == "websocket.disconnect":
                    break
                if packet.get("bytes") is not None:
                    await self._receive_audio(packet["bytes"])
                else:
                    await self._receive_message(json.loads(packet.get("text") or "{}"))
        finally:
            await self.cancel_reply(interrupted=False)
            self.pcm.clear()
            self.history.clear()

    async def _receive_audio(self, chunk: bytes) -> None:
        if self.input_id is None:
            return
        if (
            len(chunk) % 2
            or len(self.pcm) + len(chunk) > self.start.sample_rate * 2 * MAX_TURN_SECONDS
        ):
            await self.socket.send_json(
                {
                    "type": "error",
                    "message": f"Please keep each turn under {MAX_TURN_SECONDS} seconds.",
                }
            )
            self.pcm.clear()
            self.input_id = None
            return
        self.pcm.extend(chunk)

    async def _receive_message(self, data: dict[str, Any]) -> None:
        kind = data.get("type")
        turn_id = data.get("turn_id")
        if kind == "ping":
            await self.socket.send_json({"type": "pong"})
        elif kind in {"speech_start", "cancel"}:
            await self.cancel_reply()
            self.pcm.clear()
            self.input_id = turn_id if kind == "speech_start" and isinstance(turn_id, int) else None
        elif kind == "played":
            self.completed_response_id = turn_id
        elif kind == "commit" and self.input_id is not None and turn_id == self.input_id:
            if len(self.pcm) >= self.start.sample_rate // 5 and self._turn_allowed():
                await self._start_reply(
                    pcm_message(bytes(self.pcm), self.start.sample_rate), turn_id
                )
            self.pcm.clear()
            self.input_id = None
        elif kind == "text" and isinstance(turn_id, int):
            content = str(data.get("text", "")).strip()[:2000]
            if content and self._turn_allowed():
                await self._start_reply({"role": "user", "content": content}, turn_id)

    def _turn_allowed(self) -> bool:
        return time.monotonic() - self.last_turn_at > MIN_TURN_GAP_SECS

    async def _start_reply(self, message: dict, turn_id: int) -> None:
        await self.cancel_reply()
        self.last_turn_at = time.monotonic()
        self.reply_task = asyncio.create_task(self.reply(message, turn_id))

    async def cancel_reply(self, interrupted: bool = True) -> None:
        if self.reply_task:
            self.reply_task.cancel()
            with suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                await self.reply_task
            self.reply_task = None
        history = self.history
        if (
            interrupted
            and history
            and history[-1].get("role") == "assistant"
            and self.completed_response_id != self.last_response_id
        ):
            history[-1] = {"role": "assistant", "content": INTERRUPTED_REPLY}

    async def reply(self, message: dict, turn_id: int) -> None:
        self.last_response_id = turn_id
        self.history.append(message)
        del self.history[:-HISTORY_MESSAGES]
        spoken: list[str] = []  # Mira's transcript so far, also when the reply is cut off
        try:
            await self.socket.send_json({"type": "response_start", "turn_id": turn_id})
            await self._stream_reply(turn_id, spoken)
            transcript = "".join(spoken)
            self.history.append({"role": "assistant", "content": transcript or "[Spoken response]"})
            user_speech = (
                message.get("content", "") if isinstance(message.get("content"), str) else ""
            )
            await relay_board_notes(
                self.socket.send_json,
                transcript,
                turn_id=turn_id,
                user_id=self.setup.user_id,
                scenario_id=self.start.scenario,
                user_speech=user_speech,
            )
            await self.socket.send_json({"type": "response_done", "turn_id": turn_id})
        except asyncio.CancelledError:
            if "".join(spoken):
                self.history.append(
                    {"role": "assistant", "content": "[Interrupted before finishing.]"}
                )
            raise
        except (httpx.HTTPError, ValueError) as error:
            await self._report_error(error, turn_id)

    async def _stream_reply(self, turn_id: int, spoken: list[str]) -> None:
        """Forward Mira's audio and transcript to the browser, collecting the transcript."""
        heard_audio = False
        started = time.perf_counter()
        async for event in stream_audio_reply(
            self.client,
            self.setup.openrouter_key or "",
            settings.MIRA_OPENROUTER_AUDIO_MODEL,
            settings.MIRA_OPENROUTER_AUDIO_VOICE,
            [{"role": "system", "content": self.setup.instructions}, *self.history],
        ):
            if event["type"] == "transcript":
                spoken.append(event["delta"])
            elif not heard_audio:
                heard_audio = True
                logger.bind(
                    event="mira_live_first_audio",
                    milliseconds=round((time.perf_counter() - started) * 1000),
                ).info("OpenRouter audio started")
            await self.socket.send_json({**event, "turn_id": turn_id})
        if not heard_audio:
            raise ValueError("Provider returned no audio")

    async def _report_error(self, error: Exception, turn_id: int) -> None:
        code = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
        logger.bind(
            event="mira_live_audio_error", status=code, error_type=type(error).__name__
        ).warning("OpenRouter voice failed")
        message = PROVIDER_ERRORS.get(code, "Voice response failed. Please try speaking again.")
        await self.socket.send_json({"type": "error", "message": message, "turn_id": turn_id})


async def run_openrouter_audio_call(
    socket: WebSocket, start: LiveStart, setup: AudioModelCallSetup
) -> None:
    await socket.send_json(
        {"type": "ready", "sample_rate": 24000, "model": settings.MIRA_OPENROUTER_AUDIO_MODEL}
    )
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0)) as client:
        await OpenRouterAudioCall(socket, start, setup, client).serve()
