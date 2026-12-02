"""Environment-driven configuration. No secrets are hard-coded; see .env.example."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    asr_provider: str = field(default_factory=lambda: _env("ASR_PROVIDER", "mock"))
    translator: str = field(default_factory=lambda: _env("TRANSLATOR", "mock"))
    embedder: str = field(default_factory=lambda: _env("EMBEDDER", "hash"))
    reranker: str = field(default_factory=lambda: _env("RERANKER", "lexical"))
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "mock"))
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "mock"))
    price_tool: str = field(default_factory=lambda: _env("PRICE_TOOL", "mock"))
    weather_tool: str = field(default_factory=lambda: _env("WEATHER_TOOL", "mock"))
    vector_store: str = field(default_factory=lambda: _env("VECTOR_STORE", "memory"))
    retrieval_mode: str = field(default_factory=lambda: _env("RETRIEVAL_MODE", "direct"))
    allowed_approval: tuple[str, ...] = field(
        default_factory=lambda: tuple(_env("ALLOWED_APPROVAL", "approved").split(","))
    )
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL", "sqlite:///var/agri.db"))
    whatsapp_mode: str = field(default_factory=lambda: _env("WHATSAPP_MODE", "mock"))
    whatsapp_verify_token: str = field(default_factory=lambda: _env("WHATSAPP_VERIFY_TOKEN", "change-me"))
    whatsapp_app_secret: str = field(default_factory=lambda: _env("WHATSAPP_APP_SECRET", "change-me"))
    phone_hash_salt: str = field(default_factory=lambda: _env("PHONE_HASH_SALT", "change-me"))
    retention_audio_hours: int = field(default_factory=lambda: int(_env("RETENTION_AUDIO_HOURS", "24")))
    admin_tokens: str = field(default_factory=lambda: _env("ADMIN_TOKENS", "admin:admin-token,reviewer:reviewer-token,analyst:analyst-token"))
    # Confidence-gate thresholds (tuned on eval set; see docs)
    asr_min_conf: float = 0.55
    rerank_min: float = 0.30
    coverage_min: float = 0.50
    faithfulness_min: float = 0.60
    max_reply_seconds: float = 30.0
    top_k: int = 5

    def __post_init__(self) -> None:
        """Thresholds tuned on the tuning split are stored in data/thresholds.json (see evaluation/tune.py)."""
        import json
        from pathlib import Path

        f = Path(__file__).resolve().parents[1] / "data" / "thresholds.json"
        if f.exists() and not os.environ.get("IGNORE_THRESHOLDS_FILE"):
            for k, v in json.loads(f.read_text(encoding="utf-8")).items():
                if k in ("asr_min_conf", "rerank_min", "coverage_min", "faithfulness_min"):
                    setattr(self, k, float(v))

    KISAN_CALL_CENTRE = "1800-180-1551"
