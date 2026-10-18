"""Edge (Microsoft neural) text to speech, shared by the replay route and the Modelltest."""

from typing import Any


async def edge_mp3(
    text: str, voice: str, *, rate: str = "+0%", volume: str = "+0%", pitch: str = "+0Hz"
) -> tuple[bytes, list[dict[str, Any]]]:
    """MP3 of the text and its sentence boundaries (offset and duration in ms)."""
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate, volume=volume, pitch=pitch)
    audio = bytearray()
    boundaries: list[dict[str, Any]] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
        elif chunk["type"] == "SentenceBoundary":
            boundaries.append({
                "offset_ms": round(chunk["offset"] / 10000, 1),
                "duration_ms": round(chunk["duration"] / 10000, 1),
                "text": chunk.get("text", ""),
            })
    return bytes(audio), boundaries
