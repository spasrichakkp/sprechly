"""Pipecat voice pipeline for Mira's live calls.

A low-latency, low-cost pipeline: local Silero VAD, Deepgram Nova-3 German STT, an
OpenRouter model, and Deepgram Aura-2 or Microsoft Edge TTS (the voice of the replay
button), on a FastAPI WebSocket speaking Mira's browser protocol.
"""

import os

# Set before Pipecat is imported: its NLTK download must not block behind a macOS proxy.
os.environ["NLTK_ALLOW_PROXIED_URLOPEN"] = "1"
