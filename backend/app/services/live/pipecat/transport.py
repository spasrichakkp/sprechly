"""The FastAPI WebSocket transport of a Pipecat call."""

from fastapi import WebSocket
from pipecat.frames.frames import Frame
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketOutputTransport,
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)


class MiraWebsocketOutputTransport(FastAPIWebsocketOutputTransport):
    """Custom output transport that serializes non-audio frames (transcripts,
    response_start/done, board actions, interruptions) through the Mira
    WebSocket protocol serializer.

    The base FastAPIWebsocketOutputTransport only writes audio frames via the
    MediaSender; all other frames hit write_transport_frame() which is a no-op.
    This override routes them through _write_frame() → serializer.serialize().
    """

    async def write_transport_frame(self, frame: Frame) -> None:
        await self._write_frame(frame)


class MiraWebsocketTransport(FastAPIWebsocketTransport):
    """Custom transport that uses MiraWebsocketOutputTransport for non-audio frame serialization."""

    def __init__(self, websocket: WebSocket, params: FastAPIWebsocketParams, **kwargs):
        super().__init__(websocket=websocket, params=params, **kwargs)
        # Replace the default output with our custom one
        self._output = MiraWebsocketOutputTransport(
            self, self._client, self._params, name=self._output_name
        )
