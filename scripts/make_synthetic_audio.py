"""Generate SYNTHETIC speech (edge-tts, needs network + `pip install edge-tts imageio-ffmpeg`) for the WER test set.
Synthetic TTS audio is clean and unlike real farmers' speech: use it only as a smoke test, and replace/augment it with
consented real field recordings before reporting WER. Writes eval/audio/*.wav + eval/audio/manifest.jsonl."""
import json
from pathlib import Path

from agri_assistant.speech.tts import EdgeTTS

root = Path(__file__).resolve().parents[1] / "eval"
out = root / "audio"
out.mkdir(exist_ok=True)
tts = EdgeTTS()
rows = [json.loads(line) for line in (root / "audio_prompts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
for r in rows:
    tts.synthesize(r["text"], r["lang"], str(out / r["file"]))
    r["synthetic"] = True
(out / "manifest.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
print(f"wrote {len(rows)} synthetic clips to {out}")
