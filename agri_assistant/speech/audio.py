"""Audio helpers: ffmpeg conversion (OGG/Opus <-> 16 kHz mono WAV), energy-based VAD, WAV utilities."""
from __future__ import annotations

import array
import math
import shutil
import subprocess
import wave
from pathlib import Path


def ffmpeg_exe() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:  # optional bundled binary
        import imageio_ffmpeg

        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return None


def _run(args: list[str]) -> None:
    exe = ffmpeg_exe()
    if not exe:
        raise RuntimeError("ffmpeg not found; install ffmpeg or `pip install imageio-ffmpeg`")
    subprocess.run([exe, "-y", "-loglevel", "error", *args], check=True)


def to_wav16k(src: str | Path, dst: str | Path) -> None:
    """Any audio (e.g. WhatsApp OGG/Opus) -> 16 kHz mono 16-bit WAV."""
    _run(["-i", str(src), "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(dst)])


def to_opus(src: str | Path, dst: str | Path, bitrate: str = "16k") -> None:
    """WAV -> OGG/Opus voice-optimised, low bitrate for weak networks (WhatsApp voice-note format)."""
    _run(["-i", str(src), "-c:a", "libopus", "-b:a", bitrate, "-application", "voip", "-ar", "16000", "-ac", "1", str(dst)])


def wav_duration(path: str | Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def write_wav(path: str | Path, samples: array.array, rate: int = 16000) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())


def read_wav(path: str | Path) -> tuple[array.array, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise ValueError("expected 16-bit mono WAV (run to_wav16k first)")
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
        return a, w.getframerate()


def vad_trim(samples: array.array, rate: int, frame_ms: int = 30, rel_threshold: float = 0.1) -> tuple[array.array, float]:
    """Energy-based VAD. Trims leading/trailing silence; returns (trimmed, speech_ratio).
    (Production: swap for silero-vad; same signature.)"""
    n = int(rate * frame_ms / 1000)
    if n == 0 or len(samples) < n:
        return samples, 0.0
    rms = [math.sqrt(sum(s * s for s in samples[i : i + n]) / n) for i in range(0, len(samples) - n + 1, n)]
    peak = max(rms) or 1.0
    voiced = [r > rel_threshold * peak and r > 100 for r in rms]
    if not any(voiced):
        return array.array("h"), 0.0
    first, last = voiced.index(True), len(voiced) - 1 - voiced[::-1].index(True)
    return samples[first * n : (last + 1) * n], sum(voiced) / len(voiced)
