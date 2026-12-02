"""ASR providers. `mock` reads a JSON sidecar next to the WAV (for tests/demo; it does NOT recognise speech).
`whisper` uses faster-whisper (install `.[models]`)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from agri_assistant.types import Transcript


class MockASR:
    """Reads <audio>.json -> {"text","language","confidence"}. Lets the full voice pipeline run offline."""

    name = "mock-sidecar"

    def transcribe(self, wav_path: str, language_hint: str | None = None) -> Transcript:
        side = Path(wav_path).with_suffix(".json")
        if not side.exists():
            return Transcript("", language_hint or "hi", 0.0)
        d = json.loads(side.read_text(encoding="utf-8"))
        return Transcript(d["text"], d.get("language", language_hint or "hi"), float(d.get("confidence", 0.9)))


class WhisperASR:  # pragma: no cover - requires model download
    def __init__(self, size: str = "small", device: str = "cpu"):
        from faster_whisper import WhisperModel

        self.name = f"faster-whisper-{size}"
        self._m: Any = WhisperModel(size, device=device, compute_type="int8")

    def transcribe(self, wav_path: str, language_hint: str | None = None) -> Transcript:
        segs, info = self._m.transcribe(wav_path, language=language_hint, vad_filter=True, beam_size=5)
        segs = list(segs)
        text = " ".join(s.text.strip() for s in segs)
        # Confidence = geometric-mean token probability proxy from avg_logprob, penalised by no_speech_prob.
        if segs:
            lp = sum(s.avg_logprob for s in segs) / len(segs)
            ns = max(s.no_speech_prob for s in segs)
            conf = math.exp(lp) * (1 - ns)
        else:
            conf = 0.0
        return Transcript(text, info.language, float(conf))


class BhashiniASR:
    """Placeholder: Bhashini (ULCA/Dhruva) requires an account + API key and a pipeline id.
    Not implemented in v1 — see docs/deployment.md."""

    name = "bhashini"

    def transcribe(self, wav_path: str, language_hint: str | None = None) -> Transcript:
        raise NotImplementedError("Bhashini ASR is not implemented in v1; use ASR_PROVIDER=whisper or mock")


def make_asr(kind: str) -> Any:
    if kind == "mock":
        return MockASR()
    if kind.startswith("whisper"):
        size = kind.split(":", 1)[1] if ":" in kind else "small"
        return WhisperASR(size)
    if kind == "bhashini":
        return BhashiniASR()
    raise ValueError(f"unknown ASR provider {kind!r}")
