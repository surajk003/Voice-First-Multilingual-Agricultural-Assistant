"""TTS providers. `mock` writes a clearly SYNTHETIC tone WAV whose length tracks the text (for latency/length
tests; it is not speech). `edge` uses edge-tts (online, needs `.[models]`) as the demo-quality voice."""
from __future__ import annotations

import array
import asyncio
import math
from typing import Any

from agri_assistant.speech.audio import to_wav16k, wav_duration, write_wav

WORDS_PER_SECOND = 2.3  # conservative spoken rate for Hindi/Marathi


def estimate_seconds(text: str) -> float:
    return len(text.split()) / WORDS_PER_SECOND


class MockTTS:
    name = "mock-tone"

    def synthesize(self, text: str, language: str, out_path: str) -> float:
        secs = max(0.5, estimate_seconds(text))
        rate = 16000
        n = int(secs * rate)
        samples = array.array("h", (int(3000 * math.sin(2 * math.pi * 220 * i / rate)) for i in range(n)))
        write_wav(out_path, samples, rate)
        return secs


class EdgeTTS:  # pragma: no cover - needs network + edge-tts + ffmpeg
    VOICES = {"hi": "hi-IN-SwaraNeural", "mr": "mr-IN-AarohiNeural", "en": "en-IN-NeerjaNeural"}
    name = "edge-tts"

    def synthesize(self, text: str, language: str, out_path: str) -> float:
        import edge_tts

        mp3 = out_path + ".mp3"
        asyncio.run(edge_tts.Communicate(text, self.VOICES[language]).save(mp3))
        to_wav16k(mp3, out_path)
        return wav_duration(out_path)


def make_tts(kind: str) -> Any:
    if kind == "mock":
        return MockTTS()
    if kind == "edge":
        return EdgeTTS()
    raise ValueError(f"unknown TTS provider {kind!r} (bhashini/indic-tts adapters: see docs/deployment.md)")


def fit_to_duration(sentences: list[str], source_line: str, max_seconds: float) -> str:
    """Keep replies short: drop trailing sentences (never the source line) until the estimate fits."""
    body = list(sentences)
    while body and estimate_seconds(" ".join(body + [source_line])) > max_seconds:
        body.pop()
    return " ".join(body + [source_line]).strip()
