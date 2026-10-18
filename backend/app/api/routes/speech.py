"""Text to speech for replay (Wiederholen) and exercises."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from loguru import logger

from app.services.live.pipecat.tts import AURA2_GERMAN_VOICES, synthesize_aura2_wav
from app.services.speech import edge_mp3

router = APIRouter(prefix="/api/mira", tags=["mira-speech"])


@router.get("/tts")
async def get_mira_neural_tts(
    text: str,
    voice: str = "de-DE-SeraphinaMultilingualNeural",
    rate: str = "+0%",
    volume: str = "+25%",
    pitch: str = "+0Hz"
):
    """
    Generate ultra-smooth, natural, expressive German speech using Microsoft Neural voices.
    Default: 'de-DE-SeraphinaMultilingualNeural' (expressive, natural female voice with multilingual capability).
    Alternatives: 'de-DE-KatjaNeural' (warm pedagogical tone), 'de-DE-AmalaNeural' (crisp, modern),
                  'de-DE-FlorianMultilingualNeural' (clear male voice).
    """
    from fastapi.responses import Response
    try:
        clean_text = text.replace("*", "").replace("#", "").strip()
        if not clean_text:
            return Response(content=b"", media_type="audio/mpeg")

        if voice in AURA2_GERMAN_VOICES:
            # Same voice and loudness as the live Pipecat call.
            return Response(
                content=await synthesize_aura2_wav(clean_text, voice),
                media_type="audio/wav",
                headers={"Cache-Control": "public, max-age=86400", "X-Sentence-Boundaries": "[]"},
            )

        audio_bytes, sentence_boundaries = await edge_mp3(clean_text, voice, rate=rate, volume=volume, pitch=pitch)

        headers = {
            "Cache-Control": "public, max-age=86400",
            "X-Sentence-Boundaries": json.dumps(sentence_boundaries)
        }

        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers=headers
        )
    except Exception as e:
        logger.error(f"TTS generation error: {e}")
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")
