"""Voice-in -> voice-out latency with real ASR (faster-whisper small), real pipeline, edge-tts reply.

    python -m agri_assistant.evaluation.bench_voice --n 12
Uses the synthetic clean clips in eval/audio_synth (run bench_asr first). Reports p50/p95 total and per stage.
"""
from __future__ import annotations

import argparse
import json

from agri_assistant.evaluation.bench_e2e import STACK
from agri_assistant.evaluation.common import EVAL, load_questions, make_pipeline, save
from agri_assistant.evaluation.metrics import percentile


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()
    p = make_pipeline(**{**STACK, "asr_provider": "whisper:small", "tts_provider": "edge"})
    qs = [q for q in load_questions("test") if q["expected_action"] == "ANSWER" and (EVAL / "audio_synth" / f"{q['id']}.wav").exists()]
    qs = qs[: a.n] or [q for q in load_questions() if (EVAL / "audio_synth" / f"{q['id']}.wav").exists()][: a.n]
    rows = []
    for q in qs:
        r = p.handle_audio(str(EVAL / "audio_synth" / f"{q['id']}.wav"), session_lang=q["lang"])
        rows.append({"id": q["id"], "lang": q["lang"], "action": r.decision.action.value, "reason": r.decision.reason,
                     "asr_text": r.transcript.text if r.transcript else "", "timings_ms": r.timings_ms, "audio": bool(r.audio_path)})
        print(q["id"], r.decision.action.value, r.decision.reason, round(r.timings_ms["total"]), flush=True)
    stages: dict[str, list[float]] = {}
    for x in rows:
        for k, v in x["timings_ms"].items():
            stages.setdefault(k, []).append(v)
    out = {"n": len(rows), "note": "synthetic input audio; GPU 8 GB T1000; local qwen2.5:7b generation dominates",
           "latency_ms": {k: {"p50": percentile(v, 0.5), "p95": percentile(v, 0.95)} for k, v in stages.items()}, "rows": rows}
    print(json.dumps(out["latency_ms"]))
    print("saved", save("voice_latency", f"python -m agri_assistant.evaluation.bench_voice --n {a.n}", out))


if __name__ == "__main__":
    main()
