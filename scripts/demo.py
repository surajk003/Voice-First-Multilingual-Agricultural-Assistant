"""Offline demo of the acceptance scenarios (mock components, placeholder KB). Run: python scripts/demo.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agri_assistant.config import Settings  # noqa: E402
from agri_assistant.pipeline import Pipeline  # noqa: E402
from tests.helpers import make_wav  # noqa: E402

pipe = Pipeline(Settings(database_url="sqlite:///:memory:"))
tmp = Path(tempfile.mkdtemp())


def voice(name: str, text: str, lang: str, conf: float, noise: bool = False) -> None:
    wav = tmp / f"{name}.wav"
    make_wav(wav, 3.0, noise_only=noise)  # SYNTHETIC tone; transcript comes from the mock-ASR sidecar
    wav.with_suffix(".json").write_text(json.dumps({"text": text, "language": lang, "confidence": conf}, ensure_ascii=False), encoding="utf-8")
    show(f"VOICE[{lang}, asr_conf={conf}] {text}", pipe.handle_audio(str(wav)))


def show(label: str, r) -> None:  # type: ignore[no-untyped-def]
    print(f"\n> {label}\n  intent={r.understanding.intent.value} entities={r.understanding.entities}")
    print(f"  decision={r.decision.action.value} reason={r.decision.reason} reply_lang={r.language} "
          f"audio={r.audio_seconds:.1f}s total={r.timings_ms['total']:.0f}ms")
    print(f"  reply: {r.answer_text}")


voice("mr_cotton", "माझ्या कापसाची पाने पिवळी पडत आहेत, काय करावे?", "mr", 0.92)
show("TEXT weak evidence", pipe.handle_text("सोयाबीन में खाद कब डालें?"))
show("TEXT price tool", pipe.handle_text("Wheat price in Pune mandi today"))
show("TEXT dosage", pipe.handle_text("कपास में कीटनाशक कितना डालें प्रति एकड़?"))
voice("noisy", "कपास", "hi", 0.2, noise=True)
print("\nNOTE: mock ASR/LLM/TTS and SAMPLE placeholder documents. Prices/weather are MOCK fixtures.")
