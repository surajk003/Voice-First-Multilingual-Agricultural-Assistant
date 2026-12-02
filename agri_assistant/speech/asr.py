"""ASR providers. `mock` reads a JSON sidecar next to the WAV (for tests/demo; it does NOT recognise speech).
`whisper` uses faster-whisper (install `.[models]`)."""
from __future__ import annotations

import json
import math
import os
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
    """faster-whisper. GPU (float16) when CUDA libs load, else CPU int8. Audio is decoded to 16 kHz mono with the bundled
    ffmpeg and passed as an array (faster-whisper's PyAV decoder is incompatible with some installed PyAV versions)."""

    def __init__(self, size: str = "small", device: str | None = None):
        import os

        from faster_whisper import WhisperModel

        self.name = f"faster-whisper-{size}"
        try:  # torch ships the cuBLAS DLLs faster-whisper needs on Windows
            import torch

            lib = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.isdir(lib) and hasattr(os, "add_dll_directory"):
                os.add_dll_directory(lib)
            os.environ["PATH"] = lib + os.pathsep + os.environ.get("PATH", "")
            gpu = torch.cuda.is_available()
        except Exception:  # noqa: BLE001
            gpu = False
        dev = device or ("cuda" if gpu else "cpu")
        self._m: Any = WhisperModel(size, device=dev, compute_type="float16" if dev == "cuda" else "int8")

    @staticmethod
    def _load(wav_path: str) -> Any:
        import tempfile
        import wave

        import numpy as np

        from agri_assistant.speech.audio import to_wav16k

        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "a.wav")
            to_wav16k(wav_path, out)
            with wave.open(out) as w:
                return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768

    def transcribe(self, wav_path: str, language_hint: str | None = None) -> Transcript:
        segs, info = self._m.transcribe(self._load(wav_path), language=language_hint, vad_filter=True, beam_size=5)
        segs = list(segs)
        text = " ".join(s.text.strip() for s in segs)
        # Confidence = exp(mean avg_logprob) penalised by the worst no_speech_prob (a heuristic, calibrated on the tuning set).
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
