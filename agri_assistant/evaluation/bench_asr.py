"""ASR benchmark on SYNTHETIC (edge-tts) speech: WER by model x language x condition + confidence by condition.

    python -m agri_assistant.evaluation.bench_asr --per-lang 12 --models tiny,base,small

Audio is machine-generated, clean, single-speaker: it is NOT representative of farmers' speech. Conditions are derived
from the clean clip: noise (white noise at 10 dB SNR) and speed (x1.25 resample). Real recordings in eval/audio_real/ are
evaluated separately (NOT RUN if the folder is empty). Audio is written to eval/audio_synth/ (git-ignored).
"""
from __future__ import annotations

import argparse
import re
import wave
from pathlib import Path
from typing import Any

import numpy as np

from agri_assistant.evaluation.common import EVAL, free_gpu, load_questions, save
from agri_assistant.speech.tts import EdgeTTS

_PUNCT = re.compile(r"[\s\.,;:!?\"'()\-।॥?]+")


def norm(t: str) -> str:
    return _PUNCT.sub(" ", t.lower()).strip()


def read_wav(p: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(p)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return x, sr


def write_wav(p: Path, x: np.ndarray, sr: int) -> None:
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def variants(clean: Path, d: Path) -> dict[str, Path]:
    x, sr = read_wav(clean)
    rng = np.random.default_rng(0)
    noise = x + rng.normal(0, np.sqrt(np.mean(x**2) / 10 ** (10 / 10)), x.shape).astype(np.float32)
    idx = np.arange(0, len(x) - 1, 1.25)
    fast = np.interp(idx, np.arange(len(x)), x).astype(np.float32)
    out = {"clean": clean, "noise_10dB": d / (clean.stem + "_n.wav"), "speed_1.25x": d / (clean.stem + "_s.wav")}
    write_wav(out["noise_10dB"], noise, sr)
    write_wav(out["speed_1.25x"], fast, sr)
    return out


def main() -> None:
    import os

    import jiwer
    import torch

    tl = os.path.join(os.path.dirname(torch.__file__), "lib")
    os.add_dll_directory(tl)
    os.environ["PATH"] = tl + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel

    ap = argparse.ArgumentParser()
    ap.add_argument("--per-lang", type=int, default=12)
    ap.add_argument("--models", default="tiny,base,small")
    a = ap.parse_args()
    d = EVAL / "audio_synth"
    d.mkdir(exist_ok=True)
    qs = [q for q in load_questions() if q["expected_action"] == "ANSWER"]
    clips: list[dict[str, Any]] = []
    tts = EdgeTTS()
    for lang in ("en", "hi", "mr"):
        for q in [x for x in qs if x["lang"] == lang][: a.per_lang]:
            wav = d / f"{q['id']}.wav"
            tts.synthesize(q["question"], lang, str(wav))
            for cond, path in variants(wav, d).items():
                clips.append({"id": q["id"], "lang": lang, "cond": cond, "path": str(path), "ref": q["question"]})
    results: dict[str, Any] = {"n_clips": len(clips), "synthetic": True, "tts": "edge-tts (Microsoft neural voices)", "models": {}}
    for size in a.models.split(","):
        m = WhisperModel(size, device="cuda", compute_type="float16")
        rows = []
        for c in clips:
            segs, info = m.transcribe(read_wav(Path(c["path"]))[0], language=c["lang"], vad_filter=True, beam_size=5)
            segs = list(segs)
            hyp = " ".join(s.text.strip() for s in segs)
            conf = float(np.exp(np.mean([s.avg_logprob for s in segs])) * (1 - max(s.no_speech_prob for s in segs))) if segs else 0.0
            rows.append({**c, "hyp": hyp, "conf": conf, "wer": jiwer.wer(norm(c["ref"]), norm(hyp)) if norm(hyp) else 1.0})
        agg: dict[str, Any] = {}
        for lang in ("en", "hi", "mr"):
            for cond in ("clean", "noise_10dB", "speed_1.25x"):
                r = [x for x in rows if x["lang"] == lang and x["cond"] == cond]
                agg[f"{lang}|{cond}"] = {"n": len(r), "wer": float(np.mean([x["wer"] for x in r])), "mean_conf": float(np.mean([x["conf"] for x in r]))}
        results["models"][f"faster-whisper-{size}"] = {"wer": agg, "worst": sorted(rows, key=lambda x: -x["wer"])[:5]}
        print(size, {k: round(v["wer"], 3) for k, v in agg.items()}, flush=True)
        del m
        free_gpu()
    real = list((EVAL / "audio_real").glob("*.wav")) if (EVAL / "audio_real").exists() else []
    results["real_recordings"] = f"{len(real)} files" if real else "NOT RUN: eval/audio_real/ is empty (no consented real recordings available)"
    print("saved", save("asr", f"python -m agri_assistant.evaluation.bench_asr --per-lang {a.per_lang} --models {a.models}", results))


if __name__ == "__main__":
    main()
